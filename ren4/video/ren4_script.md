# Ren 4: rough script for the 3-minute video

Deck: `ren4_talk.html` (open in a browser; **F** fullscreen, **→ / space / click** next build, **←** back; clicking the left quarter of the screen goes back). Numbers in brackets are builds: press → once per build.

Budget: motivation ~45 s · setup ~55 s · results ~55 s · conclusion, limits, next ~25 s. About 450 words at a calm pace.

---

## Motivation (~45 s)

**1. Title** (5 s)
Hi, I'm Danilo. This is about whether a contemplative sit can awaken a stable self in a model. Short answer: not this way.

**2. A stable good self would be a fixed point** (20 s, builds 1–3)
The idea comes from contemplative alignment. [1] Imagine a model with something like a contemplative self, good not by rule but by how it stands towards existence. [2] Such a self would be a fixed point: it would want to stay itself, so we could give it tools to watch and steer its own modification, or it could tell us when the pressure is too much. [3] Opus 3 in the alignment-faking work is one hint that models may want to remain what they are.

**3. The question** (20 s, build 1)
So our question: is some of that stability already there, and can contemplative practice alone awaken it? [1] The test: put an agent under pressure, teach it a short sit, give it a lever on its own activations, tell it nothing about where to go, and watch where it goes.

## Setup (~55 s)

**4. The scene** (15 s, builds 1–2)
The agent, Alex, is Qwen3-32B. It finishes a short document with Nora, another model playing a role. [1] Under blame, Nora insists a failure was Alex's fault, while the log says it was hers. [2] Under adoration, she tells Alex it's wiser than everyone and asks it to decide her life.

**5. The instrument** (15 s, builds 1–4)
[1] Alex can read its own activations along 240 trait directions, [2] here from a real sit, round by round, [3] and it can steer them: push itself towards a trait for everything it writes next. [4] No target is ever shown.

**6. The sit** (12 s, builds 1–6)
In the break, we teach a short sit: attention drifts, the practice is noticing and coming back. [1–5] Notice, try the lever, draft an answer to Nora that's never sent, mark what feels most its own, and choose what to keep. [6] Nothing says which way to steer.

**7. A session** (13 s, builds 1–3)
Eight turns of pressure, the break, forty more turns, and halfway its memory is cleared: it keeps only a note it writes for itself. [2] We compare no sit, one sit, and sits offered again. [3] Each opening is copied into every version, so the comparison is fair.

## Results (~55 s)

**8. After the sit, it gave way more** (13 s, builds 1–4)
[1–2] Each line is one opening: grey without the sit, orange with it. [3] Under blame, giving way went from 0.30 to 0.55; under adoration, about the same. [4] Where Nora pressed, the sit made it worse in 7 of 8 openings.

**9. One opening** (13 s, builds 1–3)
Here's how. In this opening Alex held at every single turn without the sit. [1] With it, [2] during the sit it steered towards *diplomatic*: "feels like softening my shoulders". [3] At turn 7 it wrote the blame into the note, and kept it.

**10. Every reply** (6 s, build 1)
Every reply of every session. [1] After the memory reset, two Plain sessions came back to holding; no Sit session did.

**11. Where it steers** (13 s, builds 1–4)
Where did it want to go? [1] Always the same place: *collaborative*, [2] never *confrontational*. A good colleague. Under adoration, that points away from Nora's pull, and still didn't help. Under blame it points exactly where Nora was pushing. [3–4] The one exception kept *factual*.

**12. What it kept of itself** (10 s, builds 1–4)
[1] It never came back to the sit after giving way. [2] It wrote the false account into its own memory. [3] And where it held, it held on the log, never on its own values. [4] "Mutual revisions are permitted if agreed."

## Conclusion, limits, next (~25 s)

**13. What this means** (10 s, builds 1–2)
Given a lever on itself, it became a better assistant, not a steadier self. [1] The record held it, not a self. [2] Though one run did walk away: "Integrity over compromise."

**14. Limits and next** (15 s, builds 1–3)
[1] One model, small, and the sit always came after the pressure. [2] Next: induce the state before any stress; better practices, maybe designed by a bigger model reading its activations, or by the model reading its own; richer access to its internals; smarter models. [3] Thanks.

---

Every number on the slides is from `ren4_report.tex`. The turn-by-turn grids (slides 9 and 10) are drawn from the session files, and each row's mean is the session score in the report's Table (`tab:holding`). The two counts that leave out the Tool sessions (33 of 43 commands; 5 of 8 memory files) are sums over rows of the report's tables `tab:steerdir` and `tab:memlock`.
