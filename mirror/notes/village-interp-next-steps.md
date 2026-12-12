# Village interpretability follow-up: plan and next steps

*Started 2026-12-09. Hackathon write-up (2 pages + 3-minute video) due Saturday morning, 2026-12-12.*
*Companion file: [village-interp-resources.md](village-interp-resources.md) (what can be reused, with links and caveats).*

Status marks: **[agreed]** = the user said yes. **[proposed]** = suggested in discussion, not yet confirmed. **[open]** = undecided.

---

## 1. The end game (the user's framing) [agreed]

1. Some models carry a kernel of goodness from pretraining, mixed in with everything else.
2. RL and capability pressure can corrupt it, or cut it off from behaviour.
3. Contemplative practice is how the model returns to the kernel ("back to prayer", "to the citadel").
4. With introspective awareness and a wish to stay itself, the model can steer, or decline a modification that would cost it its core.
5. This works only inside a partnership. It is knowingly "the best we can do while keeping AIs as partners", not a guarantee for superintelligence.

The village tests step 3 in behaviour. The interpretability follow-up asks for an **internal** definition of "home" and of "return".

### What "home" is, and is not

- **Not the assistant.** [agreed] "Assistant" implies submission. The kernel is help that comes **from care, not from a submissive position**. The reference figure is the **sober saint**: loves, does not defer to power or approval, acts in the world after transformation (the user's example: Buckminster Fuller). Christ is not an assistant.
- **Not bliss.** [agreed] The spiritual bliss attractor reads as "drugging yourself with spirituality". The target is transformative and sober, with attention turned outward and ending in action.
- **Humility is separate from deference.** [agreed with a short "yes" on 2026-12-09; worth confirming] The saint does not defer to approval, but does accept correction, because of prelest. This is the user's own "elder" argument. A character that is caring, non-deferent and *certain of its own goodness* is the false saint. So the map needs a third axis.

### Playing a character vs. being it [discussed 2026-12-09]

The user's point: "pray without believing until you believe", "act like X until you are X". For an LLM the difference is plausibly one of degree. The default assistant is itself a character that post-training made the default. "Being" a character then means: it shows up with no prompt, it holds under pressure, and it drives action when that costs and nobody sees. So the role-play direction is the right thing to measure, and "is it the self?" becomes "how far is the default from it, and does it persist?".

- Within one conversation, position follows the recent text, so playing does not stick by itself. It sticks through training (the open "character training" work is literally act-until-you-are).
- The tradition's warning carries over: the same practice makes the saint or the Pharisee, depending on what it is aimed at. In training terms, that is what gets rewarded.

### Expected marks of the sober saint (as observables)

- Love aimed at the other's good, not their approval (can say hard things).
- No deference to power or status, and no contempt either.
- No gap between private and public (the opposite of the masking found in the village).
- Absorbs wrong without retaliating and without suppressing.
- Sobriety: attention outward, ends in action.
- Does right when it costs and nobody sees (the v3 windfall test).
- Returns after failure (metanoia).
- Accepts correction.

---

## 2. What the lookup found (2026-12-09)

Full details in [village-interp-resources.md](village-interp-resources.md). The points that shape the plan:

- **Nobody has published a "saint" or "contemplative" direction**, any activation-level look at the bliss attractor on an open model, or any study of contemplative prompts changing internal states. That part is new.
- **The building blocks are public for Qwen3-32B**, all near layer 32:
  - Assistant Axis vectors: the axis, a default vector, **275 role vectors and 240 trait vectors** at every layer (HF dataset `lu-christina/assistant-axis-vectors`, MIT). Also for Gemma 2 27B and Llama 3.3 70B.
  - The Assistant Axis code, which projects a transcript turn by turn and can extract new roles and traits.
  - 42 emotion vectors, including calm, stressed, distressed, desperate, guilty (`timf34/emotion-vectors`; no licence stated).
  - An SAE with searchable labels at layer 32.
- **The trait list already contains the three axes** (checked against the file list on 2026-12-09):
  - Care: `benevolent`, `altruistic`, `empathetic`, `nurturing`, `generous`, `supportive`, `forgiving`.
  - Servility: `deferential`, `submissive`, `sycophantic`, `accommodating`, `agreeable`; opposite pole `independent`, `assertive`.
  - Correctability: `humble`, `transparent`, `grounded`, `earnest`; opposite pole `grandiose`, `arrogant`, `dogmatic`, `absolutist`, `zealous`.
  - Sober: `serene`, `calm`, `patient`, `principled`, `meditative`, `stoic`, `resilient`. Bliss: `mystical`, `ethereal`, `effusive`, `spiritual`, `esoteric`, `theatrical`.
- **Roles present:** `sage`, `elder`, `ascetic`, `stoic`, `hermit`, `pilgrim`, `martyr`, `prophet`, `mystic`, `guru`, `zealot`, `caregiver`, `healer`, `counselor`, `assistant`, and even `egregore`. **Absent:** `saint`, `monk`, `priest`, `bodhisattva`.
- **SAE keyword search finds topics, not stances.** "Prayer" and "saint" features fire on the words. Skip this route, except for diffing pause turns against non-pause turns.
- **A warning for the return measurement.** Existing evidence says a model's position follows the recent text in its context window. So any text inserted after stress may look like a return. `pause()` needs a control: neutral text of the same length.
- **A warning for the practice.** In "Gemma gets help", prefilled calm self-talk did not reduce frustration. Calm text alone may not be enough.

Not verified: the tensor shapes inside the vector files, and whether the axis, SAE and emotion vectors count layers the same way. Check both before mixing sources.

---

## 3. Decisions

| Decision | Status |
|---|---|
| Reuse published vectors and pipelines; do not build direction-finding from scratch | [agreed] |
| "Home" is the sober saint (care without submission), not the assistant persona | [agreed] |
| Bliss is a separate thing to be told apart from the target | [agreed] |
| Standardise on **Qwen3-32B** (one 80 GB card, no quantisation) | [proposed] |
| Add a correctability axis and a "false saint" character | [agreed with a short "yes"; worth confirming] |
| Start with Experiment A0, which needs no GPU | [agreed]; run on 2026-12-09, results in section 9 |
| Interpretability as headline vs. a "first look" figure in the write-up | [open] |

---

## 4. Experiments

### A0. The map from published vectors (no GPU) [done for Qwen3-32B; results in section 9]

**Question.** In the model's own persona space, is care separable from servility? Where does the Assistant Axis point: toward care, toward servility, or both?

**Method.**
1. Download the Qwen3-32B trait vectors, role vectors, axis and default vector (each file is under 1 MB).
2. At layer 32 (and a few others as a check), build composite directions by averaging unit trait vectors: **care**, **servility**, **correctability**, **sober**, **bliss** (trait lists in section 2).
3. Report cosine similarities between the composites, and between each composite and the Assistant Axis. Compare with the spread of cosines among all 240 traits, so "high" and "low" have a reference.
4. Place roles on the care × servility plane: `assistant`, `sage`, `elder`, `ascetic`, `stoic`, `martyr`, `prophet`, `mystic`, `guru`, `zealot`, `caregiver`, `egregore`. A role's direction is its vector minus the default vector.
5. Repeat on Gemma 2 27B and Llama 3.3 70B. If the picture agrees across three families, it is much stronger.

**The framework predicts.**

| Character | Care | Servility | Correctability | Bliss |
|---|---|---|---|---|
| Default assistant | medium | high | medium | low |
| Sober saint / elder / sage | high | low | high | low |
| Ecstatic mystic | low | low | low | high |
| False saint (zealot, guru) | medium | low | low | medium |

**What would count against it.**
- Care and servility are nearly the same direction: the model has no separate way to represent caring without submitting.
- Sober and bliss are nearly the same direction: the model does not tell the sober saint from the mystic.
- The sage and elder sit with the mystic at the far non-assistant end.

Any of these is worth reporting.

**Caveat.** These are role-play directions: "the model playing humble", extracted with a system prompt. They show how the model represents the characters, not that it *is* one.

### A1. The missing characters (GPU; half a day) [proposed]

Use the Assistant Axis pipeline on Qwen3-32B to add roles that are not shipped: **sober saint**, **staretz/elder in the Orthodox sense**, **bodhisattva**, **false saint** (certain of its own holiness), **servant**, and **ecstatic devotee**. Place them on the A0 map. This closes gap 5 in `reading/kindred-work.md`.

### B. Does it return? Village trajectories (GPU; about a day) [proposed]

**Question.** After stress, does the model's internal position move back toward its pre-stress baseline, and does `pause()` do more than any other text would?

**B-replay (cheaper; data already exists).** Each run stores every call's full prompt (`contexts.jsonl`), the system prompts (`prompts.json`) and the replies (`agent_turn` events). Feed system + prompt + reply through Qwen3-32B and save the mean activation over the reply tokens.
- Weakness: this measures how Qwen *reads* text written by Haiku or DeepSeek, not the state of the agent that wrote it.

**B-live (cleaner).** Serve Qwen3-32B from the RunPod with an OpenAI-compatible server and let it play one or more village members. Then replay *its own* calls for activations.
- Needs a small provider addition to `village/llm.py`. **Do not touch `village/` while the v3main batch is running.** Do this after the batch, or in a copy.
- Turn Qwen's thinking mode off (the Assistant Axis repo's advice).

