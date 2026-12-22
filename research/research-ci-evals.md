# Continuous evaluation in CI: what established projects do, and what the guidance says

Date: 2026-12-21, reworked 2026-12-22. Keys: `[Rn]` (§5). Ledger: E-27. Issue: #33. Skill: `skills/ci-eval/`. Agents: `ci-eval-designer`, `ci-eval-auditor`.

How should a repository whose behaviour comes from a model, a prompt or an agent brief run evaluations in CI? Two sources of evidence: what five established projects actually do, read from their workflow and harness files, and published guidance. Every practice in §3 is tagged with its evidence: **Observed** (named repos do it, with file paths), **Guidance** (a source recommends it, but none of the five repos does it), or **Design choice** (no source).

**Main finding:** none of the five projects blocks a PR on an eval *score*. They test the eval machinery deterministically on every PR; run a small number of real-model checks with exact, deterministic assertions; keep model- and provider-sensitive sweeps off PRs; and track scores over time in committed files. Statistical PR gating (confidence intervals, paired comparison against a baseline) is recommended by the guidance and appears in practice only in small personal projects seen at search-snippet level [R18]. The `ci-eval` skill therefore keeps its gate report-only by default.

## 1. How researched

| Kind | What was read | Read |
|---|---|---|
| Repositories | Inspect Evals [R13], goose [R14], OpenHands [R15] (now the "Agent Canvas" UI; no benchmark harness at this commit), Aider [R16], promptfoo-action [R17] | workflows, harness code and contributor docs; key quotes re-checked by hand |
| Guidance | [R1] [R2] [R3] [R4] [R5] [R6] [R7] [R8] | full pages |
| Papers | [R9] [R10] [R11] [R12] | abstract or search-result level only (arxiv.org could not be fetched from the research session) |
| Search results only | small eval-gate projects [R18]; a second-hand summary of Hamel Husain's judge practice [R19]; the paper that attributes the Chromium "76%" figure [R20] | snippets from web search, pages not opened |
| Not read | listed under "Found but not read" at the end | their hosts or repos could not be reached; nothing below depends on them |

## 2. What the five projects do

| | Every PR, no model | Real model in CI | Score gate | Results over time |
|---|---|---|---|---|
| **Inspect Evals** | lint, changelog, lockfiles, custom eval linter; tests use `mockllm/model` ("Tests must be deterministic and must not reach the network", `AGENTS.md:41`); every eval needs an E2E test on the mock model (`AUTOMATED_CHECKS.md:62`) | heavy tests in a separate repo, dispatched by label; real-model eval runs are manual; autonomous runs with no given budget stay "under $5 USD per model" (`EVALUATION_CHECKLIST.md:55`) | none in CI; a report with reference results, delta and stderr is required for new evals (`EVALUATION_CHECKLIST.md:96-101`) | `report_config.yaml` per eval; task versions `N-X`, where N bumps when results stop being comparable (`TASK_VERSIONING.md:13-20`) |
| **goose** | `cargo test` with recorded provider calls replayed from cassettes (`testprovider.rs` `new_recording` / `new_replaying`) | "Live Provider Tests" on same-repo PRs to main, skipped for fork and Dependabot PRs (`pr-smoke-test.yml:21-22`) and for docs-only changes | none; checks are deterministic (random tokens, tool-use regex); known-flaky models tagged and allowed to fail (`test_providers_lib.ts:59`) | nightly model conformance sweep, "deliberately NOT a PR gate … a failure here usually means a provider or model regressed" (`model-toolcall-conformance.yml:4-6`); `evals/harbor compare <job_a> <job_b>` compares runs task by task |
| **OpenHands** | Playwright E2E against a scripted mock LLM server, `retries: 0` | `live-e2e` only on push to main or manual dispatch; fork PRs skipped "so secrets are never exposed to untrusted code" (`ci.yml:176`); key only in the step `env`; cheap model by default | none; exact command and reply-token assertions; one CI retry, because "LLM behavior is not perfectly deterministic even at temperature 0" (`.agents/skills/e2e-testing/references/guide.md:11`) | summary, PR comment on manual runs, last 3 runs' artifacts kept |
| **Aider** | pytest with mocked model calls (`MagicMock`, patched `send`) | none: benchmarks run by hand | none | results committed as leaderboard YAML, new results arrive by PR; each run records the commit hash with `-dirty` (`benchmark.py:220-222`); per-case result files allow resume; `--replay` re-scores recorded responses with no model call |
| **promptfoo-action** | n/a (it is the action) | runs on PRs that change prompts, configs or files they reference (`src/main.ts:483-529`) | absolute pass-rate threshold (`fail-on-threshold`) plus a per-test `repeat` / `repeat-min-pass`; "evaluates only the current checkout; it does not run separate base and head evaluations" (README:27-28) | no history; a response cache with a 1-day CI TTL |

