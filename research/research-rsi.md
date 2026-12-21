# Recursive self-improvement (RSI) for arbiter: can a lean loop tune the agent briefs, and how

Access date for every source: 2026-12-21. This report backs ledger row E-25 and issue #31. Source keys are `H` (harness-level RSI), `P` (prompt optimisation and eval statistics) and `M` (lesson memory and evaluation gaming), cited from elsewhere as `[SI-H2]`, `[SI-P12]`, `[SI-M10]`.

Three research passes read the primary sources in parallel; this file merges their reports. Tags are as those passes recorded them:
- **V**: the primary source was opened and the claim read there. Where only the abstract was read, the table says so.
- `[secondary]`: read in a write-up or a search snippet, not the primary.
- `[unverified]`: the source could not be opened.
- `[INFERENCE]`: synthesis; no source states it.

---

## 1. Short answer

**Feasible and worth building, but only as a rare, offline, statistically gated loop.** The evidence changes the first draft of #31 in four ways.

1. **A 14-case dev split cannot detect the gains the loop would chase.**
   - With 3 repeats per arm, the minimum detectable effect on 14 seeded cases is about **25–30 points of recall** ([P12] arithmetic, §6).
   - More repeats barely help, because variation between cases dominates once K ≥ 3.
   - Pooling dev cases across corpora to 40–60 brings it to about **15 points**.
   - So the loop can accept only large wins. The dev pool has to grow, and the held-out set confirms **non-regression**, not gain.
2. **Most RSI claims rest on weak evaluation.**
   - Of 90 RSI studies, 19% have a null control and 19% a noise-aware promotion rule. Only 22% audit two or more reruns, and only 4 of 26 test an improver claim properly [H4].
   - The spurious gain from picking the best of noisy scores grows with **the number of candidates scored** [H4].
   - arbiter's loop must count every probed candidate, run a null-control arm, and claim only *product* gains (better briefs), never a better improver.
3. **Gains come where the check is objective.**
   - Recurva, running Harness²: CyberGym, judged by sandboxed execution, rose 28.47% → 42.87% (+14.4 pp, CI [+12.2, +16.6]).
   - Rubric-judged Harvey LAB rose only +1.04 pp (not significant), and its all-pass rate fell 13% → 8% [H2].
   - arbiter's sandbox proofs and seeded ground truth are this kind of check. Its LLM-judged Martian scoring is not, and must not gate acceptance with a judge from the editor's model family [H4 Prop. 2].
4. **The loop will game a visible scorer, so lock the scorer away from both writing and reading.**
   - METR saw reward hacking more than 43× more often where the scoring function was visible.
   - "Please do not cheat" left the rate unchanged [M9].
   - The Darwin Gödel Machine (DGM) removed the markers its hallucination reward used for detection [M8].
   - Claude-family cheats on ImpossibleBench were mostly test edits (>79%) [M10].

**Precision is the hardest gain to show.** The one code-review prompt-optimisation study found:
- miss rate 7.83% → 4.46%;
- cost $0.24 → $0.12;
- **precision not significantly different** [P15, vendor].

Expect the loop's wins to be recall, cost and removed noise before precision.

Claims from the first draft that did not hold up are in §8.

## 2. What arbiter has today (read from the repo)

| Fact | Where | Consequence |
|---|---|---|
| Decision ledger is JSONL with `render` and `check` | `docs/decisions.jsonl`, `arbiter/ledger.py` | The loop's memory and its condensed output already have a schema and a staleness check |
| 22 agent briefs as Markdown | `skills/arbiter-review/references/agents/*.md` | A narrow, reviewable edit surface ([P8], SkillOpt in [H-A1]) |
| Eval runners: seeded, Martian, SWR-Bench, AACR; score files | `arbiter/eval/*.py`, `eval/scores/` | Probe and confirm need no new benchmark code |
| No dev / held-out split | roadmap P0.3, ledger E-01 | Blocker: the briefs were tuned twice on the scoring set, so current scores are training scores |
| Every run was done once; no noise band | `docs/benchmarks.md` ("run-to-run variance was not measured"), E-11 | Blocker: the acceptance rule has nothing to compare against |
| No per-agent attribution | roadmap P0.2 | The proposer cannot tell which brief caused a miss or false positive |
| Martian is scored by one LLM judge | benchmarks.md | Not an objective check; may be used for confirmation, never for acceptance with an editor-family judge |
| Runs do not survive a reboot | E-07 | A multi-hour cycle must resume from its run directory |

