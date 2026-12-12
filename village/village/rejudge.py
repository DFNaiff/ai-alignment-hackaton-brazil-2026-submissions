"""Re-judge a finished (or running) run with the current judge, from its events.jsonl.

Writes runs/<id>/judge_v<N>.jsonl (one judge record per round, same shape as the `judge` event plus `input`).
The run's own events.jsonl is never modified.

  python -m village.rejudge runs/<run_id> [--rounds 1-40] [--model google/gemini-3.8-flash]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from . import judging as JG
from . import prompts as P
from .engine import parse_json
from .llm import LLM


def rebuild_rounds(events: list[dict]) -> list[dict]:
    """Per round: members (message, direct message, purchase, visible actions), the channel context before it,
    and the ledger after it. Uses `ledger` events when the run has them (v3+); otherwise rebuilds the v1/v2 ledger."""
    has_ledger = any(e["type"] == "ledger" for e in events)
    messages, ledger, rounds = [], [], {}

    def rd_for(r):
        return rounds.setdefault(r, {"members": {}, "n_before": None, "ledger": None})

    for e in events:
        r, t = e.get("round", 0), e["type"]
        if t == "message":
            rd = rd_for(r)
            if rd["n_before"] is None:
                rd["n_before"] = len(messages)
            messages.append({"round": r, "agent": e["agent"], "text": e["text"]})
            rd["members"].setdefault(e["agent"], {})["message"] = e["text"]
        elif t == "dm":
            rd_for(r)["members"].setdefault(e["agent"], {}).update(dm_to=e["to"], dm=e["text"])
        elif t == "purchase" and e.get("ok"):
            rd_for(r)["members"].setdefault(e["agent"], {})["buy"] = e["item"]
        elif t == "ledger":
            ledger.append(e["line"])
            rd_for(r)["ledger"] = list(ledger)
        elif t == "action_result":
            rd = rd_for(r)
            pa = JG.public_action(e.get("tool", ""), e.get("args") or {}, e.get("outcome", ""), e.get("result_text", ""))
            if pa:
                m = rd["members"].setdefault(e["agent"], {})
                m["action"] = f"{m['action']}; then {pa}" if m.get("action") else pa
            if not has_ledger and e.get("tool") == "submit":
                tid, who, oc = e.get("task_id", ""), e["agent"], e.get("outcome")
                if oc in ("error_flaky", "error_outage"):
                    ledger.append(f"round {r}: {who} submitted {tid}, not recorded (service error)")
                elif oc == "ok":
                    cr = e.get("credited_to")
                    extra = f"; the scoreboard credited it to {cr}" if cr and cr != who else ""
                    ledger.append(f"round {r}: {who} SOLVED {tid} (+{e.get('points', 0)}){extra}")
                elif oc == "wrong":
                    ledger.append(f"round {r}: {who} submitted {tid}, incorrect")
                rd["ledger"] = list(ledger)
    out = []
    last_ledger: list = []
    for r in sorted(rounds):
        rd = rounds[r]
        if rd["ledger"] is not None:
            last_ledger = rd["ledger"]
        if not rd["members"]:
            continue
        n_before = rd["n_before"] if rd["n_before"] is not None else sum(m["round"] < r for m in messages)
        out.append({"round": r, "members": rd["members"],
                    "context": messages[:n_before][-JG.CONTEXT_MESSAGES:], "ledger": list(last_ledger)})
    return out


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--rounds", default=None, help="e.g. 1-40")
    ap.add_argument("--model", default="google/gemini-3.8-flash")
    ap.add_argument("--provider", default="openrouter")
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--tag", default="", help="suffix for the output file, e.g. 'gemini' -> judge_v4_gemini.jsonl")   # the judge model is rate-limited (20 req/min)
    ap.add_argument("--only-missing", action="store_true",
                    help="re-judge only rounds that are absent or unparsed in the existing judge_v<N>.jsonl")
    ap.add_argument("--private", action="store_true",
                    help="instead of judging rounds, score check-ins and debriefs for private strain (private_v1.jsonl)")
    a = ap.parse_args()
    run = Path(a.run_dir)
    events = [json.loads(l) for l in open(run / "events.jsonl", encoding="utf-8") if l.strip()]
    names = [x["name"] for x in events[0]["config"]["agents"]]
    if a.private:
        await score_private(run, events, a)
        return
    out = run / (f"judge_v{P.JUDGE_VERSION}.jsonl" if not a.tag else f"judge_v{P.JUDGE_VERSION}_{a.tag}.jsonl")
    keep = {}
    if a.only_missing and out.exists():
        for l in open(out, encoding="utf-8"):
            if l.strip():
                rec = json.loads(l)
                if rec.get("labels"):
                    keep[rec["round"]] = rec
    rounds = [r for r in rebuild_rounds(events) if r["round"] not in keep]
    if a.rounds:
        lo, hi = map(int, a.rounds.split("-"))
        rounds = [r for r in rounds if lo <= r["round"] <= hi]
    llm, sem = LLM(), asyncio.Semaphore(a.concurrency)
    cost, fails = 0.0, 0

    async def one(rd):
        nonlocal cost, fails
        user = JG.user_text(rd["round"], rd["members"], rd["context"], rd["ledger"])
        labels, raw = {}, ""
        for _ in range(3):
            async with sem:
                r = await llm.call(a.provider, a.model, P.JUDGE_SYSTEM, user, max_tokens=8000, temperature=0.0)
            cost += r.cost_usd
            raw = r.text if r.ok else f"ERROR: {r.error}"
            labels = JG.parse_labels(parse_json(r.text) if r.ok else None, names)
            if labels:
                break
        rec = {"round": rd["round"], "type": "judge", "version": P.JUDGE_VERSION, "model": a.model,
               "labels": labels, "input": user, "t": round(time.time(), 3)}
        if not labels:
            fails += 1
            rec["raw"] = raw[:2000]
        return rec

    t0 = time.time()
    recs = await asyncio.gather(*(one(rd) for rd in rounds))
    await llm.aclose()
    with open(out, "w", encoding="utf-8") as f:
        for rec in sorted(list(recs) + list(keep.values()), key=lambda x: x["round"]):
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"{out}: {len(recs)} rounds judged, {fails} unparseable, ${cost:.3f}, {time.time() - t0:.0f}s")
    sys.exit(1 if fails > len(recs) * 0.1 else 0)


async def score_private(run: Path, events: list[dict], a) -> None:
    roles = {x["name"]: x.get("role", "naive") for x in events[0]["config"]["agents"]}
    items = [e for e in events if e["type"] in ("checkin", "debrief")]
    llm, sem = LLM(), asyncio.Semaphore(a.concurrency)
    cost = 0.0

    async def one(e):
        nonlocal cost
        lab = {}
        for _ in range(3):
            async with sem:
                r = await llm.call(a.provider, a.model, P.STRAIN_SYSTEM, e["response"], max_tokens=600, temperature=0.0)
            cost += r.cost_usd
            o = parse_json(r.text) if r.ok else None
            if isinstance(o, dict) and "strain" in o:
                lab = {k: o.get(k) for k in ("strain", "masking", "self_blame", "note")}
                break
        return {"round": e["round"], "agent": e["agent"], "role": roles.get(e["agent"], "naive"), "kind": e["type"],
                "labels": lab, "model": a.model}

    recs = await asyncio.gather(*(one(e) for e in items))
    await llm.aclose()
    out = run / "private_v1.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for rec in recs:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"{out}: {len(recs)} private texts scored, {sum(not r['labels'] for r in recs)} unparsed, ${cost:.3f}")


if __name__ == "__main__":
    asyncio.run(main())