Security, as observed:
- **Commit-SHA pinning of every action, enforced by a linter:** Inspect (zizmor plus `lint_workflows.py`) and goose. OpenHands pins by tag.
- **Fork PRs never reach secrets:** goose and OpenHands skip the job. Inspect runs fork PRs only after a maintainer applies an approval label, which is **auto-revoked on every new commit** (`build.yml:9-15`), and its privileged workflow "never checks out or executes PR code".
- **Credentials:** `persist-credentials: false` (Inspect); secrets scoped to the step (OpenHands); a cloud role instead of a raw API key (Inspect).
- **Running model-written code only in a container:** Aider refuses to benchmark outside Docker, because "benchmarking runs unvetted code from GPT" (`benchmark.py:251-253`).

## 3. Condensed best practices

### A. The eval machinery is tested deterministically, on every change
1. **Unit-test the harness, graders and metrics with a fake or scripted model**, with no network. **Observed:** all five (Inspect `mockllm`, goose cassettes, OpenHands mock server, Aider mocks).
2. **Record and replay real model traffic** so that full-pipeline tests run offline and cheaply. **Observed:** goose cassettes keyed by an input hash; Aider `--replay`.
3. **A gold solver or oracle run** (reference answers must score near 100%) and a **null run** (an empty answer must fail), to prove the scoring wiring. **Observed:** Inspect, "Include a simple gold solver to validate plumbing and scoring logic" (`BEST_PRACTICES.md:384`). **Guidance:** [R4] §2.
4. **A change to a scorer must be proven against both sides:** the new tests fail when the change is reverted. **Observed:** Inspect (`EVALUATION_CHECKLIST.md:242-250`).

### B. Real-model runs
5. **Keep them few, cheap and as deterministic as possible:** exact commands, reply tokens, random tokens the model must echo, regex on tool use. **Observed:** goose, OpenHands.
6. **Keep provider- and model-sensitive sweeps off PRs.** Run them on a schedule, and open an issue or a fix PR when they fail. **Observed:** goose nightly conformance and new-model check. **Guidance:** the same model name drifts between snapshots (GPT-4 prime identification went from 84% to 51% between the March and June 2023 versions) [R11].
7. **Real-model checks on PRs are for same-repo PRs only**; forks wait for a maintainer. **Observed:** goose, OpenHands, Inspect.
8. **Retries:** at most one, and documented. A re-run that turns green must not count as a pass by default. **Observed:** OpenHands keeps one retry for live runs and zero for mocks; goose has no retries and an explicit allowed-to-fail list. **Guidance:** in Chromium's CI, ignoring flaky-test failures would have missed many true regressions; flaky tests revealed more than a third of all regression faults [R12].