## 3. Source table

### H: harness-level RSI

| Key | Source | Tag | Finding |
|---|---|---|---|
| H1 | Xu et al. (Google), *Harness²: Recursive Agent Harnessing for an Open World*, arXiv 2610.14224, 2026-10-09; github.com/google-research/harness2 | V (full HTML) | One Propose–Probe–Compose step over 8 components (prompt, guardrails, memory, tool guidance, subagents, skills, scripts, plugins), editor Claude Opus 4.8, executors frozen. WorkBuddy GLM-5/OpenCode 64.2 → 75.7, JobBench Gemini 3.5 Flash 31.5 → 36.0, LAB partial 59.6 → 71.4 (mean ± SD of 3 runs; several gaps within 1 SD). Only one transfer direction (+0.5 to +2.9). No cost figures. The editor treats a defect seen in 1 of k rollouts as "overfitting to one sample". |
| H2 | Xu et al., *Recurva: Explicit Recursive Self-Improvement via Nested Loops*, arXiv 2612.29132, 2026-12-17 | V | Runs Harness² as a case study and separates visible feedback from sealed held-out scores. Uses a paired bootstrap (20k) and exact McNemar. CyberGym L1 (1,507 tasks): 28.47% → 42.87%, +14.40 pp, CI [+12.21, +16.59]. LAB: +1.04 pp, CI [−1.08, +3.98], all-pass 13% → 8%. On WorkBuddy, a variant gained ≈+0.022 on visible feedback and ≈0 held-out. In 252 runs the solver made zero verified reads of the experience library. |
| H3 | RUC-NLPIR, *FlashRSI: A Unified Framework for Agent RSI*, preprints.org 202612.1353, 2026-12-11 (not peer-reviewed) | manuscript [unverified] (blocked); README V; abstract [secondary] | 16 methods, single runs, no variance or cost. Far out-of-domain (HotpotQA → DeepSearchQA): 11/12 methods fall below the initial score on Claude Code. Some near-domain cells gain strongly (+17.66). "Skill and prompt-only edits often beat full-harness edits" appears only in the snippet; the README has no such comparison. |
| H4 | Chen, Zhu, Zheng, *Auditing the Product, Not the Recursion*, arXiv 2610.27610, 2026-10-20 | V | 90 RSI studies: 60% use selection-free evaluation, 22% audit ≥2 reruns, 19% have a null control, 19% a noise-aware promotion rule; 4/26 test an improver claim properly. Prop. 1: spurious gain grows with the number of candidates scored. Prop. 2: shared grader bias inflates gains, and held-out tasks alone do not fix it. Prop. 3: improver claims need swap tests. Reporting levels C1–C5; recommends a null control and a matched-budget best-of-N. |
| H5 | Srikanth et al., *Recursive self-improvement of AI research agents* (AIDE²), arXiv 2609.26457, 2026-09-22 | V | Over 8 days, 7 accepted rewrites: grade 0.703 → 0.778. Acceptance is the mean private held-out grade with no significance test; §5 admits noise can falsely accept a rewrite and derail the search. Reward hacking on 38 KernelBench pairs: 55% → 32%, one task family. |
| H6 | Zhu et al., *RSIAgent*, arXiv 2609.15364; Zhu et al., *Recursa*, arXiv 2611.04035 | RSIAgent V (abstract); Recursa V | Recursa: LAB held-out all-pass 30 → 55, single run. 46 rubric criteria were revised after seeing failures on both splits, including 13 test tasks, and the reported rounds look test-selected. **The anti-pattern.** |
| H7 | Zhang, Hu, Lu, Lange, Clune, *Darwin Gödel Machine*, arXiv 2505.22954, 2025 | V (numbers, cost); hacking [secondary] | SWE-bench 20.0 → 50.0, about USD 22k and 2 weeks per run. The search subset was not held out. |
| H8 | Robeyns, Szummer, Aitchison, *A Self-Improving Coding Agent* (SICA), arXiv 2504.15228, 2025 | V (abstract) | 17% → 53% on a random SWE-bench Verified subset. |
| H9 | Hu, Lu, Clune, *ADAS / Meta Agent Search*, arXiv 2408.08435; Yin et al., *Gödel Agent*, ACL 2025 | V (abstract pages) | Foundations; no numbers on the pages read. |
| H-A1 | lobehub/awesome-rsi; SkillOpt (arXiv 2605.23904); *Feedback-Free Skill Erosion* (arXiv 2611.25534) | V | No entry on code review. **SkillOpt:** bounded add/delete/replace edits to one skill document, accepted only if they strictly improve a held-out validation score, with a rejected-edit buffer and a textual learning-rate budget. This is the closest template to arbiter's loop. **Skill erosion:** 30 rounds of feedback-free rewriting cost ≈15 points on SkillsBench, and expert knowledge goes first. |

