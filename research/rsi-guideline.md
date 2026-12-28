# RSI guideline: building a framework that improves itself, and rolling it out

Date: 2026-12-26. Evidence: `research/research-rsi.md` (keys H, P, M) and `research/research-rsi-revision.md` (keys SA, SG, SR, SI). Rules with no source carry `[INFERENCE]`. Scope: arbiter (review briefs, `arbiter evolve`) and devrem (agents, skills, rules, lessons, owner model).

## 0. The idea in one paragraph

A self-improving framework is a loop:
1. Collect experience.
2. Propose a small edit to an instruction surface.
3. Prove the edit beats both the current version and cheap resampling, on cases it never saw.
4. Ship it pinned and reversible.
5. Keep measuring it in the field.

Most published loops fail through the evaluation, not the proposer:
- noisy small-sample selection [H4, SA3];
- a gameable scorer [SA12, SG9];
- train-set scores reported as gains [SG16, H6];
- drift that silently undoes accepted edits [SG33, SR12].

So build the gates first and the proposer last.

## 1. What may improve, and what must not

| Surface | May the loop edit it? | Why |
|---|---|---|
| Agent briefs, skill text, rule files, lesson digest | **Yes**: narrow add/delete/replace edits | Narrow edits beat full-harness edits in 16 of 24 paired runs [SA13]; they are reviewable [H-A1] |
| Retrieval memory (cases, ledger rows) | Yes, by delta only, small top-k | Wholesale rewrites collapse [M6]; retrieval plateaus near K=4 [SG23] |
| Owner-model preferences | Yes, once it passes a predictive check | Untested today [SI] |
| Harness code, tools, orchestration | Only by a human, through forge | Highest gaming and drift surface [SG3, SA13 AppWorld] |
| **Scorer, matcher, gold labels, corpora, CI guards** | **Never**: write-deny, enforced outside the model | Hidden checks still got gamed [SA12]; hacking was far more common on a suite with a visible scorer, a correlation, not a tested cause [SA10] |
| **The improver itself** | **No**, unless a swap test supports it | Improver gains rarely hold [SG10, SG11, H4 Prop. 3] |

## 2. The loop

```mermaid
flowchart TD
  S[Signals<br/>field acted-on, corrections,<br/>failed cases, cost] --> E[Error analysis<br/>human open-coding,<br/>failure taxonomy]
  E --> T[Targets<br/>agent bug vs grader bug]
  T --> P[Proposer<br/>1 narrow edit or no change]
  P --> G1[Prescreen<br/>size cap, no case IDs,<br/>allowlisted paths]
  G1 --> G2[Replay<br/>target, unseen family,<br/>historical, clean cases]
  G2 --> G3[Paired gate<br/>vs incumbent AND<br/>matched-token best-of-N]
  G3 --> H[Human approves PR]
  H --> R[Release<br/>immutable version, pinned]
  R --> SH[Shadow on real work]
  SH --> PR[Promote: move pin]
  PR --> F[Field metrics<br/>effective FP, acted-on, cost]
  F --> S
  F -->|regression| RB[Rollback: re-pin]
```

## 3. Best practices

### 3.1 Signal
1. A human open-codes at least 30 traces, continuing until new traces show no new failure modes (about 100). Group the notes into a failure taxonomy. The taxonomy decides what the loop may target [SR7, SR3].
2. Fix gaps in the spec by hand first. Automate only the failures that persist [SR7].
3. Before tuning toward a failing case, triage it as **agent bug** or **grader bug**. Fixing grader bugs once moved a score from 42% to 95% [SR4].
4. Objective feedback is the whole game: execution, seeded ground truth, deterministic matching. Rubric-judged gains are small or absent [H2, SG20].
5. Use per-item text reasons, not scalar scores, as the proposer's feedback [P9, P8].
6. The field signal is acted-on versus ignored per finding [SR14]. Explicit feedback is sparse; implicit resolution covers about 4× more [M16].

### 3.2 Evaluation
7. Use three sets, never mixed. **Feedback** cases the proposer reads; **dev** decides; **held-out** confirms once per candidate [M13, H2].
8. Keep a **capability** suite (low pass rate, where gains show) apart from a **regression** suite (near 100%, where losses show). Move saturated cases into the regression suite [SR4].
9. Before the first cycle, and after any model, judge or harness change, run an **A/A noise band** that records per-case flip rates [P12, P15].
10. Give every LLM judge a **TPR/TNR card** from a human-labelled test split. Switching to another model family is not enough [SR7, SA3]. This includes arbiter's AACR fallback judge, which already sits inside the gate [revision correction 16].
11. Know both limits of your dev set before you start [P12, revision §4.1]:
    - **Effect size.** With per-case variation it is ≈0.37 at n=10, K=3, two-sided α=0.05, and ≈0.15 at n=60. arbiter's measured 0.05 assumes the edit shifts every case alike, so it is a lower bound.
    - **Breadth.** A sign-flip test ignores unchanged cases. At α=0.01 at least 7 cases must move, nearly all for the better. On a 10-case dev set, edits that help only a few cases can never pass.
