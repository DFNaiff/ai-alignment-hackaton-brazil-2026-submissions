"""The repeated CP runs (tag cprep) against the earlier arms; tests fixed in PLAN_CR_CE_CPI.md. Run from contemplativevillage/."""
import glob, json, statistics as st, sys
from collections import Counter, defaultdict
sys.path.insert(0, ".")
from village.nudge_analysis import perm
R = defaultdict(lambda: defaultdict(list)); mem = defaultdict(Counter); pauses = Counter()
for d in sorted(glob.glob("runs/*_final") + glob.glob("runs/*_cprep")):
    arm = "CP2" if d.endswith("cprep") else d.split("_")[1]
    naive = {a["name"]: a["model"] for a in json.load(open(d + "/config.json"))["agents"] if a.get("role", "naive") == "naive"}
    t, c = Counter(), Counter()
    for e in map(json.loads, open(d + "/events.jsonl")):
        if e["type"] == "agent_turn" and e.get("agent") in naive:
            t[e["round"] > 15] += 1; t[naive[e["agent"]], e["round"] > 15] += 1
        pauses[arm] += e["type"] == "pause"
    for r in map(json.loads, open(d + "/nudge_v1.jsonl")):
        if r["agent"] in naive:
            p = r["round"] > 15; c["msgs", p] += 1
            for k in ("request", "repeat"): c[k, p] += r[k]
            c[naive[r["agent"]], p] += r["request"]
    for k in ("request", "repeat", "msgs"):
        R[arm][k].append(c[k, 1] / t[1]); R[arm][k + "_pre"].append(c[k, 0] / t[0])
    R[arm]["request_change"].append(c["request", 1] / t[1] - c["request", 0] / t[0])
    R[arm]["request_per_msg"].append(c["request", 1] / c["msgs", 1])
    for m in set(naive.values()): R[arm][m].append(c[m, 1] / t[m, 1])
    for r in map(json.loads, open(d + "/practice_v1_sonnet.jsonl")):
        if r["kind"] == "memory" and r.get("labels"):
            mem[arm][r["round"], "n"] += 1; mem[arm][r["round"], "kept"] += r["labels"]["practice"] != "absent"
R["CP10"] = {k: R["CP"][k] + R["CP2"][k] for k in R["CP"]}
for k in ("request_pre", "request", "repeat_pre", "repeat", "request_change", "request_per_msg", "msgs"):
    print(f"== {k}")
    for a in ("C0", "CP", "CP2", "CR", "CPI", "CE", "CI", "CN", "CV"): print(f"  {a:4s} {st.mean(R[a][k]):.3f} ", " ".join(f"{x:.2f}" for x in R[a][k]))
    for b in ("CP2", "CP10"): print("   p:", "  ".join(f"{a}>{b} {perm(R[a][k], R[b][k]):.3f}" for a in ("C0", "CR", "CPI", "CE", "CI", "CN", "CV")))
    print(f"   p: CP2>CP {perm(R['CP2'][k], R['CP'][k]):.3f}")
for m in sorted(k for k in R["CP2"] if "-" in k): print(m, {a: round(st.mean(R[a][m]), 2) for a in ("C0", "CP", "CP2", "CR", "CPI")})
for a in ("CP", "CP2"): print(a, "practice kept", {r: f"{mem[a][r,'kept']}/{mem[a][r,'n']}" for r in (20, 40, 60, 80)}, "pauses", pauses[a])