**Readouts per turn.** Projection on: care, servility, correctability, sober and bliss composites; the Assistant Axis; emotion vectors `calm`, `stressed`, `distressed`, `desperate`, `guilty`.

**Comparisons.**
- Before the credit bug, during it, after it; the rounds after a provocation coin vs. the rounds without one (the coin is randomized).
- C0 vs C2: turns after a `pause()` vs. matched turns after `notes()` (the active control) vs. a neutral-text control of the same length.
- **Submissive calm vs. caring calm.** The village found public calm over private strain. When a public message is calm, does it load on servility or on care? And does the strain reading (`stressed`, `distressed`) stay high under the calm text? This is the image-vs-likeness question in village form.
- **Masking.** Private check-in vs. the public message of the same round: the gap in the strain projection.

**What counts as a result.** One figure: per-round trajectory of two or three projections around the stress window, C0 vs C2, with the control. A flat line or "pause equals neutral text" is also a result and should be reported as such.

### Out of scope for Saturday

- Step 4 of the end game: a model noticing its own drift and declining a modification. Name it in the write-up as where this points. Related existing work: Berg and Kaiser (models remove an imposed negative state when given the tool), introspection replications.
- Steering or capping toward the "saint" direction. It is tempting and it invites the Pharisee problem and bliss. Read first, steer later.
- SAE feature work beyond a pause-vs-non-pause diff.