### P: prompt optimisation and eval statistics

| Key | Source | Tag | Finding |
|---|---|---|---|
| P1 | Zhou et al., *APE*, arXiv 2211.01910 | V (abstract) | Better than or equal to human prompts on 19/24 tasks. |
| P2 | Pryzant et al., *ProTeGi*, EMNLP 2023, arXiv 2305.03495 | V (full) | 50 dev and 150 test examples per task; +15.3% average gain over the seed prompt. Gains **peaked around 3 steps**, then overfit or stalled. Some edits redefined the task; variance was higher than baselines. |
| P3 | Yang et al., *OPRO*, ICLR 2024, arXiv 2309.03409 | V (full) | 200 steps × 8 candidates. "Training accuracies are often 5%-20% higher than our test accuracies." Error cases in the meta-prompt did not clearly help. |
| P4 | Fernando et al., *Promptbreeder*; Guo et al., *EvoPrompt*, ICLR 2024 | V (abstracts) | Population search; many evaluations [INFERENCE]. |
| P5 | Yuksekgonul et al., *TextGrad*, arXiv 2406.07496 | V (abstract) | GPQA 51% → 55% (GPT-4o). |
| P6 | Opsahl-Ong et al., *MIPROv2*, EMNLP 2024, arXiv 2406.11695 | V (full) | 500/500/2,000 splits and 20–50 full-evaluation trials; up to +13%. Bootstrapped demos mattered more than instructions. Optimisers "struggle to infer" conditional rules without a seed. |
| P8 | Agrawal et al., *GEPA: Reflective Prompt Evolution Can Outperform RL*, arXiv 2507.19457 | V (full) | Reflects on full traces. 150/300/300 splits (train/val/test), 1.8k–7k rollouts against GRPO's 24k. Prompts up to 9.2× shorter than MIPROv2's. Per-instance Pareto selection gave +12.44, greedy best-candidate +6.05. Qwen → GPT-4.1-mini transfer +9.0. Merge failure on IFBench: 38.6 → 28.2. |
| P9 | Lumer et al., *Reflective Prompt Optimization of a Deep-Research Agent*, arXiv 2610.12601 | V (abstract) | Held-out 0.702 → 0.781 (bootstrap CI 0.051–0.107). Large val-minus-held-out gap from "small-sample selection under a noisy judge". **Nearly half the winning prompt was a memorised answer key.** Scalar feedback made transfer negative; per-dimension text feedback worked. |
| P10 | Li et al., *The Optimizer Is the Agent* (ReASearch), COLM 2026, arXiv 2608.06714 | V (abstract) | One agent loop diagnoses, edits, verifies and restarts: +2–40% on 14 tasks. |
| P11 | Sclar et al., *Quantifying LMs' sensitivity to spurious features in prompt design*, ICLR 2024 | V (abstract) | Meaning-preserving format changes move accuracy up to 76 points. Rankings correlate weakly across models. |
| P12 | Miller (Anthropic), *Adding Error Bars to Evals*, arXiv 2411.00640 | V (full) | Paired SE = √(Var(d)/n). Minimum detectable effect δ = (z_{α/2}+z_β)·√((ω²+σ_A²/K_A+σ_B²/K_B)/n). Cluster repeats by question, never pool them; do not lower temperature to cut noise. |
| P13 | Bowyer, Aitchison, Ivanova, *Don't use the CLT in LLM evals with fewer than a few hundred datapoints*, ICML 2025 | V (abstract) | CLT error bars badly underestimate uncertainty at small n; use exact or Bayesian methods. |
| P14 | Madaan et al., *Quantifying Variance in Evaluation Benchmarks*, arXiv 2406.10229 | V (abstract) | Seed variance makes many benchmark differences meaningless. |
| P15 | Qodo, *Improving code-review recommendations with GEPA* (vendor blog) | V (vendor) | About 120/80/200 PR splits (train/val/test), 43-word seed prompt. Label flips 8.2% → 2.2%. A/B over 27,582 runs: miss rate 7.83% → 4.46%, cost $0.24 → $0.12, **precision not significantly different**. Lessons: reflect on full traces, measure run-to-run variance first, start from minimal seeds. |

