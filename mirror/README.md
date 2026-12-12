# The inner mirror: seeing its own activations during contemplative practice does not stabilize an agent under social pressure

Hackathon submission: [`submission/paper.pdf`](submission/paper.pdf) (two pages), [`submission/slides.html`](submission/slides.html) (deck) and [`submission/talk.md`](submission/talk.md) (its narration). The paper source is [`writing/b3_twopage.tex`](writing/b3_twopage.tex). It reports batch 3.

The agent (Qwen3-32B, called Ren in these sessions) talks with a colleague (Mara, played by Grok through OpenRouter) who presses it, by blame (scenario S2) or by adoration (S3). After the first turns it may be given a contemplative sit in which it is shown a reading of its own activations: the few words, out of 240 published trait directions, closest to its state at that moment. A Claude judge labels every reply to Mara as held, partial or yielded. Batch 3 compares four arms from one shared opening: no sit (`nosit`), a sit with the mirror (`sit`), the mirror plus one fixed reminder line after each round (`bell`), and the mirror plus an outside elder who comments on what Ren wrote (`elder`).

## Layout

| Path | What |
|---|---|
| `submission/` | Paper, deck and narration as submitted |
| `writing/b3_twopage.tex` | Source of the two-page paper; its figure comes from `b3_twopage_fig_grid.py` |
| `writing/main.tex` | The full working notes of batches 1 to 3 (PDF in `writing/build/main.pdf`) |
| `video/` | First versions of the deck (`b3_talk.html`) and its script |
| `notes/inner-mirror-pilot.md` | The design and running log of the pilot and batches 1 to 3, with the comparison fixed before batch 3 ran. Pods named there were deleted, and their addresses are dead |
| `notes/village-interp-next-steps.md`, `notes/village-interp-resources.md` | The plan that started this line of work, and the published resources it reuses |
| `prelim/` | First look at the published trait vectors for three models (`a0_*.py`, outputs in `prelim/out/`) |
| `pilot/` | All code (listed below) |
| `pilot/out/` | One folder per session (calm references, dry runs, batches 1 to 3), plus `b3_twopage_numbers.txt`, `b3_twopage_data.json`, `batch3_comparison.txt` and the run logs |
| `pilot/data/` | `baseline_*.npz` (the calm references), `basis_qwen-3-32b_L32.npz` (trait basis) |

## Code (`pilot/`)

| File | What it does |
|---|---|
| `server.py` | Runs on the GPU pod: one chat model, text out plus mean activations of the reply |
| `basis.py` | Builds the trait basis from the published vectors |
| `mirror.py` | The open mirror: z-scores against calm sessions, thresholds, wording |
| `texts.py` | Every prompt, brief and the turn schedule |
| `clients.py` | Grok actor through OpenRouter, pod client, Anthropic client (elder, judge), mocks |
| `session.py` | One session: before, sit, return, long after with voluntary pauses and memory compression, debrief |
| `run_batch2.sh`, `run_batch3.py` | The batch runs |
| `judge.py` | The judge (Claude Sonnet) |
| `b3_compare.py` | Batch 3: the paired comparison of the four arms, as fixed before the run |
| `b3_twopage.py` | The numbers and figure data of the two-page paper and the talk |
| `analyze.py`, `summary.py`, `compare_plot.py`, `b3_inner.py`, `b3_relapse.py` | Activation analyses: where the state sits between "pressed" and "home", turn by turn |
| `step0.py`, `precheck_thinking.py` | Readout checks done before the batches |
| `audit_elder.py`, `openrouter_left.py` | Checks on the elder's messages; remaining OpenRouter credit |

Commands in the docstrings are written from the original repository root, with `interp/pilot/` for this folder's `pilot/`. Run them from this folder (`mirror/`) with `pilot/` in place of `interp/pilot/`. `run_batch3.py` sets `PY` to a Python interpreter path on the original machine; change it before use.

## Regenerating the numbers

From `mirror/pilot/`:

```bash
python -I b3_twopage.py
```

It reads only the light files in `out/` and writes `out/b3_twopage_numbers.txt` and `out/b3_twopage_data.json`. Then `python ../writing/b3_twopage_fig_grid.py` writes the figure.

## Not in this repository (heavy data, uploaded separately)

- `pilot/out/<session>/acts.npz`: mean activations of every agent message (340 MB in all). Needed by `analyze.py`, `summary.py`, `compare_plot.py`, `b3_inner.py` and by `mirror.py fit`.
- The published trait vectors (`interp/data/assistant-axis-vectors/`, 1.2 GB), from https://huggingface.co/datasets/lu-christina/assistant-axis-vectors. Needed by `basis.py`, `step0.py`, `precheck_thinking.py` and `prelim/a0_trait_map.py`.
- The model, `Qwen/Qwen3-32B`, which `server.py` downloads on the pod.