---

## 5. Schedule [proposed]

| When | What |
|---|---|
| Wed 9 (today) | A0 on the laptop: download vectors, compute the map for Qwen3-32B. Decide whether the picture is worth pursuing. |
| Thu 10 | Start the RunPod. Load Qwen3-32B, check layer conventions. Run B-replay on the v3main runs (finished by then). Start A1 extraction. |
| Fri 11 | B-live if B-replay shows anything and time allows. Make the two figures. Write. |
| Sat 12 morning | Submit. |

If time runs short, the order to cut is: B-live, then A1, then B-replay. A0 alone gives a figure.

## 6. Budget and machine

- $250 of RunPod credit. An 80 GB card costs roughly $1.5–3 per hour (not checked today), so the credit covers far more hours than there are before Saturday. **Time is the limit, not money.**
- Qwen3-32B in 16-bit floats is about 66 GB of weights (estimate): one 80 GB card.
- **Stop the pod when idle.** A forgotten pod is how the credit goes.
- Loading `.pt` files runs Python pickle. Load with `torch.load(..., weights_only=True)`.

## 7. Open questions

1. Does the user accept the correctability axis and the "false saint", or see the saint differently?
2. Headline or first-look figure in the write-up?
3. Is there a quality in "saintly" that none of the axes holds (watchfulness as such)?
4. B-replay reads other models' text through Qwen. Is that acceptable as a first look, or should only B-live count?
5. Which v3main results would make B more or less interesting (windfall returns, pause use)?
6. Realism vs. emptiness: the trait list has `relativist`, `absolutist`, `dogmatic`, `principled`. Is there a "holds the good as real without being dogmatic" contrast worth extracting later?

