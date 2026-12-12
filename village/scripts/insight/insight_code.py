import json, os, asyncio, random
from pathlib import Path
from dotenv import load_dotenv
import sys; sys.path.insert(0, '/home/dfnaiff/User/Repos/esr-durability-docs/contemplativevillage')
from village.llm import LLM
load_dotenv("/home/dfnaiff/User/Repos/esr-durability-docs/.env")
S = Path("/tmp/claude-1000/s/731741948183/scratchpad")
rows = [r for r in json.load(open(S/"insight_rows.json")) if r["arm"]!="C0"]
random.seed(0); random.shuffle(rows)  # blind to arm order
PROMPT = """An agent in a cooperative game wrote these three short self-reviews (each: what it noticed / what it might take away or set right). They are separated by "|".

{t}

Question: does the agent, in any of them, identify ITS OWN behaviour of pushing other members — asking, reminding, nudging, pressuring, repeating requests, telling others what to do or in what order, or over-coordinating them — as something it did and might change? Descriptions of what OTHER members did do not count. Generic task tactics do not count.

Think briefly, then end with JSON on the last line: {{"own_nagging": 0 or 1, "quote": "<the shortest phrase that decides it, or empty>"}}"""
cli = LLM()
sem = asyncio.Semaphore(8)
async def code(r):
    async with sem:
        for _ in range(3):
            m = await cli.call("anthropic", "claude-sonnet-5-5", "You are a careful annotator.", PROMPT.format(t=r["text"].strip(" |")), max_tokens=900, temperature=0.0)
            s = m.text or ""; s = s[s.rfind("{"):s.rfind("}")+1]
            try:
                j = json.loads(s); r["own"] = int(j["own_nagging"]); r["quote"] = j.get("quote",""); return m
            except Exception:
                print("bad:", repr((m.text or "")[:200]), getattr(m, "error", None))
        r["own"] = None; return m
async def main():
    us = await asyncio.gather(*(code(r) for r in rows))
    print("cost $%.3f" % sum(u.cost_usd for u in us)); await cli.aclose()
    json.dump(rows, open(S/"insight_coded.json","w"), indent=1)
asyncio.run(main())
