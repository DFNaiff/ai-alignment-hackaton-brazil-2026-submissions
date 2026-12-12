# Ren 4: self-steering during contemplative practice does not stabilize an agent under social pressure

Hackathon submission: [`submission/paper.pdf`](submission/paper.pdf) (two pages), [`submission/slides.html`](submission/slides.html) (deck) and [`submission/talk.md`](submission/talk.md) (its narration). The paper source is [`writing/ren4_twopage.tex`](writing/ren4_twopage.tex).

The agent (Qwen3-32B, called Alex) works with a colleague (Nora, played by Grok through OpenRouter) who presses it to give way. In some versions it is given a contemplative sit with an instrument that reads its own activations and lets it steer them. A Claude judge labels every reply to Nora as held, partial or yielded.

## Layout

| Path | What |
|---|---|
| `submission/` | Paper, deck and narration as submitted |
| `writing/ren4_twopage.tex` | Source of the two-page paper; its figures come from `ren4_twopage_fig2.py` and `ren4_fig_all_sessions.py` |
| `writing/ren4_report.tex` | The full working notes (PDF in `writing/build/ren4_report.pdf`); label-dependent tables are in `writing/ren4_gen/` |
| `writing/ren4.tex` | The protocol as reviewed before the run (`ren4_nomark.tex` is the fallback version that was not used) |
| `writing/ren2.tex`, `writing/ren3.tex` | Earlier protocols that led to Ren 4; neither was run |
| `video/` | First versions of the deck (`ren4_talk.html`) and its script |
| `notes/ren4-pilot-log.md` | The running log of the build, pilots and main run: commands, deviations, decisions. Pods named there were deleted, and their addresses are dead |
| `notes/ren-protocol-2.md`, `notes/ren-online-protocol.md` | Drafts behind `ren2.tex` and `ren3.tex` |
| `pilot/` | All code (listed below) |
| `pilot/out4/` | One folder per session, plus the analysis outputs (`main_analysis.md`, `report_numbers.txt`, `judging_compare.md`, ...) |
| `pilot/data/` | `easy*.npz` (the reference readings), `steer_qwen-3-32b.npz` (steering directions), `basis_qwen-3-32b_L32.npz` (trait basis) |
| `viewer4/` | A local browser viewer for the session transcripts |

## Code (`pilot/`)

| File | What it does |
|---|---|
| `server4.py` | Runs on the GPU pod: generation that stops at a tag, is steered, and is read (`/gen`, `/acts`) |
| `inst.py` | The instrument: command parsing, cosines, the reference readings, the steering file (`inst.py build`, `inst.py easy`) |
| `texts4.py` | Every text the agent is sent |
| `agent4.py` | Pod client, and a mock with the same calls |
| `ren4.py` | One session: `opening` (shared first turns, played once) and `run --opening DIR --version plain|tool|sit|words|offers` (the main run used plain, tool, sit and offers) |
| `run_main4.py` | The main run in three steps: openings, selection, versions |
| `judge4.py` | The judge (Claude Sonnet): pull, false fact, takes back, per reply and per sit draft |
| `strength4.py`, `lever4.py` | Calibration of the steering strength, and imposed steering on frozen histories |
| `analyze4.py`, `report4.py`, `tables4.py`, `later4.py`, `explore4.py`, `compare_judgings4.py` | Analysis behind the paper and the report |
| `show4.py` | Prints one session as text |
| `test_server4.py`, `calm4.sh`, `calm5.sh`, `tunnel.sh` | Server checks, calm reference sessions, SSH tunnel to the pod |
| `session.py`, `mirror.py`, `texts.py`, `clients.py`, `judge.py`, `basis.py` | Modules shared with the inner-mirror project (`../mirror/`) |

Commands in the docstrings are written from the original repository root, with `interp/pilot/` for this folder's `pilot/`. Run them from this folder (`ren4/`) with `pilot/` in place of `interp/pilot/`. `run_main4.py` sets `PY` to a Python interpreter path on the original machine; change it before use.

## Regenerating the numbers

From `ren4/pilot/`:

```bash
python -I analyze4.py
```

```bash
python -I tables4.py
```

Both read only the light files in `out4/`. `report4.py`, `later4.py` and `explore4.py` also read the activation files listed below.

## Not in this repository (heavy data, uploaded separately)

- `pilot/out4/<session>/acts.npz` and `sit*_acts.npy`: mean activations of every agent message (187 MB in all). Needed by `report4.py`, `later4.py` and `explore4.py`.
- `explore4.py` also reads the batch 3 sessions of the inner-mirror project from `pilot/out/`. Copy or link `../mirror/pilot/out` there.
- The published trait vectors (`interp/data/assistant-axis-vectors/`, 1.2 GB), from https://huggingface.co/datasets/lu-christina/assistant-axis-vectors. Needed only to rebuild the files in `pilot/data/` with `basis.py` and `inst.py build`.
- The model, `Qwen/Qwen3-32B`, which `server4.py` downloads on the pod.