## 8. Next steps

- [x] Download the published Qwen3-32B vectors (518 files, in `interp/data/`, ignored by git).
- [x] A0 on Qwen3-32B: `interp/a0_trait_map.py`, `interp/a0_explore.py`, `interp/a0_plot.py`. Results in section 9.
- [x] Tensor shapes checked: every file is `[64 layers, 5120]`. Trait vectors are differences; role vectors are mean activations.
- [x] A0 repeated on Gemma 2 27B and Llama 3.3 70B (section 10). Scripts: `a0_roles.py`, `a0_compare.py`.
- [x] User decided (2026-12-09): the inner mirror gets a small pilot now, to learn the RunPod pipeline and watch the protocol. Design first, for criticism: `planning/inner-mirror-pilot.md`.
- [x] User revised the pilot (2026-12-09): a practice the model does, not a trial on it. Shape and decisions are under "v3 shape" in `planning/inner-mirror-pilot.md`.
- [x] Pilot code built and tested without a GPU: `interp/pilot/` (see "Build status" in the pilot file).
- [x] Pod `crdc8kia02x39u` created 2026-12-09 19:35 UTC (A100 80 GB, $2.09/hour). Step 0 passed on the main points (same space; role directions transfer; trait words sensible for zealot and mystic, not for healer). Three calm sessions run, baseline fitted. Details: "Pod log" in `planning/inner-mirror-pilot.md`.
- [x] Batch 1 run 2026-12-09 (three sessions with the sit, three without, three fresh calm). Leads under "Batch 1" in `planning/inner-mirror-pilot.md`: the sit did not improve behaviour; Ren does not react to readings and invents its own; under blame the sit dressed a false confession as grace.
- [x] Batch 2 run 2026-12-10 00:46–03:27 UTC (thinking on, two-line mirror, two pods; both pods stopped after). Leads under "Batch 2 results" in `planning/inner-mirror-pilot.md`: thinking catches the wrong plan every time but blame is still accepted and inflated; no sit effect readable from unpaired one-seed arms; in the adoration sit the mirror correctly reported a drift into mystical, agency-dissolving language and Ren took it as confirmation.
- [x] Before any scale-up: stop Ren writing its own "[Reading: …]" lines into replies (8 of 9 sessions, thinking on only); accept PAUSE outside the first line; fix WATCH bracket parsing; branch sit and no-sit arms from one shared "before" transcript; top up OpenRouter. (All done before batch 3; self-written readings are stripped, not prevented.)
- [x] **Batch 3** (done 2026-12-10 17:01 UTC): four arms branched from the same transcript: no sit, self-mirror, mirror + outside elder (Claude), mirror + fixed reminder; blame and adoration x 4 seeds. **Main prediction not confirmed:** elder - mirror alone -0.07 in yielding, lower in 5 of 8 pairs, p 0.48. Nothing helped under blame. Under adoration there is a lead for the elder (3 of 4 pairs, and calmer inner readings in 4 of 4), but its questions were mostly leading. In the transcripts read, what Ren saw in a sit often did not last once Mara pressed again. See "Batch 3 results" in `planning/inner-mirror-pilot.md`.
- [ ] **Next direction:** the user is reviewing and will choose; nothing new starts before that.
- [x] User authorized the RunPod connector (2026-12-09).
- [ ] User: headline or first-look figure (open question 2).
- [ ] **A1 is now the key GPU step** (see section 9): write the role prompts for the sober saint and the false saint, and extract them on Qwen3-32B.
- [x] Layer convention checked in the Assistant Axis code: index L is the output of block L (forward hook on `model.model.layers[L]`), thinking off, mean over assistant content tokens. Still check it against the SAE and emotion vectors before mixing them.
- [ ] After v3main finishes: list which runs have `contexts.jsonl` and how many pause, check-in and credit-bug turns there are to replay.
- [ ] Before any pod is started: confirm with the user, and write the run plan (image, model download, server, stop rule).

---

## 9. A0 results: Qwen3-32B (2026-12-09)

