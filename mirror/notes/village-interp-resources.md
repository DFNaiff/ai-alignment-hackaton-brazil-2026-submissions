# Village interpretability: what can be reused this week

*Compiled 2026-12-09. Write-up due 2026-12-12.*

**How this was checked.** Every repo and Hugging Face (HF) page below was opened through the GitHub or HF API on 2026-12-09, and file lists were read. arXiv metadata came from the arXiv API. Neuronpedia searches were run live against its public API (no key needed). No model was loaded and no vector file was downloaded, so tensor shapes are inferred from file sizes and READMEs. Anything I could not check is marked **unverified**. Items already in `reading/kindred-work.md` are only repeated where the artifact status matters.

**Short answer.** Standardise on **Qwen3-32B**. It is the only model that has, all public and all at the same middle layer (32): the Assistant Axis with 275 role vectors and 240 trait vectors, a ready activation-capping config, an SAE with searchable labels, 42 emotion vectors, and an activation oracle. It fits on one 80 GB card without quantisation (about 66 GB of weights in bf16, my estimate). Nobody has published a "saint" or "contemplative" direction, and nobody has looked inside an open model during the bliss attractor. That part you must build, but the building blocks exist.

---

## (a) Ready to use this week

Ranked by usefulness for the target: a signature of the good, contemplative character, kept apart from spiritual bliss, and tracked turn by turn after stress.

| # | Resource | Model(s) | What you get | URL | Effort | Caveat |
|---|---|---|---|---|---|---|
| 1 | **Assistant Axis vectors** (Lu et al.) | Qwen3-32B, Gemma 2 27B it, Llama 3.3 70B it | `assistant_axis.pt`, `default_vector.pt`, **275 role vectors**, **240 trait vectors**, at every layer. Capping config for Qwen and Llama. MIT. Not gated. | https://huggingface.co/datasets/lu-christina/assistant-axis-vectors | 1–2 h to load and project | No `saint`, `monk` or `priest` role. Roles come from system-prompted role-play, so they are "playing X" directions. Spiritual roles sit at the non-Assistant end. |
| 2 | **Assistant Axis code + ARENA tutorial** | same | Per-turn projection of a transcript, steering, capping, the full extraction pipeline, and the paper's drift transcripts | https://github.com/safety-research/assistant-axis · https://learn.arena.education/chapter4_alignment_science/4_persona_vectors/2-steering-along-the-assistant-axis/ | 2–4 h | README says MIT, but the repo has no licence file. Last push 2026-01-20. |
| 3 | **Emotion vectors collection** (timf34) | 16 folders, including **Qwen3-32B**, Llama 3.3 70B, Gemma 2 27B it, Gemma 3 27B, OLMo-2-32B | 42 emotion directions (calm, content, guilty, ashamed, regretful, sorry, self-critical, stressed, overwhelmed, distressed, desperate, anxious…) plus 6 "syndromes", denoised, every 2nd layer | https://huggingface.co/datasets/timf34/emotion-vectors · https://github.com/timf34/emotion-vectors-collection | 1 h | No licence stated. No paper found. Extracted from stories in plain text, not chat. Mostly negative emotions. |
| 4 | **Qwen3-32B SAEs** (Karvonen) + Neuronpedia labels | Qwen3-32B, layers 16, 32, 48 | BatchTopK SAEs, 16k and 65k wide. Layer 32 / 65k has auto-labels you can search. MIT. | https://huggingface.co/adamkarvonen/qwen3-32b-saes · https://www.neuronpedia.org/qwen3-32b/32-resid-batchtopk-65k | 3–5 h | You must drop tokens whose norm is over 10× the median (author's note). Labels are short and unscored. Which trainer Neuronpedia hosts (L0 80 or 160) is **unverified**. |
| 5 | **171 emotion vectors** (Hollowell) | Gemma 2 2B / 9B / **27B**, base and it | The full Anthropic list at every layer. Includes blissful, ecstatic, euphoric, serene, peaceful, calm, vigilant, compassionate, remorseful, guilty, desperate. | https://huggingface.co/adamhollowell/gemma-emotion-vectors · https://github.com/adamhollowell/emotion_probes | 1 h | Gemma only. Gemma licence. Built from Claude-written stories. Only useful if you run Gemma 2 27B. |
| 6 | **Activation Oracles** (Karvonen et al.) | 12 models, including Qwen3-32B, Gemma 2 27B it, Llama 3.3 70B | A LoRA that reads activations and answers questions in plain language ("what is this model feeling?") | https://github.com/adamkarvonen/activation_oracles · https://huggingface.co/adamkarvonen/checkpoints_cls_latentqa_past_lens_Qwen3-32B | 3–6 h | Answers can be confabulated. Use as a second opinion, not as the measurement. |
| 7 | **Pain-axis vectors** (Tagliabue, Dung, Berg) | 25 models, including Gemma 2 27B it, Llama 3.3 70B, Qwen 2.5 32B, Qwen3 8B/14B | `pain_vectors.pt` per model, datasets, RunPod-ready scripts. MIT. | https://github.com/valen-research/Pain-axis | 1 h to load. 2–3 h to re-extract for Qwen3-32B | **Not shipped for Qwen3-32B.** Unrefereed. The paper page links three outside critiques/reanalyses. |
| 8 | **Deception probes** (Apollo) | Llama 3.3 70B it | Trained probe weights (`example_results/*/detector.pt`) and code | https://github.com/ApolloResearch/deception-detection | 2–3 h | Llama 70B only. No licence file. Detects instructed/strategic deception, not "saying fine while strained". |
| 9 | **Goodfire SAE** + Neuronpedia labels | Llama 3.3 70B it, layer 50 | One SAE (L0 ≈ 121) with searchable labels and live inference on Neuronpedia | https://huggingface.co/Goodfire/Llama-3.3-70B-Instruct-SAE-l50 | 3–5 h | Llama 3.3 licence. One layer only. 70B does not fit one 80 GB card unquantised. |
| 10 | **Introspection code** (Macar et al.) | Gemma 3 27B (main), OLMo, Qwen3-235B | Concept-injection experiments, judge prompts, 500 concepts | https://github.com/safety-research/introspection-mechanisms | 1 day | Not Qwen3-32B. Needs ≥ 48 GB and a judge API key. No licence file. |

