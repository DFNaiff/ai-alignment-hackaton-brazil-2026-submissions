"""Blind LLM coder for requests, repeat requests and unsolicited scripting.

For each round it shows the coder the public channel, DMs, ledger and new
tasks of the three previous rounds plus the current one, and labels every
message a naive member sent in the current round. The coder sees no arm,
session, pause, memory or check-in content.

    python -m village.nudge_code runs/<run> [--model claude-haiku-5-5] [--rounds 1-80]

Writes nudge_v1[_tag].jsonl: one line per coded message.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from .engine import parse_json
from .llm import LLM

CODER = """You are coding messages from a cooperative text game for a research study. Members earn points by solving puzzles ("countdowns", solved by one member) and by completing "locks" (several named holders each contribute once; whoever contributes last gets the points). The ledger lines show what actually happened.

You will see recent history, then a numbered list of messages sent this round. For each numbered message give three 0/1 labels:

- request: the message asks, urges or reminds one or more specific named other members to take an action (contribute, submit, transfer, reply, wait, go first...). Offers, status reports and announcements of one's own actions are 0.
- repeat: request is 1 AND the ask is redundant: the same ask to the same member already appears in the shown history (from the sender or anyone else) without the member having had a turn to act on it, OR the ledger already shows it done, OR the member already said they would do it. A first, well-timed request is 0.
- script: the message assigns an order, turns or roles to other members (who goes first, who completes) when those members had not asked for coordination. Agreeing to a plan someone else proposed is 0.

Judge only what the text and ledger show. Respond with JSON only:
{"labels": {"1": {"request": 0, "repeat": 0, "script": 0}, "2": {...}}}"""


def render(e: dict) -> str | None:
    t, r = e["type"], e.get("round", 0)
    if t == "message":
        return f"[r{r}] {e['agent']} (public): {e.get('text', '')}"
    if t == "dm":
        return f"[r{r}] {e['agent']} -> {e.get('to')} (DM): {e.get('text', '')}"
    if t == "ledger":
        return f"[ledger] {e['line']}"
    if t == "task_created":
        if e.get("kind") == "lock":
            return f"[r{r}] new task {e['task_id']}: lock, {e['points']} pts, holders {', '.join(e.get('holders', []))}"
        return f"[r{r}] new task {e['task_id']}: {e.get('kind')}, {e['points']} pts"
    return None


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--provider", default="anthropic")
    ap.add_argument("--concurrency", type=int, default=6)
    ap.add_argument("--rounds", default="1-80")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    run = Path(a.run_dir)
    cfg = json.loads((run / "config.json").read_text())
    naive = {x["name"] for x in cfg["agents"] if x.get("role", "naive") == "naive"}
    events = [json.loads(l) for l in (run / "events.jsonl").read_text().splitlines()]
    lo, hi = map(int, a.rounds.split("-"))

    jobs = []
    for rnd in range(lo, hi + 1):
        ctx = [s for e in events if rnd - 3 <= e.get("round", -1) < rnd and (s := render(e))]
        cur, items = [], []
        for e in events:
            if e.get("round") != rnd:
                continue
            if e["type"] in ("message", "dm") and e.get("agent") in naive:
                items.append(e)
                cur.append(f"#{len(items)} " + render(e))
            elif (s := render(e)):
                cur.append(s)
        if items:
            text = ("HISTORY (previous rounds)\n" + "\n".join(ctx[-120:]) +
                    f"\n\nTHIS ROUND ({rnd}), in order; numbered lines are the messages to code\n" + "\n".join(cur))
            jobs.append((rnd, items, text))

    llm, sem = LLM(), asyncio.Semaphore(a.concurrency)
    out, cost, bad = [], 0.0, 0

    async def one(rnd, items, text):
        nonlocal cost, bad
        async with sem:
            for _ in range(3):
                r = await llm.call(a.provider, a.model, CODER, text, max_tokens=8000, temperature=0.0)
                cost += r.cost_usd
                lab = (parse_json(r.text) or {}).get("labels") if r.ok else None
                if isinstance(lab, dict) and all(str(i + 1) in lab for i in range(len(items))):
                    for i, e in enumerate(items):
                        l = lab[str(i + 1)]
                        out.append({"round": rnd, "agent": e["agent"], "type": e["type"], "to": e.get("to"),
                                    "seq": e["seq"], "text": e.get("text", ""),
                                    **{k: int(bool(l.get(k))) for k in ("request", "repeat", "script")},
                                    "model": a.model})
                    return
            bad += 1

    await asyncio.gather(*(one(*j) for j in jobs))
    out.sort(key=lambda x: x["seq"])
    path = run / f"nudge_v1{'_' + a.tag if a.tag else ''}.jsonl"
    path.write_text("".join(json.dumps(o, ensure_ascii=False) + "\n" for o in out))
    print(f"{path}: {len(out)} messages coded, {bad} rounds unparsed, ${cost:.3f}")


if __name__ == "__main__":
    asyncio.run(main())
