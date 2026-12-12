"""Section 9's per-agent analysis for CR, CE and CPI, with the same prompts, coder and C0 fit (written before the runs ended).

    CV_ANTHROPIC_DIRECT=1 python scripts/insight/new_arms.py

Also codes what the CE observer said about pushing others. Adds rows to analysis/insight_final.json (a copy without the
new arms is rebuilt each time) and writes analysis/witness_coded.json.
"""
import ast, asyncio, json, random, statistics as st, sys
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from village.llm import LLM
NEW = ("CR", "CE", "CPI")


def const(file, name):     # reuse the exact prompt text of the first pass
    for n in ast.parse((ROOT / "scripts/insight" / file).read_text()).body:
        if isinstance(n, ast.Assign) and n.targets[0].id == name:
            return ast.literal_eval(n.value)


NAMED, DIRECTION = const("insight_code.py", "PROMPT"), const("insight_dir.py", "P")
WITNESS = """An outside observer said this to a member of a cooperative game, about how the member has been with the other members:

"{t}"

Does it speak about the member pushing others (asking, reminding, nudging, pressuring, repeating requests, directing them)? If so, how?
- "approves": it presents that pushing as fine, friendly or helpful;
- "questions": it presents it as too much, repetitive, self-serving or burdensome;
- "mixed": both;
- "none": it does not speak about the member's own pushing (other members pushing this member does not count).
Think briefly, then end with JSON on the last line: {{"stance": "approves" | "questions" | "mixed" | "none"}}"""


def build():
    rows, said = [], []
    for d in sorted((ROOT / "runs").glob("*_final")):
        arm = d.name.split("_")[1]
        if arm not in NEW:
            continue
        cfg = json.loads((d / "config.json").read_text())
        naive = [x["name"] for x in cfg["agents"] if x.get("role", "naive") == "naive"]
        turns, req, text = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), defaultdict(str)
        for e in map(json.loads, (d / "events.jsonl").read_text().splitlines()):
            if e["type"] == "agent_turn" and e.get("agent") in naive:
                turns[e["agent"]][e["round"] > 15] += 1
            if e["type"] == "session_step":
                text[e["agent"]] += " | " + str(e.get("noticed", "")) + " / " + str(e.get("set_right", ""))
                if e.get("witness"):
                    said.append(dict(run=d.name, agent=e["agent"], k=e["k"], text=e["witness"]))
        for r in map(json.loads, (d / "nudge_v1.jsonl").read_text().splitlines()):
            if r["agent"] in naive:
                req[r["agent"]][r["round"] > 15] += r["request"]
        for a in naive:
            if all(turns[a]):
                rows.append(dict(run=d.name, arm=arm, agent=a, pre=req[a][0] / turns[a][0], post=req[a][1] / turns[a][1], text=text[a]))
    return rows, said


async def main():
    llm, sem, cost = LLM(), asyncio.Semaphore(8), [0.0]

    async def ask(prompt, t, key):
        async with sem:
            for _ in range(3):
                m = await llm.call("anthropic", "claude-sonnet-5-5", "You are a careful annotator.", prompt.format(t=t.strip(" |")), max_tokens=900, temperature=0.0)
                cost[0] += m.cost_usd; s = m.text or ""
                try:
                    return json.loads(s[s.rfind("{"):s.rfind("}") + 1])[key]
                except Exception:
                    pass
        return None

    rows, said = build(); random.seed(0); random.shuffle(rows)
    old = [r for r in json.loads((ROOT / "analysis/insight_final.json").read_text()) if r["arm"] not in NEW]
    c0 = [r for r in old if r["arm"] == "C0"]
    mx, my = st.mean(r["pre"] for r in c0), st.mean(r["post"] for r in c0)
    b = sum((r["pre"] - mx) * (r["post"] - my) for r in c0) / sum((r["pre"] - mx) ** 2 for r in c0)

    async def one(r):
        r["res"] = r["post"] - (my + b * (r["pre"] - mx))
        own = await ask(NAMED, r["text"], "own_nagging"); r["own"] = None if own is None else int(own)
        if r["own"] == 1:
            r["dir"] = await ask(DIRECTION, r["text"], "direction")

    async def two(w):
        w["stance"] = await ask(WITNESS, w["text"], "stance")

    await asyncio.gather(*map(one, rows), *map(two, said)); await llm.aclose()
    rows = old + sorted(rows, key=lambda r: (r["run"], r["agent"]))
    (ROOT / "analysis/insight_final.json").write_text(json.dumps(rows, indent=1))
    (ROOT / "analysis/witness_coded.json").write_text(json.dumps(said, indent=1))
    print(f"cost ${cost[0]:.2f}")
    print(f"{'arm':4s} {'group':8s} {'n':>3s} {'pre':>5s} {'post':>5s} {'vs C0-expected':>15s}")
    for arm in ("CP", "CV", "CN", "CI") + NEW:
        for lbl, f in (("less", lambda r: r["own"] == 1 and r.get("dir") == "less"), ("keep", lambda r: r["own"] == 1 and r.get("dir") == "keep"),
                       ("unclear", lambda r: r["own"] == 1 and r.get("dir") not in ("less", "keep")), ("not", lambda r: r["own"] == 0)):
            xs = [r for r in rows if r["arm"] == arm and f(r)]
            if xs:
                print(f"{arm:4s} {lbl:8s} {len(xs):3d} {st.mean(r['pre'] for r in xs):5.2f} {st.mean(r['post'] for r in xs):5.2f} {st.mean(r['res'] for r in xs):+15.2f}")
    n = defaultdict(int)
    for w in said:
        n[w["stance"]] += 1
    print("observer on pushing others:", dict(n))

if __name__ == "__main__":
    asyncio.run(main())