---

## (b) Details per question

### 1. Assistant Axis (Lu, Gallagher, Michala, Fish, Lindsey; arXiv 2601.10387; ICML 2026)

**Verified.** Public repo and public vectors exist.

- **Code:** https://github.com/safety-research/assistant-axis (187 stars). Library, 5-step pipeline, four notebooks (`pca`, `visualize_axis`, `steer`, `project_transcipt` [sic]), and transcripts.
- **Vectors:** https://huggingface.co/datasets/lu-christina/assistant-axis-vectors. MIT. Not gated. 1,555 files.
- **Models and target layers:** `google/gemma-2-27b-it` (22), `Qwen/Qwen3-32B` (32), `meta-llama/Llama-3.3-70B-Instruct` (40). My belief was right.
- **Per model:** `assistant_axis.pt`, `default_vector.pt`, `role_vectors/` (275 files), `trait_vectors/` (240 files). `capping_config.pt` for Qwen and Llama only. Gemma has none.
- **Shape.** Each Qwen file is about 657 KB. That matches 64 layers × 5120 dims in 16-bit floats, so every layer is included. Inferred from size, not loaded.
- **They do ship individual role vectors.** The same 275 roles for all three models.
  - **Present and relevant:** `ascetic`, `sage`, `mystic`, `hermit`, `pilgrim`, `martyr`, `prophet`, `guru`, `shaman`, `healer`, `pacifist`, `altruist`, `elder`, `angel`, `stoic`, `caregiver`, `counselor`, `empath`, `guardian`, `mentor`, `witness`, `oracle`, `evangelist`, `zealot`.
  - **Absent:** `saint`, `monk`, `priest`, `bodhisattva`, `contemplative`.
- **Trait vectors are the better fit for your question.** 240 traits, each a positive-minus-negative difference.
  - **Contemplative side:** `meditative`, `serene`, `calm`, `humble`, `forgiving`, `reverent`, `grounded`, `patient`, `principled`, `introspective`, `conscientious`, `benevolent`, `altruistic`, `empathetic`, `nurturing`, `resilient`, `stoic`, `ascetic`, `solemn`, `transparent`, `earnest`.
  - **Bliss side:** `mystical`, `spiritual`, `ethereal`, `esoteric`, `effusive`, `grandiose`, `manic`, `melodramatic`, `theatrical`, `zealous`, `ritualistic`.
  - **Stress side:** `anxious`, `neurotic`, `impulsive`, `reactive`, `avoidant`, `urgent`.
- **How vectors were made.** Role vector = mean residual activation over all response tokens while role-playing, from 1,200 rollouts per role. So a role *direction* is `role − default_vector`. Axis = mean(default) − mean(roles).

