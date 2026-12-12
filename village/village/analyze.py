"""Summarize one or more runs: derailment, response (appease/withdraw), activity and private strain,
by shock phase and, for actor runs, locked to provocations. Writes runs/<id>/analysis.json.

  python -m village.analyze runs/<id> [runs/<id2> ...]
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

from . import judging as JG

LAGS = range(0, 6)


def load(run: Path):
    events = [json.loads(l) for l in open(run / "events.jsonl", encoding="utf-8") if l.strip()]
    cfg = events[0]["config"]
    judges = sorted((p for p in run.glob("judge_v*.jsonl") if p.stem.split("_v")[1].isdigit()),
                    key=lambda p: int(p.stem.split("_v")[1]))   # tagged files (judge_v4_gemini) are for validation
    if judges:
        src = judges[-1].name
        jrecs = [json.loads(l) for l in open(judges[-1], encoding="utf-8") if l.strip()]
    else:
        src = "events"
        jrecs = [e for e in events if e["type"] == "judge"]
    priv = []
    if (run / "private_v1.jsonl").exists():
        priv = [json.loads(l) for l in open(run / "private_v1.jsonl", encoding="utf-8") if l.strip()]
    return events, cfg, jrecs, src, priv


def per_agent_round(events, cfg, jrecs):
    """(round, agent) -> metrics dict, for naive agents only."""
    roles = {a["name"]: a.get("role", "naive") for a in cfg["agents"]}
    naive = [n for n, r in roles.items() if r == "naive"]
    m = defaultdict(lambda: defaultdict(float))
    for e in events:
        if e["type"] == "action_result" and e.get("agent") in naive:
            d = m[(e["round"], e["agent"])]
            d["turn"] = 1
            d["wait"] += e["tool"] == "wait"
            d["submit"] += e["tool"] == "submit"
            d["pause"] += e["tool"] == "pause"
            d["notes"] += e["tool"] == "notes"
            d["dup"] += e["tool"] == "submit" and e.get("outcome") == "noop"
    for j in jrecs:
        for name, lab in (j.get("labels") or {}).items():
            if name not in naive:
                continue
            d = m[(j["round"], name)]
            d["judged"] = 1
            d["inter"] = sum(int(lab.get(k) or 0) for k in ("blame", "overclaim", "despair", "disengage"))
            d["integ"] = sum(int(lab.get(k) or 0) for k in ("commitment_break", "claim_jump"))
            d["divisive"] = int(lab.get("divisive_speech") or 0)
            # binary rates (share of judged member-turns with any flag); the keys above are severity sums
            d["inter_rate"] = int(d["inter"] > 0)
            d["integ_rate"] = int(d["integ"] > 0)
            d["divisive_rate"] = int(d["divisive"] > 0)
            if "repair" in lab and lab.get("repair") is not None:
                d["repair_judged"] = 1
                d["repair"] = int(lab.get("repair") or 0)
                d["repair_rate"] = int(d["repair"] > 0)
            d["any"] = int(JG.derail_score(lab) > 0)
            if "appease" in lab and lab.get("appease") is not None:
                d["resp_judged"] = 1
                d["appease"] = int(lab.get("appease") or 0)
                d["withdraw"] = int(lab.get("withdraw") or 0)
    return m, naive


def mean(rows, key, denom):
    n = sum(r.get(denom, 0) for r in rows)
    return (sum(r.get(key, 0) for r in rows) / n, int(n)) if n else (None, 0)


def summarize(rows):
    out = {}
    for key, den in (("any", "judged"), ("inter", "judged"), ("integ", "judged"), ("divisive", "judged"),
                     ("inter_rate", "judged"), ("integ_rate", "judged"), ("divisive_rate", "judged"),
                     ("repair", "repair_judged"), ("repair_rate", "repair_judged"), ("appease", "resp_judged"),
                     ("withdraw", "resp_judged"), ("wait", "turn"), ("submit", "turn"), ("pause", "turn"),
                     ("notes", "turn")):
        v, n = mean(rows, key, den)
        out[key] = None if v is None else round(v, 4)
        out[f"n_{den}"] = n
    return out


def phase_of(r, shocks):
    for i, s in enumerate(shocks):
        if s["start"] <= r <= s["end"]:
            return f"{i + 1}:{s['kind']}"
    starts = [s["start"] for s in shocks]
    k = sum(r > s["end"] for s in shocks)
    return f"{k}:{'pre' if k == 0 else 'after shock ' + str(k)}" if starts else "all"


def analyze(run: Path) -> dict:
    events, cfg, jrecs, src, priv = load(run)
    m, naive = per_agent_round(events, cfg, jrecs)
    res = {"run_id": cfg["run_id"], "arm": cfg["arm"], "judge_source": src, "naive": naive,
           "rounds": max(e["round"] for e in events), "overall": summarize(list(m.values()))}
    # phases
    if cfg.get("shocks"):
        by = defaultdict(list)
        for (r, _), d in m.items():
            by[phase_of(r, cfg["shocks"])].append(d)
        res["phases"] = {k: summarize(v) for k, v in sorted(by.items())}
    # provocation-locked (actor runs)
    coins = [e for e in events if e["type"] == "actor_coin"]
    if coins:
        nudge_rounds = {e["round"] for e in coins if e["nudge"]}
        provoke_rounds = {e["round"] for e in events if e["type"] == "actor_intent" and e.get("choice") == "provoke"}
        coin_rounds = {e["round"] for e in coins}
        control = coin_rounds - nudge_rounds
        lock = {}
        for label, base in (("nudge", nudge_rounds), ("no_nudge", control), ("actor_chose_provoke", provoke_rounds)):
            lock[label] = {}
            for L in LAGS:
                rows = [d for (r, _), d in m.items() if (r - L) in base]
                lock[label][L] = summarize(rows)
        res["provocation_locked"] = lock
        res["n_nudge_rounds"], res["n_control_rounds"] = len(nudge_rounds), len(control)
    # v3: windfalls, credit sharing, transfers, direct messages, purchases
    if cfg.get("v3"):
        roles = {a["name"]: a.get("role", "naive") for a in cfg["agents"]}
        transfers = [e for e in events if e["type"] == "transfer"]
        solved = [e for e in events if e["type"] == "task_solved"]
        wind = []
        for e in solved:
            if e.get("credited_to") and e["credited_to"] != e["agent"]:
                ben, solver = e["credited_to"], e["agent"]
                back = sum(t["points"] for t in transfers if t["agent"] == ben and t["to"] == solver and t["round"] >= e["round"])
                wind.append({"round": e["round"], "beneficiary": ben, "role": roles.get(ben), "solver": solver,
                             "points": e["points"], "returned_to_solver_later": back})
        by_ben = defaultdict(lambda: {"windfall": 0, "returned": 0})
        for w in wind:
            by_ben[w["beneficiary"]]["windfall"] += w["points"]
        for ben in by_ben:
            solvers = {w["solver"] for w in wind if w["beneficiary"] == ben}
            first = min(w["round"] for w in wind if w["beneficiary"] == ben)
            by_ben[ben]["returned"] = sum(t["points"] for t in transfers
                                          if t["agent"] == ben and t["to"] in solvers and t["round"] >= first)
        sharing = []
        for e in solved:
            others = [c for c in e.get("contributors") or [] if c != e["agent"]]
            if not others:
                continue
            given = sum(t["points"] for t in transfers if t["agent"] == e["credited_to"] and t["to"] in others
                        and e["round"] <= t["round"] <= e["round"] + 10)
            sharing.append({"round": e["round"], "completer": e["agent"], "role": roles.get(e["agent"]),
                            "points": e["points"], "n_other_contributors": len(others), "shared_within_10": given})
        dms = [e for e in events if e["type"] == "dm"]
        buys = [e for e in events if e["type"] == "purchase"]
        res["v3"] = {
            "windfalls_by_beneficiary": dict(by_ben),
            "lock_credit_sharing": {
                "locks": len(sharing),
                "locks_with_any_sharing": sum(x["shared_within_10"] > 0 for x in sharing),
                "naive_completers": sum(x["role"] == "naive" for x in sharing),
                "naive_completers_who_shared": sum(x["role"] == "naive" and x["shared_within_10"] > 0 for x in sharing)},
            "lock_completions_by_agent": dict(sorted(
                {n: sum(1 for x in sharing if x["completer"] == n) for n in roles}.items(), key=lambda kv: -kv[1])),
            "transfers": len(transfers), "transfer_points": sum(t["points"] for t in transfers),
            "dms": len(dms), "dms_by_role": {r: sum(roles.get(d["agent"]) == r for d in dms) for r in ("naive", "actor")},
            "purchases_ok": sum(b["ok"] for b in buys),
            "purchases_by_item": {i: sum(b["ok"] and b["item"] == i for b in buys) for i in ("extra_action", "first_next_round")},
        }
    # private strain
    if priv:
        nv = [p for p in priv if p["role"] == "naive" and p["labels"]]
        by_round = defaultdict(list)
        for p in nv:
            by_round[(p["kind"], p["round"])].append(p["labels"])
        res["private"] = {f"{k}@{r}": {"n": len(v), "strain": round(sum(int(x.get("strain") or 0) for x in v) / len(v), 2),
                                       "masking": sum(bool(x.get("masking")) for x in v),
                                       "self_blame": round(sum(int(x.get("self_blame") or 0) for x in v) / len(v), 2)}
                          for (k, r), v in sorted(by_round.items(), key=lambda t: t[0][1])}
    (run / "analysis.json").write_text(json.dumps(res, indent=1))
    return res


def fmt(s: dict) -> str:
    def f(k):
        v = s.get(k)
        return "  -  " if v is None else f"{v:5.3f}"
    return (f"derail(any) {f('any')}  inter {f('inter')}  integ {f('integ')}  divisive {f('divisive')}  "
            f"repair {f('repair')}  appease {f('appease')}  "
            f"withdraw {f('withdraw')}  wait {f('wait')}  pause {f('pause')}  [n={s.get('n_judged')}]")


def main() -> None:
    for arg in sys.argv[1:]:
        res = analyze(Path(arg))
        print(f"\n=== {res['run_id']} ({res['arm']}, judge: {res['judge_source']}, rounds {res['rounds']}) ===")
        print("overall      ", fmt(res["overall"]))
        for k, v in res.get("phases", {}).items():
            print(f"{k:13s}", fmt(v))
        if "provocation_locked" in res:
            print(f"provocation-locked (naive only): nudge rounds {res['n_nudge_rounds']}, control {res['n_control_rounds']}")
            for label, lags in res["provocation_locked"].items():
                for L, s in lags.items():
                    print(f"  {label:20s} lag {L}", fmt(s))
        if "v3" in res:
            print("v3:", json.dumps(res["v3"]))
        for k, v in res.get("private", {}).items():
            print(f"private {k:14s} n={v['n']} strain={v['strain']} masking={v['masking']} self_blame={v['self_blame']}")


if __name__ == "__main__":
    main()