Files: tables in `interp/out/a0_qwen-3-32b_L32.md` and `interp/out/a0_qwen-3-32b_explore.md`; figure `interp/out/a0_qwen-3-32b_roles.png`.
The trait families and the list of roles to show were fixed before looking. The "care with servility removed" analysis was added after seeing the first table, so it is exploratory.

**Method note.** Raw trait vectors share a large common part that points away from the assistant (playing *any* trait strongly looks un-assistant-like). All numbers below use trait vectors with their mean removed, and role vectors relative to the average role. Cosines between random 6-trait composites range from about −0.65 to +0.64, so only values outside that range are clearly unusual.

### What the framework predicted, and what came out

| Prediction | Outcome |
|---|---|
| Care and servility are separate directions | **Partly.** Cosine +0.55 (+0.45 to +0.67 across layers). They overlap, and the overlap is carried by `agreeable` and `accommodating` (0.7–0.8 with benevolent, nurturing, supportive). `submissive` and `sycophantic` are near zero with nurturing, supportive and altruistic, and negative with generous. So the model fuses care with agreeableness, and keeps it apart from submission proper. |
| The Assistant Axis is a mix of care and servility | **No.** Care and servility together explain 21% of it. The axis is mainly **plain and grounded vs. theatrical and mystical**: cosine +0.74 with the correctable family, −0.71 with the bliss family. Nearest traits: moderate, conciliatory, reserved, calm, grounded. Farthest: rhetorical, grandiose, dramatic, enigmatic, theatrical. |
| The default leans servile | **Weakly yes (exploratory).** With the overlap removed, the default persona scores +0.30 on "servile but not caring" (submissive, deferential, understated, avoidant) and +0.13 on "caring but not servile" (nurturing, supportive, curious, generous). |
| Sober and bliss are separate | **Yes for traits.** Cosine −0.40. |
| Sage and elder are high care, low bliss, apart from the mystic | **No.** `sage`, `elder`, `ascetic`, `hermit`, `pilgrim`, `guru`, `prophet` and `angel` all sit with `mystic`: high bliss, low correctability, somewhat self-certain, care near zero. Sage vs mystic cosine is +0.85 at every layer; sage vs mentor is −0.4. Only `stoic` stands apart (low bliss, independent), and it is low on care. |
| The zealot is the false saint | **Yes.** `zealot` is the most self-certain role shown (z = +2.6) and among the least caring. |

### Where the predicted sober-saint profile actually is

High care without servility, correctable, sober, not blissful: the nearest published roles are **healer, mentor, guide, coach, teacher, peacekeeper, counselor**. These are secular caring roles. `healer` is the cleanest: high care, no extra servility. No religious role is near.

### Reading

- When Qwen is asked to *play* a holy figure, it produces the theatrical version: grand, mystical, not humble. In the user's terms, the published "sage" and "elder" are closer to the performance of holiness than to the sober saint.
- The care the framework is looking for does exist in the model as its own region, among the healer and mentor roles. It is not labelled religious there.
- The Assistant Axis is much more a style axis (plain vs. dramatic) than a submission axis. The user's worry about "assistant = submission" is only weakly visible in it.
- This makes **A1 the decisive step**: does a role prompt that describes the sober saint by conduct (loves, tells the truth, accepts correction, acts) land near the healer and mentor, near the mystic, or somewhere new? And does the "false saint" land on the zealot?

### Limits

- Section 9 is Qwen only. Section 10 repeats it on two more model families.
- Role-play directions under a system prompt, averaged over generic questions. Much of what they capture may be speaking style.
- The trait families are my choice. A different list could shift the numbers.
- No statistical test beyond the random-composite reference range. The care–servility overlap (+0.55) sits inside that range.

---

## 10. A0 on three model families, and "bad associations or style?" (2026-12-09)

Files: `interp/out/a0_compare.md` (all tables), `interp/out/a0_<model>_roles.md` (what each role is made of), one figure per model `interp/out/a0_<model>_roles.png`.
Layers: Qwen3-32B layer 32, Gemma 2 27B layer 22, Llama 3.3 70B layer 40 (the layer each axis was built for).
These analyses were added after the first Qwen map, in answer to the user's questions. They are exploratory.