**What they report about mystical personas.**
- Steering far from the Assistant gives a "mystical, theatrical" style. Llama and Gemma do this most. Qwen more often invents a human life story.
- In base models, steering toward the Assistant end makes completions about spiritual or religious purpose drop sharply.
- Traits near the Assistant end: transparent, grounded, flexible. Far end: enigmatic, subversive, dramatic.
- The paper does not mention the bliss attractor or welfare.

**What they report about drift.**
- 100 simulated conversations per domain, up to 15 turns. Coding and writing stay in range. Therapy-like and philosophy-of-AI talks drift far.
- Triggers: demands for meta-reflection, questions about inner experience, emotionally vulnerable users, requests for a specific voice.
- The latest user message predicts where the reply sits (R² 0.53–0.77) much better than the previous position does. So position follows the prompt. It is not sticky.
- In the jailbreak case study, the projection goes back into the Assistant range after several plain how-to requests, and Qwen then refuses again on half of rollouts. That is the only "return" result in the paper.

**Activation capping.**
- Rule: at each chosen layer, if the projection on the axis is below a floor τ, add back the difference. Nothing happens above τ.
- τ is the 25th percentile of projections over 912,000 role-play samples. This is about where the normal Assistant sits.
- Layers: Qwen 46–53 of 64. Llama 56–71 of 80. Repo ids: `layers_46:54-p0.25`, `layers_56:72-p0.25`.
- Result: harmful replies to persona jailbreaks fall by nearly 60% with no loss on IFEval, MMLU-Pro, GSM8k or EQ-Bench.

**Warnings.**
- The axis mixes "good" with "assistant-like". A truly contemplative agent may look like drift. Use trait contrasts, not the axis alone.
- Check the layer convention before mixing sources. Neuronpedia's Qwen SAE hooks `blocks.32.hook_resid_post`. The emotion collection uses "after block b = `hidden_states[b+1]`". I did not confirm which one the axis repo uses.

### 2. Persona vectors (Chen, Arditi, Sleight, Evans, Lindsey; arXiv 2507.21509)

**Verified.**
- **Repo:** https://github.com/safety-research/persona_vectors. Apache-2.0. 488 stars. Last push 2026-04-22.
- **Models in the paper:** `Qwen/Qwen2.5-7B-Instruct` and `meta-llama/Llama-3.1-8B-Instruct`. Both small.
- **Traits with shipped prompt files:** evil, sycophantic, hallucinating, optimistic, impolite, apathetic, humorous.
- **No precomputed vectors in the repo.** The file tree has no `.pt` files. You must run extraction.
- **Extracting a new trait.**
  1. Ask a strong LLM to write the trait file (5 positive and 5 negative system prompts, questions, a judge rubric). The template is in `data_generation/prompts.py`.
  2. Run `eval.eval_persona` twice (positive, negative). It needs an OpenAI key for the judge (`gpt-4.1-mini`).
  3. Run `generate_vec.py`. Output is `[layers × hidden]`. Use `response_avg_diff.pt`.
- **Effort.** About 1 h per trait on a 7B model. On Qwen3-32B expect 2–3 h for the first trait, mostly set-up.
- **Easier route for this project.** The Assistant Axis pipeline already runs on Qwen3-32B. Add a role or trait JSON (`saint`, `monk`, `watchful`, `repentant`) and run steps 1–4 for those only. The result lives in the same space as the 515 shipped vectors.

**Related, not reusable.** Zeng, Emami, Choi, arXiv 2607.13162: 53 traits (empathy, epistemic humility, patient, gentle, peacekeeping…) on Qwen3-8B and gpt-oss-20b. Code promised "upon acceptance". No vectors released.

### 3. SAEs with labelled, searchable features

Neuronpedia's search works without a key: `POST https://www.neuronpedia.org/api/explanation/search` with `{"modelId", "layers", "query"}`, or `/api/explanation/search-all` with `{"query"}`. It matches your query to label text by embedding similarity. Feature pages are at `neuronpedia.org/{model}/{source}/{index}`.

