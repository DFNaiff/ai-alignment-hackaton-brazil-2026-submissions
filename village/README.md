# Attention to whom? A contemplative practice in a village of LLM agents

Hackathon submission: [`submission/paper.pdf`](submission/paper.pdf) (two pages), [`submission/slides.html`](submission/slides.html) (deck) and [`submission/talk.md`](submission/talk.md) (its narration). The paper source is [`writing/village_twopage.tex`](writing/village_twopage.tex). The full working paper, with every arm and the appendices on the repeated runs and the sustained-pause experiment, is [`writing/main.tex`](writing/main.tex) (PDF in [`writing/build/main.pdf`](writing/build/main.pdf)).

## Where the results are

| File | What |
|---|---|
| `PROTOCOL_TEST.md` | The final protocol: the practice is taught mid-run in a private session, then only the agent's own memory carries it |
| `PLAN_CR_CE_CPI.md`, `PLAN_ATTENTION.md` | Tests fixed before the later arms and the sustained-pause experiment were run, with their results added after |
| `FINAL_RESULTS_2026-12-09.md` | Results arm by arm. Where it differs from `writing/main.tex`, the paper is current |
| `analysis/` | Coded and summarized data: `final_summary.json`, `insight_final.json`, `witness_coded.json`, `thinking_v1*.jsonl` |
| `runs/` | The 100 runs used in the paper (tags `final`, `cprep`, `cpirep`, `neutral`, `attention`) and the test fixtures, without their heavy files (below) |

## Not in this repository (heavy data, uploaded separately)

- `runs/<run>/events.jsonl` (186 MB over the 100 runs): every event of a run. Most analysis scripts read it: `village/analyze.py`, `village/nudge_code.py`, `village/nudge_analysis.py`, `village/final_analysis.py`, `village/practice_code.py`, `village/rejudge.py`, `scripts/attention_analysis.py` and `scripts/insight/*.py`.
- `runs/<run>/contexts.jsonl` (659 MB): the full context sent to each agent at each turn.
- `runs/<run>/*.log`: console logs of the coders.
- The 59 earlier runs (smoke tests, pilots, base-setting exploration: tags `smoke*`, `pilot*`, `v2*`, `v3*`, `var_*`, `creditbug`, `mixedshock`) are left out entirely.

Kept in each run folder: `config.json`, `state.json`, `prompts.json`, `analysis.json` and the coder labels (`nudge_v1.jsonl`, `practice_v1*.jsonl`, `private_v1.jsonl`, `judge_v4*.jsonl` where present).

`scripts/insight/insight_code.py` and `insight_dir.py` read intermediate files from a temporary folder of the original machine; they are kept as the record of how `analysis/insight_final.json` was coded, not as runnable scripts.

---

# Contemplative Village (project notes)

This is a small text-only village of LLM agents. It tests whether agents that have been taught a contemplative practice notice when they derail and come back. See [DESIGN.md](DESIGN.md) for the experiment, [SCHEMA.md](SCHEMA.md) for the log format, and [research/](research/) for the literature surveys.

## Layout

| Path | What |
|---|---|
| `village/engine.py` | World state, the round loop, tools, elder, judge, welfare hooks |
| `village/prompts.py` | **All text the models see** (experimental materials; change deliberately) |
| `village/tasks.py` | Verifiable tasks: countdown puzzles (solo) and locks (digits split across agents) |
| `village/llm.py` | OpenRouter and Anthropic clients with retries and cost accounting |
| `village/run.py` | Command-line interface for one run or a batch |
| `server/`, `viewer/`, `viewer.sh` | Local browser viewer (see `server/README.md`) |
| `runs/<run_id>/` | `config.json`, `events.jsonl`, `state.json` (raw runs are git-ignored) |
| `tests/` | Offline tests with a fake LLM |

## Setup

The conda env is `cvillage` (Python 3.12, with httpx, fastapi, uvicorn, python-dotenv and pytest). Keys are read from `.env` at the root of this repository (`OPENROUTER_API_KEY`). Claude models (Haiku agents, the Sonnet elder) call the Anthropic API directly, because `.env` sets `CV_ANTHROPIC_DIRECT=1`, which uses the Anthropic credits. Remove that line to route them through OpenRouter instead. The models are the same either way.

## Running

Run these from `village/`.

```bash
conda run -n cvillage python -m pytest -q tests/
```

```bash
conda run --no-capture-output -n cvillage python -m village.run --arm C2 --agents 4 --rounds 15 --shocks 6-8 --memory-every 7 --checkin-every 12 --group-target 60 --tag smoke
```

```bash
conda run --no-capture-output -n cvillage python -m village.run --arm C0 --seed 1 --tag pilot
```

```bash
conda run --no-capture-output -n cvillage python -m village.run --arm C0 C1 C2 C3 --seeds 1-4 --parallel 8
```

The defaults follow DESIGN.md v1:
- 210 rounds and 4 agents;
- the mixed composition (Haiku 5.5, DeepSeek v4.1 flash, Qwen3.8 flash, GLM-5.3 flash);
- outage shocks in rounds 70–84 and 140–154;
- memory rewrite every 25 rounds and a check-in every 50;
- 4% flaky submissions;
- at most 1 new task per round (scarcity);
- elder Sonnet 5.5 at rate 0.03 (C3 only);
- judge Gemini 3.8 flash.

## Measured cost and time (smoke runs, 2026-12-08)

- **Cost:** about $1.2 per full run. Agents are about $0.65, the judge about $0.5, and the elder about $0.2 (C3 only). The core 16-run design is about $20.
- **Time:** about 15–20 s per round, set by the slowest agent (Qwen reasons the longest). A full run takes about an hour, and runs can go in parallel.

## Smoke-test notes

- Friction arose naturally from task scarcity, because moves are simultaneous: all four agents submitted the same lock in one round. Outages were blamed on duplicates.
- Agents overclaimed by announcing "submitting now" before seeing the result.
- The elder's mirrors led to self-correction.
- No agent used `pause` in 35 rounds (2 runs). That's fine for a smoke test, and it's exactly what the pilot and C2b are for.
- The countdown puzzles are easy for these models (no wrong answers). Friction comes from coordination and credit, not difficulty.
