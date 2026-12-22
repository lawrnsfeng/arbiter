# Audit checklist

Apply each item to the repository's actual runner, grader, cases, gate and workflow files, not its README `[R4]`. First run the suite once on a few cases, or find a recent results file: a lot of eval debate turns out to be about code that does not run `[R4]`.

Severity:
- **M (misleading)**: the numbers can point the wrong way, or the job is unsafe. Any M makes the verdict `UNSOUND`.
- **N (noise)**: the gate can flap or miss real drops, but does not mislead. Any N (and no M) makes it `GAPS`.
- **H (hygiene)**: worth fixing, does not change a decision.

Each item names the reference that defines it.

## Suite (`suite.md`)

| ID | Sev | Check |
|---|---|---|
| S1 | M | Ground truth is reachable by the SUT (prompt, few-shot, workspace file, git history, judge prompt it can read) |
| S2 | M | Gold is a model's output and the eval compares that model against another |
| S3 | N | No should-not / clean cases: false positives are invisible |
| S4 | N | A sample of 10 cases has gold a reviewer would dispute, or cases two experts would grade differently |
| S5 | N | Cases nothing passes, not checked for being broken |
| S6 | N | The gated set is saturated (≈100% for months) with no harder cases added |
| S7 | H | Cases lack `origin` or `tags[0]`; new incidents do not become cases |
| S8 | M | The set the gate uses for a release number is also the set prompts are tuned on, with no held-out set |
| S9 | N | No record/replay T0: the real pipeline (prompts, parsing, scoring) is never run end to end without a model call (`replay.md`) |

## Graders (`graders.md`)

| ID | Sev | Check |
|---|---|---|
| G1 | M | Infra errors, timeouts, truncations or unparseable outputs are scored as fails (or passes) |
| G2 | M | "No answer" and "negative answer" share a label where "none" is a valid answer |
| G3 | M | Judge model not pinned, or the judge is the SUT's own model |
| G4 | N | Judge never calibrated against human labels, or agreement unknown / below ~90% on clear cases |
| G5 | N | No oracle run (reference answers pass) and no null run (empty answer fails) |
| G6 | N | Grader checks the path (exact tool sequence, wording) where the outcome is what matters |
| G7 | N | Judge verdicts change when the same output is graded twice, and that variance is not measured |
| G8 | M | The served model is not checked against the configured model |
| G9 | H | Several properties blended into one score |
| G10 | N | No gold solver run (reference answers score near 100%) and no null run (an empty answer scores near 0) on record |

## Gate (`gates.md`)

| ID | Sev | Check |
|---|---|---|
| N1 | N | The gate blocks with no measured run-to-run noise (no ≥3-run measurement on record) |
| N2 | M | The gate compares a point estimate to a fixed number or to the baseline with no interval |
| N3 | N | Baseline and candidate not paired on the same cases, or the baseline was produced with other models, judge, reps or grader |
| N4 | N | Noise floor at the CI size wider than the smallest drop the gate claims to block, and the report does not say so |
| N5 | M | `critical` behaviours averaged in with everything else instead of fail-on-any |
| N6 | N | Single rep per case on a non-deterministic SUT |
| N7 | H | No written override path; re-running until green is the practice |
| N8 | N | Stored baseline older than the last model, judge or harness change |

## Pipeline (`pipeline.md`)

| ID | Sev | Check |
|---|---|---|
| P1 | N | The runner, grader and gate have no deterministic tests (T0) |
| P2 | H | No path filter: every PR spends tokens |
| P3 | H | No concurrency cancel, no job timeout, or no per-case timeout |
| P4 | N | Response cache used in a gated comparison, a noise measurement or the baseline |
| P5 | H | No cost cap, or spend estimated rather than read from usage |
| P6 | H | Report lacks models, reps, suite version, baseline date, or per-case moves |
| P7 | N | No scheduled full run: provider drift and smoke-set blind spots go unseen |
| P8 | H | Provider or model sweeps run on PRs instead of on a schedule (`pipeline.md` §1) |

## Security (`pipeline.md` §3)

Each row applies to both forges; the examples name what to look for.

| ID | Sev | Check |
|---|---|---|
| X1 | M | A pipeline triggered by an untrusted MR or PR runs its code with secrets available (GitHub: `pull_request_target`, `workflow_run` or `issue_comment` checking out the PR head; GitLab: a fork MR pipeline run in the parent project without maintainer review) |
| X2 | M | An eval that holds secrets runs automatically on fork contributions (GitHub: no same-repo check and no approval label, or a label not revoked on push; GitLab: the key job has no `$CI_MERGE_REQUEST_SOURCE_PROJECT_ID == $CI_PROJECT_ID` rule) |
| X3 | M | An agent under test can run commands outside a sandbox, or on a reused runner (GitHub: a reused self-hosted runner; GitLab: a shared runner that also runs protected deploy jobs) |
| X4 | N | The CI token can write where the job does not need it (GitHub: `GITHUB_TOKEN` write permissions on jobs that do not comment; GitLab: a broad `CI_JOB_TOKEN` allowlist, or the note token defined for every job) |
| X5 | N | Third-party code not pinned (GitHub: actions not pinned to a commit SHA; GitLab: images not pinned by digest, `include:` not pinned to a SHA `ref:`) |
| X6 | N | Untrusted PR or MR text interpolated into a script (GitHub: `${{ github.event.pull_request.title }}` or the branch name in `run:`; GitLab: unquoted `$CI_MERGE_REQUEST_TITLE` or `$CI_COMMIT_REF_NAME` in `script`) |

## Output

Report observations with evidence (file, line, case id), most severe first. Say when an area is fine; do not invent concerns `[R4]`. Offer the fix for small items.

```
VERDICT: SOUND | GAPS | UNSOUND
- <ID> (<M|N|H>) <file:line or case id>: <what was observed> — <exact fix>
Measured: noise floor ±x pp at n cases × R reps (or: not measured)
```