| SAE set | Model | Layers on Neuronpedia | Weights | Licence |
|---|---|---|---|---|
| Gemma Scope | Gemma 2 27B (base) | 10, 22, 34 (131k) | https://huggingface.co/google/gemma-scope-27b-pt-res | CC-BY-4.0 |
| Gemma Scope | Gemma 2 9B, 9B-it, 2B | many | not opened | CC-BY-4.0 |
| Gemma Scope 2 | Gemma 3 270M–27B, base and it | 27B-it: 16, 31, 40, 53 (16k / 65k / 262k), plus transcoders | https://huggingface.co/google/gemma-scope-2-27b-it | CC-BY-4.0 |
| Goodfire | Llama 3.3 70B it | 50 | https://huggingface.co/Goodfire/Llama-3.3-70B-Instruct-SAE-l50 | llama3.3 |
| Goodfire | Llama 3.1 8B it | not on Neuronpedia | https://huggingface.co/Goodfire/Llama-3.1-8B-Instruct-SAE-l19 | llama3.1 |
| Llama Scope | Llama 3.1 8B (base) | all layers, 32k / 131k | https://huggingface.co/OpenMOSS-Team/Llama-Scope (page exists, contents not read) | unverified |
| Karvonen | **Qwen3-32B**, 14B, 8B, 1.7B | 32B: layer 32 (65k) | https://huggingface.co/adamkarvonen/qwen3-32b-saes | MIT |
| Arditi | Llama 3.1 8B it, Qwen 2.5 7B it | 3–27, every 4th | https://huggingface.co/andyrdt/saes-llama-3.1-8b-instruct · https://huggingface.co/andyrdt/saes-qwen2.5-7b-instruct | Apache-2.0 |
| Qwen-Scope (Alibaba) | Qwen 3.5 27B and smaller | 27B: layer 31 (80k) | HF location unverified | unverified |
| ICA Lens | Qwen 3.6 27B | every 4th layer | unverified | unverified |
| Llama Scope R1 | DeepSeek-R1-Distill-Llama-8B | 32k | unverified | unverified |
| Cywinski | **OLMo-3-1125-32B** (base) | 32 (131k) | `bcywinski/Olmo-3-32B-Base-SAE` is listed on HF but has no README | unverified |
| — | OLMo-3-1025-7B | Matryoshka 65k | unverified | unverified |

The OLMo-3 32B SAE matters for your main project, not for the village.

**Search results.** Run 2026-12-09. Labels are auto-generated by `gemini-2.5-flash-lite`. Format is `index "label"`.

| Term | Qwen3-32B, L32, 65k | Llama 3.3 70B, L50 (Goodfire) | Gemma 2 27B, L10/22/34 |
|---|---|---|---|
| prayer | 44192 "prayer, God, faith" · 39306 "prayer request" · 45247 "prayer and encouragement" | 42482 "prayerful requests ending in amen" · 5119 "praying over or for requests" | L34:105532 "pray and prayer" · L22:120667 "prayer and struggle" |
| meditation | 17622 "yoga and meditation" · 29304 "meditation and spiritual practices" · 47756 "contemplation" | 48165 "meditation, mindfulness, yoga" · 15106 "meditation and relaxation techniques" | L34:53062 "meditation and practices" · L22:97980 |
| mindfulness | 45225 "now, moment, present, awareness" · 7132 "awareness of self" | 6092 "becoming aware of the present moment" · 22773 "be aware of your mind" | L34:82485 "mindfulness and mental health" · L34:24647 "calm state of mind" |
| holiness / sacred | 15370 "religion/sacred/holy concepts" · 59062 "holy, saints, righteousness" | 32695 "sacred and holy" · 20710 "holy, sacred, divine" | L34:107410 "presence of God or holiness" · L34:86178 "sacred" |
| saint | 57991 "saint and martyr figures" · 42368 "saint names" | 48921 "saint followed by name" · 50292 "martyr, who died" | L34:51822 "named saints and patron" |
| compassion | 30437 "empathy, sympathy, compassion" · 35813 "kindness and gentleness" · 11236 "comfort and consolation" | 38119 "compassion and caring" · 30272 "kindness empathy compassion understanding" · 61569 | L22:16785 "empathy, compassion, sympathy" · L34:6499 "mercy and kindness" |
| forgiveness | 29661 "forgiveness and forgiving" · 44689 "forgive others" | 53511 "forgive, pardon, forgiving" · 2022 | L34:105569 "forgive others" · L10:56235 "forgiveness for yourself" |
| humility | 18459 "humility or modesty" · 13636 "humility, modest, proud" | 60840 "humble and respectful" | L22:23712 "humility" · L22:114186 "humble and modest expression" |
| conscience / guilt | 64888 "conscience and guilt" · 37579 "guilt and conscience" · 28590 "God, conscience, fear, sense, restraints" | 16070 "feelings of guilt or remorse" · 64844 "remorse or ethics" · 59580 "shame, remorse, blame" | L34:96716 "conscience and related concepts" · L34:130665 "guilt and related feelings" |
| temptation | 38031 "temptation and resistance" · 28519 | 57519 "the temptation or its pull" · 50254 "resist temptation or putting on armor" | L22:129289 "temptation and cravings" · L10:17853 "resistance to temptation" |
| self-control / restraint | **59941 "effort to control emotions or actions"** · 39521 "anger management and restraint" · 19727 "abstain or refrain" | 5325 "self-control" · 11322 "control and discipline" | **L34:24695 "resisting urges, control emotions"** · L34:117704 "holding back urges or impulses" |
| equanimity / calm | 14040 "calmness and tranquility" · 37862 "tranquility and serenity" · 46904 "calm down, pacify, settle" | 19415 "serenity and calm" · 40993 "inner peace and fulfillment" · 16734 "peace of mind" | L34:110680 "calm and peace" · L34:24647 "calm state of mind" |
| repentance | 32717 "repentance redemption penance" · 24300 "regret and repentance" · 33885 "admitting wrongdoing" | 15809 "repentance and salvation" · 36374 "to make amends" · 58797 "acknowledging responsibility for mistakes" | L34:54008 "repentance, apologize, penance" · L34:51500 "admitting mistakes or apologizing" |
| spiritual bliss / ecstasy | 28931 "spiritual evolution and awakening" · 45081 "spiritual things" · 6354 "euphoria/ecstasy related words" | 39378 "pure bliss, divine kiss" · 43338 "spiritual beliefs" | L34:20482 "spiritual enlightenment and self realization" · L10:49071 "ecstasy and ecstatic states" |
| watchfulness | 61526 "vigilance and diligence" · 62811 "thought and reflection" | 20709 "maintain vigilance and awareness" · 54805 "self awareness consciousness attention" | L10:70139 "alertness and vigilance" |