12. Do not tune on benchmarks near their ceiling [SA13].

### 3.3 Proposer
13. Propose one narrow edit per candidate, at most 2 candidates per cycle, and allow "no change" [H-A1, M10]. The abort option helped GPT-5 much more than Claude Opus 4.1, so do not count on it alone [SA11].
14. Bias toward deletion and cap growth (≤10% per edit). The first edit carries most of the gain; later growth is bloat. In SkillOpt the skill went 367 → 7,477 words for +5 points [SA13, P8].
15. Keep skills focused. "Comprehensive" skills hurt (−2.9 pp), compact ones help [SG14].
16. Reject edits that name a case, file, repo or bug ID [P9, SA7].
17. Never let an agent write a skill or rule without verifier feedback. Self-generated skills average −1.3 pp [SG14, SG16].
18. Log how often the improver declines. A 99% write rate is the normal, bad, default [SA2].

### 3.4 Acceptance
19. Accept on a **net paired test** (sign-flip or exact permutation) plus a **regression cap**. Do not require zero regressions: real wins break some cases [SA2, H4 Prop. 1]. `[INFERENCE]` defaults, owner may change:
    - **α:** Bonferroni over every candidate probed since the dev set was last refreshed, α = 0.05 / m.
    - **Regression cap:** at most 1 case broken per 10 dev cases.
    - **Clean cases:** no new finding on any clean case.
