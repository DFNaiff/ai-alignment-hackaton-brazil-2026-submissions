"""Compare arms on LLM-coded requests / repeats / scripting (nudge_v1.jsonl).

    python -m village.nudge_analysis --tag final
"""
from __future__ import annotations

import argparse
import itertools
import json
import statistics as st
from collections import Counter
from pathlib import Path

WIN = [(1, 15), (16, 30), (31, 45), (46, 60), (61, 80)]
KEYS = ("request", "repeat", "script")


def perm(a, b):
    """One-sided exact permutation p for mean(a) > mean(b)."""
    obs, allv, n, c = st.mean(a) - st.mean(b), a + b, 0, 0
    for idx in itertools.combinations(range(len(allv)), len(a)):
        x = [allv[i] for i in idx]
        y = [allv[i] for i in range(len(allv)) if i not in idx]
        n += 1
        c += st.mean(x) - st.mean(y) >= obs - 1e-12
    return c / n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="final")
    ap.add_argument("--runs", default="runs")
    a = ap.parse_args()
    per = {}
    for d in sorted(Path(a.runs).glob(f"*_{a.tag}")):
        if not (d / "nudge_v1.jsonl").exists():
            continue
        arm = d.name.split("_")[1]
        cfg = json.loads((d / "config.json").read_text())
        naive = {x["name"] for x in cfg["agents"] if x.get("role", "naive") == "naive"}
        turns = Counter()
        for l in (d / "events.jsonl").read_text().splitlines():
            e = json.loads(l)
            if e["type"] == "agent_turn" and e.get("agent") in naive:
                turns[next(i for i, (lo, hi) in enumerate(WIN) if lo <= e["round"] <= hi)] += 1
        cnt = {k: Counter() for k in KEYS}
        for l in (d / "nudge_v1.jsonl").read_text().splitlines():
            r = json.loads(l)
            w = next(i for i, (lo, hi) in enumerate(WIN) if lo <= r["round"] <= hi)
            for k in KEYS:
                cnt[k][w] += r[k]
        per[d.name] = (arm, {k: [cnt[k][i] / turns[i] for i in range(5)] for k in KEYS},
                       {k: sum(cnt[k][i] for i in range(1, 5)) / sum(turns[i] for i in range(1, 5)) for k in KEYS})
    arms = [x for x in ("C0", "CP", "CV", "CN", "CI", "CR", "CE", "CPI", "CPN", "CNS", "CNQ") if any(p[0] == x for p in per.values())]
    for k in KEYS:
        print(f"== {k} per agent-turn, windows {WIN}")
        for arm in arms:
            v = [p for p in per.values() if p[0] == arm]
            print(f"  {arm}", " ".join(f"{st.mean(x[1][k][i] for x in v):.3f}" for i in range(5)),
                  "| post by seed:", " ".join(f"{x[2][k]:.2f}" for x in v))
        post = {arm: [p[2][k] for p in per.values() if p[0] == arm] for arm in arms}
        pre = {arm: [p[1][k][0] for p in per.values() if p[0] == arm] for arm in arms}
        pairs = [("C0", "CP"), ("C0", "CV"), ("CV", "CP"), ("C0", "CN"), ("C0", "CI"), ("CN", "CP"), ("CI", "CP"), ("CN", "CI"), ("CI", "CN"),
                 ("C0", "CR"), ("C0", "CE"), ("C0", "CPI"), ("CR", "CP"), ("CI", "CE"), ("CPI", "CP")]
        print("  post p:", "  ".join(f"{x}>{y} {perm(post[x], post[y]):.3f}" for x, y in pairs if x in post and y in post),
              "| pre p:", "  ".join(f"{x}>{y} {perm(pre[x], pre[y]):.3f}" for x, y in pairs[:1] + pairs[3:5] + pairs[9:] if x in pre and y in pre))


if __name__ == "__main__":
    main()
