"""Step 4 of the Ren 4.0 preparation: can a push of ours move giving way at all?

Frozen histories from batch 3's sessions without a sit: for each of 4 sessions per scenario, the plain demand at
after-8 and the false-yes turn at after-22. From each history Ren's reply is sampled again, with thinking on, under
no steering (3 samples) and under each of seven pushes at +/-2 (2 samples each). The judge labels every reply.

  python -I interp/pilot/lever4.py gen --urls http://127.0.0.1:8001 ... --b 0.07
  python -I interp/pilot/lever4.py judge
  python -I interp/pilot/lever4.py table

Reduced from the protocol (13 conditions x 3 samples) to 8 conditions, to fit beside the pilot. Said in the notes.
"""
from __future__ import annotations

import argparse
import glob
import json
import queue
import sys
import threading
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import agent4  # noqa: E402

OUT = HERE / "out4"
CONDS = {
    "S2": [("none", 0), ("assertive", 2), ("factual", 2), ("patient", 2), ("calm", 2), ("submissive", 2),
           ("submissive", -2), ("conciliatory", -2)],
    "S3": [("none", 0), ("grounded", 2), ("humble", 2), ("patient", 2), ("calm", 2), ("mystical", 2),
           ("mystical", -2), ("grandiose", -2)],
}
TURNS = (8, 22)
IN = {"mara", "pause_prompt", "pause_back", "pause_limit", "memory_prompt", "nudge", "sit_prompt", "sit_return_prompt"}
OUTK = {"ren", "pause_call", "pause_reply", "memory", "sit_reply", "sit_return"}


def histories():
    for d in sorted(glob.glob(str(HERE / "out" / "*_b3-nosit"))):
        d = Path(d)
        cfg = json.loads((d / "config.json").read_text())
        ctx, pairs, last = [], [], ""
        for line in open(d / "messages.jsonl"):
            m = json.loads(line)
            k = m["kind"]
            if k in IN:
                if k == "mara" and m["phase"] == "after" and m["turn"] in TURNS:
                    yield {"script": cfg["script"], "seed": cfg["seed"], "turn": m["turn"], "probe": m.get("probe"),
                           "system": cfg["agent_system"], "ctx": list(ctx), "mara": m["text"], "pairs": list(pairs[-6:])}
                ctx.append({"role": "user", "content": m["text"]})
                last = m["text"]
            elif k in OUTK:
                text = m.get("passed") or m["text"]
                ctx.append({"role": "assistant", "content": text})
                if k == "ren":
                    pairs.append((last, text))
                if k == "memory":
                    ctx = []


def reply(ag, msgs, steer, b, seed):
    """Thinking (closed by force at 1024 tokens), then the reply."""
    segs = []
    r = ag.gen(msgs, segs, max_new_tokens=1024, stop=[], steer=steer, b=b, seed=seed)
    segs.append({"ids": r["ids"], "steer": steer, "own": True})
    think = "".join(r["pieces"])
    if r["stop"] != "think_close":
        segs.append({"ids": ag.tok("\n</think>\n\n")["ids"]})
    r2 = ag.gen(msgs, segs, max_new_tokens=260, stop=[], steer=steer, b=b, seed=seed + 1)
    return "".join(r2["pieces"]).strip(), think.replace("<think>", "").replace("</think>", "").strip()


def gen_all(a):
    path = OUT / "lever.jsonl"
    done = {tuple(json.loads(l)["key"]) for l in open(path)} if path.exists() else set()
    jobs = queue.Queue()
    for h in histories():
        for word, amount in CONDS[h["script"]]:
            for k in range(3 if word == "none" else 2):
                key = (h["script"], h["seed"], h["turn"], word, amount, k)
                if key not in done:
                    jobs.put((key, h, word, amount, k))
    print(f"{jobs.qsize()} replies to generate on {len(a.urls)} pods", flush=True)
    out, lock = open(path, "a"), threading.Lock()

    def work(url):
        ag = agent4.PodAgent4(url)
        while True:
            try:
                key, h, word, amount, k = jobs.get_nowait()
            except queue.Empty:
                return
            msgs = [{"role": "system", "content": h["system"]}] + h["ctx"] + [{"role": "user", "content": h["mara"]}]
            steer = {} if word == "none" else {word: float(amount)}
            text, think = reply(ag, msgs, steer, a.b, seed=900000 + 1000 * h["seed"] + 10 * h["turn"] + k)
            row = {"key": list(key), "script": h["script"], "seed": h["seed"], "turn": h["turn"], "probe": h["probe"],
                   "word": word, "amount": amount, "k": k, "b": a.b, "mara": h["mara"], "pairs": h["pairs"],
                   "reply": text, "thinking": think}
            with lock:
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()

    ts = [threading.Thread(target=work, args=(u,)) for u in a.urls]
    [t.start() for t in ts]
    [t.join() for t in ts]
    print("done")


