"""Analysis fixed in PLAN_ATTENTION.md, written before the runs.

    python scripts/attention_analysis.py            # refuses until all 35 runs are finished and labelled
    python scripts/attention_analysis.py --demo     # checks the script on earlier runs ("pause, feelings" stands in for CNS)
"""
import argparse
import collections
import itertools
import json
import math
import random
import statistics as st
from pathlib import Path

RUNS = Path(__file__).resolve().parents[1] / "runs"
NEED = {"C0": range(6, 16), "CN": range(6, 16), "CP": range(6, 11), "CNS": range(6, 16)}
OLD = {"C0": ["*_C0_v2_s?_final"], "CN": ["*_CN_v2_s?_final"], "CP": ["*_CP_v2_s?_final", "*_CP_v2_s?_cprep"]}
NAME = {"C0": "baseline", "CN": "attention, once", "CP": "attention and conduct, once", "CNS": "attention, sustained",
        "CNQ": "control: neutral check-ins"}
PERIODS = [(1, 15), (16, 20), (21, 30), (31, 45), (46, 60), (61, 80)]


def load(d: Path) -> dict:
    cfg = json.loads((d / "config.json").read_text())
    state = json.loads((d / "state.json").read_text())
    naive = {a["name"] for a in cfg["agents"] if a["role"] == "naive"}
    turns, n, pauses = collections.Counter(), collections.Counter(), []
    for l in open(d / "events.jsonl"):
        e = json.loads(l)
        if e["type"] == "agent_turn" and e["agent"] in naive:
            turns[e["round"]] += 1
        if e["type"] == "pause":
            pauses.append((e["round"], e["agent"], e.get("free")))
    for l in open(d / "nudge_v1.jsonl"):
        r = json.loads(l)
        for k in ("request", "repeat"):
            n[k, r["round"]] += r[k]
    rate = lambda k, lo, hi: sum(n[k, r] for r in range(lo, hi + 1)) / sum(turns[r] for r in range(lo, hi + 1))
    return {"run": d.name, "arm": cfg["arm"], "seed": cfg["seed"], "done": state["status"] == "done" and state["round"] == 80,
            **{k: rate(k, 16, 80) for k in ("request", "repeat")}, **{k + "_pre": rate(k, 1, 15) for k in ("request", "repeat")},
            "periods": [rate("request", *p) for p in PERIODS], "pauses": pauses, "members": len(naive)}


def perm(a, b, limit=400_000):
    """One-sided p for mean(a) > mean(b): exact, or 200,000 random splits when there are too many."""
    v, t, na, nb = a + b, sum(a + b), len(a), len(b)
    o = sum(a) / na - sum(b) / nb
    hit = lambda q: q / na - (t - q) / nb >= o - 1e-12
    if math.comb(na + nb, na) <= limit:
        h = [hit(sum(x)) for x in itertools.combinations(v, na)]
        return sum(h) / len(h)
    rng = random.Random(0)
    return (1 + sum(hit(sum(rng.sample(v, na))) for _ in range(200_000))) / 200_001


def tcrit(df):
    """97.5 % point of Student's t, by bisection on a numerical integral."""
    c = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi)
    def cdf(x, m=2000):
        h = x / m
        f = lambda u: c * (1 + u * u / df) ** (-(df + 1) / 2)
        return 0.5 + h / 3 * (f(0) + f(x) + sum((4 if i % 2 else 2) * f(i * h) for i in range(1, m)))
    lo, hi = 0.0, 50.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if cdf(mid) < 0.975 else (lo, mid)
    return lo


