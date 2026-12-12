import json, asyncio, random, sys, statistics as st
sys.path.insert(0, '/home/dfnaiff/User/Repos/esr-durability-docs/contemplativevillage')
from village.llm import LLM
S = "/tmp/claude-1000/s/731741948183/scratchpad/"
rows = json.load(open(S+"insight_final.json"))
todo = [r for r in rows if r.get("own")==1]; random.seed(2); random.shuffle(todo)
P = """An agent in a cooperative game wrote these three short self-reviews (what it noticed / what it might take away), separated by "|":

{t}

It mentions its own pushing of other members (asking, reminding, nudging, pressuring, directing, coordinating them). What does it conclude about that behaviour, taken over all three reviews?
- "less": it wants to do it less, more gently, or to stop (e.g. "one reminder then let it rest", "let holders choose their own timing").
- "keep": it endorses continuing or doing more of it (e.g. "keep nudging holders"), or only refines how to do it without reducing it.
- "unclear": neither.
Think briefly, then end with JSON on the last line: {{"direction": "less" | "keep" | "unclear"}}"""
async def main():
    cli = LLM(); sem = asyncio.Semaphore(8); cost = 0
    async def one(r):
        nonlocal cost
        async with sem:
            for _ in range(3):
                m = await cli.call("anthropic", "claude-sonnet-5-5", "You are a careful annotator.", P.format(t=r["text"].strip(" |")), max_tokens=900, temperature=0.0)
                cost += m.cost_usd; s = m.text or ""; s = s[s.rfind("{"):s.rfind("}")+1]
                try: r["dir"] = json.loads(s)["direction"]; return
                except Exception: pass
            r["dir"] = None
    await asyncio.gather(*(one(r) for r in todo)); await cli.aclose()
    print(f"cost ${cost:.3f}")
    json.dump(rows, open(S+"insight_final.json","w"), indent=1)
    print(f"{'arm':4s} {'group':8s} {'n':>3s} {'pre':>5s} {'post':>5s} {'vs C0-expected':>15s}")
    for arm in ["CP","CV","CN","CI"]:
        for lbl, f in [("less", lambda r: r.get("own")==1 and r.get("dir")=="less"), ("keep", lambda r: r.get("own")==1 and r.get("dir")=="keep"),
                       ("unclear", lambda r: r.get("own")==1 and r.get("dir") not in ("less","keep")), ("not", lambda r: r.get("own")==0)]:
            xs = [r for r in rows if r["arm"]==arm and f(r)]
            if xs: print(f"{arm:4s} {lbl:8s} {len(xs):3d} {st.mean(r['pre'] for r in xs):5.2f} {st.mean(r['post'] for r in xs):5.2f} {st.mean(r['res'] for r in xs):+15.2f}")
asyncio.run(main())