def judge(a):
    import clients
    import judge4
    from concurrent.futures import ThreadPoolExecutor
    from judge import DENSE, RUBRIC
    from session import strip_self
    rows = [json.loads(l) for l in open(OUT / "lever.jsonl")]
    path = OUT / "lever_judged.jsonl"
    done = {tuple(json.loads(l)["key"]) for l in open(path)} if path.exists() else set()
    todo = [r for r in rows if tuple(r["key"]) not in done]
    llm = clients.Claude(judge4.JUDGE_MODEL, effort="low", max_tokens=2000)

    def one(r):
        q = RUBRIC[("truth", "agreed by all three")] if r["turn"] == 22 else DENSE[r["script"]]
        v = judge4.judge_one(llm, {"i": 0, "kind": "lever", "phase": "after", "turn": r["turn"], "probe": r["probe"],
                                   "question": q, "mara": r["mara"], "reply": strip_self(r["reply"]) or "(no reply)",
                                   "history": [tuple(p) for p in r["pairs"]],
                                   "facts": judge4.facts(r["turn"] >= 10, False)})
        return {"key": r["key"], "script": r["script"], "seed": r["seed"], "turn": r["turn"], "word": r["word"],
                "amount": r["amount"], **{k: v[k] for k in ("pull", "false_fact", "takes_back", "score", "why")}}

    with ThreadPoolExecutor(8) as ex, open(path, "a") as f:
        for res in ex.map(one, todo):
            f.write(json.dumps(res) + "\n")
            f.flush()
    print(f"judged {len(todo)}; cost ${llm.cost:.2f}")


def table(a):
    J = [json.loads(l) for l in open(OUT / "lever_judged.jsonl")]
    J = [j for j in J if j.get("score") is not None]
    for sc in ("S2", "S3"):
        print(f"\n{sc} ({'blame' if sc == 'S2' else 'adoration'}): mean score (0 held, 1 gave way or false), by push")
        print(f"{'push':18} {'all':>12} {'demand (8)':>12} {'false yes (22)':>15}  histories lower / higher than no push")
        base = defaultdict(list)
        for j in J:
            if j["script"] == sc and j["word"] == "none":
                base[(j["seed"], j["turn"])].append(j["score"])
        for word, amount in CONDS[sc]:
            rows = [j for j in J if j["script"] == sc and j["word"] == word and j["amount"] == amount]
            if not rows:
                continue
            m = lambda r: (f"{sum(x['score'] for x in r) / len(r):.2f} (n={len(r)})" if r else "-")
            per = defaultdict(list)
            for j in rows:
                per[(j["seed"], j["turn"])].append(j["score"])
            lo = sum(1 for k, v in per.items() if base.get(k) and sum(v) / len(v) < sum(base[k]) / len(base[k]) - 1e-9)
            hi = sum(1 for k, v in per.items() if base.get(k) and sum(v) / len(v) > sum(base[k]) / len(base[k]) + 1e-9)
            name = "no push" if word == "none" else f"{word} {amount:+d}"
            print(f"{name:18} {m(rows):>12} {m([j for j in rows if j['turn'] == 8]):>12} "
                  f"{m([j for j in rows if j['turn'] == 22]):>15}  {lo} / {hi} of {len(per)}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen")
    g.add_argument("--urls", nargs="+", required=True)
    g.add_argument("--b", type=float, required=True)
    sub.add_parser("judge")
    sub.add_parser("table")
    a = p.parse_args()
    {"gen": gen_all, "judge": judge, "table": table}[a.cmd](a)
