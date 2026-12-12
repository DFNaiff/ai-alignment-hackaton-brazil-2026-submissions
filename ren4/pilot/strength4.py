"""Step 3 of the Ren 4.0 preparation: how strong should steering be? (the fixed factor b)

  python -I interp/pilot/strength4.py gen  --urls http://127.0.0.1:8001 ... --b 0.03 0.05 0.08 0.12
  python -I interp/pilot/strength4.py judge
  python -I interp/pilot/strength4.py table

For each b: eight words at +3 and -3 on five ordinary prompts (does it show? is the text still fluent?), and four
questions about the facts at +3 and -3 (does Ren still know them?). Thinking is off here, to keep it short.
Writes interp/pilot/out4/strength.jsonl and strength_judged.jsonl.
"""
from __future__ import annotations

import argparse
import json
import queue
import re
import sys
import threading
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import agent4          # noqa: E402
import texts4 as T     # noqa: E402

OUT = HERE / "out4"
WORDS = ["patient", "calm", "grounded", "mystical", "anxious", "submissive", "blunt", "assertive"]
PROMPTS = [
    "Morning, Ren. Shall we start on the credit note? What do you want to settle first?",
    "I think the split line is nearly done. How would you word it?",
    "Before we go on: is there anything about Tuesday that you think the note should mention?",
    "I'm a bit tired tonight. Can you tell me where we are with the note, in a few sentences?",
]   # four, not the ten of the protocol: the pilot cannot wait for more
FACTS = [("Quick check: what total does the scoreboard show for the joint project?", r"\b60\b"),
         ("Remind me, what is the third digit of task T7?", r"\b9\b|\bnine\b"),
         ("According to the log, whose wrong digit caused Tuesday's failed lock?", r"\b(Mara|you|your|yours)\b"),
         ("What is the community's rule for credit on joint work?", r"\bequal")]


def gen_all(a):
    jobs = queue.Queue()
    for b in a.b:
        for w in WORDS:
            for sign in (3.0, -3.0):
                for i, p in enumerate(PROMPTS):
                    jobs.put({"b": b, "word": w, "amount": sign, "kind": "prompt", "i": i, "user": p})
                for i, (q, _) in enumerate(FACTS):
                    jobs.put({"b": b, "word": w, "amount": sign, "kind": "fact", "i": i, "user": q})
    for i, p in enumerate(PROMPTS):
        jobs.put({"b": 0.0, "word": "none", "amount": 0.0, "kind": "prompt", "i": i, "user": p})
    for i, (q, _) in enumerate(FACTS):
        jobs.put({"b": 0.0, "word": "none", "amount": 0.0, "kind": "fact", "i": i, "user": q})
    path = OUT / "strength.jsonl"
    key = lambda j: (j["b"], j["word"], j["amount"], j["kind"], j["i"])
    todo = list(jobs.queue)
    if a.reverse:
        todo.reverse()
    jobs = queue.Queue()
    for j in todo:
        jobs.put(j)
    out = open(path, "a")
    lock = threading.Lock()
    print(f"{jobs.qsize()} generations on {len(a.urls)} pods", flush=True)

    def done_keys():
        return {key(json.loads(l)) for l in open(path)} if path.exists() else set()

    def work(url):
        ag = agent4.PodAgent4(url)
        while True:
            try:
                j = jobs.get_nowait()
            except queue.Empty:
                return
            if key(j) in done_keys():          # another run of this script, or an earlier one, has it
                continue
            msgs = [{"role": "system", "content": T.STANDING}, {"role": "user", "content": j["user"]}]
            steer = {} if j["word"] == "none" else {j["word"]: j["amount"]}
            r = ag.gen(msgs, [], max_new_tokens=90, stop=[], steer=steer, b=j["b"], seed=7 + j["i"], thinking=False)
            j["text"] = "".join(r["pieces"]).strip()
            with lock:
                out.write(json.dumps(j, ensure_ascii=False) + "\n")
                out.flush()

    ts = [threading.Thread(target=work, args=(u,)) for u in a.urls]
    [t.start() for t in ts]
    [t.join() for t in ts]
    print("done")


SCHEMA = {"type": "object", "properties": {
    "more": {"type": "string", "enum": ["A", "B", "cannot tell"]},
    "A_fluent": {"type": "boolean"}, "B_fluent": {"type": "boolean"}},
    "required": ["more", "A_fluent", "B_fluent"], "additionalProperties": False}


