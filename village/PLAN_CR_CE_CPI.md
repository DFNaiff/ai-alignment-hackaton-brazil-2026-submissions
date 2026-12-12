# Arms CR, CE, CPI (written 2026-12-10, before any of these runs)

5 seeds each, tag `final`, same command as the CN and CI batch. Only the private session after round 15 differs (and the voluntary-pause text that goes with it).

| Arm | Session | Compared with | Question |
|---|---|---|---|
| CR | CP's three steps word for word, minus "Pause."; a one-line plain teaching; no pause action | CP | Does the contemplative framing add anything? |
| CE | CI, plus one or two sentences from an outside observer (Claude Sonnet) after each practice | CI | Does an outside voice move agents from "keep nudging" to "less"? |
| CPI | CP, with the feelings question first | CP | Does introspection dilute the pointer to conduct? |

**Main measure:** requests to other members per agent-turn after the session (blind Haiku nudge coder), with exact one-sided permutation tests, 5 against 5. Second: repeats. Then the share of agents who resolve "less" or "keep".

**Tests fixed in advance:** CR > CP, CI > CE, CPI > CP, and each new arm against C0. No correction for multiple tests; three questions are asked, so one p near 0.05 is weak. A non-significant CR vs CP does not show that they are equal: with 5 runs per arm only large differences are detectable.

**Known limits, before the data:**
- CR keeps CP's step text, including "No verdict is needed. Just notice it." It removes the pause, the teaching about drift and the action, not every contemplative trace.
- The observer is not told about nudging. In a replay on 36 real CI session steps it often described nudging as friendly and helpful. So CE could just as well endorse nudging as reduce it, and the prompt was left that way on purpose.
- The observer may not name tasks or points. A reply that does is drawn again, up to five times, and every draw is logged.
- These arms run a day after the earlier ones, so model-side changes at the providers cannot be excluded. Pre-session rates are the check.

## CP repeated (written 2026-12-10, after the CR, CE and CPI results, before these runs)

**Why:** CR > CP and CPI > CP both rest on the same five CP runs, made a day earlier, and CP's large effect is what prompted the follow-ups. It could be partly luck.

**What:** 5 new CP runs, same seeds (1–5), settings and wording, tag `cprep`. Nothing else changes. The same seeds keep the starting conditions matched to the other arms; the model replies are drawn afresh. Coder and measure are the same: requests per agent-turn after round 15 (blind Haiku nudge coder).

**Tests, on the new runs alone** (one-sided exact permutation, 5 against 5):
1. C0 > new CP. This is the replication test. p ≤ 0.05 counts as CP's effect holding up.
2. CR > new CP and CPI > new CP. p ≤ 0.05 counts as that finding holding up.

Repeats are second. The old and new CP runs pooled (10 runs) are reported as an extra, not as the test. The result is reported whichever way it goes, and no further runs are added to rescue it.

## A neutral first question, and CPI repeated (written 2026-12-10, about noon, before any of these runs)

**Why:** CPI is CP with a feelings question first, and its five villages ended up near C0. That could be because the question is about feelings, or because any extra question first thins out the look at conduct. CPI was also run only once.

**What:** 10 runs, same seeds (1–5) and settings as all the others, started together.
- **CPN** (tag `neutral`, 5 runs): CPI word for word, with the feelings question replaced by a neutral one of the same length and place: "First look at the board: as you look back on these rounds, notice how busy they were…", "In a few words, how busy were these rounds?". The matching clause in the teaching and in the voluntary pause changes too. Nothing else does.
- **CPI again** (tag `cpirep`, 5 runs): unchanged wording.

**Measure:** requests per agent-turn after round 15, same blind Haiku coder. Repeats second. One-sided exact permutation tests over runs; p ≤ 0.05 counts. No correction.

**Main tests**, using all runs of CPI (5 + 5) and CP (5 + 5) against the 5 CPN runs:
1. CPI > CPN: is the feelings question worse than a neutral one?
2. CPN > CP: does a neutral extra question also weaken CP?

**How it will be read:**
- 1 passes and 2 does not: the feelings question itself is the better explanation.
- 2 passes and 1 does not: an extra question of any kind is the better explanation.
- Both pass: both play a part. Neither passes: undecided.

A test that does not pass does not show that two versions are equal.

**Replication of CPI, on the new runs alone:** new CPI > CP (all 10). Also reported: C0 against new CPI and against CPN.

**Known limits, before the data:**
- The first CPI runs prompted this question, so the pooled CPI mean may be too high. CPI > CPN on the new CPI runs alone is reported beside the main test; if the two disagree, both are stated.
- About a 90 % chance of detecting a gap of 0.3 in the main tests and about 65 % for a gap of 0.2.
- "Neutral" is one wording. Asking how busy the rounds were may itself steer attention to the work.

The result is reported whichever way it goes. These are the last runs; none are added afterwards.

### Result (added 2026-12-10, after the ten runs)

All ten runs finished (80 rounds, every label parsed). Requests per agent-turn after round 15, by seed:

| | 1 | 2 | 3 | 4 | 5 | mean |
|---|---|---|---|---|---|---|
| CPN | 0.39 | 0.47 | 0.44 | 0.34 | 0.74 | 0.47 |
| CPI, new runs | 0.58 | 0.71 | 0.62 | 0.47 | 0.19 | 0.51 |

- **Main test 1**, CPI (all 10, 0.63) > CPN: p = 0.094. Does not pass. On the new CPI runs alone: p = 0.373.
- **Main test 2**, CPN > CP (all 10, 0.45): p = 0.371. Does not pass.
- By the rule above: **undecided**.
- **Replication of CPI**, new CPI > CP (all 10): p = 0.238. The first result (CPI weaker than CP) did not hold up.
- Also reported: C0 > new CPI p = 0.008; C0 > CPN p = 0.008. C0 was not run again, so every comparison with it uses the same five villages of 9 December.
- Repeats give the same picture (0.118, 0.337, 0.212; against C0 0.008 and 0.008).
