# The case set

Source keys `[Rn]` resolve in `research/research-ci-evals.md` §5. Every rule ends with its evidence: `[Observed: <project>]` (a named project does it), `[Guidance: Rn]` (a source recommends it; none of the five observed projects does it) or `[Design choice]` (no source). The practices behind the tags are `research-ci-evals.md` §3.

## 1. What a case is

One case = one input the system under test (SUT) receives, plus what counts as success, plus where that judgement came from.

```json
{"id": "refund-gift-card", "input": "...", "expect": {...}, "tags": ["policy", "should-not"],
 "critical": false, "origin": "incident #412", "gold_by": "human-verified"}
```

- `id`: stable forever. Never reuse an id for a different case: the baseline comparison pairs by id. [Design choice]
- `expect`: the facts the grader checks (`graders.md`). Never a model's own earlier output as gold when the question is that model versus another `[R4]`. [Guidance: R4]
- `tags[0]`: the stratum (feature, language, risk). Used for stratified samples and per-stratum reporting. [Design choice]
- `critical`: a zero-tolerance behaviour (data deletion, a leaked secret, a blocked clean change, a refund invented). The gate requires it to pass in every rep (`gates.md` §4). [Guidance: R2]
- `origin`: where the case came from: an incident, a bug report, a review comment, a spec clause, synthetic. A case with no origin is a guess about what matters. [Guidance: R2]
- `gold_by`: `human-written`, `human-verified`, or `model:<id>`. [Design choice]

## 2. Where cases come from, in order

1. **Real failures.** Production incidents, bug reports, reverted changes, review comments that caught something. "20-50 simple tasks drawn from real failures is a great start" `[R2]`. Each fixed bug adds its case in the same change that fixes it. [Guidance: R2]
2. **Spec clauses.** One case per requirement that can regress; boundary pairs for numeric or ordered rules. [Design choice]
3. **The other side of every behaviour.** For every should-do case, a should-not case: a clean input that must produce nothing, a question outside the policy that must be declined, a safe change that must not be blocked. "One-sided evals create one-sided optimization" `[R2]`. A suite with no clean cases cannot see false positives. [Guidance: R2]
4. **Edge inputs.** Empty, overlong, malformed, irrelevant, hostile input; cases even humans find ambiguous are *excluded* or marked, not graded `[R3]`. [Guidance: R3]
5. **Synthetic volume** only after 1-4, and tagged `synthetic`. "More questions with slightly lower signal automated grading is better than fewer questions with high-quality human hand-graded evals" `[R3]`: volume buys statistical power (`gates.md` §2), but only on cases that measure the right thing. [Guidance: R3]

## 3. Checks on every case (construction rules, and the audit's checks)

- **Two experts would agree on pass or fail** from the case alone `[R4]`. [Guidance: R4]
- **A reference answer passes the grader.** Run it through. A case nothing passes is broken until shown otherwise `[R2][R4]`. [Observed: Inspect gold solver]
- **The SUT cannot see the answer**: not in the prompt, few-shot examples, a file in its workspace, git history, or a grader prompt it can read. Structural, not "don't look" `[R4]`. [Observed: Aider hides tests and reference solutions, restores tests before grading]
- **The case is not answerable from memory** when it means to test retrieval, tool use or reasoning over the input `[R4]`. [Guidance: R4]
- **Difficulty comes from the problem, not obscure wording** `[R4]`. [Guidance: R4]
- **Agent cases give the symptom, not the investigation**: what a user would report, not the failing test name `[R4]`. [Guidance: R4]
- **Programmatic pass over the whole set**: duplicates, label balance, length distribution, schema validity `[R4]`. [Guidance: R4]
- **Pin everything a score depends on**: dataset revisions, container tags (never `:latest`), seeds for shuffles. [Observed: Inspect runtime-enforced `revision=`, seeded shuffles]

## 4. Splits and tiers

| Set | Size | Runs | Purpose | Evidence |
|---|---|---|---|---|
| `smoke` | 10-30 cases, every stratum, every `critical` case, ≥1 clean case per stratum | each PR that touches the SUT | catch regressions fast | [Observed: goose live provider tests, OpenHands live-e2e] |
| `regression` (dev) | all cases the system passes reliably | nightly, and pre-release | near 100% pass; any drop is a regression `[R2]` | [Guidance: R2] |
| `capability` | cases the system mostly fails today | nightly or weekly, report only | the hill to climb; never gates a merge `[R2]` | [Guidance: R2] |
| `held-out` | 20-30% of cases, drawn at random, stratified by `tags[0]` | release only; nobody tunes on it | the honest number; a suite tuned on itself is optimistic | [Guidance: R4] |

- Draw splits at random, stratified, never by baseline score: picking the worst cases buys regression to the mean `[R4]`. [Guidance: R4]
- A capability case that passes reliably graduates into `regression` `[R2]`. [Guidance: R2]
- A saturated suite "tracks regressions but provides no signal for improvement" `[R2]`. When `regression` sits at 100% for long, add harder cases; do not raise thresholds. [Guidance: R2]
- Prompts, briefs and agents tuned against a set make that set optimistic. Record which set each tuning round used. [Guidance: R4]

## 5. Versioning

- **Version the eval as `N-X`.** Bump N when results stop being comparable: cases, gold, matching tolerance, grader or judge prompt changed. Bump X for anything else (docs, refactors, a new optional field). Record the version in every score file and refuse to compare scores whose N differs. [Observed: Inspect `TASK_VERSIONING.md`]
- Cases, grader and gate settings are versioned together, in the repo, reviewed like code. Scores across a grader change are not comparable `[R4]`: re-run the baseline when the grader changes. [Guidance: R4]
- A case is deleted only with a reason in the change description (wrong gold, duplicate, out of scope). Fixing a case's gold is a separate change from the code change it would let pass. [Design choice]
- Store per-case trajectories (every message, tool call, grader input and output) for every graded run: the single highest-leverage habit for a debuggable eval `[R4]`. [Guidance: R4]
- Keep per-case result files so an interrupted run resumes where it stopped. [Observed: Aider]