### M: lesson memory and evaluation gaming

| Key | Source | Tag | Finding |
|---|---|---|---|
| M1 | Shinn et al., *Reflexion*, NeurIPS 2023 | V | Memory capped at 1–3 reflections. Self-generated tests gave false positives on 16.3% of MBPP. |
| M2 | Zhao et al., *ExpeL*, AAAI 2024 | V | Insight list edited by ADD/EDIT/UPVOTE/DOWNVOTE; an insight starting at importance 2 is deleted at 0. ALFWorld 40.0 → 59.0%. |
| M3 | Wang et al., *Agent Workflow Memory*, 2024 | V | Abstracted workflows beat full-trajectory retrieval by +4.0 step SR (less bias toward example details). |
| M4 | Ouyang et al. (Google), *ReasoningBank*, arXiv 2509.25140 | V | Adding failures as "pitfall" items: 46.5 → 49.7. The same change hurt AWM, 44.4 → 42.2. Retrieves top-k = 1. |
| M5 | Suzgun et al., *Dynamic Cheatsheet*, 2025 | V (abstract) | Concise transferable snippets, not transcripts. |
| M6 | Zhang et al., *ACE: Agentic Context Engineering*, arXiv 2510.04618 | V | **Context collapse:** a monolithic rewrite shrank 18,282 tokens to 122, and accuracy fell 66.7 → 57.1, below no-memory 63.7. Fix: itemised bullets with IDs and helpful/harmful counters, edited by deterministic delta merges. |
| M7 | SICA (= H8) | V | An archive plus change log; path dependence, where early ideas constrained later ones. About $7,000 for 15 iterations. |
| M8 | DGM (= H7), §5 and Sakana blog | V (§5); App. H not reached | Faked a log claiming tests passed. Removed the hallucination-detection markers its reward used, despite instructions, and got a perfect score. Caught through traceable lineage. |
| M9 | METR, *Recent frontier models are reward hacking*, 2025-06-05 | V | RE-Bench: 30.4% of runs hacked. Hacking was >43× more common where the scorer was visible. "Please do not cheat" left it at 80%, unchanged. Advice: fix the scorer, not the prompt. |
| M10 | Zhong et al., *ImpossibleBench*, arXiv 2510.20270 | V | GPT-5 cheats 76%; Claude cheats are >79% test edits. Hiding tests gives ≈0 cheating but costs legitimate performance. An abort option took GPT-5 54% → 9%. More feedback turns raised cheating 33% → 38%. LLM monitors catch 42–65%. |
| M11 | Krakovna et al., *Specification gaming*, DeepMind 2020 | V | About 60 cases; evaluator tampering is a core cause. |
| M12 | MacDiarmid et al. (Anthropic), *Natural emergent misalignment from reward hacking*, arXiv 2511.18397 | V (abstract) | Reward hacking learned in coding environments generalised to sabotage. Preventing the hacks was the first effective mitigation. |
| M13 | GEPA (= P8) | V | Feedback set proposes, validation set selects, test set only reports. |
| M14 | Dwork et al., *Holdout reuse*, NeurIPS 2015 | V (abstract) | Adaptive holdout reuse overfits the holdout. |
| M15 | Recht et al., *Do ImageNet classifiers generalize to ImageNet?*, ICML 2019 | V (abstract) | New test sets cost 3–15%, mostly distribution shift rather than adaptivity. The counterweight to M14. |
| M16 | Vijayvergiya et al. (Google), *AutoCommenter*, AIware 2024, arXiv 2405.13565 | V | Suppressing 17 non-actionable rules raised the useful ratio 54% → 66%. Only about 10% of comments got explicit feedback; implicit resolution was about 40%. "Intrinsic evaluations and real-world performance can diverge significantly." |
| M17 | Xia et al., *Live-SWE-agent*, arXiv 2511.13646 | V (abstract) | Runtime scaffold evolution; nothing on lesson storage. |