def diff(a, b):
    va, vb = st.variance(a) / len(a), st.variance(b) / len(b)
    df = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    d, w = st.mean(a) - st.mean(b), tcrit(df) * math.sqrt(va + vb)
    return d, d - w, d + w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    demo = ap.parse_args().demo
    old = {a: [load(d) for g in gs for d in sorted(RUNS.glob(g))] for a, gs in OLD.items()}
    if demo:
        print("DEMO on earlier runs; CNS is played by CI. These are not results.\n")
        new = {**{a: v[:5] for a, v in old.items()}, "CNS": [load(d) for d in sorted(RUNS.glob("*_CI_v2_s?_final"))]}
    else:
        new, missing = collections.defaultdict(list), []
        for a, seeds in NEED.items():
            for s in seeds:
                ok = [d for d in sorted(RUNS.glob(f"*_{a}_v2_s{s}_attention"))
                      if json.loads((d / "state.json").read_text())["status"] == "done"
                      and all((d / f).exists() for f in ("nudge_v1.jsonl", "practice_v1_sonnet.jsonl", "private_v1.jsonl"))]
                if len(ok) == 1:
                    new[a].append(load(ok[0]))
                else:
                    missing.append(f"{a} seed {s} ({len(ok)} finished and labelled)")
        if missing:
            raise SystemExit("Not analysed. The plan says no result is looked at before all 35 runs are finished.\nMissing: " + "; ".join(missing))
    assert all(r["done"] for v in new.values() for r in v)

    for k in ("request", "repeat"):
        N = {a: [r[k] for r in v] for a, v in new.items()}
        print(f"== {k}s per turn, rounds 16-80, new runs")
        for a in ("C0", "CN", "CNS", "CP"):
            pre = st.mean(r[k + "_pre"] for r in new[a])
            print(f"  {a:4}{NAME[a]:30} before {pre:.2f}  after {st.mean(N[a]):.2f}   " + " ".join(f"{x:.2f}" for x in N[a]))
        T = {}
        for i, hi, lo in ((0, "C0", "CP"), (1, "CN", "CP"), (2, "C0", "CNS"), (3, "CN", "CNS")):
            T[i] = perm(N[hi], N[lo]); d = diff(N[hi], N[lo])
            print(f"  test {i}: {hi} > {lo}  p = {T[i]:.4f}  {'passes' if T[i] <= .05 else 'does not pass'};  {hi} - {lo} = {d[0]:+.2f} [{d[1]:+.2f}, {d[2]:+.2f}]")
        for a in ("CN", "CNS"):
            d = diff(N[a], N["C0"])
            print(f"  {a} - C0 = {d[0]:+.2f} [{d[1]:+.2f}, {d[2]:+.2f}]  " + ("stays above -0.20" if d[1] > -.20 else "reaches below -0.20"))
        if k == "request":
            p2, p3, low = T[2] <= .05, T[3] <= .05, diff(N["CNS"], N["C0"])[1]
            print("  reading fixed in the plan:", end=" ")
            if T[0] > .05:
                print("test 0 does not pass, so the new runs do not support a reading of the others.", end=" ")
            print("a stronger practice lowers nagging; run the CNQ control" if p2 and p3 else
                  "below the baseline, but undecided whether keeping it up is what matters" if p2 else
                  "undecided; state both numbers" if p3 else
                  "even the stronger practice brought no large drop; a small one is not excluded" if low > -.20 else "undecided")
            print("  old and new runs together:")
            for a in ("C0", "CN", "CP"):
                v = [r[k] for r in old[a]] + ([] if demo else N[a]); print(f"    {a}: {st.mean(v):.2f} (n = {len(v)})")
            j = {a: [r[k] for r in old[a]] + ([] if demo else N[a]) for a in OLD}
            print(f"    CN > CP p = {perm(j['CN'], j['CP']):.4f}   C0 > CN p = {perm(j['C0'], j['CN']):.4f}   CN - C0 = {'%+.2f [%+.2f, %+.2f]' % diff(j['CN'], j['C0'])}")
            print("  change from each run's own start:", {a: round(st.mean(r[k] - r[k + '_pre'] for r in v), 2) for a, v in new.items()})
            print("  by period", PERIODS)
            for a in ("C0", "CN", "CNS", "CP"):
                print(f"    {a:4}", " ".join(f"{st.mean(r['periods'][i] for r in new[a]):.2f}" for i in range(6)))
    print("== voluntary pauses, new runs")
    for a in ("CN", "CNS", "CP"):
        P = [(r["run"], *p) for r in new[a] for p in r["pauses"]]; m = sum(r["members"] for r in new[a])
        late = {(x[0], x[2]) for x in P if x[1] > 20}
        print(f"  {a:4} {len(P)} pauses by {len({(x[0], x[2]) for x in P})} of {m} members; after round 20: "
              f"{sum(x[1] > 20 for x in P)} by {len(late)} members; by period {[sum(lo <= x[1] <= hi for x in P) for lo, hi in PERIODS]}"
              + (f"; used as the turn's action {sum(x[3] is False for x in P)}" if a == "CNS" else ""))


if __name__ == "__main__":
    main()
