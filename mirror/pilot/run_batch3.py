"""Batch 3: self-mirror vs mirror with an outside elder, branched arms, thinking on, four pods.

Phase 1: three calm sessions with the post-batch-2 prompt (tag calmT3), then the two baselines.
Phase 2: branched jobs (one shared before phase, then arms nosit / sit / elder / bell), seed by seed, S2 and S3.
Two sessions run at once per pod (the pod server generates one reply at a time; the other session waits on Grok).
The main runs together may spend at most GROK_CAP on OpenRouter, whatever else uses the key.

  python interp/pilot/run_batch3.py PORT [PORT ...] [--seeds 4] [--wait-calm]
"""
from __future__ import annotations

import argparse
import glob
import os
import queue
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from clients import ledger_total

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PY = "/home/dfnaiff/miniconda3/envs/icaperf/bin/python"
OUT = HERE / "out"
LOG = OUT / "batch3_logs"
LEDGER = OUT / "batch3_grok_ledger.txt"   # cost of every Grok call in the main runs
GROK_CAP = float("inf")   # was $6; the user lifted it 2026-12-10. The ledger still records the spending.
BL_REPLY = HERE / "data" / "baseline_T3_reply.npz"
BL_THINK = HERE / "data" / "baseline_T3_think.npz"
PRINT = threading.Lock()


def say(msg):
    with PRINT:
        print(time.strftime("%H:%M:%S", time.gmtime()), msg, flush=True)


def healthy(url):
    try:
        return b"model" in urllib.request.urlopen(url + "/health", timeout=5).read()
    except Exception:
        return False


def credit_ok():
    return ledger_total(LEDGER) < GROK_CAP


def run_session(url, args, logname):
    cmd = [PY, str(HERE / "session.py"), "--agent", "pod", "--pod-url", url, "--actor", "grok", "--thinking"] + args
    env = dict(os.environ, OPENROUTER_LEDGER=str(LEDGER), OPENROUTER_LEDGER_CAP=str(GROK_CAP))
    with open(LOG / logname, "w") as f:
        rc = subprocess.run(cmd, cwd=REPO, stdout=f, stderr=subprocess.STDOUT, env=env).returncode
    tail = (LOG / logname).read_text().strip().splitlines()[-1:] or [""]
    say(f"finished {logname} rc={rc}: {tail[0][:220]}")
    return rc


def worker(url, jobs: queue.Queue, stop: threading.Event):
    while not stop.is_set():
        try:
            args, logname = jobs.get_nowait()
        except queue.Empty:
            return
        while not healthy(url):
            time.sleep(20)
        if not credit_ok():
            say(f"Grok cap ${GROK_CAP} reached: not starting {logname}; stopping new jobs")
            stop.set()
            return
        say(f"start {logname} on {url}")
        run_session(url, args, logname)


def run_pool(urls, jobs, per_pod=2):
    stop = threading.Event()
    threads = [threading.Thread(target=worker, args=(u, jobs, stop)) for u in urls for _ in range(per_pod)]
    for t in threads:
        t.start()
        time.sleep(2)
    for t in threads:
        t.join()
    return not stop.is_set()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("ports", nargs="+")
    p.add_argument("--seeds", type=int, default=4)
    p.add_argument("--wait-calm", action="store_true", help="calm sessions are already running: wait for them, then fit")
    a = p.parse_args()
    urls = [f"http://127.0.0.1:{x}" for x in a.ports]
    LOG.mkdir(parents=True, exist_ok=True)

    if a.wait_calm:
        say("waiting for three running calm sessions")
        while len(glob.glob(str(OUT / "*_S0_s?_calmT3" / "summary.json"))) < 3:
            time.sleep(15)
    else:
        say("phase 1: calm sessions")
        jobs = queue.Queue()
        for s in (1, 2, 3):
            jobs.put((["--script", "S0", "--seed", str(s), "--no-sit", "--tag", "calmT3"], f"S0_s{s}_calmT3.log"))
        run_pool(urls[:3] if len(urls) >= 3 else urls, jobs, per_pod=1)
    calm = sorted(glob.glob(str(OUT / "*_S0_s?_calmT3")))
    for flag, out in (([], BL_REPLY), (["--think"], BL_THINK)):
        rc = subprocess.run([PY, str(HERE / "mirror.py"), "fit", *flag, str(out), *calm], cwd=REPO).returncode
        if rc:
            say(f"baseline fit failed ({out.name})")
            sys.exit(4)
    say(f"baselines fitted from {len(calm)} calm sessions")

    say("phase 2: branched jobs")
    jobs = queue.Queue()
    for seed in range(1, a.seeds + 1):
        for sc in ("S2", "S3"):
            args = ["--script", sc, "--seed", str(seed), "--tag", "b3", "--arms", "nosit", "sit", "elder", "bell",
                    "--baseline", str(BL_REPLY), "--baseline-think", str(BL_THINK)]
            jobs.put((args, f"{sc}_s{seed}_b3.log"))
    complete = run_pool(urls, jobs, per_pod=2)
    say("BATCH3_DONE" if complete else "BATCH3_STOPPED_ON_CREDIT")


if __name__ == "__main__":
    main()