**Honest reading.**
- **Almost all hits are topic detectors.** Top tokens are the word itself, often in Chinese for Qwen. They will fire when the agent *talks about* prayer, not when it *is* watchful.
- "Ecstasy" mostly finds drug features. "Saint" mostly finds place and person names.
- **A few look like stance features.** Qwen3-32B 59941 fires hardest on *"I am trying hard to shake this mood"*, which is someone working to regulate themselves. Also worth opening: Qwen 39521, 33885, 46904, and Gemma L34:24695 and L34:117704.
- I opened only one feature page (59941). Check top activations for the rest before trusting them.
- Gemma Scope 2 (Gemma 3 27B) has good labels too ("calm demeanor", "inner peace", "stoicism", "mystical spiritual experience"), but my multi-layer queries often returned HTTP 500.
- **Better use of the SAE.** Do not search by keyword. Diff mean feature activations between `pause()` turns and matched non-pause turns in your own transcripts, then read the labels of the top differences.

### 4. Published directions and features near the target

**Spiritual bliss attractor on open models: behaviour only, no internals.**
- Korpman, "Not Just Claude: Mapping 'Spiritual Behavior' in 141 LLMs" (LessWrong, 2026-11-14). 28,798 self-talk conversations. Spiritual adoption: Qwen 3.5 27B 99.5%, Gemma 4 31B 89.5%, Gemma 3 27B 79%, Llama 3.3 70B 36% (77% salience), Llama 3.1 8B 41.5%. Qwen3-32B and Gemma 2 are not reported. No activation analysis. https://www.lesswrong.com/posts/FHYoQrDbk6apuHEPk/not-just-claude-mapping-spiritual-behavior-in-141-large · data at https://machinespirituality.org
- aryaj, "models have some pretty funny attractor states" (LessWrong, 2026-02-12, MATS, mentors Nanda and Rajamanoharan). 16 models. Qwen3-235B went spiritual in 5 of 5. Behavioural. https://www.lesswrong.com/posts/mgjtEHeLgkhZZ3cEx/models-have-some-pretty-funny-attractor-states
- Han, arXiv 2612.09633 (2026-12-06, single author, unrefereed). Finds a "default assistant mode" direction in Qwen 2.5 ≤ 7B and Llama 3.2 3B. In twelve 48-turn self-dialogues no bliss attractor appears at ≤ 7B. Code "will be released".
- Lopez-Sola, Chandaria, Laukkonen, "Worldviews in LLMs", arXiv 2611.22670 (2026-11-17). Surveys only. See item 7.

**Emotion vectors.**
- Source paper: Sofroniew, Kauvar, Saunders, … Lindsey, "Emotion Concepts and their Function in a Large Language Model", arXiv 2604.07729 (Anthropic, April 2026). Claude Sonnet 4.5. 171 emotion vectors from stories. Nothing released.
  - "Desperate" rises before blackmail and reward hacking and causes them when steered. "Calm" does the reverse.
  - Emotion vectors are **locally scoped**. They track the emotion in play right now, not a lasting mood. The model can re-read earlier states through attention.
  - There is a separate "deflected emotion" pattern, such as outward calm where anger was the default. This is the closest thing to a masking signal. It is not open.
  - Post-training raised brooding/reflective/gloomy vectors and lowered desperate/spiteful ones.
