# Planning with a human: how an agent plans precisely and reads the owner's intent correctly

Date: 2026-12-20. Keys: `[PI-n]`. Ledger: PL-01..PL-22. Examples: `research/examples/planning-intent/`.

## 1. Scope and reading depth

The question: how should an agent plan a software change together with its owner so that the plan carries the
owner's real intent, asks only what it must, checks what the change touches, and leaves something that the tests,
not prose, keep true? Planning is treated as the phase that shapes everything after it: an error made here survives
hardening, because the implementation faithfully builds the wrong thing.

| Depth | Sources |
|---|---|
| full | Spec Kit `/clarify` prompt [PI-1]; Spec Kit vs Kiro clarification survey [PI-2]; Kiro requirements-analysis post [PI-3]; arbiter's report UX design [PI-21]; the field log [PI-22] |
| abstract + one section | Waypoint (formative findings F1–F5 and the plan artefact sections) [PI-5] |
| abstract | Rifts [PI-4]; Value of Information [PI-6]; CIPHER / PRELUDE [PI-7]; TDAD [PI-8] |
| second-hand (search summary or quoted by another source) | GuessingGame [PI-9]; Yang et al. and Larbi et al., as quoted by [PI-3] [PI-10] [PI-11]; Example Mapping [PI-12]; Shape Up pitch [PI-13]; Dan North [PI-14]; Better Specs [PI-15]; Go table-driven tests and subtests [PI-16]; living documentation [PI-17]; code impact analysis [PI-18]; GATE [PI-19]; Clark & Brennan grounding [PI-20]; Learning to Ask [PI-23] |
| not read | Kiro product, Spec Kit product (neither was run); Waypoint results section; full papers behind the abstracts |

## 2. What it is

Effective planning with a human is four jobs:

1. **Understand the intent**: the why behind the what, how firmly each statement is meant, and which lists are
   examples rather than the full set.
2. **Decide with the owner, not for them, and not by interrogating them**: ask only questions whose answer changes
   the outcome and that tools cannot answer; decide the rest from a learned model of the owner, visibly.
3. **Check the blast radius before asking anything**: what the change touches, what already exists to reuse, which
   current behaviours must keep holding, and what other work is in flight.
4. **Leave a plan whose claims become executable**: acceptance criteria worded as the paths of the tests that will
   prove them, so after the change the code and tests are the only current truth and no prose spec can rot.

