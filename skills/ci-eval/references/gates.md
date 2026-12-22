# Gates: the statistics of "did it get worse?"

Source keys `[Rn]` resolve in `research/research-ci-evals.md` §5. Evidence tags as in `suite.md`. `templates/gate.py` implements §1, §3 and §4.

## 1. Results format

One JSON line per (case, rep), written by the runner, read by the gate:

```json
{"case": "refund-gift-card", "rep": 0, "status": "ok", "pass": true, "critical": false,
 "model": "served-model-id", "attempts": 1, "usage": {"input_tokens": 812, "output_tokens": 140}}
```

- `status`: `ok`, `truncated` (graded and counted, reported separately) or `error` (no gradable output: timeout, API error after retries, grader crash, served-model mismatch). `error` rows never enter the pass rate `[R4]`. [Observed: Inspect Score.unscored()]
- Several properties per case: one row per (case, rep, property), with `case` set to `<id>/<property>`, or one run file per property. [Design choice]
- Keep per-case trajectories beside the file; the gate only needs these fields. [Guidance: R4]
- Each run file sits beside its provenance: the SUT commit with a dirty flag, models, judge and its prompt version, eval version, tokens and cost. [Observed: Aider commit hash with `-dirty`, Inspect report schema]

## 2. Noise floor and sizing

The eval score is an estimate of the system's mean over all the inputs it could see; report it with its standard error `[R1]`.

- **95% half-width** of a mean: `1.96 × SEM` `[R1]`. For a pass rate near 50% over n cases × R reps of independent grades, roughly `1/sqrt(n·R)`: 25 × 2 ≈ ±14 points, 100 × 2 ≈ ±7 `[R4]`. [Guidance: R1, R4]
- **Cluster on the case.** Reps of one case are not independent; neither are cases that share a source document or repository. Compute the SE over cluster means (the gate averages reps per case first). Clustered SEs on popular evals "can be over three times as large as naive standard errors" `[R1]`. [Guidance: R1]
- **Reps reduce within-case noise, cases reduce between-case noise.** Resampling several answers per question and scoring the per-question mean is the cheap variance cut `[R1]`; only more cases narrow the between-case part. Budget both knobs together `[R4]`. [Guidance: R1]
- **Compare paired, never two independent numbers.** Run baseline and candidate on the same cases and take per-case differences: question difficulty cancels, and the SE of the mean difference shrinks as the per-case scores correlate (frontier-model correlations "between 0.3 and 0.7") `[R1]`. Unpaired comparison of two headline numbers needs far larger suites for the same power. [Guidance: R1]
- **Size from the smallest drop worth blocking.** Put the noise floor next to the headroom and the smallest change anyone would act on. If the floor is wider, say so and add reps, cases, a continuous metric, or narrow the smoke set to discriminating cases `[R4]`. A gate whose floor is ±20 points cannot block a 5-point regression; it can only block disasters, and should say so in its report. [Guidance: R4]

## 3. Measure the noise before gating on it

1. Run the unchanged system on the gate's suite at least 3 times, at the CI settings (same models, effort, reps, parallelism). [Guidance: R4]
2. `gate.py noise run1.jsonl run2.jsonl run3.jsonl --report evals/noise.md`: spread of run scores, the line `Suggested --min-effect: <x>` (two standard deviations of the run score), and the cases whose grade flips between reps or runs. [Design choice]
3. Commit the noise file next to the gate settings, dated, with the models used. `compare --block` requires it, and reads `--min-effect` from it when the flag is not given. [Design choice]
4. Re-measure after any model, judge, harness or suite change, and when the gate starts failing or passing in ways the diffs do not explain. [Guidance: R4]

Until this is done, the gate reports but does not block. [Design choice]

## 4. Gate rules

Default: report only. Blocking (`--block`) needs a noise file (§3). Paired-CI gating is recommended by [R1] [R4] but none of the five observed projects gates PRs on a score [Guidance]. The closest observed practice is an absolute pass-rate threshold with per-test repeats and no interval (promptfoo-action `fail-on-threshold`, `repeat-min-pass`), which flaps on small suites. Report-only, the gate prints `Gate (report only)` with the same checks and exits 0; with `--block` it exits 1 on a failed check.

Checks, each a named line in the report:

| Check | Rule | Why | Evidence |
|---|---|---|---|
| Confident regression | the 95% CI of the paired mean difference lies entirely below zero, and the drop is ≥ `--min-effect` | blocks real drops, not noise `[R1]` | [Guidance: R1] |
| Critical cases | every rep of every `critical` case passes (pass^k) | rare, high-stakes behaviour is fail-on-any `[R2][R4]` | [Observed: promptfoo-action `repeat-min-pass`] |
| Floor (optional) | candidate pass rate ≥ an absolute floor | a slowly eroding baseline cannot ratchet quality down | [Observed: promptfoo-action `fail-on-threshold`] |
| Lost case (optional) | a case that passed at least once now fails every rep | a clear per-case loss, even when the average holds | [Design choice] |

- Never fail on: a single point estimate below the baseline, a case that failed one rep of several on a non-critical case, a grader `unknown`, or an infra error. [Guidance: R4]
- The gate gives **no verdict** (exit 3), not a pass or a fail, when the error rate is above its limit or nothing can be compared: plumbing, not quality. This holds report-only too. [Observed: Inspect Score.unscored()]
- An inconclusive result (the CI straddles zero, and its lower end is a drop worth acting on) passes, and its report says so. Re-run with more reps if the change is risky. [Design choice]
- Retries: at most one per live check, documented; a re-run that turns green does not count as a pass by default. [Observed: OpenHands one live retry, goose none]

## 5. pass@k and pass^k

- **pass@k**: at least one of k attempts succeeds. Fits tasks where one success suffices (a search, a retry-able generation). [Guidance: R2]
- **pass^k**: all k attempts succeed. Fits anything customer-facing or irreversible. 75% per attempt gives (0.75)³ ≈ 42% pass^3 `[R2]`. [Guidance: R2]
- Say which the suite reports. The gate uses the mean per-case pass rate for the regression check and pass^k for `critical` cases. [Design choice]
- A case at 0% across many attempts is more often a broken case than an incapable system `[R2]`. [Guidance: R2]

## 6. The baseline

- **Best: both arms in the same job.** Run the base commit and the PR head on the same cases, interleaved, at the same time. Model drift, provider load and time-of-day effects cancel. Costs two runs. [Design choice]
- **Cheaper: a stored baseline from the default branch**, re-measured nightly. Store the results file (as a CI artifact, or committed under `evals/baseline/`) with the commit, models, judge and date. A baseline older than the last model, judge or harness change is stale: re-run it before comparing. [Observed: Aider committed results, goose nightly]
- Never compare against a baseline produced with different gate settings, reps, models, grader or eval version N. [Observed: Inspect `N-X`]
- Refreshing the baseline is a reviewed change when it is committed: a drop that is "accepted" belongs in the change description. [Observed: Aider results arrive by PR]
- Compare runs task by task, not only by the headline. [Observed: goose `harbor compare`]

## 7. Overrides

- A failed blocking gate can be overridden only with a written reason in the PR or MR (a label plus a comment, or the repo's equivalent), naming the check and why the drop is accepted. Record the accepted drop where the scores live. [Design choice]
- Re-running CI until it passes is not an override: it turns the gate into a coin flip. If a re-run is needed because of infra errors, the gate reports exit 3 and the re-run is legitimate. [Guidance: R12]
