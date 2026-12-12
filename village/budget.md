# Budget sketch (2026-12-08)

> **Measured, from the smoke runs:** a full run (210 rounds, 4 agents) costs about **$1.2**, which is higher than the estimate below. The breakdown:
> - agents about $0.65;
> - the judge (Gemini 3.8 flash, one call per round) about $0.5;
> - the elder (Sonnet, C3 only) about $0.2.
>
> The core 16 runs come to about $20. The judge could be swapped for a cheaper model if needed.

Prices are from the OpenRouter `/api/v1/models` endpoint, fetched 2026-12-08, in USD per 1M tokens.

## Assumptions for one run

- 4 agents × 150 turns = 600 model calls.
- About 15k input tokens per call (system prompt, memory file and recent chat), with 70% served from the prompt cache.
- About 600 output tokens per call, with reasoning kept low.
- Judge passes over the transcripts are not included. They are cheap with a flash-class model, roughly $0.5–2 per run.

| Model | in / out / cache-read | $ per run | $ for 16 runs (4 conditions × 4 seeds) |
|---|---|---|---|
| deepseek-v4.1-flash | 0.05 / 0.48 / 0.018 | 0.42 | 6.7 |
| claude-haiku-5.5 | 0.10 / 0.50 / 0.01 | 0.51 | 8.2 |
| qwen3.8-flash | 0.113 / 0.382 / 0.014 | 0.53 | 8.5 |
| glm-5.3-flash | 0.105 / 0.34 / 0.02 | 0.53 | 8.5 |
| gemini-3.8-flash | 0.825 / 4.125 / 0.083 | 4.2 | 68 |
| kimi-k3.1-pro | 0.253 / 8.1 / 0.18 | 4.7 | 76 |
| claude-sonnet-5.5 | 2 / 10 / 0.1 | 9.6 | 154 |
| grok-4.7 | 2 / 6 / 0.5 | 10.7 | 171 |
| claude-opus-5.5 | 4 / 20 / 0.2 | 19.3 | 308 |

## Reading

- **The full design fits in about $10 with cheap models.** A mixed village (for example Haiku, DeepSeek, Qwen and GLM, one agent each) costs about $0.5 per run.
- Mixing model families is also a natural source of friction: different models have different temperaments.
- Frontier models can be added for a few showcase runs. Two Sonnet runs cost about $20.
- What drives the cost is input context per call. Prompt caching matters only if the system prompt and memory form a **stable prefix** and the new chat goes at the end.
- Reasoning models can produce many more output tokens. Cap reasoning effort, or the output column dominates.
