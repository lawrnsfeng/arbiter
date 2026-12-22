# The pipeline: tiers, triggers, cost and security

Source keys `[Rn]` resolve in `research/research-ci-evals.md` §5. Evidence tags as in `suite.md`. Templates: `templates/github/eval-ci.yml` (GitHub Actions) and `templates/gitlab/eval-ci.gitlab-ci.yml` (GitLab CI).

## 1. Tiers

| Tier | Trigger | Runs | Blocks? | Budget | Evidence |
|---|---|---|---|---|---|
| T0 checks | every push and PR/MR | unit tests, lint, workflow lint, the harness and grader on recorded (`replay.md`) or fake model output, `gate.py` on fixture files | yes | free | [Observed: all five projects] |
| T1 smoke | PRs/MRs that change the SUT (path filter), same-repository only, or after a maintainer's approval | `smoke` set × 2-3 reps, compared with the baseline | report only; blocks on `gates.md` §4 only with `--block` and a measured noise file | minutes and a fixed $ cap | [Observed: goose, OpenHands] |
| T2 nightly | schedule on the default branch | full `regression` set, plus `capability` report-only; refreshes the stored baseline | no: opens an issue on a confident drop | hours | [Observed: goose nightly conformance] |
| T3 release | tag or manual | held-out set and external benchmarks; scores appended to the project's benchmark record | sign-off | expensive, rare | [Observed: Aider benchmarks run by hand, results by PR] |

- **T0 is the foundation.** Most eval failures are harness bugs `[R4]`; test the runner, the grader and the gate with no model call, deterministically, on every change. [Observed: Inspect `mockllm`, goose cassettes, OpenHands mock server, Aider mocks]
- **Deterministic live assertions.** A real-model check asserts something exact: the model echoes a random token the test generated, runs an exact command, or calls a tool matching a regex. No judge, no threshold. [Observed: goose random tokens and tool-use regex, OpenHands exact command and reply-token assertions]
- **Provider and model sweeps stay off PRs.** Run them on a schedule and open an issue or a fix PR when they fail: "deliberately NOT a PR gate … a failure here usually means a provider or model regressed" (goose). The same model name drifts between snapshots `[R11]`. [Observed: goose nightly]
- **Path filters**: run T1 only when something that changes behaviour changes: prompts, agent briefs, model settings, the SUT's code, the cases, the grader `[R5][R6]`. Changes to docs only do not spend tokens. [Observed: goose paths filter, promptfoo-action]
- **Smoke ≠ regression.** The smoke set is chosen for coverage and speed; the nightly full run catches what it misses and catches provider-side drift with no code change at all. [Design choice]
- Automated evals suit "CI/CD, running on each agent change and model upgrade" `[R2]`. A model upgrade is a change: run T2 on it before it ships. [Guidance: R2]

## 2. Job settings

- **Cancel stale runs.** GitHub: `concurrency` keyed on the PR, with `cancel-in-progress: true`. GitLab: `interruptible: true` on eval jobs, with "Auto-cancel redundant pipelines" on. A new push cancels the stale eval instead of paying for it. [Observed: Inspect `cancel-in-progress`]
- **Timeouts**: `timeout-minutes` (GitHub) or `timeout:` (GitLab) on every job, plus a per-case wall-clock ceiling inside the runner; a hung case is an `error` row, never a fail `[R4]`. [Guidance: R4]
- Retries with jittered backoff on 429/5xx inside the runner, attempt count recorded per row; never re-run a failed *case* until it passes `[R4]`. [Guidance: R4]
- **Cost cap per run**, enforced by the runner (stop and report `error` rows), and spend reported from the API's `usage` fields, not estimated `[R4]`. Cheap default models for live checks. [Observed: OpenHands cheap default model, Inspect $5-per-model default]
- **Response caching**: a cache keyed on (model, prompt, settings) saves money on unchanged inputs `[R5][R6]`, but a cached answer is a single frozen sample. Never cache in a noise measurement, a nightly baseline, or a gate whose verdict depends on variance; caching the *unchanged* arm of a paired comparison hides drift. Cache only fixture recordings for T0. [Design choice]
- Artifacts: the results files, per-case trajectories, and the gate's markdown report, kept for at least as long as the PR is open (GitHub `retention-days`, GitLab `expire_in`). [Observed: OpenHands keeps the last 3 runs' artifacts]
- **Report**: write the gate's markdown to the job summary (GitHub `$GITHUB_STEP_SUMMARY`) or post it as an MR note (GitLab `glab mr note`); post or update one PR comment with the gate's report. Exit code is the gate's exit code. promptfoo-action evaluates only the current checkout; it does not run separate base and head evaluations [R17], so a before/after table needs both arms or a stored baseline (`gates.md` §6). [Observed: OpenHands summary and PR comment]

## 3. Security: an eval job holds an API key and runs model-chosen actions

### 3.1 GitHub Actions