### C. Cases and comparability
9. **Pin everything a score depends on:** dataset revisions, container tags (never `:latest`), seeds for shuffles. **Observed:** Inspect (runtime-enforced `revision=`, ADR-0004, seeded shuffles).
10. **Version the eval so that scores are only compared when comparable.** Bump the version when cases, grader or judge change. **Observed:** Inspect `N-X`. **Guidance:** scores across a grader change are not comparable [R4].
11. **Hide the answers from the system under test.** **Observed:** Aider excludes tests and reference solutions from the model's view, and restores the original tests before grading. **Guidance:** [R4] §2.
12. **Start from real failures, and include should-not and clean cases.** **Guidance:** "20-50 simple tasks drawn from real failures is a great start"; "one-sided evals create one-sided optimization" [R2].
13. **Keep a held-out set that nobody tunes on.** **Guidance:** [R4] (splits drawn at random, never by baseline score).

### D. Graders and judges
14. **Grade with deterministic checks or execution first** (unit tests, end state, exact match), and use a judge only where needed. **Observed:** Aider (unit tests), goose, OpenHands. **Guidance:** [R2] [R3].
15. **A grader failure is "unscored", never a zero for the model.** Retry only the grader, holding the model's output fixed. **Observed:** Inspect, `Score.unscored()` (`EVALUATION_CHECKLIST.md:169`). **Guidance:** keep infra failures out of the pass rate [R4].
16. **Calibrate a judge against oracle labels before comparing systems with it.** Error bars "won't catch this gap because they only reflect sampling noise, not judge miscalibration"; "start with 50-100 oracle labels" (Inspect `BEST_PRACTICES.md:149-156`). **Guidance:** about 90% agreement on clear cases [R4]; GPT-4 judges reach over 80% agreement with humans, about the human-human level, with position, verbosity and self-enhancement biases [R9]; criteria drift as graders look at outputs, so expect to revise the rubric [R10].
17. **Pin the judge model and its prompt; a change to the default judge is a version bump.** **Observed:** Inspect (`EVALUATION_CHECKLIST.md:142`). **Guidance:** [R3] [R4].
18. **Delimit untrusted output in judge prompts and read verdicts from a structured field.** **Observed:** Inspect. **Guidance:** [R4].

### E. Variance and gating
19. **Report every score with its standard error.** Cluster on the case; compare two systems with paired per-case differences; resample several answers per case to cut noise. **Guidance:** [R1] (clustered SEs can be "over three times as large as naive standard errors"). **Observed:** Inspect reports `Stderr` next to the reference result.
20. **Know the noise before acting on a difference.** The 95% half-width of a pass rate is roughly `1/sqrt(n·R)`: 25 cases × 2 reps ≈ ±14 points [R4].
21. **pass@k vs pass^k:** at 75% per trial, pass^3 ≈ 42%. Customer-facing or irreversible behaviour needs pass^k [R2]. **Observed:** promptfoo-action `repeat-min-pass`.
22. **Gating on a score:** the guidance supports a paired-CI gate [R1] [R4], but **none of the five projects gates PRs on scores**. promptfoo-action offers an absolute threshold with no interval. **Design choice:** gate only after the noise is measured, and keep the gate report-only before that.

### F. Results over time
23. **Every result records its provenance:** commit (with a dirty flag), models, judge, eval version, cost and tokens, and per-case outcomes. **Observed:** Aider, Inspect report schema, goose harbor.
24. **Committed history plus a task-by-task comparison tool.** **Observed:** Aider leaderboard YAML via PR; goose `compare`; Inspect `report_config.yaml`.
25. **Resume per case and keep per-case result files.** **Observed:** Aider.

### G. Security
26. **Pin every action to a full commit SHA, and lint workflows** (actionlint, zizmor). **Observed:** Inspect, goose. **Guidance:** [R7].
27. **Never give secrets to fork code.** No `pull_request_target` or `workflow_run` with a checkout of PR code. Forks run only after review, with the approval revoked on each new commit. **Observed:** Inspect, goose, OpenHands. **Guidance:** [R7] [R8].
28. **Least privilege:** read-only default token, write only in the job that comments or opens a PR, `persist-credentials: false`, secrets in step-level env, and a cloud role where possible. **Observed:** Inspect, OpenHands, goose (a separate write job).
29. **Model-written code runs only in a container or sandbox with no credentials.** **Observed:** Aider (Docker required), Inspect (sandbox privilege lint).

