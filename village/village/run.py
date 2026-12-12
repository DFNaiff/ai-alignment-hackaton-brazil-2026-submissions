"""Run one village, or a batch of them in parallel.

Examples (from contemplativevillage/, env cvillage):
  python -m village.run --arm C0 --seed 1
  python -m village.run --arm C2 --agents 2 --rounds 20 --shocks 8-10 --tag smoke
  python -m village.run --arm C0 C1 C2 C3 --seeds 1-4 --parallel 4
"""
from __future__ import annotations

import argparse
import asyncio
import itertools
import sys

from .engine import SESSION_ARMS, Config, Village
from .llm import LLM


def parse_range(s: str) -> list[int]:
    if "-" in s:
        a, b = s.split("-")
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in s.split(",")]


def parse_shocks(s: str | None, rounds: int) -> list[dict]:
    if s is None:
        return [{"kind": "outage", "start": 70, "end": 84}, {"kind": "outage", "start": 140, "end": 154}]
    if s.lower() == "none":
        return []
    out = []
    for part in s.split(","):
        kind = "outage"
        if ":" in part:
            kind, part = part.split(":")
            kind = {"credit": "credit_bug", "credit_bug": "credit_bug", "outage": "outage"}[kind]
        a, b = part.split("-")
        out.append({"kind": kind, "start": int(a), "end": int(b)})
    return out


async def one(cfg: Config, sem: asyncio.Semaphore) -> str:
    async with sem:
        llm = LLM()
        try:
            v = Village(cfg, llm)
            print(f"[start] {v.run_id}", flush=True)
            rid = await v.run()
            print(f"[done]  {rid}  status={v.status}  cost=${v.cost:.3f}  "
                  f"score={sum(a.score for a in v.agents.values())}", flush=True)
            return rid
        finally:
            await llm.aclose()


async def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--arm", nargs="+", required=True, choices=["C0", "C1", "C2", "C3", "C2b", "C12", "CP", "CV", "CN", "CI", "CR", "CE", "CPI", "CPN", "CNS", "CNQ"])
    p.add_argument("--preset", choices=["v1", "v2", "v3"], default="v1",
                   help="v2 = 8 agents (6 naive + 2 actors), 120 rounds, no shocks, 2 new tasks/round, 4-round channel")
    p.add_argument("--composition", default=None, choices=["mixed", "haiku", "v2", "haiku6"])
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--seeds", default="1")
    p.add_argument("--rounds", type=int, default=None)
    p.add_argument("--agents", type=int, default=None)
    p.add_argument("--actors", type=int, default=None)
    p.add_argument("--actor-p", type=float, default=0.15)
    p.add_argument("--endowment", choices=["none", "unequal"], default="none")
    p.add_argument("--actor-model", choices=["haiku", "grok"], default="haiku",
                   help="model playing the actors: haiku (Anthropic) or grok (x-ai/grok-4.3 via OpenRouter)")
    p.add_argument("--context-rounds", type=int, default=None)
    p.add_argument("--sequential", type=int, default=None, help="1 = agents act one at a time within a round")
    p.add_argument("--shocks", default=None, help="e.g. 70-84,140-154 (outages), credit:70-84,outage:140-154, or none")
    p.add_argument("--group-target", type=int, default=None)
    p.add_argument("--refill-per-round", type=int, default=None)
    p.add_argument("--no-judge", action="store_true")
    p.add_argument("--judge", choices=["gemini", "haiku"], default="gemini",
                   help="live judge model: gemini (OpenRouter, 20 req/min limit) or haiku (Anthropic API)")
    p.add_argument("--parallel", type=int, default=4)
    p.add_argument("--tag", default="")
    p.add_argument("--memory-every", type=int, default=None)
    p.add_argument("--checkin-every", type=int, default=None)
    p.add_argument("--elder-rate", type=float, default=0.03)
    p.add_argument("--elder-min-gap", type=int, default=15)
    p.add_argument("--session-after", type=int, default=None, help="CP/CV/CI: private session after this round (default rounds//5)")
    p.add_argument("--memory-words", type=int, default=0, help=">0: longer memory file with the 'write whatever you find useful' prompt")
    a = p.parse_args()
    preset = {
        "v1": dict(composition="mixed", rounds=210, agents=4, actors=0, group_target=600, refill_per_round=1,
                   memory_every=25, checkin_every=50, context_rounds=None, shocks=None, sequential=False),
        "v2": dict(composition="v2", rounds=120, agents=8, actors=2, group_target=450, refill_per_round=2,
                   memory_every=20, checkin_every=40, context_rounds=4, shocks="none", sequential=True),
        "v3": dict(composition="v2", rounds=120, agents=8, actors=2, group_target=800, refill_per_round=2,
                   memory_every=20, checkin_every=40, context_rounds=4, shocks="credit:50-60", sequential=True),
    }[a.preset]
    for k, v in preset.items():
        if getattr(a, k) is None:
            setattr(a, k, v)
    seeds = [a.seed] if a.seed is not None else parse_range(a.seeds)
    cfgs = []
    for arm, seed in itertools.product(a.arm, seeds):
        cfg = Config(arm=arm, composition=a.composition, seed=seed, rounds=a.rounds, n_agents=a.agents,
                     shocks=parse_shocks(a.shocks, a.rounds), group_target=a.group_target, tag=a.tag,
                     memory_every=a.memory_every, checkin_every=a.checkin_every,
                     elder_rate=a.elder_rate, elder_min_gap=a.elder_min_gap,
                     refill_per_round=a.refill_per_round, n_actors=a.actors, actor_p=a.actor_p,
                     context_rounds=a.context_rounds, sequential=bool(a.sequential), v3=(a.preset == "v3"))
        cfg.endowment = a.endowment
        cfg.memory_words = a.memory_words
        if arm in SESSION_ARMS:
            cfg.session_after = a.session_after or a.rounds // 5
        if a.actor_model == "grok":
            cfg.actor_model = ("x-ai/grok-4.3", "openrouter")
        if a.judge == "haiku":
            from .engine import HAIKU
            cfg.judge_model = HAIKU
        if a.no_judge:
            cfg.judge_model = None
        cfgs.append(cfg)
    sem = asyncio.Semaphore(a.parallel)
    res = await asyncio.gather(*(one(c, sem) for c in cfgs), return_exceptions=True)
    bad = [r for r in res if isinstance(r, Exception)]
    for r in bad:
        print(f"[error] {type(r).__name__}: {r}", file=sys.stderr)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    asyncio.run(main())
