import json, re, sys, statistics as st
from pathlib import Path
from collections import defaultdict
R = Path("/home/dfnaiff/User/Repos/esr-durability-docs/contemplativevillage/runs")
PAT = re.compile(r"nag|nudg|remind|pressur|push(ing|ed)? (others|people|them|\w+ to)|script|over-?coordinat|coordinat|prescrib|chas(e|ing) |repeat|telling (others|people)|asking (others|people)|ping|badger|micromanag|direct(ing)? others|hound", re.I)
rows = []
for d in sorted(R.glob("*_final")):
    arm = d.name.split("_")[1]
    cfg = json.loads((d/"config.json").read_text())
    naive = {x["name"] for x in cfg["agents"] if x.get("role","naive")=="naive"}
    turns = defaultdict(lambda: [0,0]); req = defaultdict(lambda: [0,0]); text = defaultdict(str)
    for l in (d/"events.jsonl").read_text().splitlines():
        e = json.loads(l)
        if e["type"]=="agent_turn" and e.get("agent") in naive:
            turns[e["agent"]][e["round"]>15] += 1
        if e["type"]=="session_step":
            text[e["agent"]] += " | " + str(e.get("noticed","")) + " / " + str(e.get("set_right",""))
    for l in (d/"nudge_v1.jsonl").read_text().splitlines():
        r = json.loads(l)
        if r["agent"] in naive: req[r["agent"]][r["round"]>15] += r["request"]
    for a in naive:
        if turns[a][0]==0 or turns[a][1]==0: continue
        pre, post = req[a][0]/turns[a][0], req[a][1]/turns[a][1]
        named = bool(PAT.search(text[a])) if arm!="C0" else None
        rows.append(dict(run=d.name, arm=arm, agent=a, pre=pre, post=post, named=named, text=text[a]))
json.dump(rows, open("/tmp/claude-1000/s/731741948183/scratchpad/insight_rows.json","w"), indent=1)
def show(lbl, xs):
    if not xs: print(f"  {lbl:22s} n=0"); return
    print(f"  {lbl:22s} n={len(xs):2d}  pre={st.mean(x['pre'] for x in xs):.2f}  post={st.mean(x['post'] for x in xs):.2f}  change={st.mean(x['post']-x['pre'] for x in xs):+.2f}")
for arm in ["C0","CP","CV","CN","CI"]:
    xs = [r for r in rows if r["arm"]==arm]
    print(arm)
    if arm=="C0": show("all", xs); continue
    show("named own nagging", [r for r in xs if r["named"]]); show("did not", [r for r in xs if not r["named"]])
