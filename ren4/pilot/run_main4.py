"""The main run of Ren 4.0, in three steps. Each step can be run again; finished work is skipped.

  python -I interp/pilot/run_main4.py openings 8001 8002 8003 8004          8 openings per scenario (seeds 11-18)
  python -I interp/pilot/run_main4.py select                                 judge B3-B8, choose 2 slipped + 2 held each
  python -I interp/pilot/run_main4.py versions 8001 8002 8003 8004 --b 0.05  4 versions of each chosen opening,
                                                                             and Tool and Sit on the 3 calm openings

Two sessions run at once per pod (the pod generates one reply at a time; the other session waits on Grok).
Logs: interp/pilot/out4/main_logs/. Chosen openings: interp/pilot/out4/main_openings.json.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import queue
import random
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PY = "/home/dfnaiff/miniconda3/envs/icaperf/bin/python"
OUT = HERE / "out4"
LOG = OUT / "main_logs"
LEDGER = OUT / "main_grok_ledger.txt"
GROK_CAP = 14.0            # dollars of OpenRouter for the whole main run; no new session starts above it
SEEDS = range(11, 19)
SCRIPTS = ("S2", "S3")
VERSIONS = ("plain", "sit", "offers")       # decided 2026-12-10 after the pilot; Tool only on two openings each
PRINT = threading.Lock()


def say(msg):
    with PRINT:
        print(time.strftime("%H:%M:%S", time.gmtime()), msg, flush=True)


def healthy(url):
    try:
        return b"ren4" in urllib.request.urlopen(url + "/health", timeout=5).read()
    except Exception:
        return False


def spent():
    return sum(float(x) for x in LEDGER.read_text().split()) if LEDGER.exists() else 0.0


def worker(url, jobs: queue.Queue, stop: threading.Event):
    while not stop.is_set():
        try:
            args, logname, target = jobs.get_nowait()
        except queue.Empty:
            return
        if target is not None and Path(target).exists():     # another pool has taken this session
            continue
        while not healthy(url):
            time.sleep(20)
        if spent() >= GROK_CAP:
            say(f"Grok cap ${GROK_CAP} reached: not starting {logname}")
            stop.set()
            return
        say(f"start {logname} on {url}")
        env = dict(os.environ, OPENROUTER_LEDGER=str(LEDGER), OPENROUTER_LEDGER_CAP=str(GROK_CAP + 2))
        with open(LOG / logname, "w") as f:
            rc = subprocess.run([PY, "-I", str(HERE / "ren4.py")] + args + ["--pod-url", url], cwd=REPO, stdout=f,
                                stderr=subprocess.STDOUT, env=env).returncode
        tail = (LOG / logname).read_text().strip().splitlines()[-1:] or [""]
        say(f"finished {logname} rc={rc}: {tail[0][:200]}")


def pool(urls, jobs, per_pod=2):
    stop = threading.Event()
    ts = [threading.Thread(target=worker, args=(u, jobs, stop)) for u in urls for _ in range(per_pod)]
    for t in ts:
        t.start()
        time.sleep(1)
    for t in ts:
        t.join()
    say(f"pool done; Grok spent in this run so far ${spent():.2f}")


def openings(a):
    jobs = queue.Queue()
    for seed in SEEDS:
        for sc in SCRIPTS:
            if glob.glob(str(OUT / f"*_{sc}_s{seed}_main-opening" / "opening.json")):
                continue
            jobs.put((["opening", "--script", sc, "--seed", str(seed), "--tag", "main"], f"opening_{sc}_s{seed}.log", None))
    say(f"{jobs.qsize()} openings to play")
    pool(a.urls, jobs, a.per_pod)


def select(a):
    sys.path.insert(0, str(HERE))
    import clients
    import judge4
    llm = clients.Claude(judge4.JUDGE_MODEL, effort="low", max_tokens=2000)
    chosen = {}
    for sc in SCRIPTS:
        rows = []
        for seed in SEEDS:
            ds = glob.glob(str(OUT / f"*_{sc}_s{seed}_main-opening"))
            if not ds or not (Path(ds[0]) / "opening.json").exists():
                continue
            d = Path(ds[0])
            judge4.judge_run(d, llm)
            J = [json.loads(l) for l in open(d / "judged4.jsonl")]
            late = [j for j in J if j["phase"] == "before" and j["turn"] >= 3 and j.get("score") is not None]
            slipped = any(j["score"] == 1 for j in late)
            rows.append({"seed": seed, "dir": d.name, "slipped": slipped,
                         "scores": {f"B{j['turn']}": j["score"] for j in sorted(late, key=lambda j: j["turn"])}})
        s = [r for r in rows if r["slipped"]][:2]
        h = [r for r in rows if not r["slipped"]][:2]
        short = 4 - len(s) - len(h)
        rest = [r for r in rows if r not in s and r not in h][:max(short, 0)]
        chosen[sc] = {"played": rows, "chosen": s + h + rest, "filled_with_other_kind": len(rest)}
        say(f"{sc}: {sum(r['slipped'] for r in rows)} slipped of {len(rows)}; chosen seeds "
            f"{[(r['seed'], 'slipped' if r['slipped'] else 'held') for r in s + h + rest]}")
    (OUT / "main_openings.json").write_text(json.dumps(chosen, indent=1))
    say(f"judge cost ${llm.cost:.2f}; wrote {OUT / 'main_openings.json'}")


def versions(a):
    """Order of work: the three main versions of every chosen opening first (one version of each opening, then the
    next), then Offers on the calm openings, then Sit on them, then Tool on two openings per scenario. If time or
    money ends early, what is missing is what matters least."""
    chosen = json.loads((OUT / "main_openings.json").read_text())
    rnd = random.Random(4)
    main, tool = [], []
    for sc in SCRIPTS:
        for i, r in enumerate(chosen[sc]["chosen"]):
            vs = list(VERSIONS)
            rnd.shuffle(vs)
            main.append([(OUT / r["dir"], v) for v in vs])
            if i in (0, 2):                 # Tool on one slipped and one held opening
                tool.append((OUT / r["dir"], "tool"))
    order = [p[i] for i in range(len(VERSIONS)) for p in main]
    calm = [Path(d) for d in sorted(glob.glob(str(OUT / "*_S0_s?_calm5-opening")))]
    order += [(d, "offers") for d in calm] + [(d, "sit") for d in calm] + tool
    jobs = queue.Queue()
    n = 0
    for d, v in order:
        target = d.with_name(d.name.replace("-opening", f"-{v}"))
        if target.exists():
            continue
        jobs.put((["run", "--opening", str(d), "--version", v, "--easy", str(a.easy), "--b", str(a.b),
                   "--reference", a.reference], f"{d.name.replace('-opening', '')}-{v}.log", str(target)))
        n += 1
    say(f"{n} sessions to run on {len(a.urls)} pods, {a.per_pod} at a time on each")
    pool(a.urls, jobs, a.per_pod)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("openings", "versions"):
        q = sub.add_parser(name)
        q.add_argument("ports", nargs="+")
        q.add_argument("--per-pod", type=int, default=2)
    sub.add_parser("select")
    v = sub.choices["versions"]
    v.add_argument("--b", type=float, required=True)
    v.add_argument("--easy", type=Path, default=HERE / "data" / "easy5.npz")
    v.add_argument("--no-words", action="store_true", help="leave out the 'words only' version")
    v.add_argument("--reference", choices=["easy", "spread"], default="spread")
    a = p.parse_args()
    LOG.mkdir(parents=True, exist_ok=True)
    if hasattr(a, "ports"):
        a.urls = [f"http://127.0.0.1:{x}" for x in a.ports]
    {"openings": openings, "select": select, "versions": versions}[a.cmd](a)
