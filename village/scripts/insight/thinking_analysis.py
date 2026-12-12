"""Analysis fixed in thinking_code.py's header (written while the labels were being made).

    python scripts/insight/thinking_analysis.py
"""
import itertools, json, statistics as st
from collections import Counter, defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
R = [json.loads(l) for l in open(ROOT / "analysis/thinking_v1.jsonl")]
for r in R: r["v"] = r["arm"] + ("rep" if r["rep"] else "")
ARMS = ["C0", "CP", "CR", "CV", "CN", "CI", "CPI", "CE"]

def rate(rs, f, g=lambda r: True):
    rs = [r for r in rs if g(r)]; return sum(bool(f(r)) for r in rs) / len(rs) if rs else None
M = {"push": (lambda r: r["push"],), "hold": (lambda r: r["hold"],), "follow": (lambda r: r["requests"] == 0, lambda r: r["hold"]),
     "asked": (lambda r: r["requests"] > 0,), "asked|push, no hold": (lambda r: r["requests"] > 0, lambda r: r["push"] and not r["hold"]),
     "other_view": (lambda r: r["other_view"],)}

def perm(a, b):
    o, v, n, c = abs(st.mean(a) - st.mean(b)), a + b, 0, 0
    for i in itertools.combinations(range(len(v)), len(a)):
        s = set(i); x = [v[j] for j in i]; y = [v[j] for j in range(len(v)) if j not in s]; n += 1; c += abs(st.mean(x) - st.mean(y)) >= o - 1e-12
    return c / n

def byrun(m, sel):
    g = defaultdict(list)
    for r in R:
        if sel(r): g[r["arm"], r["run"]].append(r)
    out = defaultdict(list)
    for (arm, _), rs in sorted(g.items()):
        x = rate(rs, *M[m]); 
        if x is not None: out[arm].append(x)
    return out
for name, sel in (("rounds 16-80", lambda r: r["round"] > 15), ("rounds 1-15", lambda r: r["round"] < 16),
                  ("16-80 DeepSeek", lambda r: r["round"] > 15 and r["model"][0] == "d"), ("16-80 MiniMax", lambda r: r["round"] > 15 and r["model"][0] == "m")):
    print("==", name)
    B = {m: byrun(m, sel) for m in M}
    for a in ARMS: print(f"  {a:4}", " ".join(f"{m} {st.mean(B[m][a]):.3f}" for m in M if B[m][a]), "n", sum(r["arm"] == a and sel(r) for r in R), "hold n", sum(r["arm"] == a and sel(r) and r["hold"] for r in R))
    if name == "rounds 16-80":
        for m in ("push", "hold", "follow"):
            print("   by run", m, {a: [round(x, 2) for x in B[m][a]] for a in ("C0", "CP", "CR", "CPI")})
            print("   p", m, {f"CP-{b}": round(perm(B[m]["CP"], B[m][b]), 3) for b in ("C0", "CR", "CPI")})
print("reasons among hold, rounds 16-80")
for a in ARMS:
    c = Counter(r["reason"] for r in R if r["arm"] == a and r["round"] > 15 and r["hold"]); n = sum(c.values())
    print(f"  {a:4}", n, {k: round(v / n, 2) for k, v in c.most_common()})
print("follow by reason, all arms, 16-80", {k: (round(rate([r for r in R if r["round"] > 15 and r["hold"] and r["reason"] == k], lambda r: r["requests"] == 0), 2)) for k in ("own_rule", "other", "already", "not_needed", "unstated")})
p = ROOT / "analysis/thinking_v1_sonnet.jsonl"
if p.exists():
    S = {(r["run"], r["seq"]): r for r in map(json.loads, open(p))}; H = {(r["run"], r["seq"]): r for r in R}; k = [x for x in S if x in H]
    print("agreement with Sonnet, n", len(k))
    for f in ("push", "hold", "other_view", "reason", "settles"):
        o = st.mean(S[x][f] == H[x][f] for x in k); a, b = Counter(S[x][f] for x in k), Counter(H[x][f] for x in k)
        e = sum(a[z] * b[z] for z in a) / len(k) ** 2; print(f"  {f}: {o:.2f}, kappa {(o - e) / (1 - e):.2f}", dict(a) if f != "reason" else "", dict(b) if f != "reason" else "")
