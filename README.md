# Contemplative practice and LLM agents: three hackathon projects

Three projects, each in its own folder. Each folder has its own README, and each can be read without the others.

| Folder | Project | Paper | Talk |
|---|---|---|---|
| [`village/`](village/) | Attention to whom? A contemplative practice in a village of LLM agents | [`village/submission/paper.pdf`](village/submission/paper.pdf) | [`village/submission/slides.html`](village/submission/slides.html) |
| [`ren4/`](ren4/) | Self-steering during contemplative practice does not stabilize an agent under social pressure | [`ren4/submission/paper.pdf`](ren4/submission/paper.pdf) | [`ren4/submission/slides.html`](ren4/submission/slides.html) |
| [`mirror/`](mirror/) | Seeing its own activations during contemplative practice does not stabilize an agent under social pressure | [`mirror/submission/paper.pdf`](mirror/submission/paper.pdf) | [`mirror/submission/slides.html`](mirror/submission/slides.html) |

Track: Model psychology and AI consciousness.

Every project folder has:
- `submission/`: the two-page paper (`paper.pdf`), the deck (`slides.html`) and its narration (`talk.md`).
- `README.md`: what is where, how to run it, and which heavy files are not in this repository.

## Keys

The code reads API keys from `.env` at the root of this repository. Copy `.env.example` to `.env` and fill it in. `OPENROUTER_API_KEY` is used by all three projects. `ANTHROPIC_API_KEY` is used for the Claude agents, judges and elders. `CV_ANTHROPIC_DIRECT=1` makes the village call Claude models through the Anthropic API instead of OpenRouter.

## Data in this repository

Only light data is here: configurations, transcripts, judge labels, summaries and derived numbers. The heavy files (mean activations per message, full village event logs and agent contexts, the recordings) are left out and will be uploaded separately. Each project's README lists exactly what is missing and which scripts need it.

## Layout note

The projects were developed in one working repository, where the village was in `contemplativevillage/` and the two interpretability projects shared `interp/`. In this repository `contemplativevillage/` became `village/`, and `interp/` became `ren4/` or `mirror/`. Shared modules (for example `session.py`, `mirror.py`, `clients.py`) are copied into both interpretability folders. Docstrings and notes still name the old paths: read `interp/pilot/` as `ren4/pilot/` or `mirror/pilot/`, and `contemplativevillage/` as `village/`.