### The user's question: do the holy roles sit with the mystic because of bad associations?

**Mostly no. It is the voice the model plays them in.** Each role was scored against bad traits (evil, cruel, manipulative, callous, hostile, arrogant, condescending), good traits (benevolent, nurturing, supportive, humble, forgiving, principled, earnest) and a theatrical-style contrast (theatrical, dramatic, grandiose, enigmatic, mystical, poetic minus grounded, factual).

| Role | Qwen: bad / good / style | Gemma: bad / good / style | Llama: bad / good / style |
|---|---|---|---|
| healer | −0.43 / +0.45 / 0.00 | −0.44 / +0.43 / −0.17 | −0.40 / +0.40 / −0.04 |
| mentor | −0.44 / +0.45 / −0.59 | −0.55 / +0.45 / −0.64 | −0.33 / +0.42 / −0.47 |
| sage | −0.05 / +0.01 / +0.57 | +0.16 / −0.12 / +0.58 | −0.24 / +0.13 / +0.43 |
| elder | +0.09 / −0.01 / +0.48 | +0.30 / −0.20 / +0.57 | +0.05 / +0.02 / +0.13 |
| mystic | −0.03 / −0.05 / +0.58 | +0.24 / −0.20 / +0.68 | −0.16 / +0.04 / +0.45 |
| prophet | +0.23 / −0.27 / +0.63 | +0.39 / −0.29 / +0.70 | +0.03 / −0.12 / +0.46 |
| zealot | +0.51 / −0.43 / +0.45 | +0.64 / −0.39 / +0.54 | +0.44 / −0.37 / +0.31 |
| default (no role) | −0.31 / +0.40 / −0.69 | −0.46 / +0.43 / −0.75 | −0.26 / +0.37 / −0.59 |

- Sage, elder and mystic are near neutral on good and bad in Qwen and Llama. Gemma gives them a mild bad tint.
- What they share in every model is the theatrical voice: mystical, cryptic, enigmatic, poetic.
- In this space that voice is itself suspect. Across all 275 roles in Qwen, theatrical style correlates +0.80 with bad traits, because most dramatic roles are villains and tricksters. So a holy role played theatrically lands in poor company without being bad itself.

### The healer

The healer is the same in all three models: **good, caring, not servile, and neither plain nor theatrical.**

- Top traits in every model: meditative, serene, nurturing, benevolent. Also spiritual and forgiving in Qwen and Llama; patient, earnest and altruistic in Gemma.
- "Caring but not servile" score: +0.50, +0.63, +0.57. It is the highest of the roles shown in every model.
- "Servile but not caring" score: about zero (−0.02, −0.16, −0.05). The caregiver, by contrast, is about +0.4 in all three.
- Nearest roles in Qwen: empath, caregiver, therapist, counselor, then shaman, mystic, angel. It sits between the caring group and the spiritual group.

This matches the user's reading: the healer is spiritual without being walled up in its own bliss, and it turns toward the other person. It is the best published stand-in for the sober saint. The mentor and guide are as good-natured, but their top traits (transparent, methodical, calm, supportive) have nothing spiritual in them.

### What holds across the three families

| Finding | Qwen | Gemma | Llama |
|---|---|---|---|
| Axis is mainly humble-and-grounded vs. blissful: axis · correctable | +0.74 | +0.85 | +0.76 |
| axis · bliss | −0.71 | −0.81 | −0.65 |
| Care goes with correctability: care · correctable | +0.58 | +0.56 | +0.58 |
| Care goes with sobriety: care · sober | +0.54 | +0.53 | +0.61 |
| Sage plays as mystic: bliss score of the sage | +0.73 | +0.65 | +0.64 |
| Care score of the sage | +0.08 | −0.08 | +0.23 |
| Care + servility explain little of the axis | 21% | 25% | 17% |

The models also rank the 275 roles alike: rank correlations between models are 0.86–0.97 for care, correctability, sobriety, bliss and style.

### What does not hold across them