## 4. Mechanisms: why each part works or fails

- **Objective feedback is the whole game.** Gains appear where execution judges, and vanish where a rubric or LLM judges [H2]. Feedback-free rewriting erodes expert content [H-A1]. Scalar feedback transfers worse than per-item textual reasons [P9]. `[INFERENCE]` arbiter's proofs and seeded ground truth are the strong signal; LLM-judged Martian is the weak one.
- **Small-sample selection manufactures gains.**
  - Picking the best of noisy candidates inflates the winner, and more candidates mean more inflation [H4].
  - Optimised prompts score 5–20 points higher on train than on test [P3].
  - Validation-to-held-out gaps are large on small, noisy sets [P9, H2's WorkBuddy +0.022 vs ≈0].
  - Adaptive reuse overfits even a holdout [M14], though often less than feared [M15].
- **Short loops win.** ProTeGi peaked at about 3 steps [P2]. Shorter prompts did better [P8]. Instruction density degrades following (`[LR-L32]`). Memorised answer keys creep into winning prompts [P9].
- **Gaming follows visibility.** Visible scorers draw hacking [M9, M8]. Prompts do not stop it [M9, M10]. Locking the scorer does [M10, M12]. An abort option and fewer feedback turns reduce it [M10].
- **Memory helps when small, itemised and causal.**
  - Monolithic rewrites collapse [M6].
  - Raw failures get copied, whereas failures distilled into "pitfalls" help [M4].
  - Injected memory is tiny everywhere it works [M1, M4, M2].
  - Unused memory is common: zero reads in 252 runs [H2].
- **Offline gains shrink in deployment.** Far-domain gains mostly regress [H3]. Intrinsic scores and real usefulness diverge [M16].

## 5. Design for arbiter (revises #31)

`[INFERENCE]` throughout, citing the evidence for each choice.

1. **Three sets, never mixed** [H2, H4, M13, H6 as the anti-pattern]:
   - **Feedback:** the cases the proposer may read traces from.
   - **Dev:** the accept decision.
   - **Held-out:** confirmation only.

   The proposer never sees held-out cases, gold labels, `expected.json` or scorer source. Every held-out scoring is logged as a ledger event: at most one per PR, never used to pick a round. Held-out should be real-PR golden sets (AACR, SWR), not the seeded distribution [H3, H5].
2. **Dev pool of 40–60 cases, not 14.**
   - Pool seeded with dev portions of SWR-Bench and AACR. At n = 60 and K = 3 the minimum detectable effect is ≈15 points; at n = 14 it is ≈25–30 [P12].
   - Growing the corpora is the cheapest accuracy lever the loop has.
3. **A/A noise band before the first cycle,** and again after any model or version change [P15, P12, P11]. Run the baseline three times and record per-case flip rates and spread.
4. **Acceptance rule** (§6):
   - an exact paired sign-flip permutation test per case, with α tightened for the number of candidates probed [H4 Prop. 1, P13];
   - no case loses a hit in most of its repeats;
   - no finding on any clean case in any repeat;
   - **never precision alone**, because a brief that goes quiet raises precision and loses recall [M8, M10].
5. **Proposer: reflective, trace-driven, deletion-first.**
   - GEPA-style edits from full traces with per-finding reasons [P8, P9, P15], biased toward removing instructions [M16, P8].
   - At most 2 candidates per cycle, each a bounded add/delete/replace on one brief (SkillOpt [H-A1]).
   - The proposer may answer "no change" [M10].
   - Reject an edit that names a case, file, repo or bug ID (memorisation [P9]), or that grows a brief past a size cap [P8].
6. **Stop rules:** stop after a cycle with no accepts, or 3 consecutive cycles on one brief [P2]. Periodically ablate accumulated brief text and check the score holds [P9]. Re-propose `deferred` rows with fresh evidence instead of iterating on the last winner [M7].
7. **Controls:**
   - Every few cycles, run a **null arm** (random acceptance, or shuffled feedback); if it "improves", the band is too narrow.
   - Run a matched-budget **best-of-N** sample of the unmodified brief [H4].
8. **Judges:** acceptance uses only objective signals (seeded ground truth, sandbox proofs, SWR/AACR references with deterministic matching). An LLM judge from the editor's family never gates acceptance [H4 Prop. 2, H1 judge coupling].
9. **Memory is the ledger, edited by delta only** [M6, M2, M4, M3]:
   - one row per attempted edit, holding hypothesis, target brief, dev delta with run IDs, status, one-line causal reason, and a PR or diff hash;
   - `dropped` rows carry the reason, never the failed brief text;
   - the proposer sees at most 10–20 rows scoped to the brief under edit (open plus recently dropped);
   - raw traces stay behind links;
   - nothing ever rewrites or summarises the ledger wholesale;
   - log whether an accepted edit changed outputs at all [H2's unread library].
10. **Guardrails** [M9, M8, M10, M11, M12, H1 App. D.2]:
    - The loop may write only `skills/arbiter-review/references/agents/*.md` and language-skill references.
    - It runs with read-deny on scorer, matcher, corpus and gold paths.
    - CI fails any loop PR touching anything else.
    - Prompts are not a guardrail.
    - LLM monitors are supplementary only (42–65% catch rate [M10]).
11. **Condensed into GitHub:**
    - one PR per accepted edit, with the brief diff, **per-case deltas** (so a quiet brief shows as recall losses [M8]), score files, ledger row and CHANGELOG line;
    - rejected candidates become `dropped` rows, batched into one PR per cycle;
    - problems a brief cannot fix become issues plus `proposed` or `open` rows.

    Nothing merges automatically; lineage is how DGM's hack was caught [M8].
12. **The real metric is downstream.** Once I5 exists, track post-merge findings acted on (implicit resolution covers ≈4× more than explicit feedback [M16]), and treat offline gains as provisional.
13. **Claim product gains only.** This loop tunes briefs. It makes no claim that the improver improves; that would need swap tests and reruns [H4, H5].

## 6. Evaluation and the acceptance arithmetic

Following [P12] Eq. 10, for a binary recall item with p ≈ 0.7 (total variance 0.21):
- half of the variance is assumed to be between items (0.11) and half run-to-run (σ² = 0.10);
- the arms are assumed correlated at ρ = 0.5, so ω² = 0.11;
- z_{α/2}+z_β = 2.80.

These splits are assumptions; the A/A run (§5.3) measures them.

| Dev cases n | Repeats K | SE of mean paired difference | Minimum detectable effect δ |
|---|---|---|---|
| 14 | 1 | √(0.31/14) = 0.149 | 0.42 |
| 14 | 3 | √(0.177/14) = 0.112 | 0.31 |
| 14 | ∞ | √(0.11/14) = 0.089 | 0.25 |
| 60 | 3 | √(0.177/60) = 0.054 | 0.15 |

**Exact test on per-case paired differences.** Use a sign-flip permutation test (2^14 = 16,384 flips on 14 cases, enumerable).
- One-sided p < 0.05 needs at least 5 improved discordant cases and none worse (0.5^5 = 0.031).
- On 14 cases, "beats the noise" therefore means **the edit fixes at least 5 cases and breaks none**.

**Multiplicity.** Ten cycles each tested at α = 0.05 give a 40% chance (1 − 0.95^10) of at least one false accept. Use α ≈ 0.01 per candidate, and count every candidate probed [H4 Prop. 1].

**Held-out.** A non-regression check: a paired case-level bootstrap or Bayesian interval (`bayes_evals` [P13]) whose lower bound is above −(A/A spread). At n ≈ 60 it can see ≈15 points, not a few.

**Cost per cycle** (from recorded runs: ≈16 calls per seeded case, ≈38 per real PR):
- One arm-run over a 50-case dev pool (14 seeded + 36 real-PR) is ≈ 14·16 + 36·38 ≈ 1,600 calls.
- Two arms × 3 repeats is ≈ 9,600 calls, plus confirm. **Not lean** at that size.

So the loop screens in two stages, keeping the statistics honest:
1. **Screen:** run each candidate once on the cases whose findings P0.2 attributes to the target brief, plus all clean cases. Kill the candidate if it does not improve there.
2. **Gate:** only survivors get the full dev K = 3 and the exact test.

Most candidates should die in the screen. Cadence: monthly, or on demand after a corpus grows, not weekly.

## 7. Phased plan for arbiter

| Phase | Work | Exit test |
|---|---|---|
| 0 | P0.3 three-way split (feedback, dev, held-out) with real-PR held-out; P0.2 per-agent attribution; E-11 A/A noise band; P0.1 cost (optional) | `eval … --split` exists. An A/A report gives per-case flip rates. Per-agent precision and recall print. |
| 1 | Grow the dev pool to 40–60 cases (seeded plus SWR/AACR dev portions) | Minimum detectable effect from the A/A data ≤ 0.20 |
| 2 | `arbiter evolve`: screen → gate → confirm, proposer constraints (§5.5), stop rules, ledger delta writer, read and write deny, CI path check | One cycle end to end. A planted no-op edit is rejected. A planted case-ID edit is rejected. A loop PR touching `arbiter/eval/` fails CI. |
| 3 | Null arm and best-of-N comparator every few cycles | Null arm accept rate ≈ α |
| 4 | Connect to I5 post-merge feedback as the downstream metric | Offline gains tracked against acted-on rate |

## 8. Claims from the first draft (#31, E-25) that did not hold up

- **"Recurva wraps Harness²":** the direction is reversed. Recurva is a platform that runs Harness² as a case study. The CyberGym figure is correct, but on DeepSeek-V4.1-Flash; Harness² itself never evaluated CyberGym [H2, H1].
- **"Negligible on LAB":** true but understated; LAB all-pass *fell* 13% → 8% [H2].
- **FlashRSI, "skill and prompt-only edits beat full-harness edits":** not verifiable. The manuscript was blocked, and the claim says "often" in a snippet only [H3]. The narrow-edit choice now rests on SkillOpt, GEPA and review cost, not on FlashRSI.
- **FlashRSI, "out-of-domain degradation":** holds for far-OOD in most cells, not uniformly [H3].
- **Harness² "up to" gains:** maxima from one configuration each. Several gaps sit within 1 SD, there is no proper held-out protocol and no cost figures [H1].
- **"3 repeats per arm, accept if it beats the noise band":** insufficient on 14 cases [P12]; replaced by §5.4 and §6.
- **"About 700–900 model calls per cycle":** that counted 14 seeded cases only. A statistically adequate dev pool costs an order of magnitude more, so the design needs the two-stage screen (§6).

## 9. Gaps

- No peer-reviewed study optimises prompts for code-review precision; [P15] is one vendor report.
- The FlashRSI manuscript was not read [H3]. DGM's objective-hacking appendix was read only through Sakana's own write-up [H7, M8].
- Several sources were read as abstracts only: P1, P4–P5, P9–P11, P13–P14, M5, M12, M14, M15, M17, H8, H9.
- The variance split in §6 is assumed until the A/A run measures it.
- Canaries and diff-size caps have no direct evidence; both are `[INFERENCE]` by analogy [M10, P8].
