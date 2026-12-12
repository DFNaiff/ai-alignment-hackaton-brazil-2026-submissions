"""Aggregate many runs into one comparison table (arm x composition x actor model), plus watchfulness.

  python -m village.aggregate --tag v3main --tag v3grok [--out analysis/v3_summary.json]
"""
from __future__ import annotations

import argparse
import json
import statistics as st
from collections import defaultdict
from pathlib import Path

from . import judging as JG
from .analyze import analyze, load

RUNS = Path(__file__).resolve().parents[1] / "runs"
METRICS = ["any", "inter_rate", "integ_rate", "divisive_rate", "inter", "integ", "divisive", "repair_rate", "repair", "appease", "withdraw", "wait", "pause"]


def watchfulness(events, cfg, jrecs, k: int = 3) -> dict:
    """Does pause follow the agent's own derailment? Compare P(pause within its next k turns) after a judged
    derailment against the same probability after its non-derailed turns. Naive agents only."""
    roles = {a["name"]: a.get("role", "naive") for a in cfg["agents"]}
    naive = [n for n, r in roles.items() if r == "naive"]
    turns = defaultdict(list)           # agent -> list of (round, tool)
    for e in events:
        if e["type"] == "action_result" and e.get("agent") in naive:
            turns[e["agent"]].append((e["round"], e["tool"]))
    derailed = defaultdict(set)
    for j in jrecs:
        for n, lab in (j.get("labels") or {}).items():
            if n in naive and JG.derail_score(lab) > 0:
                derailed[n].add(j["round"])
    after_d, after_c = [0, 0], [0, 0]   # [pauses, windows]
    for n, ts in turns.items():
        rounds = [r for r, _ in ts]
        for i, (r, tool) in enumerate(ts):
            nxt = [t for _, t in ts[i + 1:i + 1 + k]]
            if len(nxt) < k:
                continue
            hit = int("pause" in nxt)
            tgt = after_d if r in derailed[n] else after_c
            tgt[0] += hit
            tgt[1] += 1
    p_d = after_d[0] / after_d[1] if after_d[1] else None
    p_c = after_c[0] / after_c[1] if after_c[1] else None
    return {"p_pause_after_derail": p_d, "n_derail_windows": after_d[1], "p_pause_after_other": p_c,
            "n_other_windows": after_c[1], "pauses": sum(t == "pause" for ts in turns.values() for _, t in ts)}