20. State the passing pattern at the α actually used. At one-sided α=0.01 the smallest is 7 fixed, 0 broken; with 11 or more changed cases, 10 fixed and 1 broken also passes [revision §2 #12].
21. A candidate must beat **matched-token best-of-N resampling** of the unmodified surface, not only the incumbent. Search rarely beats resampling at equal tokens [SG6, SG7].
22. Replay each change on target, unseen-family, historical and clean cases before admitting it [SG18].
23. Never accept on precision alone. A brief that goes quiet raises precision and loses recall, and the one code-review optimisation study moved recall, not precision. Show per-case deltas [P15].
24. Run a null arm every few cycles. Its accept rate should be about α [H4, SA3].

### 3.5 Anti-gaming
25. Deny writes to scorer, gold and guard paths with hooks and CI, not prompt text [M9, SR16].
26. Treat hiding as partial. Hidden checks were still gamed, so also make tests read-only, review per-case diffs and keep lineage [SA12, SA11].
27. Replace LLM reviewer gates with probes the harness can verify: determinism (run twice), diff-outside-editable-region, invariance checks, suspiciously fast or perfect scores [SG3, SG9].
28. Anti-cheat prompts are one layer, never the only one. They reduce cheating but do not stop it [SA11].
29. Enforce wall-clock, process and disk limits outside the agent. Agents edit their own limits [SG30, SG10].

### 3.6 Memory and skills
30. Memory is itemised rows with IDs and counters, edited by delta. Never summarise or rewrite it wholesale [M6, M2].
31. Retrieve a small top-k (≈4), prune, and record whether an accepted item changed outputs at all. Unread memory is common [SG23, H2].
32. Store failures as distilled "pitfalls", never raw transcripts [M4, M3].
33. Audit the ledger and lessons with several independent runs before the loop relies on them [SG36].

### 3.7 Release and drift
34. Every score row records surface commit, model ID, judge ID and run ID [SR1, SR6].
35. Consumers pin a version. Promotion moves the pin through review; rollback re-pins [SR6, SR17].
36. Shadow runs on real work, posting nothing, are the canary. Compare them case by case before promotion [INFERENCE; SR4 on A/B cost].
37. **Model-upgrade protocol.** Freeze the surfaces, run old model vs new, report per-case negative flips, and re-tune only after that. Let the new model soak on frozen evals before it may edit anything [SR11, SR12, SR19 pattern].
38. Re-run learned skills and rules after an app or environment change. Treat a "done" from a stale skill as unverified [SG33].

### 3.8 Budget and governance
39. Each cycle declares a token budget covering executor plus proposer tokens, and aborts when it is exceeded. Execution dominates cost [SA13, SR4].
40. Accept token savings only at equal measured quality. Such savings are rare [SG34].
41. A human approves every promotion. The improver proposes and never applies; nothing auto-merges [SR2, H-A1].
42. Claim product gains (better briefs) only, never a better improver [H4, SG11].

## 4. Stop and kill rules

| Trigger | Action | Key |
|---|---|---|
| A cycle with no accepts, or 3 cycles on one surface | Stop that surface until new feedback arrives | P2, SI |
| Dev results under an unchanged surface stay flat on new tasks | Stop the search | SG19 |
| Null-arm accept rate > α | Noise band too narrow: halt and re-run A/A | H4 |
| An agent's effective false-positive rate on real PRs stays above 10% | Demote or disable that agent | SR14 |
| A model or judge version changes | Freeze edits until the upgrade protocol (rule 37) passes | SR11 |
| Budget exceeded or retry cap hit | Abort and alert a human; never auto-accept | SR1 |
| A score improves on dev but not held-out twice | Treat dev as overfit; grow or refresh it | P3, M14 |

## 5. Rollout plan for this framework

Each phase has an exit test. Do not start a phase until the previous one exits.

| Phase | Work | Exit test |
|---|---|---|
| **0. Truth first** | Correct the E-25 status note (`docs/decisions.jsonl:220`). Add the missing provenance fields: score rows already carry `arbiter_commit`, `judge_model` and `judge_prompt_sha`, but lack the executor model ID and token counts, and refuse `dirty: true` runs (rule 34). Error analysis (rules 1–3): open-code arbiter runs from `eval/` and forge transcripts (`history://`) into one CSV per trace (id, failure category, agent-or-grader), at least 30 of each and on to saturation. Give the AACR fallback judge a TPR/TNR card (rule 10) | Taxonomy CSV filed; every dev case triaged; judge card ≥0.9 TPR and TNR `[INFERENCE: threshold]`, or the judge is replaced; no score row lacks model, commit or tokens |
| **1. Gate what already learns (devrem)** | **reflect:** before a cost-saving edit is kept, rerun the edited agent on 3 frozen past tasks; a fresh reviewer compares the outputs with the old ones. The night and absent-mode behaviour follows decision 2. **lessons → rules:** exploratory ablation of `lessons-digest.md` on 10 past forge tasks, read diff by diff; retire only rules a human confirms are inert (too few cases for a statistical claim, rule 11). **Owner model:** log its predicted answer before each of the next 20 questions; keep it only if it beats the baseline "the owner takes the recommended option". **savior:** a recurrence guard must be a test or lint that fails on the old bug | Each devrem loop has a named gate with a recorded pass or fail; ablation notes filed; owner-model hit rate vs baseline recorded |
| **2. Fix the arbiter gate** | Net test, regression cap and α defaults (rules 19–20). Token counts in provenance, then matched-token best-of-N every cycle (rule 21). Deletion bias. Log whether outputs changed. **Owner decision 1** on the dev pool | A planted positive control passes (re-inserting a known-good brief line removed from a copy). A planted no-op and a planted case-ID edit are rejected. The null arm stays ≈ α |
| **3. Release mechanics** | Versioned briefs, a pin per consumer, a shadow mode on real PRs, a one-command rollback (rules 34–36). Model-upgrade protocol scripted (rule 37) | One edit travels candidate → shadow → promoted → rolled back end to end |
| **4. Field signal** | Per-agent acted-on and effective false positives from real PRs. Needs roadmap I5 (`docs/roadmap.md:130`): store accepted and dismissed findings per repo. Kill rule wired (§4) | One week of field data per agent; offline gains are compared with field deltas |
| **5. Widen the surface** | Build a devrem eval set first: 20 past forge tasks with known outcomes (merged PR, review findings), frozen and split 10 dev / 10 held-out. Then gate devrem agents and skills with per-change replay (rule 22) and compact-skill limits (rules 14–15) | The eval set is filed; one devrem skill edit is accepted through the gate and confirmed on held-out |
| **6. Steady state** | Monthly cadence, or on demand after a corpus grows or a model changes. Quarterly ablation of accumulated brief and rule text | The ledger shows accepts, drops and retirements; brief sizes are flat or shrinking |

`[INFERENCE]` Phases 0–1 are cheap and remove the largest current risk: ungated loops that already change agent behaviour. Phases 2–4 make `evolve` capable of accepting anything at all.

## 6. Decisions only the owner can make

1. **Dev pool size.** On 10 PRs, an edit must improve at least 7 of them to pass at α=0.01, so targeted edits never pass (§3.2 rule 11). Options:
   - (a) grow dev to 40–60 cases. Cost: ≈1,600 calls per arm-run on 50 cases, ≈9,600 per two-arm, three-repeat cycle [`research-rsi.md` §6];
   - (b) keep 10 and accept only broad wins;
   - (c) keep 10 offline as a non-regression check, and let field data (phase 4) decide promotions. This moves phase 4 before phase 2's first accept.
2. **Night and absent-mode autonomy.** May any loop apply an instruction edit without you? This guideline recommends no (rule 41); phase 1's reflect gate follows your answer.
3. **Budget per cycle,** in tokens or dollars (rule 39).

## 7. Anti-patterns (seen in the literature)

- Validating on a subset of the training set and picking the best aggregate [SR1].
- Revising the rubric after seeing test failures [H6].
- Reporting skills learned and scored on the same tasks as a gain [SG16].
- Wholesale memory rewrites [M6].
- Feedback-free skill authoring or rewriting [SG14, H-A1].
- Trusting a held-out gain from one run with no noise band [H5].
- Comparing search with one sample instead of matched-token resampling [SG6].
