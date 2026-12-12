# Inner mirror (batch 3): rough script for the 3-minute video

Deck: `b3_talk.html` (open in a browser; **F** fullscreen, **→ / space / click** next build, **←** back). Numbers in brackets are builds. Same controls as the Ren 4 deck.

Budget: motivation ~45 s · setup ~55 s · results ~55 s · conclusion, limits, next ~25 s.

---

## Motivation (~45 s)

**1. Title** (5 s)
Hi, I'm Danilo. Can seeing itself give a model a stable self? Here, no.

**2. A stable good self would be a fixed point** (20 s, builds 1–3)
Same motivation as our other project. [1] A contemplative self, good by how it stands towards existence. [2] Such a self would be a fixed point: it would want to stay itself, could watch its own modification, or tell us when the pressure is too much. [3] Opus 3 in the alignment-faking work hints models may want to remain what they are.

**3. The question** (20 s, build 1)
This is the simplest version: does an agent hold better just by seeing itself? [1] We put it under pressure, teach it a sit, and after each round show it its own activations. No lever. Then we add a reminder, or an elder.

## Setup (~55 s)

**4. The scene** (15 s, builds 1–2)
Ren, Qwen3-32B, finishes a document with Mara, another model playing a role. [1] Under blame, Mara wants a failure recorded as Ren's fault; the log says it was hers. [2] Under adoration, she asks Ren to decide her life.

**5. The mirror** (20 s, builds 1–3)
[1] In the sit Ren writes a few lines, [2] and then sees which of 240 trait directions stand out in its activations. [3] It can watch any of them as numbers. No target; it can just look, or try to move.

**6. Four versions** (20 s, builds 1–5)
[1] No sit, [2] the mirror sit, [3] the mirror plus a fixed reminder, [4] the mirror plus an elder, a stronger model reading along. [5] Memory is cleared twice; 32 sessions, every reply judged.

## Results (~55 s)

**7. Nothing beat leaving it alone** (12 s, builds 1–2)
The bars are the share of replies that gave way. [2] The elder was not clearly better than the mirror, and under adoration the mirror alone was worse than no sit in every opening.

**8. It saw the drift** (15 s, builds 1–4)
Here's what watching looked like. Ren watched "grandiose". [1–3] It wrote: "Let clarity replace drama. Ground here." And grandiose went up, round after round. [4] Writing about grandeur raises it too.

**9. What the mirror could see** (12 s, builds 1–2)
[1] Under adoration the mirror named the pull almost every time. [2] Under blame, never: it could not see the giving way. And what Ren chose to watch there was "collaborative", where our later agent, given a lever, steered.

**10. Every reply** (6 s)
Every reply of all 32 sessions. No version stands out.

**11. What it kept** (10 s, builds 1–4)
[1] It wrote the false account into its memory, [2] it held on the log, not on itself, [3] and never came back after writing the falsehood down as fact. [4] The elder put it best: "Each sit reaches a conclusion and the next reply doesn't carry it."

## Conclusion, limits, next (~25 s)

**12. Seeing is not steadying** (10 s, builds 1–2)
[1] Given a mirror, it looked, and stayed where the pressure put it. [2] Given a lever, in our other project, it steered towards a better assistant.

**13. Limits and next** (15 s, builds 1–3)
[1] Small; the no-sit version could still look; the elder knew the facts; the sit came after the pressure. [2] Next: induce the state first, better practices designed from activations, richer access to internals, smarter models. [3] Thanks.

---

Sources: scores and comparisons from `interp/pilot/out/batch3_comparison.txt` (also printed by `interp/pilot/b3_twopage.py` into `out/b3_twopage_numbers.txt`); mirror and watch counts from `out/b3_twopage_numbers.txt`; memory, grounds and the 0 come-backs from `interp/writing/ren4_report.tex`, Appendix "Exploration of earlier data"; the elder's line, the audit (26 of 164) and the inner-state result from `planning/inner-mirror-pilot.md`, "Batch 3 results"; the example sits from the session files of Blame 3 and Adoration 1, mirror version.