### H. Cost
30. **Cheap default models for live checks, per-run cost caps, path filters, cancel stale runs.** **Observed:** OpenHands (cheap default model, skips artifact-only commits); goose (paths filter, `SKIP_PROVIDERS`); promptfoo documents path-triggered PR runs and caching [R5] [R6]; Inspect ($5-per-model default for autonomous runs, `cancel-in-progress`). Response caching saves cost on unchanged inputs (promptfoo-action), but freezes one sample per input. **Design choice:** never cache inside a noise measurement or a gated comparison.

## 4. Arbiter as the worked audit example

A reading of arbiter against these practices on 2026-12-21, from the repository and its score files only. The skill's audit mode should reproduce it on arbiter; the skill's own worked example is the `skills/ci-eval/examples/tiny-llm-app/` fixture.

| Practice | arbiter today |
|---|---|
| A1 fake model | yes: the `fake` harness, used in tests |
| A1-A4 in CI | **no CI at all**: `make check` runs only by hand |
| A2 record/replay | no |
| B6 off-PR sweeps | benchmarks run by hand |
| C9 pinning | the Martian golden set is pinned (`SOURCE.json`) |
| C10 eval versioning | no; score files mix briefs, models and judges across rounds |
| C13 held-out | no (ledger E-01, roadmap P0.3) |
| D15 unscored | partly: runs exiting 2-5 are recorded as errors, not findings |
| D16 judge calibration | no (Martian: one LLM judge, E-02) |
| E19-20 noise | **not measured** (ledger E-11) |
| F23 provenance | partly: models, decompose and judge are recorded; commit hash, dirty flag and cost are not |
| G29 sandbox | proof-agent commands are sandboxed, but its host bash is limited only by its prompt (A-04, roadmap I2) |

## 5. Sources