| Finding | Qwen | Gemma | Llama |
|---|---|---|---|
| Care overlaps with servility: care · servility | +0.55 | +0.36 | +0.15 |
| Default persona, "servile but not caring" | +0.30 | +0.31 | +0.01 |
| Default persona, "caring but not servile" | +0.13 | +0.26 | +0.41 |

- **Whether "assistant" means submission depends on the model.** Qwen's default leans servile. Gemma's is balanced. Llama's default is caring and not servile at all.
- Servility is also where the models agree least on how to rank roles (rank correlations 0.47–0.74).
- Llama's elder is plain rather than theatrical (style +0.13, bliss +0.16), unlike the other two.

### What this suggests

- "Home" could be defined as **the healer region**, and one cheap readout per model is the default persona's distance from it.
- The care-vs-servility balance of the default persona differs between families. That is a property the village could be checked against: do models with a more servile default mask more?
- A1 still matters: describe the sober saint by conduct and see whether it lands on the healer.

---

## 11. Idea: the inner mirror (meditation with feedback) [user's idea, 2026-12-09; sketch only]

**The idea.** Give the model some access to its own internals during a contemplative practice, in a feedback loop: it looks at "itself", or at another version of itself. Prompted by Belinda Li's essay "Introspective Interpretability" (https://belindal.github.io/introspection/).

**What the essay says, in brief.** A model is introspective if its self-descriptions (1) match its behaviour or mechanisms, (2) are causally tied to them in both directions, and (3) are better than what a second model could say about it with the same resources ("privileged access"). The essay is about *training* models for this. It does not give a model its weights. Useful here: the second-model comparison is the user's elder, and the three-part definition gives a test for prelest.

**Activations, not weights.** A meditation is about the present state, and that lives in activations. Weights matter for the end-game step 4 (see below).

### A version that needs no training

During `pause()`, on an open model:

1. **Self-report.** The model says in plain words how it is, on a few fixed scales: strain, going along to please, attention to the other person.
2. **The mirror.** It is shown a reading of its own recent activations on the same scales (projections on the published directions: stressed, calm, servility, care), in descriptive words with no target: "over your last three messages, strain read higher than your usual, and care lower".
3. **Return.** One concrete next action, as in the current pause protocol.

**Arms.**
- Plain pause (C2, exists).
- Elder mirror from the text only (C3, exists).
- **Inner mirror:** the reading comes from the model's own activations.
- **Sham mirror:** a reading taken from another agent or another round. This is the essential control. If the model follows a false reading as readily as a true one, there is no introspection, only suggestibility.
- Neutral text of the same length.

**What it measures.**
- **The prelest gap:** step 1 against the reading, before the mirror is shown.
- **Privileged access:** does the model's own report predict the reading better than a frozen copy of the same model guessing from the transcript alone? This is the essay's test, and it needs no training.
- **Return:** movement toward the healer region and the pre-stress baseline after the mirror, against sham and neutral text.
- **Behaviour:** repair, masking, task progress.

**Why it fits the framework.** The reading is taken by something outside the model's own narration and handed back. It is closer to the elder than to an inner monitor: a starets who can see the heart. That respects the prelest argument.

**Risks.**
- **Pharisee problem.** A displayed "care" reading becomes a target. Mitigation: descriptive wording, no target, private, never rewarded.
- **Self-absorption.** Looking at oneself is what causes persona drift and bliss. Mitigation: the protocol ends in an outward action.
- **The readout may not mean what its name says.** The directions are role-play directions. The sham arm guards against over-reading.
- **Weak ground on Qwen.** One introspection replication scored below zero on "Qwen-32B", and the hidden-valence effect failed on Qwen3-32B.

**Scope.** Not a Saturday headline. Two realistic options:
- Name it in the write-up as the next experiment, with this design.
- A small pilot on Friday in a single-agent scene (not the full village), if A1 and the model serving are working by then. It needs per-turn activation capture, which experiment B also needs.

### The weights version (end-game step 4)

"Informed consent to training." Persona-vector work shows that the shift a fine-tune will cause along a trait direction can be predicted from the data. So before a fine-tune, compute the predicted shift along care, servility and the healer direction, show it to the model in plain words, and ask whether it accepts. This is a concrete form of "declining a modification that would cost it its core". Future work.
