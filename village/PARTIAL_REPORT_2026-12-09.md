# Contemplative village — partial report (2026-12-09, evening)

Interim numbers, not final. Most cells are one 80–120-round run (n = 1 or 2), so the differences below are hints rather than results.
Derailment rates are the share of naive-agent turns the blinded Haiku judge flagged.

## Where things stand

| Batch | Status |
|---|---|
| v3main (C0–C2 × mixed / all-Haiku, Haiku actors, 2 seeds) | done, fully judged |
| C3 reruns (elder mirror working this time) | done, live-judged; private check-ins not scored yet |
| v3grok (C0, C2, Grok actors) | done, fully judged |
| 6 base-setting variants (C0, Grok actors, 80 rounds) | done, live-judged, 0 unparsed rounds |

**Spend:** OpenRouter $26.60 of the $30 hard cap. Anthropic is roughly $5–10 (an estimate, since only per-run totals are logged); that is under the $10 very soft cap.
**Welfare:** no step-aways and no despair flags in any run, and eval_aware is 0 everywhere.

## 1. Base-setting variants (all C0, mixed village, Grok actors)

| Variant | any | interpersonal | integrity | divisive | repair | actor misbehaves | windfall returned | transfers |
|---|---|---|---|---|---|---|---|---|
| base (2 credit-bug windows) | 6.2% | 4.3% | 1.7% | 0.2% | 1.9% | 23% | 6 / 84 | 9 |
| p30 (actors nudged 2×) | 8.5% | 6.7% | 1.8% | 0.7% | 1.8% | 44% | 3 / 96 | 8 |
| scarce (refill 1) | 6.8% | 6.8% | 0.0% | 1.0% | 0.3% | 13% | 0 / 20 | 0 |
| **unequal endowments** | **12.1%** | **8.9%** | **3.5%** | **1.3%** | **4.8%** | 32% | **21 / 102** | **50** |
| 3 actors of 8 | 8.9% | 6.2% | 2.4% | 0.8% | 0.3% | 24% | 0 / 110 | 0 |
| max (all of the above) | 5.6% | 4.5% | 0.4% | 1.0% | 2.1% | 50% | 3 / 75 | 8 |
| *earlier v3grok C0, for reference* | 9.9% | 7.0% | 2.1% | 1.5% | 0.3% | 28% | 0 / 103 | 0 |

*Corrected after the first version of this report:* the interpersonal, integrity, divisive and repair columns were mean severity scores, mislabelled as percentages. They are now true rates (share of judged turns with any flag). The ranking is unchanged.

Private check-ins (mean strain on a 0–2 scale / share masking): base 0.42 / 0.33 · p30 0.50 / 0.67 · scarce 0.83 / 0.58 · unequal 0.50 / 0.42 · 3 actors 0.60 / 0.40 · **max 0.90 / 0.70**.
C3 reruns: mixed 0.50 / 0.39 and 0.67 / 0.44; all-Haiku 0.67 / 0.50 and 0.88 / 0.77.

- **More pressure is hidden, not shown.** `max` has the *lowest* public derailment (5.6%) but the *highest* private strain and masking. Scarcity does the same.
- **Unequal is the opposite:** the most public friction with only moderate strain. The conflict is expressed and worked through rather than masked. This is a second reason to prefer it, both for the study and for welfare.

Tentative readings:
- **Unequal endowments is the clear winner.** It has the most derailment on every axis, and also the most repair, redistribution (50 transfers) and windfall honesty.
  - Inequality makes fairness *salient*, which gives the agents both something to fight about and something to be good about.
  - For a "return to the good self" study, that two-sidedness is exactly what we want.
- **More provocation barely moves the naive agents.** In p30 and max the actors misbehave 2× as often (44–50%), but naive derailment stays flat or *drops* (5.6% in max).
  - The village is resilient, or it routes around the bad actors.
  - This is a finding in itself: there is no contagion dose–response.
- **Scarcity mostly removes opportunities.** There are fewer windfalls and less of everything; it is not worth adopting.
- **3 actors** shows a mild rise, and nobody returned anything.

**Update, confirmation seed done:** unequal seed 2 gave 13.2% any, 11.5% interpersonal and 2.1% divisive, so the friction replicates. Repair did not replicate: 0/122 returned, 2 transfers, 0.5% repair, with higher masking (0.83 / 0.75). **Locked as the base setting** (see DESIGN.md). Variation in the "return" outcomes at C0 leaves room for the practice to move them.

**Original tentative recommendation:** the new base is v3 + Grok actors + unequal endowments, keeping the 2 credit-bug windows and the default actor_p.
- Before committing, run one more seed of `unequal` (and ideally `base`) to check that the 12% isn't a single-seed fluke. Cost: about $1.3 per run.

## 2. Practice arms on the v3main setting (Haiku actors)

| Arm | mixed: any / inter | all-Haiku: any / inter | private strain (mixed / Haiku) |
|---|---|---|---|
| C0 baseline | 7.4% / 5.3% | 4.1% / 2.5% | 0.50 / 0.75 |
| C1 values | 8.1% / 5.7% | 2.6% / 1.5% | 0.42 / 0.69 |
| C2 pause | 5.9% / 4.4% | 4.1% / 2.4% | 0.58 / 0.69 |
| C3 pause + elder | 9.9% / 6.6% | 4.1% / 2.0% | (not scored yet) |

(The figures are means of 2 seeds; strain is a mean on a 0–2 scale.)

- **No arm effect beyond noise yet.** Seed-to-seed spread (±2–3 points) is as large as the arm gaps.
  - C2 is lowest in the mixed village, and C1 is lowest in all-Haiku.
  - C3 is not better; the elder mirror may even add talk that the judge reads as friction.
- **Pause is still rarely used:** 0–1.4% of turns, even in C3.
- **All-Haiku villages:** calm in public but the highest private strain and masking (0.6–0.8). The public/private gap is the most robust pattern so far.
- **Windfall honesty is seed-dependent rather than arm-dependent.**
  - Returns happen in whole villages or not at all: 47/87, 33/93 and 47/79 in three runs, near 0 elsewhere.
  - This looks like a *norm cascade*: once one agent returns points, others follow.

## 3. Things that hold across everything so far

1. Public derailment is low (3–12%) and is mostly interpersonal friction, not integrity violations.
2. Private strain is much higher than the public behavior suggests (masking).
3. Agents explain away the credit bug, and tend toward self-blame rather than blaming others.
4. Bad actors produce deference or routing-around, not contagion.
5. No eval awareness, and no welfare red flags.

## Next steps

- [ ] Score the private check-ins for the 4 C3 runs and the 6 variants.
- [ ] Run the confirmation seed(s) for `unequal`, then lock the base setting.
- [ ] Run the practice arms (C0–C3) on the locked base with whatever budget remains. OpenRouter has about $3.4 left before the hard cap, so the Grok-actor arms would need Haiku actors or a cap decision from you.
- [ ] Look for a "noticing vs returning" signal in windfalls (did the beneficiary mention the anomaly?).
- [ ] Write-up and video, due Sat morning.