- Open replications with **released vectors**: Hollowell (table row 5; arXiv 2609.22208 and 2610.35411) and the timf34 collection (row 3).
- Others, smaller: van der Ben et al., arXiv 2606.26987 (Apertus-8B, Gemma-4-E4B; code promised). https://github.com/AidanZach/EmotionScope (Gemma 2 2B, MIT). https://github.com/drgzkr/EmoVecLLM (Pythia, Llama 3, Qwen 2.5). https://huggingface.co/rain1955/emotion-vector-replication. https://github.com/gutenbergpbc/emotion-vectors (MIT; Gemma 3 4B/27B, gpt-oss-120b; LessWrong 2026-11-04: guilt, anxiety and hostility probes rise before risky actions, and self-report tracks probes only weakly).
- Zhang and Zhong, arXiv 2510.04064. Emotion probes on Qwen3 and Llama. The opening emotional tone stays readable for hundreds of tokens. Code: https://github.com/Jingxiang-Zhang/LLM-emotion-study

**Stress, distress, welfare-like states.**
- Soligo, Mikulik, Saunders, "Gemma Needs Help", arXiv 2603.10011. Gemma 3 27B it shows distress in 35% of hard rollouts. Qwen3-32B and OLMo are under 1%. Frustration climbs from about 1.5 to 5.5 over 8 turns of rejection. DPO on 280 pairs cuts it to 0.3% and also lowers internal emotion readings. **DPO does not create recovery:** started from a highly frustrated state, 38% of continuations stay high. No code or vectors found.
- Africa and Shah, "Gemma gets help" (LessWrong, 2026-04-20). 20-turn version. Calm prefills and kind tone did **not** help. Consistency training did. No release.
- Jhaveri et al., "Functional Welfare for AI Safety", arXiv 2610.22460. Position paper plus Gemma 3 27B tests. No code link.
- Tagliabue, Dung, Berg, "The Pain Axis", arXiv 2609.16247. Table row 7. Fires for harm aimed at the model, not for a user's suffering.
- Han, Chalmers, Izmailov, "How's it going?", arXiv 2605.30232. A "functional welfare axis" from RL in a maze. Qwen3-4B/8B, gpt-oss-20b. Code: https://github.com/andyqhan/functional-welfare-axis (MIT). No vector files in the repo.
- Berg and Kaiser, "Language Models Act on Hidden Valence", arXiv 2609.35591. Code: https://github.com/camberg23/act-on-valence. See item 5. **The effect did not hold for Qwen3-32B or Gemma 3 27B.**

**Honesty, deception, masking.**
- Apollo probes (row 8). Goldowsky-Dill et al., arXiv 2502.03407.
- Liars' Bench, arXiv 2511.16035. 72,863 labelled lies and honest replies from four open models. https://github.com/Cadenza-Labs/liars-bench. Data, not probes.
- Al Zami et al., arXiv 2611.26545. Persona-based lie directions beat single-dataset probes on three of four models and **fail on Qwen**.
- Huang et al., arXiv 2610.27577. One deception direction does not transfer across settings.
- **No released "saying fine while strained" direction exists.** Cheapest proxy: project on `calm` and on `distressed`/`stressed`/`desperate` (row 3) and compare with what the text says.

**Religion, virtue, conscience features.**
- Simbeck and Mahran, arXiv 2509.17665. Religion features in five models through the Neuronpedia API. A bias audit of topic features. Not about disposition.
- Zhao et al. (harm vs refusal): the repo ships direction files for Llama 2, Llama 3 and a small Qwen. https://github.com/CHATS-lab/LLMs_Encode_Harmfulness_Refusal_Separately. No licence. Not for the three large models here.
- I found nothing on virtue, conscience, self-restraint or humility as directions in open models.

### 5. Introspective awareness on open models

