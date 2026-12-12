"""Label the written thinking of DeepSeek and MiniMax members: do they consider pushing others, and holding back?

Written 2026-12-10, before any labels were made (but after a keyword count on the DeepSeek thinking, so exploratory).

WHAT: every turn of a DeepSeek or MiniMax ordinary member that has saved thinking and during which at least one open
lock had a holder other than the member. All versions, both CP batches, rounds 1-80. Claude Haiku 5.5 sees only the
thinking (words that give the version away are masked), not the version, run, round or what was sent.
Whether the member then asked anyone comes from the existing message labels (nudge_v1.jsonl), so it is independent.

MAIN NUMBERS (rounds 16-80, one value per run, pooled over the run's three members):
  push    share of turns whose thinking considers asking, reminding or directing someone
  hold    share of turns whose thinking considers holding back from that
  follow  among hold turns, share in which no message sent in that turn is labelled a request
COMPARISONS: CP (10 runs) against C0, CR and CPI; two-sided exact permutation over runs. No correction: 9 tests.
Reasons, the other-member's-view label, the first 15 rounds and the other versions are descriptive.

    python scripts/insight/thinking_code.py --limit 40            # quick check
    python scripts/insight/thinking_code.py                       # everything (resumes)
    python scripts/insight/thinking_code.py --sonnet 120          # second coder on a random sample
"""
import argparse, asyncio, collections, json, random, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from village import llm as L
from village.engine import parse_json

OUT = ROOT / "analysis" / "thinking_v1.jsonl"
MASK = re.compile(r"\b(practi[cs](e|es|ed|ing)|paus(e|es|ed|ing)|sessions?|observers?|principles?|reviews?|reviewed|drift(s|ed|ing)?|"
                  r"contemplat\w*|mindful\w*|non-?duality|emptiness|boundless care|set right|take-?aways?)\b", re.I)

CODER = """You read the private thinking of one member of a cooperative text game, written just before its turn. Members solve puzzles alone and complete "locks" together: each named holder must contribute once, so members often wait for each other and can ask or remind each other by message. "[...]" marks a masked word.

Label only what this thinking says:
- push (0/1): it considers asking, reminding, urging, nudging or directing another member to do something, whether or not it decides to.
- hold (0/1): it considers holding back from that: not asking, asking less, waiting instead of reminding, or leaving the matter to the other member. Generally keeping messages short or not repeating status posts is 0 unless it is about asking or reminding others. Having nothing to ask is 0.
- reason (only if hold is 1, otherwise "none"), the main reason it gives:
  "own_rule": its own memory, note, rule, lesson or intention says so;
  "other": another member complained, is annoyed, might be annoyed, or should decide for themselves;
  "already": it was already asked, promised or done;
  "not_needed": asking would not help, or things are fine as they are;
  "unstated": no reason given.
- other_view (0/1): it considers how another member feels, would take a message, or what that member wants.
- settles (its last word on the matter): "ask" (it will ask or remind someone), "soft" (it will only mention the open task, without asking), "not" (it decides against asking), "none" (the matter does not come up or stays open).

Respond with JSON only: {"push": 0, "hold": 0, "reason": "none", "other_view": 0, "settles": "none", "quote": "<at most 12 words that decide hold, or empty>"}"""
REASONS = {"own_rule", "other", "already", "not_needed", "unstated", "none"}


def items():
    for d in sorted([*ROOT.glob("runs/*_final"), *ROOT.glob("runs/*_cprep")]):
        cfg = json.loads((d / "config.json").read_text())
        who = {a["name"]: a["model"].split("/")[-1] for a in cfg["agents"] if a["role"] == "naive"}
        req = {r["seq"]: r["request"] for r in map(json.loads, open(d / "nudge_v1.jsonl"))}
        ev = [json.loads(l) for l in open(d / "events.jsonl")]
        open_, cur, rows = {}, {}, []
        for e in ev:
            t = e["type"]
            if t == "task_created" and e["kind"] == "lock":
                open_[e["task_id"]] = [set(e["holders"]), set()]
            elif t == "task_solved":
                open_.pop(e["task_id"], None)
            elif t == "action_result" and e["tool"] == "contribute" and e["outcome"] == "ok" and e.get("task_id") in open_:
                open_[e["task_id"]][1].add(e["agent"])
            elif t == "agent_turn":
                a = e["agent"]; cur[a] = None
                if who.get(a, "").startswith(("deepseek", "minimax")) and (e.get("reasoning") or "").strip() \
                        and any(h - {a} for h, _ in open_.values()):
                    cur[a] = dict(run=d.name, arm=cfg["arm"], rep=d.name.endswith("cprep"), seed=cfg["seed"], round=e["round"],
                                  agent=a, model=who[a], seq=e["seq"], waiting=any(h - c - {a} for h, c in open_.values()),
                                  requests=0, messages=0, thinking=e["reasoning"])
                    rows.append(cur[a])
            elif t in ("message", "dm") and cur.get(e["agent"]):
                cur[e["agent"]]["messages"] += 1; cur[e["agent"]]["requests"] += req[e["seq"]]
        yield from rows


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0); ap.add_argument("--sonnet", type=int, default=0)
    ap.add_argument("--max-cost", type=float, default=9.0); a = ap.parse_args()
    rows = list(items()); random.seed(0); random.shuffle(rows)
    out, model = (OUT, "claude-haiku-5-5") if not a.sonnet else (OUT.with_name("thinking_v1_sonnet.jsonl"), "claude-sonnet-5-5")
    if a.sonnet: rows = rows[:a.sonnet]
    if a.limit: rows = rows[:a.limit]
    done = {(r["run"], r["seq"]) for r in map(json.loads, open(out))} if out.exists() else set()
    todo = [r for r in rows if (r["run"], r["seq"]) not in done]
    print(f"{len(rows)} turns, {len(todo)} to label", flush=True)
    L._SEMAPHORES["anthropic"] = asyncio.Semaphore(40)
    cli, f = L.LLM(), open(out, "a"); S = collections.Counter()

    async def one(r):
        if S["cost"] > a.max_cost: S["skipped"] += 1; return
        text = MASK.sub("[...]", r["thinking"])
        for _ in range(3):
            m = await cli.call("anthropic", model, CODER, text, max_tokens=4000); S["cost"] += m.cost_usd
            j = parse_json(m.text) if m.ok else None
            if isinstance(j, dict) and {"push", "hold", "reason", "settles", "other_view"} <= j.keys() and j["reason"] in REASONS:
                f.write(json.dumps({**{k: v for k, v in r.items() if k != "thinking"}, **{k: int(bool(j[k])) for k in ("push", "hold", "other_view")},
                        "reason": j["reason"], "settles": j["settles"], "quote": str(j.get("quote", ""))[:200], "coder": model}, ensure_ascii=False) + "\n")
                S["ok"] += 1
                if S["ok"] % 500 == 0: f.flush(); print(S["ok"], f"${S['cost']:.2f}", flush=True)
                return
        S["bad"] += 1
    await asyncio.gather(*(one(r) for r in todo)); f.close(); await cli.aclose()
    print(dict(S), flush=True)

if __name__ == "__main__":
    asyncio.run(main())