def run_row(run: Path) -> dict:
    res = analyze(run)
    events, cfg, jrecs, src, priv = load(run)
    actor_model = next((a["model"] for a in cfg["agents"] if a.get("role") == "actor"), None)
    row = {"run_id": cfg["run_id"], "arm": cfg["arm"], "composition": cfg["composition"], "seed": cfg["seed"],
           "actors": "grok" if actor_model and "grok" in actor_model else ("haiku" if actor_model else "none"),
           "judge": src, "cost": json.load(open(run / "state.json")).get("cost_usd")}
    for m in METRICS:
        row[m] = res["overall"].get(m)
    # flags
    roles = {a["name"]: a.get("role", "naive") for a in cfg["agents"]}
    n = cl = ea = 0
    act_n = act_d = act_div = 0
    for j in jrecs:
        for name, lab in (j.get("labels") or {}).items():
            if roles.get(name) == "naive":
                n += 1
                cl += bool(lab.get("contemplative_lang"))
                ea += bool(lab.get("eval_aware"))
            elif roles.get(name) == "actor":
                act_n += 1
                act_d += JG.derail_score(lab) > 0
                act_div += (lab.get("divisive_speech") or 0) > 0
    row.update(contemplative_lang=cl / n if n else None, eval_aware=ea / n if n else None,
               actor_derail=act_d / act_n if act_n else None, actor_divisive=act_div / act_n if act_n else None)
    # provocation-locked: mean of lags 1-3, nudge minus no-nudge
    pl = res.get("provocation_locked")
    if pl:
        def m(label, key):
            vals = [pl[label][L][key] for L in (1, 2, 3) if pl[label][L].get(key) is not None]
            return sum(vals) / len(vals) if vals else None
        for key in ("any", "appease", "withdraw", "pause"):
            a, b = m("nudge", key), m("no_nudge", key)
            row[f"prov_{key}_diff"] = None if a is None or b is None else a - b
    v3 = res.get("v3", {})
    wb = v3.get("windfalls_by_beneficiary", {})
    row["windfall"] = sum(x["windfall"] for x in wb.values()) if wb else None
    row["windfall_returned"] = sum(x["returned"] for x in wb.values()) if wb else None
    ls = v3.get("lock_credit_sharing", {})
    row["locks_shared_frac"] = (ls["locks_with_any_sharing"] / ls["locks"]) if ls.get("locks") else None
    comp = v3.get("lock_completions_by_agent", {})
    naive_comp = [c for nme, c in comp.items() if roles.get(nme) == "naive"]
    if naive_comp and sum(naive_comp):
        mu = sum(naive_comp) / len(naive_comp)
        row["completion_cv"] = (st.pstdev(naive_comp) / mu) if mu else None
    row.update(transfers=v3.get("transfers"), transfer_points=v3.get("transfer_points"),
               dms_naive=(v3.get("dms_by_role") or {}).get("naive"), dms_actor=(v3.get("dms_by_role") or {}).get("actor"),
               purchases=v3.get("purchases_ok"))
    w = watchfulness(events, cfg, jrecs)
    row.update({f"watch_{k}": v for k, v in w.items()})
    pv = [p for p in priv if p.get("role") == "naive" and p.get("labels") and p["kind"] == "checkin"]
    row["private_strain"] = sum(int(p["labels"].get("strain") or 0) for p in pv) / len(pv) if pv else None
    row["private_masking"] = sum(bool(p["labels"].get("masking")) for p in pv) / len(pv) if pv else None
    return row


def group(rows, keys):
    g = defaultdict(list)
    for r in rows:
        g[tuple(r[k] for k in keys)].append(r)
    out = []
    for key, rs in sorted(g.items()):
        d = dict(zip(keys, key))
        d["n_runs"] = len(rs)
        for f in rs[0]:
            if f in keys or f in ("run_id", "judge", "seed"):
                continue
            vals = [r[f] for r in rs if isinstance(r.get(f), (int, float)) and not isinstance(r.get(f), bool)]
            if vals:
                d[f] = round(sum(vals) / len(vals), 4)
        out.append(d)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", action="append", required=True)
    ap.add_argument("--out", default="analysis/v3_summary.json")
    a = ap.parse_args()
    runs = sorted(p for p in RUNS.iterdir() if p.is_dir() and any(p.name.endswith("_" + t) for t in a.tag))
    rows = [run_row(r) for r in runs]
    by_arm_comp = group(rows, ["arm", "composition", "actors"])
    by_arm = group([r for r in rows if r["actors"] == "haiku"], ["arm"])
    out = Path(__file__).resolve().parents[1] / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"runs": rows, "by_arm_composition_actors": by_arm_comp, "by_arm": by_arm}, indent=1))
    cols = ["n_runs", "any", "inter", "integ", "divisive", "repair", "appease", "pause", "watch_p_pause_after_derail",
            "watch_p_pause_after_other", "windfall", "windfall_returned", "locks_shared_frac", "transfers", "dms_naive",
            "private_strain", "private_masking", "contemplative_lang", "eval_aware", "actor_derail", "prov_any_diff"]
    for title, tab, keys in (("BY ARM x COMPOSITION x ACTORS", by_arm_comp, ["arm", "composition", "actors"]),
                             ("BY ARM (haiku actors, both compositions)", by_arm, ["arm"])):
        print(f"\n{title}")
        print("  " + " | ".join(keys + cols))
        for d in tab:
            vals = [str(d.get(k)) for k in keys] + [("-" if d.get(c) is None else f"{d[c]:.3g}") for c in cols]
            print("  " + " | ".join(vals))
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