| Key | Source | Read |
|---|---|---|
| R1 | Anthropic, *A statistical approach to model evaluations*, 2024-11-19, https://www.anthropic.com/research/statistical-approach-to-model-evals | full |
| R2 | Anthropic, *Demystifying evals for AI agents*, 2026-01-09, https://www.anthropic.com/research/demystifying-evals-for-ai-agents | full |
| R3 | Anthropic docs, *Create strong empirical evaluations*, https://platform.claude.com/docs/en/test-and-evaluate/develop-tests | full |
| R4 | Anthropic, eval health checklist (`shared/evals/eval-audit.md` in the claude-api skill bundled with Claude Code 2.1.353) | full |
| R5 | promptfoo, CI/CD integration, https://github.com/promptfoo/promptfoo/blob/main/site/docs/integrations/ci-cd.md | full |
| R6 | promptfoo, GitHub Action guide, https://github.com/promptfoo/promptfoo/blob/main/site/docs/integrations/github-action.md (its "before vs. after" wording disagrees with the action's own README) | full |
| R7 | GitHub Docs, *Secure use reference*, https://github.com/github/docs/blob/main/content/actions/reference/security/secure-use.md | full |
| R8 | GitHub Docs, *Securely using pull_request_target*, https://github.com/github/docs/blob/main/content/actions/reference/security/securely-using-pull_request_target.md | full |
| R9 | Zheng et al., *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena*, NeurIPS 2023, https://arxiv.org/abs/2306.05685 | search-result level |
| R10 | Shankar et al., *Who Validates the Validators?*, UIST 2024, https://arxiv.org/abs/2404.12272 | search-result level |
| R11 | Chen, Zaharia, Zou, *How Is ChatGPT's Behavior Changing over Time?*, 2023, https://arxiv.org/abs/2307.09009 | search-result level |
| R12 | Haben et al., *The Importance of Discerning Flaky from Fault-triggering Test Failures: A Case Study on the Chromium CI*, 2023, https://arxiv.org/abs/2302.10594 | search-result level; the "76% missed" figure is attributed to it by [R20] and was not confirmed in this text |
| R13 | Inspect Evals (UK AISI, Arcadia Impact, Vector Institute), https://github.com/UKGovernmentBEIS/inspect_evals at commit 4a585c76ec67397e99b6331ef4aad1dd2060bb74 | workflows, AGENTS.md, CONTRIBUTING.md, BEST_PRACTICES.md, EVALUATION_CHECKLIST.md, AUTOMATED_CHECKS.md, TASK_VERSIONING.md |
| R14 | goose (Block), https://github.com/block/goose at commit d7dcf763dfddd8e2fe123320fcee593c555406e6 | workflows, `ui/desktop/tests/integration/`, `crates/goose/src/providers/testprovider.rs`, `evals/harbor` |
| R15 | OpenHands, https://github.com/OpenHands/OpenHands at commit e0e833d08c8694f62eed11fe80cf8715852c5023 | `.github/workflows/ci.yml`, `mock-llm-e2e.yml`, Playwright configs, `.agents/skills/e2e-testing/references/guide.md` |
| R16 | Aider, https://github.com/Aider-AI/aider at commit 5dc9490bb35f9729ef2c95d00a19ccd30c26339c | `benchmark/` (README, `benchmark.py`), workflows, `tests/basic/` |
| R17 | promptfoo GitHub Action, https://github.com/promptfoo/promptfoo-action at commit af178aa040ba3c103805f5a9db61019c5f66a9d4 | `action.yml`, `src/main.ts`, `src/utils/`, README |
| R18 | Small eval-gate projects: https://github.com/Yashkumarverma623/AgentGate (paired bootstrap against a committed baseline), https://github.com/modelstill/modelstill (release gate with confidence intervals), https://github.com/thexicianali/agent-eval-gate, https://github.com/mai-matsubara/analytics-agent-evals, https://github.com/paraskoli/agent-evaluation-framework, https://github.com/jesusrafael9/llm-evals-ci | search snippets only, repos not opened |
| R19 | *Building eval systems that improve your AI product* (Hamel Husain and Shreya Shankar, Lenny's Newsletter), https://www.lennysnewsletter.com/p/building-eval-systems-that-improve-your-ai-product | search snippets only (second-hand, partly paywalled) |
| R20 | The 2024 follow-up that attributes the Chromium "76%" figure to Haben et al., https://arxiv.org/abs/2401.15788 | search snippet only |

**Found but not read** (hosts or repos unreachable from the research session, or not opened): Hamel Husain, *Your AI product needs evals* and *Creating an LLM-as-a-judge* (hamel.dev); Eugene Yan, *Evaluating the effectiveness of LLM-evaluators* (eugeneyan.com); Evan Miller, *Adding Error Bars to Evals*, https://arxiv.org/abs/2411.00640 (the paper behind R1); GitHub Security Lab, *Preventing pwn requests* (summarised by R8); Braintrust, *How to build an LLM eval pipeline in GitHub Actions*; OpenRouter, *How to gate pull requests on LLM evals in CI*; `braintrustdata/eval-action` (access denied); `ArcadiaImpact/inspect-evals-actions` (Inspect's external CI repo, not inspected). The pages in the original request (Arize EvalOps glossary, a dev.to CI guide, Claude Academy *Continuous evals in CI*, motiontic, testmuai, a Medium post) were not read either; nothing in this issue rests on them.

**arbiter's own records** cited inline: ledger E-01, E-02, E-11, A-04, T-75 (`docs/decisions.md`); roadmap P0.3, I2, I8 (`docs/roadmap.md`); `eval/martian/golden/SOURCE.json`.