A small example from the field log [PI-22]: the owner wrote "it should support English and Japanese". The planner
read a closed set and bound the design to two languages; the owner corrected it twice ("and again, NOT ONLY English
+ Japanese … it should not bind to any language"). One open-or-closed-set probe in round 1 ("only these two, or any
language?") would have caught it (PL-04).

## 3. Findings

### 3.1 Agents under-ask at the start and over-ask later
- Models start clarification three times less often than humans and ask for follow-up sixteen times less often;
  early grounding failures predict later breakdowns [PI-4]. Round 1 is where grounding effort pays most.
- Without a gate, tool-using agents fill missing arguments arbitrarily rather than ask [PI-23]; on underspecified
  prompts models fill gaps silently, and such prompts are about twice as likely to regress across model or prompt
  changes [PI-10]; ambiguous, contradictory or incomplete task text drops Pass@1 by 20–40% [PI-11].
- Field log: once a planner asks, it over-asks. 407 questions offered a recommended option; 331 (81%) were answered
  with it (preselected, so time-outs count). Filed plans averaged 6.3 decisions, up to 18 over five rounds [PI-22].
  Most questions confirmed what the planner already believed.

### 3.2 Whether to ask is a value-of-information decision
- Value of Information weighs the expected utility gain of a question against the cognitive cost to the user, with
  task risk, query ambiguity and user effort as the factors; it matched or beat hand-tuned thresholds across four
  domains with no tuning [PI-6].
- Questions with one standard deviation more information gain cut game length by 43% [PI-9]. Spec Kit ranks
  candidate questions by impact × uncertainty and caps a session at five [PI-1]; users asked for more than five
  (issue #617, closed unplanned) [PI-2], so a fixed cap is a crude stand-in for VoI [INFERENCE].
- Kiro reduces every finding to a two-option question (keep as is / change as proposed) and lets an LLM critic
  answer for the user if they wish [PI-3].

### 3.3 The owner's lean is learnable, but only from corrections
- CIPHER infers a written preference per context from the user's edits of agent output and retrieves the k closest
  past contexts later; the learned preference stays readable and editable by the user [PI-7].
- Field log: a tracker that recorded the scope tag of every picked option read simpler 22, richer 15, neutral 13 and
  never reached its 75% threshold [PI-22]. Because 81% of picks were the recommendation, and the recommendations
  leaned simpler, it measured the planner's bias, not the owner's [INFERENCE from PI-22].
- The overrides tell a different story. Of 45 hand-classified overrides, about 24 went richer (more control, more
  configuration, more coverage, "both options"), about 5 cut a whole sub-feature, and about 16 supplied a domain fact
  or asked for research or explanation [PI-22]. So the lean has at least two axes: **depth** (richer) and **breadth**
  (leaner). One simpler/richer ratio cannot hold that.
- Domain-fact overrides ("only for kanji", "only if that site can be parsed", "reuse the existing image preview") are
  owner-only knowledge or missed context; no preference model can supply the first kind, and a blast check supplies
  the second [INFERENCE].

### 3.4 Ambiguity is found by comparing readings and by showing concrete cases
- Kiro samples several formalisations of each requirement, clusters them by logical equivalence and measures
  semantic entropy; between two thresholds it asks the owner, phrasing the semantic diff of the top two readings as
  "in this situation these two readings disagree on X; which did you mean?" [PI-3].
- Kiro also generates accepted and rejected scenarios from the formal model and shows only those an LLM judge finds
  surprising, to avoid flooding the user [PI-3].
- Example Mapping structures the conversation as rules, examples per rule, and open questions [PI-12]; people
  recognise a concrete case faster than they recall a rule [INFERENCE].
- Kiro's four requirement-bug classes: wrong level of detail (thesis-level or recipe), ambiguity, inconsistency,
  incompleteness; good requirements are testable, solution-free, unambiguous, consistent and complete [PI-3].

### 3.5 Impact analysis before the change cuts regressions
- TDAD gives an agent a map from source to the tests that cover it before it patches; regressions fell 70% (6.08% to
  1.82%) on SWE-bench Verified, while adding TDD instructions without that targeted context raised regressions to
  9.94% [PI-8]. Context beats procedure.
- Impact analysis follows dependencies from the changed code to callers, services and configuration [PI-18].
- Field log: overrides such as "reuse the image preview from the assets screen" show plans that missed an existing
  building block [PI-22].

### 3.6 Plans as artefacts, not chat
- In Waypoint's formative study (N = 10), plan review was shallow and became rubber-stamping (F1): five participants
  had accepted plans they did not fully understand; a plan's validity depends on inputs it does not expose (F2);
  feedback is indirect and coarse (F3); an accepted plan does not bind its implementation (F4); rationale is fragile
  (F5) [PI-5]. Waypoint replaces chat plans with structured, editable plans: assumptions and decisions as
  addressable callouts, acceptance gates as checklists, file references one click away, version diffs [PI-5].
- arbiter's report rules apply unchanged: cut what does not change the decision, outcome and next action first,
  evidence beside its claim, at most two folds, a hard cap on items, unknowns shown in plain words, a table for
  anything with two or more attributes, diagrams only when they earn their place [PI-21].

### 3.7 Persistent prose specs rot; executable text does not
- Spec Kit writes spec, plan, tasks, research and data-model files and logs each clarification in the spec [PI-1]
  [PI-2]; reported problems include specs drifting from shipped code and clarify re-asking answered questions
  [PI-2]. The owner's experience: generated specs lived unmaintained for hundreds of commits.
- Field log: two application repositories hold 208 and 132 prose spec entries (13.3 MB together), and 6,537 test
  names start with an issue-local AC number (`ac1` alone 383 times), an id that means nothing after the change ships
  [PI-22].
- "Test method names should be sentences" [PI-14]; contexts start with when / with / without, and outcomes avoid
  "should" [PI-15]; Go names table rows and subtests so each case reports by name [PI-16]. Living documentation is
  knowledge kept true by a mechanism that checks it, not by goodwill [PI-17].
- Conclusion [INFERENCE]: a written description is safe only where something executes against it. Code says what the
  system does; test names and their tables say what it must do; the issue says why, dated, like an immutable decision
  record; the plan itself is throwaway.

### 3.8 Why, appetite and no-gos
- A Shape Up pitch has five ingredients: problem, appetite (how much time the outcome is worth), solution, rabbit
  holes and no-gos [PI-13]. Appetite bounds the options before any is offered [INFERENCE].
- Kiro calls a requirement that prescribes a mechanism a defect ("solution-free") [PI-3]. Owners often state a how
  ("a toggle", "a queue"); the planner climbs to the why before accepting it [INFERENCE].

## 4. Tools and current practice

| Tool | Languages | What it does for planning | Maturity | Key |
|---|---|---|---|---|
| Spec Kit `/speckit.clarify` | any (agent prompt) | Clear/Partial/Missing scan over a fixed category list; ≤ 5 questions, one at a time, recommended first; answers logged in the spec and merged with "no contradictory text left" | 152.6k stars, MIT, release 1.4.5 | [PI-1] [PI-2] |
| Kiro requirements analysis | any (IDE/CLI) | Refinement to EARS, sampled formalisation, semantic-entropy ambiguity questions, SMT conflict and completeness checks, surprising-scenario questions | shipped 2026-05; paid credits; "minutes, not seconds" | [PI-3] [PI-2] |
| Waypoint | any (VS Code) | Structured editable plan: scope, assumptions, decisions, verification gates, version diffs, anchored comments | research prototype, 2026 | [PI-5] |
| CIPHER | any | Preference descriptions inferred from user edits, retrieved by context | research code (NeurIPS 2024) | [PI-7] |
| TDAD | Python (SWE-bench) | Source-to-test impact map delivered as an agent skill file | open source, 2026 | [PI-8] |

## 5. SDLC map

| Stage | What the technique does here | Carried by (proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | Intent ledger, why and appetite, blast scout, owner model, ask gate, examples, ACs worded as test paths, visual plan report | `plan-intent` skill with `intent-planner` agent; `impact-scout` agent; `plan-report` skill (PL-17..PL-19) | none in arbiter |
| Design review | A fresh judge checks the plan before approval: every impact landed, every AC a test path, no open contradiction | `plan-judge` agent (PL-11) | e2e-judge design stage checks a suite, not a plan (`skills/e2e-judge/`) |
| Implement | Tests named by the grammar are written first from the AC paths | test authors; `behaviour-catalog` lists what exists | e2e-design writes e2e tests (`skills/e2e-design/`) |
| Code review | Name grammar lint on changed tests; decisions-aware review checks the diff against the plan's Decisions | arbiter gate (PL-07); T-49 | T-49 decisions-aware review (`docs/decisions.md`) |
| Test | AC path exists, fails before, passes after; judge reads bodies, mutants on changed lines catch a name that lies | e2e-judge evidence stage | `skills/e2e-judge/` |
| Release | Behaviour changes listed at plan time are checked against flipped tests | `behaviour-catalog` diff | n/a today |
| Operate | Plan-escape rate: production bugs whose root cause is the plan | metric (PL-12) | n/a: no measure exists |

## 6. Relation to the other topics

- **T-49 decisions-aware review** consumes what this produces: the Decisions a plan records become D requirements in
  review. Complementary.
- **e2e-design / e2e-judge**: obligations, EARS clauses, the 14 unhappy classes and four-part oracles are the test
  side of PL-06; their title rule (`O7+O8: …`, `obligations.md`) conflicts with PL-07 and would change.
- **Report UX and visual report (RC, RP, RS, RM, RA, VR)**: the plan report reuses their rules, layers and render
  stack; the decision situation S3 is the question shape of PL-02.
- **T-52 property tests, T-57 Z3**: Kiro's formal analysis (PL-15, deferred) would reuse that machinery.

## 7. Proposals

The techniques required for effective planning, as ledger rows. Owner-approved choices are marked; the rest await
triage.

| id | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| PL-01 | Owner model learned from overrides, per axis, written in words and editable | proposed | [PI-7] measured on simulated users; [PI-22] 76 overrides, 22/15/13 ratio failure | plan-intent skill | Replay 76 overrides: does the model predict the next override's direction? |
| PL-02 | Ask gate by value of information; everything else decided visibly in a veto deck | proposed | [PI-6] four domains; [PI-22] 81% acceptance | plan-intent skill | Replay a past batch: questions per intention and veto rate |
| PL-03 | Round-0 blast scout: callers, data readers and writers, behaviours at risk, building blocks, in-flight work | proposed | [PI-8] −70% regressions; [PI-22] missed reuse | impact-scout agent | Run on 5 past intentions; count impacts the original plan missed |
| PL-04 | Intent ledger: owner clauses graded must / example / preference / later / aside; open-or-closed-set probe on every list | proposed | [PI-4]; [PI-22] repeat misreading (anecdote) | plan-intent round 1 | Re-plan the misread intention with the ledger |
| PL-05 | Why and appetite first; out of scope split into not-now and never | proposed | [PI-13] [PI-3]; no measurement | plan-intent round 1 | none needed: wording change |
| PL-06 | AC wording is the test path: feature › rule › case | proposed, owner-approved 2026-12-20 | [PI-14] [PI-15] [PI-16] [PI-17]; [PI-22] 6,537 dead-id names | plan template, test authors | Write one feature's ACs and tests this way |
| PL-07 | No issue, AC or obligation ids in test names; id ↔ test map lives outside the repo; old names renamed when touched; diff-scoped grammar lint | proposed, owner-approved 2026-12-20 | [PI-22]; [PI-17] | arbiter gate, e2e-design titles | Lint on one repo's changed tests |
| PL-08 | Behaviour catalog generated from test names with tree-sitter, never stored | proposed | [PI-17] [PI-8] | behaviour-catalog tool | List one Rust and one Go module |
| PL-09 | Plans are ephemeral: no persistent prose spec files; the issue holds the dated why | proposed, owner-approved 2026-12-20 | [PI-2] drift reports; [PI-22] 13.3 MB of specs | plan-intent output | Archive specs and watch whether anything needs them |
| PL-10 | Visual plan report: needs-you, rollout lanes, impact map, decisions, AC trace, diff since last round, unknowns | proposed | [PI-5] F1–F5; [PI-21] | plan-report skill | Render one real batch; time-to-approve vs chat |
| PL-11 | Plan judge: one fresh reviewer checks a plan before approval | proposed, not yet discussed with the owner | arbiter T-49 evidence (one reviewer beat a panel) [INFERENCE for plans] | plan-judge agent | Judge 5 filed plans; count real gaps |
| PL-12 | Planning metrics: questions per intention, override rate, veto rate, behaviour changes caught at plan time, plan-escape rate | proposed | [PI-22] baselines 6.3 and 19% | plan-intent ledger | Record for 10 intentions |
| PL-13 | Confirm concrete examples with boundary pairs; add surprising-scenario questions | proposed | [PI-3] [PI-12] | plan-intent CONFIRM step | Compare corrections with and without the scenario step |
| PL-14 | Several independent readings in round 1, asked only where they diverge | deferred | [PI-3] | — | Adds questions; revisit once PL-02 runs |
| PL-15 | Formal (SMT) conflict and completeness analysis of the ACs | deferred | [PI-3] | — | Heavy; reuse T-57 if wanted |
| PL-16 | Clarification protocol: closed question, recommended option first with the why, ≤ 4 per round, an "explain deeper" option that loops with harder cases, free text read as an answer or a focused explain request | proposed | [PI-1] [PI-21] (S3); field use [PI-22] | plan-intent skill | none needed: already practised |
| PL-17 | Skill `plan-intent` and agent `intent-planner` carry PL-01, 02, 04, 05, 06, 13, 16 | proposed | this file | `skills/plan-intent/`, `agents/intent-planner.md` | Build after owner triage |
| PL-18 | Agent `impact-scout` (read-only) and tool `behaviour-catalog` carry PL-03 and PL-08 | proposed | this file | `agents/impact-scout.md`, `arbiter behaviours` | Build after owner triage |
| PL-19 | Skill `plan-report` carries PL-10 on the visual-report render stack | proposed | this file | `skills/plan-report/` | Build after PL-17 data exists |

Rejected (ledger area `rejected`):

| id | source | what | why the source uses it | why dropped |
|---|---|---|---|---|
| PL-20 | Spec Kit [PI-1] | Persistent spec, plan, tasks, research and data-model files per feature | One durable place for every later command to read | Rots without maintenance; code and tests are the truth (PL-09) |
| PL-21 | Spec Kit [PI-1] | A fixed cap of five clarification questions per session | Bounds user effort simply | Arbitrary; users asked for more; VoI decides per question (PL-02) |
| PL-22 | an earlier planner design [PI-22] | One global simpler/richer tendency counted from picks | Cheap: one counter | Counts accepted recommendations, so it measures the planner; the owner's lean has depth and breadth axes (PL-01) |

### Required agents and skills (contracts)

| Part | Kind | Inputs | Outputs | Never |
|---|---|---|---|---|
| `intent-planner` | agent (strong model, high effort) | owner's words, scout facts, owner model, behaviour catalog of touched modules | per round: playback, intent ledger, ≤ 4 gated questions, veto-deck items, examples; finally a plan with ACs as test paths | decides an irreversible choice; edits code or tests |
| `plan-intent` | skill | one or more intentions | state file per intention; the clarification loop; owner-model updates from overrides; issue draft | stores a prose spec in the repo |
| `impact-scout` | agent (cheap, read-only) | the intention's symbols, routes, collections, settings | impact list: callers, data readers and writers, behaviours at risk (test paths), building blocks, in-flight work, knock-on surfaces | recommends or decides |
| `behaviour-catalog` | tool | a path | feature › rule › case tree from test names (Rust, Go, TypeScript, Python), plus a diff-scoped grammar lint | stores its output |
| `plan-report` | skill | state files of a batch | one self-contained HTML page (layers L0–L3) | loads anything from the network |
| `plan-judge` | agent (fresh context) | the plan only | gaps: unlanded impacts, ACs not worded as test paths, contradictions, unknowns not shown | sees the conversation |

## 8. Risks and open questions

- The owner model can entrench a wrong lean; the veto rate (PL-12) is the guard, and every model decision stays
  visible and overturnable.
- A test name can lie about its body. The grammar lint checks form only; the e2e judge's stripped-assertion check and
  mutants on changed lines check substance.
- Some ACs cannot be automated (device and visual checks); they stay in the issue as history, not as tests.
- Cross-cutting owner rules ("never bind to one language") are not per-module tests; they need a project rule plus a
  contract lint.
- "≤ 3 questions per intention" is a target, not a measurement.
- The overrides classification is one person's hand labelling of 45 of 76 items.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| PI-1 | `templates/commands/clarify.md` | GitHub Spec Kit | main, read 2026-12-20 | https://github.com/github/spec-kit/blob/main/templates/commands/clarify.md | full |
| PI-2 | Clarification features in Spec Kit and Kiro | awalsh128/spec-ledger | 2026-11-28 | https://github.com/awalsh128/spec-ledger/blob/main/docs/clarification-features.md | full |
| PI-3 | Requirements analysis: catching requirement bugs before they become code | Kiro (Dobe, Arora, Zetzsche, Labai, Delmas) | 2026-05-12 | https://kiro.dev/blog/deep-spec-analysis/ | full |
| PI-4 | Navigating Rifts in Human-LLM Grounding: Study and Benchmark | Shaikh, Mozannar, Bansal, Fourney, Horvitz (ACL 2025) | 2025-03-18 | https://arxiv.org/abs/2503.13975 | abstract |
| PI-5 | Waypoint: Collaborative Planning and Authorising with Coding Agents | arXiv 2611.36197 | 2026-11 | https://arxiv.org/html/2611.36197v1 | abstract + §3.3, §4.3 |
| PI-6 | Value of Information: A Framework for Human-Agent Communication | Dong, Hu, Hui, Zhang, Vulić, Bobu, Collier (ACL 2026) | 2026-01-10 | https://arxiv.org/abs/2601.06407 | abstract |
| PI-7 | Aligning LLM Agents by Learning Latent Preference from User Edits (CIPHER, PRELUDE) | Gao, Taymanov, Salinas, Mineiro, Misra (NeurIPS 2024) | 2024-04-23 | https://arxiv.org/abs/2404.15269 | abstract |
| PI-8 | TDAD: Test-Driven Agentic Development | Alonso, Yovine, Braberman | 2026-03-18 | https://arxiv.org/abs/2603.17973 | abstract |
| PI-9 | GuessingGame: Measuring the Informativeness of Open-Ended Questions in LLMs | EMNLP 2025 | 2025 | https://aclanthology.org/2025.emnlp-main.876.pdf | second-hand |
| PI-10 | What Prompts Don't Say: Understanding and Managing Underspecification in LLM Prompts | Yang et al. | 2025 | https://arxiv.org/abs/2505.13360 | second-hand (via PI-3) |
| PI-11 | When Prompts Go Wrong: Evaluating Code Model Robustness to Ambiguous, Contradictory, and Incomplete Task Descriptions | Larbi et al. | 2025 | https://arxiv.org/abs/2507.20439 | second-hand (via PI-3) |
| PI-12 | Example Mapping | Cucumber (Matt Wynne) | — | https://cucumber.io/docs/bdd/example-mapping/ | second-hand |
| PI-13 | Shape Up, ch. 6: Write the Pitch | Basecamp (Ryan Singer) | — | https://basecamp.com/shapeup/1.5-chapter-06 | second-hand |
| PI-14 | Introducing BDD | Dan North | 2006 | https://dannorth.net/blog/introducing-bdd | second-hand |
| PI-15 | Better Specs | betterspecs.org | — | https://www.betterspecs.org/ | second-hand |
| PI-16 | TableDrivenTests; Using Subtests and Sub-benchmarks | Go wiki; Go blog | — | https://go.dev/wiki/TableDrivenTests, https://go.dev/blog/subtests | second-hand |
| PI-17 | Principles of living documentation | Peter Hilton (after Cyrille Martraire) | — | https://hilton.org.uk/blog/living-documentation-principles | second-hand |
| PI-18 | Code impact analysis: how to find what a change will break | Sourcegraph | — | https://sourcegraph.com/blog/code-impact-analysis | second-hand |
| PI-19 | Eliciting Human Preferences with Language Models (GATE) | Li, Tamkin, Goodman, Andreas (ICLR 2025) | 2025 | https://proceedings.iclr.cc/paper_files/paper/2025/file/c9867d5a22653ce98b02595061e40f12-Paper-Conference.pdf | second-hand |
| PI-20 | Grounding in communication (via NN/g "Common Ground and UX") | Clark & Brennan 1991 | 1991 | https://www.nngroup.com/articles/common-ground | second-hand |
| PI-21 | Report UX design, rules E1–E19, situations S1–S8 | arbiter | 2026-11-26 | `research/research-report-ux.md` | full |
| PI-22 | Field log: one owner's planning sessions (207 forms, 92 filed plans, two application repos) | owner's archive | 2026-12-20 | `research/examples/planning-intent/` | measured |
| PI-23 | Learning to Ask: When LLM Agents Meet Unclear Instruction | EMNLP 2025 | 2025 | https://aclanthology.org/2025.emnlp-main.1104 | second-hand |