- **Never run an eval that holds secrets on code from a fork.** `pull_request` from a fork gets a read-only token and no secrets, by design `[R8]`. Do not work around it with `pull_request_target` plus a checkout of the PR head: that runs attacker-controlled code (a Makefile, a test, a dependency, a config file) with your secrets and a write token, a "pwn request" `[R7][R8]`. [Observed: OpenHands skips fork PRs "so secrets are never exposed to untrusted code"]
- **Same-repository PRs only** for automatic runs (`github.event.pull_request.head.repo.full_name == github.repository`); fork PRs run after a maintainer applies a label, through an environment with required reviewers, so a human approves each use of the secret `[R7]`. [Observed: goose, OpenHands]
- **The approval label is revoked on every new commit**, so a fork cannot push new code after approval: a `pull_request: types: [synchronize]` job removes it. [Observed: Inspect `build.yml`]
- **Least-privilege token**: default `permissions: contents: read`; grant `pull-requests: write` only to the job that comments; `persist-credentials: false` on checkout `[R7]`. [Observed: Inspect, OpenHands, goose separate write job]
- **Pin third-party actions to a full commit SHA**, and lint the workflows (actionlint, zizmor) in T0 `[R7]`. [Observed: Inspect zizmor plus `lint_workflows.py`, goose]
- **Secrets in step-level `env`**, one secret per value, never structured data; mask derived values `[R7]`. [Observed: OpenHands key only in the step env]
- **Untrusted PR text** (title, body, branch name) reaches scripts only through an intermediate environment variable, never interpolated into a `run:` line `[R7]`. [Guidance: R7]
- **An agent under test that can run commands is untrusted execution.** Run it in a sandbox with no credentials and no network except the model API; never on a self-hosted runner that is reused or can reach internal hosts `[R7][R8]`. A prompt is not a sandbox. [Observed: Aider refuses to benchmark outside Docker]
- **Treat a `workflow_run` artifact from a PR run as untrusted data** `[R8]`. [Guidance: R8]

### 3.2 GitLab CI

Each GitHub rule above, mapped:

- **Fork MRs**: a fork MR's pipeline runs in the fork, with the fork's settings and variables and none of the parent's secrets. It runs in the parent project only when a parent-project member starts it from the MR's Pipelines tab, accepting GitLab's warning; that member reviews the diff first. This replaces the GitHub approval label, and each new push needs a new maintainer run, so approval is revoked on every commit by construction. The smoke job also requires `$CI_MERGE_REQUEST_SOURCE_PROJECT_ID == $CI_PROJECT_ID`, so a parent-run fork pipeline never spends the key automatically. [Observed: Inspect approval label revoked per commit, mapped]
- **Protected and masked variables**: `MODEL_API_KEY` is masked (hidden in logs) and protected. A protected variable reaches an MR pipeline only when both source and target branches are protected, the starter can push to the target, both branches are in the same project, and the project allows MR pipelines to access protected variables. Use it only inside `script`, never echoed. [Guidance: R7, mapped]
- **`CI_JOB_TOKEN` scope**: restrict its allowlist to the projects the job must reach; it is not a substitute for the note token. The MR note uses a project access token (`GITLAB_NOTE_TOKEN`, Reporter role, `api` scope), defined only in the job that posts it. [Observed: goose separate write job, mapped]
- **Pin images and includes**: images by digest (`python:3.13-slim@sha256:…`), `include:` entries by a commit SHA `ref:`. Lint the file in T0 with `glab ci lint`. [Observed: Inspect and goose SHA pinning, mapped]
- **Untrusted MR text**: `$CI_MERGE_REQUEST_TITLE`, `$CI_MERGE_REQUEST_DESCRIPTION` and `$CI_COMMIT_REF_NAME` are attacker-controlled on MRs. Never interpolate them into a `script` line unquoted; pass them through a quoted variable (`"$CI_MERGE_REQUEST_TITLE"`) to programs as data. [Guidance: R7, mapped]
- **Runners**: model-written code runs in a container on a runner that is not shared with protected deploy jobs; use protected runners for jobs that hold the key. [Observed: Aider Docker, mapped]

## 4. Reporting

Every compared run reports, in this order:
1. Verdict (PASS, FAIL, NO VERDICT) and the check that decided it, with `Gate (report only)` when not blocking. [Design choice]
2. Baseline and candidate score on the shared cases, the paired difference with its 95% CI, and the noise floor. [Guidance: R1]
3. Infra errors, truncations and refusals, as counts. [Guidance: R4]
4. The cases whose grades moved, worst first, each linked to its trajectory. [Observed: goose `harbor compare`]
5. Models (SUT and judge), reps, suite version, baseline commit and date, spend. [Observed: Aider, Inspect report schema]

Where it goes: the job summary and one updated PR comment (GitHub), or an MR note (GitLab). Scores without models, reps and suite version are not comparable later. Keep every compared score file (or its summary) where the project keeps its benchmark history. [Observed: Aider leaderboard YAML via PR, Inspect `report_config.yaml`]