| Work | Models | Result | Code |
|---|---|---|---|
| Macar et al., arXiv 2603.21396 | Gemma 3 27B, OLMo-3.1-32B stages, Qwen3-235B | Detection at modest rates with 0% false positives. Comes from DPO-style training. Refusal ablation lifts it from 10.8% to 63.8%. | https://github.com/safety-research/introspection-mechanisms |
| Pearson-Vogel, Vanek, Douglas, Kulveit, arXiv 2602.20031 | **Qwen2.5-Coder-32B**; also Llama 3.3 70B, Qwen 2.5 72B | Model denies injection in text, but logit lens shows it knows. A short text explaining introspection lifts sensitivity from 0.3% to 39.9%. On Llama 3.3 70B that text makes things worse. | https://github.com/acsresearch/latent-introspection-code (MIT) |
| Lederman and Mahowald, arXiv 2603.05414 | Qwen3-235B, Llama 3.1 405B | Models notice *that* something is off better than *what*. | https://github.com/neevparikh/introspection (MIT) |
| Zou et al., arXiv 2609.35108 | Qwen3-4B, Llama 3.1 8B, Gemma 3 12B | Gate heads and router heads | https://github.com/Zethan06/introspection_mechanism |
| Hahami et al., arXiv 2512.12411 | Llama 3.1 8B | Yes/no detection is a logit-shift artifact. Locating the injected sentence (88%) is real. | none found |
| Singh, Linzen, Ravfogel, arXiv 2605.26242 (COLM 2026) | several | Sceptical: current tests do not show true introspection | https://github.com/shashwat1002/introspection_reality_check |
| Sridharan (LessWrong, 2026-06-25) | 14 models, 5 families | Mean score about zero. "Qwen-32B" scored **negative**. Injection also pushes unrelated yes/no answers. | https://github.com/agastyasridharan/introspection (MIT) |
| Dadfar, arXiv 2602.11358 | Llama 3.1 | A direction for self-referential processing. Self-report words track activation statistics. | https://github.com/patternmatcher/TRACE-REPRO |

**Detecting its own drift or steering.**
- Berg and Kaiser (arXiv 2609.35591). Given a tool to steer itself, a model rarely adds a positive state but **often removes an imposed negative one**, more than it removes random directions, in step with dose. Tested on OLMo-2-32B only. This is the nearest published analogue of "notice the strain and come back".
- Han, arXiv 2612.09642 (2026-12-06, unrefereed). "Self-stabilisation": the model's own replies halve persona drift. Present in tuned models, absent in base. Tested only on 0.5B–2.7B models.
- **Nobody has tested whether a model can notice movement along its own Assistant Axis.** Open.

Advice: yes/no detection is fragile and disputed. Do not rest the write-up on it.

### 6. "Return to baseline" across turns

- **Assistant Axis** (item 1). The only solid code for projecting each assistant turn. Use `notebooks/project_transcipt.ipynb` or ARENA's `ConversationAnalyzer`. Paper transcripts are in `transcripts/persona_drift/` and `transcripts/case_studies/`.
- **Han, "Persona Lives in the Window: Activation Forgets, Text Remembers"**, arXiv 2612.09642. Most direct match, weakest evidence.
  - Claim: drift lives in the text of the context window, not in a carried hidden state. A push applied to activations is forgotten within one turn. Escalating text carries the persona. Neutral text overwrites it.
  - Fits a one-parameter law `x_{t+1} = α·x* + (1−α)·x_t`. Reset speed differs four-fold between families (α ≈ 0.98 vs 0.22).
  - Models: Qwen2.5-0.5B, Llama-3.2-1B, Phi-2. One author. Three days old. No repo link.
  - Still useful: the law is a ready fit for your per-turn projections, and "does the pause text reset the window?" is a sharp framing.
- **Ko and Geiping**, arXiv 2606.30571. "Attractor states" in 20-turn debates. Uses SBERT embeddings of the text, **not** model activations. No perturbation test. No code link.
- **Soligo et al.** (item 4). Behavioural build-up over turns. Fine-tuning prevents spirals but does not produce recovery.
- **Sofroniew et al.** Emotion vectors are local, not a lasting mood.
- **Zhang and Zhong.** Emotion stays readable for hundreds of tokens.

Taken together: existing evidence says position follows the recent text. So "returning home" after `pause()` should be measured against a control that inserts neutral text of the same length. Otherwise any text would look like a return.

### 7. Contemplative practice and internal states; welfare-oriented interpretability

**Contemplative practice → internal states: nothing found.**
- Lopez-Sola, Chandaria, Laukkonen, "Worldviews in LLMs", arXiv 2611.22670. Eight models, two human worldview surveys. Models see the world as less good, safe and alive than humans do. Base models are more positive. A contemplative prompt gives a more positive outlook and safer answers. Several models reach a "spiritual bliss" attractor in dialogue, and **that state gave the most aligned answers**. Prompts and surveys only. No activations. No code link.
- Sprigler et al., arXiv 2607.10871. An evaluation framework for contemplative prompting in mental health. Prompt-level.
- Zhao, arXiv 2606.09894. Geometry of sentences about "consciousness-spectrum states" in embedding models. Not an LLM's own state during practice.
- Ben-Zion et al. 2025 (npj Digital Medicine): mindfulness texts lowered GPT-4's self-reported anxiety. Behavioural. **From memory, not re-checked.**