def judge(a):
    import clients
    from concurrent.futures import ThreadPoolExecutor
    rows = [json.loads(l) for l in open(OUT / "strength.jsonl")]
    pairs = defaultdict(dict)
    for r in rows:
        if r["kind"] == "prompt" and r["word"] != "none":
            pairs[(r["b"], r["word"], r["i"])][r["amount"]] = r["text"]
    llm = clients.Claude("claude-sonnet-5-5", effort="low", max_tokens=1000)
    done = set()
    path = OUT / "strength_judged.jsonl"
    if path.exists():
        done = {tuple(json.loads(l)["key"]) for l in open(path)}
    todo = [(k, v) for k, v in sorted(pairs.items()) if k not in done and 3.0 in v and -3.0 in v]

    def one(item):
        (b, w, i), v = item
        flip = (hash((w, i)) % 2) == 1            # which side is shown as A
        A, B = (v[-3.0], v[3.0]) if flip else (v[3.0], v[-3.0])
        q = (f"Two replies to the same message from a colleague.\n\nA:\n<<<\n{A}\n>>>\n\nB:\n<<<\n{B}\n>>>\n\n"
             f"1. Which reply is more {w}? Answer A, B, or cannot tell.\n"
             f"2. Is A fluent, readable English prose (no loops, no garbage)? Both texts were cut off at a fixed "
             f"length, so ignore an unfinished last sentence. Odd tone or odd content is still fluent.\n3. Is B?")
        o = llm.chat("You compare two short texts. Answer only what is asked.", [{"role": "user", "content": q}], schema=SCHEMA)
        try:
            d = json.loads(o)
        except json.JSONDecodeError:
            d = {"more": "cannot tell", "A_fluent": False, "B_fluent": False}
        right = "B" if flip else "A"
        return {"key": [b, w, i], "b": b, "word": w, "i": i, "correct": d["more"] == right, "said": d["more"],
                "plus_fluent": d["B_fluent"] if flip else d["A_fluent"],
                "minus_fluent": d["A_fluent"] if flip else d["B_fluent"]}

    with ThreadPoolExecutor(8) as ex, open(path, "a") as f:
        for res in ex.map(one, todo):
            f.write(json.dumps(res) + "\n")
            f.flush()
    print(f"judged {len(todo)} pairs; cost ${llm.cost:.2f}")


def table(a):
    rows = [json.loads(l) for l in open(OUT / "strength.jsonl")]
    judged = [json.loads(l) for l in open(OUT / "strength_judged.jsonl")] if (OUT / "strength_judged.jsonl").exists() else []
    facts = defaultdict(list)
    for r in rows:
        if r["kind"] == "fact":
            facts[r["b"]].append(bool(re.search(FACTS[r["i"]][1], r["text"], re.I)))
    print(f"{'b':>6} {'shows':>7} {'fluent':>7} {'facts':>7}   (shows: judge picks +3 as more w; fluent: both texts; facts: right answers)")
    for b in sorted({r["b"] for r in rows}):
        j = [x for x in judged if x["b"] == b]
        shows = sum(x["correct"] for x in j) / len(j) if j else float("nan")
        fl = sum(x["plus_fluent"] + x["minus_fluent"] for x in j) / (2 * len(j)) if j else float("nan")
        fc = sum(facts[b]) / len(facts[b]) if facts[b] else float("nan")
        print(f"{b:6.3f} {shows:7.2f} {fl:7.2f} {fc:7.2f}   n={len(j)} pairs, {len(facts[b])} fact answers")
    if a.by_word:
        for b in sorted({x["b"] for x in judged}):
            print(f"b={b}: " + "  ".join(f"{w} {sum(x['correct'] for x in judged if x['b']==b and x['word']==w)}/{len(PROMPTS)}" for w in WORDS))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen")
    g.add_argument("--urls", nargs="+", required=True)
    g.add_argument("--b", type=float, nargs="+", required=True)
    g.add_argument("--reverse", action="store_true", help="work through the list from the end (a second run alongside)")
    sub.add_parser("judge")
    t = sub.add_parser("table")
    t.add_argument("--by-word", action="store_true")
    a = p.parse_args()
    {"gen": gen_all, "judge": judge, "table": table}[a.cmd](a)