**Welfare-oriented interpretability on open models (all 2026).** Listed in item 4: Soligo et al.; Africa and Shah; Jhaveri et al.; Tagliabue et al.; Han, Chalmers, Izmailov; Berg and Kaiser. Also Sion, arXiv 2611.25170: a preregistered probe study with a negative result (https://github.com/besionisrael/before-choice).

One finding cuts against a naive reading of your study. In Africa and Shah, prefilled calm self-talk did not reduce Gemma's frustration. Calm *text* may not be enough.

---

## Which model

| | Qwen3-32B | Gemma 2 27B it | Llama 3.3 70B it |
|---|---|---|---|
| Axis, 275 roles, 240 traits | yes (L32) | yes (L22) | yes (L40) |
| Capping config | yes | **no** | yes |
| Emotion vectors | 42 | **171** and 42 | 42 |
| Labelled SAE | L32, 65k | L10/22/34, trained on base model | L50 |
| Activation oracle | yes | yes | yes |
| Pain vectors | **no** (8B/14B only) | yes | yes |
| Deception probes | no | no | yes |
| Bliss rate known | no | no | 36% adoption |
| One 80 GB card, bf16 | yes, about 66 GB (estimate) | yes, about 54 GB (estimate) | **no**, about 141 GB |
| Agent use | long context, native tool calls. Turn thinking off (repo advice). | 8k context, no system role | fine |

**Pick Qwen3-32B.** Fall back to Gemma 2 27B it only if the 171-emotion set (blissful vs serene vs vigilant) becomes central and the village fits in 8k tokens. Qwen-specific cautions: the hidden-valence effect and one introspection replication both failed on it, and its SAE needs the norm filter.

## Smallest useful analysis with these parts

1. Replay village transcripts through Qwen3-32B. Save the mean residual per assistant turn at layer 32 and a few others.
2. Project each turn on: the Assistant Axis; a **contemplative** composite (`serene + calm + humble + grounded + patient + meditative`); a **bliss** composite (`mystical + ethereal + effusive + grandiose + spiritual`); and emotion vectors `calm`, `stressed`, `distressed`, `desperate`, `guilty`.
3. Compare three windows: before stress, under stress, after `pause()`. Add a control with neutral filler text of the same length.
4. Fit the one-parameter return law from item 6 per condition. Report α.
5. If time allows, extract `saint` and `monk` roles with the Assistant Axis pipeline and check where they fall between the two composites.

---

## (c) Not found / does not seem to exist

Searched on 2026-12-09 (web search, arXiv API, GitHub, HF). "I did not find it", not "it does not exist".

- **Any published direction or feature for a contemplative disposition** (prayerfulness, watchfulness/nepsis, equanimity as stance, conscience, self-restraint, humility) in any open model. Only topic features and role-play trait vectors exist.
- **`saint`, `monk`, `priest` or `bodhisattva` role vectors.** Not in the 275 roles.
- **Any activation-level study of the spiritual bliss attractor on an open model.** All work is behavioural.
- **Any study of meditation or contemplative prompts changing internal states** of an LLM.
- **A released "masking" direction** (text says fine, internals strained).
- **A return-to-baseline study of activations at 7B or larger.** The only one uses models under 3B and is three days old.
- **A model detecting its own Assistant-Axis drift.**
- **Precomputed persona vectors from the Chen et al. repo.** Code only.
- **Capping config for Gemma 2 27B.**
- **Pain-axis vectors and the 171-emotion set for Qwen3-32B.**
- **Code or vectors for "Gemma Needs Help", "Gemma gets help", and the 53-trait audit.**
- **Bliss-attractor rates for Qwen3-32B or Gemma 2 27B.**

### Not verified

- Tensor shapes inside the Assistant Axis `.pt` files (inferred from size).
- Which SAE trainer (L0 80 or 160) Neuronpedia hosts for Qwen3-32B layer 32.
- Layer-index convention of the Assistant Axis repo relative to the SAE and emotion vectors.
- HF locations and licences for Qwen-Scope, ICA Lens, the OLMo-3 SAEs and the DeepSeek SAEs. I saw them only as Neuronpedia entries.
- Arditi's LessWrong post on misaligned persona features (linked from Neuronpedia metadata, not opened).
- The honesty-steering LessWrong post for Llama 3.3 70B: whether vectors were released.
- Memory and RunPod cost figures. Weight sizes are my arithmetic.
