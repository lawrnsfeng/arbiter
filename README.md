# arbiter

Autonomous, evidence-gated code review for Python, Go, Rust and TypeScript. A deterministic Python pipeline
(`arbiter run`) splits `base...HEAD` into small units and runs one-job LLM agents on each: correctness, edge cases,
errors, security, concurrency, contracts, supply chain, performance, ops, a11y, idiom, design and docs. A disprove
panel votes on every candidate. Functional findings must be proven in a bubblewrap sandbox (repro test, snippet,
race detector, ...) before they can block. It never asks questions and ends with a verdict and an exit code.

**Current scores:** see [Accuracy](#accuracy) below. Full results are in [docs/benchmarks.md](docs/benchmarks.md), and the score files in [eval/scores/](eval/scores/).

## Material

Documentation:
- [docs/decisions.md](docs/decisions.md): every idea and concern raised, adopted, behind a switch, proposed, deferred or dropped, with the evidence
- [docs/methodology.md](docs/methodology.md): design, the evidence behind each decision, decision log, deviations from the plan, limitations
- [docs/sources.md](docs/sources.md): papers, benchmarks and documents used, and what each changed
- [docs/benchmarks.md](docs/benchmarks.md): datasets, ground truth, scoring, full results, threats to validity
- [docs/roadmap.md](docs/roadmap.md): Python-first improvement plan, next datasets, path to an independent agent
- [CHANGELOG.md](CHANGELOG.md): every release, with the approach tried and the evidence behind it

Research (byte-identical copies from the 2026-11-21 research session; each file has its own source table with URLs):
- [research/research-axes.md](research/research-axes.md): review-axis taxonomy, agent grouping, priority
- [research/research-decompose-verify.md](research/research-decompose-verify.md): unit sizing, per-language command cookbook, evidence ladder, sandbox rules
- [research/research-security.md](research/research-security.md): security review method, per-language checklists, supply chain, LLM vulnerability-detection accuracy
- [research/research-ai-review-systems.md](research/research-ai-review-systems.md): how current AI review systems work, published benchmarks, precision techniques
- [research/prior-mint-review-research.md](research/prior-mint-review-research.md): OCR, mattpocock, Google eng-practices, pstack code judo
- [research/review-python.md](research/review-python.md), [research/review-go.md](research/review-go.md), [research/review-rust.md](research/review-rust.md), [research/review-typescript.md](research/review-typescript.md): per-language canon, tool layer, idioms, patterns, smells, severity

Later research:
- [research/research-decompose-hierarchical.md](research/research-decompose-hierarchical.md) (2026-11-23): hierarchical, syntax-aware review units, shared context, cross-unit merge, and the A/B plan behind `--decompose`
- [research/research-accuracy-techniques.md](research/research-accuracy-techniques.md) (2026-11-23): other accuracy techniques (voting, cascades, SAST triage, co-change context…), ranked for cheap models
- [research/research-learned-rules.md](research/research-learned-rules.md) (2026-11-23): learning review rules from past PRs/MRs, suppression, rule mining, risks, phased plan
- [research/research-code-quality-platforms.md](research/research-code-quality-platforms.md) (2026-11-23): Codacy, SonarQube, Qlty, DeepSource, Semgrep Pro, Snyk, CodeQL: what to leverage
- [research/research-e2e-best-practices.md](research/research-e2e-best-practices.md) (2026-11-25): e2e suite design and adequacy judging, synthesised from `research-e2e-{design,adequacy,unhappy,current,prior-art}.md`
- [research/research-leader-approaches.md](research/research-leader-approaches.md) (2026-11-24): Augment, Qodo 2.0, cubic, alibaba OpenCodeReview and AACR-Bench: what the leaders do that arbiter missed
- [research/research-report-ux.md](research/research-report-ux.md) (2026-11-26): the human-facing report design (layers, five markup components, UML-style diagrams, the eight reporting situations S1–S8, `report.json` schema, render stack, plan), synthesised from `research-report-{cognition,prior-art,render-stack,components,situations}.md` plus the [mock-ups](research/mockups/); how it was produced, with the prompts, is in [research-report-log.md](research/research-report-log.md)
- [research/refactorer-context.md](research/refactorer-context.md) (2026-11-26, draft): context for a refactorer specialist: how design and clean code are reviewed today, where a user rulebook plugs in, measured maintainability recall, open concerns; draft Fable prompt in [research/prompts/](research/prompts/)
- [research/rulebook-feasibility/README.md](research/rulebook-feasibility/README.md) (2026-11-26): can the owner's × / ✓ rulebook become scanners that miss nothing? Sample OOP rules run on 3,819 sentry files
- [rulebook/](rulebook/README.md): the owner's Python rulebook, R1–R90 (OOP, design patterns, maintainability), one folder per rule with clauses, × / ✓ examples, a stdlib-`ast` detector and/or model-scan instructions; `replay.py` curates it, `scan.py` runs every rule over code (`--diff REF` for changed code only)

Skills and agent prompts:
- [skills/arbiter-review/SKILL.md](skills/arbiter-review/SKILL.md): the core launcher
- [skills/arbiter-review/references/](skills/arbiter-review/references/): the shared material, listed in the table below
- Language skills, each with `references/` (canon, tools, idioms, design, severity, security, cookbook): [python-review](skills/python-review/), [go-review](skills/go-review/), [rust-review](skills/rust-review/), [ts-review](skills/ts-review/)
- [skills/e2e-design/](skills/e2e-design/) and [skills/e2e-judge/](skills/e2e-judge/): design a ground-truth e2e suite from requirements and their approved examples, judge it before the change exists (`--stage design`, which freezes the suite), then prove the change with one evidence record per obligation (`--stage evidence`, [evidence ladder](skills/e2e-judge/references/evidence.md)); [agents/](agents/) runs each as a subagent (`e2e-designer`, `e2e-judge`)
- [skills/python-refactor/](skills/python-refactor/SKILL.md) and the `refactorer` agent: apply the rulebook and perform the refactors, behaviour-preserving (tests green before and after, never commits); scope defaults to uncommitted changes, `--scope branch` or `all` on request. Review stays on behaviour: when a review's `report.json` has `refactor.needed` (clean-code findings on Python files), the review skills hand off to the refactorer
- [skills/plan-intent/](skills/plan-intent/SKILL.md): plan a change with the owner in the loop - an owner model that decides what the owner's leans already answer, a blast-radius scout before the first question, gated questions with an explain-deeper ladder, a veto deck, acceptance criteria as test paths (feature › rule › case), a blind plan judge and a visual plan report; [agents/](agents/) runs its parts (`intent-planner`, `impact-scout`, `plan-judge`)
- [skills/ci-eval/](skills/ci-eval/SKILL.md): design, build or audit continuous evaluation (CI evals) in any repository whose behaviour comes from a model, prompt or agent - every rule tagged Observed, Guidance or Design choice; case set from real failures with should-not and critical cases, a grader ladder with gold and null runs, record/replay for T0, a paired-CI gate that reports only until the noise is measured ([templates/gate.py](skills/ci-eval/templates/gate.py), stdlib, copyable), and fork-safe GitHub Actions or GitLab CI templates (`--forge github|gitlab`); worked example [examples/tiny-llm-app/](skills/ci-eval/examples/tiny-llm-app/); [agents/](agents/) runs each mode as a subagent (`ci-eval-designer`, `ci-eval-auditor`). Evidence: [research/research-ci-evals.md](research/research-ci-evals.md)
- [skills/visual-report/](skills/visual-report/SKILL.md): turn agent work (implementation report, PR recap, research answer, explainer, status page) into one offline HTML report with its own diagrams plus a GitHub-markdown twin; the agent writes a `*.vr.md` draft and `vr render` refuses to write while it has errors. The look is set in [DESIGN.md](skills/visual-report/DESIGN.md); needs Node 22+

| File | Contents |
|---|---|
| [agent-preamble.md](skills/arbiter-review/references/agent-preamble.md) | rules shared by every agent |
| [schema.md](skills/arbiter-review/references/schema.md) | the JSON output schemas |
| [axes.md](skills/arbiter-review/references/axes.md) | the review axes |
| [evidence.md](skills/arbiter-review/references/evidence.md) | the evidence ladder |
| [security-method.md](skills/arbiter-review/references/security-method.md) | the security review method |
| [exclusions.md](skills/arbiter-review/references/exclusions.md) | known false-positive patterns to exclude |
| [threat-model-template.md](skills/arbiter-review/references/threat-model-template.md) | the threat-model template |
| [agents/](skills/arbiter-review/references/agents/) | the 18 agent briefs |

Evaluation data:
- [eval/seeded/](eval/seeded/): 32 seeded cases. Each has `base/`, `change.patch` and the ground truth in `expected.json`.
- [eval/martian/golden/](eval/martian/golden/): the Martian golden comments for sentry, grafana and cal.com. [SOURCE.json](eval/martian/golden/SOURCE.json) pins the upstream commit and records the MIT licence.
- [eval/scores/](eval/scores/): the score file of every reported run.

## Install

```bash
make install          # `arbiter` on PATH (uv tool, editable) + skills linked into ~/.omp/agent/skills, agents into ~/.omp/agent/agents
make install-claude   # optional: also link the skills into ~/.claude/skills and the agents into ~/.claude/agents (Claude Code)
make check            # ruff, mypy and the unit tests (no network, no LLM)
make uninstall        # removes the tool and only the symlinks that point into this checkout
```

Skills: `arbiter-review` (core launcher), `python-review`, `go-review`, `rust-review`, `ts-review`, `python-refactor`, `e2e-design`, `e2e-judge`, `plan-intent`, `ci-eval`. Agents: `refactorer`, `e2e-designer`, `e2e-judge`, `intent-planner`, `impact-scout`, `plan-judge`, `ci-eval-designer`, `ci-eval-auditor`.

Claude Code can load the same skills and agents as a plugin instead of `make install-claude` (use one or the other, or each appears twice): `claude plugin marketplace add lawrnsfeng/arbiter`, then `claude plugin install arbiter@arbiter`. Plugin components are namespaced (`arbiter:e2e-judge`). The review skills still need the CLI from `make install`. From a checkout, `claude --plugin-dir .` loads it without installing.

## Run

```bash
arbiter run [--repo .] [--base REF] [--effort quick|standard|deep] \
  [--lang python,go,rust,typescript] [--harness omp|claude] [--model M] [--verify-model M] [--out RUN] [--jobs N] [--max-agents N] \
  [--decompose ocr|hier|hier-split] [--decide] [--finder-passes 1|2] [--state enforce|report|off] [--gates enforce|report] \
  [--issue N]...
```

Without `--out`, `RUN` is `$XDG_STATE_HOME/arbiter/runs/<repo>-<head>-<UTC stamp>` (default
`~/.local/state/arbiter/runs/…`), on disk rather than `/tmp`: the review's worktrees build there, and `/tmp` is often
RAM. Each review removes its worktrees when it ends; the JSON and reports stay.

The report is `RUN/report.md` (human) and `RUN/report.json` (machine). `report.md` opens with the verdict, the
tier counts and the next action, then lists the requirements (claims from commits, issues and specs, `R1…`, `[block]`
repo rules, `B1…`, and agreed decisions, `D1…`) with the findings that put each at risk. Findings follow by action
tier: must fix (proven blockers), should fix (fix or reply `decision: <why>`), verify (unproven; a human decides), then one line
of optional items and the pre-existing ones. Each finding folds its evidence and fix: the proof run, the minimal
fix the proof agent applied in the sandbox, and up to two GitHub suggestion patches. Two folds close the report:
every review axis with its counts per tier and whether an agent checked it, and the coverage. `report.json` adds
`tier` and `sarif_level` to each finding, plus `requirements` and `decision`.

Agreed decisions (T-49) come from the `## Decisions` sections of linked issues (issues named in commit messages or
the branch's open PR, plus each `--issue N`, or `ARBITER_ISSUES=12,34`) and of binding design documents: specs the
change edits or names, and accepted ADRs that name a changed file. Write one item per decision, e.g.
`- D1 (owner, 2026-12-01): … Rival rejected: …`. At standard and deep effort the SPEC agent checks the diff against
each decision (a violation blocks only with a proof) and against design documents under `specs/`, `docs/designs/`,
`rfcs/` or `adr/` that name a changed file (T-50); design drift is at most should-fix. Issues are read with `gh`: an
`--issue N` it cannot read stops the run (exit 2); an issue only referenced in a commit or the PR is skipped and noted
in the coverage. A referenced issue's Decisions count only when a repo owner, member or collaborator wrote it, since
anyone can open an issue; an issue you name with `--issue` always counts.

`--decide` (or `ARBITER_DECIDE=1`) adds one Opus call at the end of the run that links findings to requirements,
dismisses noise among non-blocking findings, flags must-fix findings it doubts and names up to three missed concerns
(unverified, never blocking). It is strict: once per run (a claim file in `RUN`), no retry, no tools, and omp's
`--max-cost` cap `ARBITER_DECIDE_MAX_USD` (default `1.00`, at most 5). Only an Opus model is accepted
(`ARBITER_DECIDE_MODEL`, default `anthropic/claude-opus-5-5`), and only through omp. Every omp call arbiter makes
loads `arbiter/omp-overlay.yml`, which turns omp's advisor off. The decide call may not dismiss a maintainability,
idiom, design or docs finding that cites a measured fact (`measure`) or a repo precedent (`precedent`): arbiter keeps
such a finding in place and counts the dismissal as `refused` in the coverage.

Every per-unit finder runs twice by default (in deep mode, every finder not already run three times), each pass
with its own file order, and the candidates are merged by location before the verifier ([benchmarks
§3.11](docs/benchmarks.md)). `--finder-passes 1` (or `ARBITER_FINDER_PASSES=1`) runs one pass. Over the agent
budget, the second pass is the last thing dropped, after deep mode's k.

The state step (`--state`, or `ARBITER_STATE`; default `enforce`) runs at every effort on changed Python code. For
each changed class or module, agent ST writes the implicit state machine down as JSON (variables with small string
domains, guarded actions, invariants quoted from a stated contract) and maps every changed branch to an action or
marks it stateless. A module none of whose functions writes module-level state (no `global` or `globals()`, no assignment to or
mutating call on a module-level name, `os.environ` included) is stateless without an agent call and takes no slot
under the target cap. The agents model at most `--state-max-targets` targets (`ARBITER_STATE_MAX_TARGETS`, default
20), those with the most static signs of state first (attribute writes, `global`/`nonlocal`, module-level writes,
branches and loops on a state-like name), then by churn; a target past the cap is `not modelled (cap N)` and makes the
step incomplete. arbiter enumerates every reachable state, renders the TLA+ (`RUN/state/<id>/`) and requires the
Rust checker everystate (installed into `~/.cache/arbiter/bin`) to agree; agent SJ then judges the model against the
code, with up to two repair rounds. An invariant break becomes a `logic` candidate that the verifiers and the proof agent
must replay before it can block. The project's pytest runs once more in the sandbox with a line tracer, and each
changed branch or modelled transition no test executes is a should-fix finding (`arbiter-state-coverage`). Under
`enforce`, a target that could not be modelled, checked and judged, or tests that could not run, withhold a passing
verdict (exit 5); `report` records the gap and keeps the verdict; `off` skips the step. The `State machines` section
of `report.md` and `RUN/state.json` list each target; the `state-check` skill and `state-judge` agent explain them.

A build, type or test gate that gave no result (its tool is not installed or not found, npx or python cannot start
it, or the sandbox is unavailable, including after a failed dependency fetch on HEAD) is listed as `no result` in
`gates.json` and the report. Under `--gates enforce` (or `ARBITER_GATES`; default `enforce`) it withholds a passing
verdict (exit 5); `report` keeps the verdict. Evals default to `report`.

`arbiter evolve tick [--project PATH] [--max-usd 10] [--root PATH]... [--check ROOT=CMD]... [mine flags]` turns
`arbiter evolve mine` findings into fixes. It mines in-process, then works through the decided findings, most calls
first, with clusters that share a target merged. A policy, visibility or brief finding gets its target located under
the roots (decide's target; else the file that emits the blocking message; for a brief, the agent definition that
holds at least half of the failing agents' role lines, plus the spawner a tools-less finder call picks from the
roots' file lists). One tools-less Opus `mine-fix` call writes the edits in a fresh worktree off `origin/master`;
they may touch only those files (brief files only gain lines; no symlinks), and a target holding a secret-like value
is never sent. One `mine-review` call reviews the redacted diff before the root's check runs it; the check must pass
and change no other path. The tick then commits only the edited paths, signed, pushes `mine/<fingerprint>` and opens
a PR in that root's GitHub `origin`. The commit's `git log --format=%G?` must print `G`, else the tick stops with
exit 3 and leaves no unsigned commit; with SSH signing that needs `gpg.ssh.allowedSignersFile` set, or git cannot
verify its own signature. Environment and recipe findings, and every failed step, file a `mine:<fingerprint>` issue in the
project instead; a fingerprint with an open PR or issue is skipped. Before each fix call the tick reserves the fix
and review caps (`ARBITER_MINE_FIX_MAX_USD` each) on top of the decide cap; a pair that would pass `--max-usd` is not
made and the finding is `capped`; the budget rounds down to the cent and each cap up. A git or gh failure ends only
its finding as `error`, with no issue filed, and the next tick retries it. Roots (each a git work tree), checks,
worktree dirs and the PR title prefix come from
`<project>/.arbiter/tick.toml` (`arbiter evolve tick --help` shows the template) or the flags. Per-finding states go
to `~/.cache/arbiter/evolve/mine/<project>/tick.json`, so a rerun redoes only capped, stopped or interrupted
findings; the report gains a `## Tick` section. It needs `--harness omp`, never merges or closes a PR, and never
writes to a main checkout.

`arbiter feedback accept|dismiss RUN ID... [--reason TEXT]` records your verdict on a run's findings (roadmap I5);
a dismissal needs a reason. Rows go to `$XDG_STATE_HOME/arbiter/feedback/<owner__repo>.jsonl` with the flagged code
cut from the reviewed commit; the last verdict per finding wins. In every later review of that repo, a finding that
repeats a dismissal (same file, same rule or axis, a similar claim, and a line within 20 of the dismissed one, or for
a blocking finding the same flagged line) is suppressed: it moves
to the report's `Suppressed by your past dismissals` section with the dismissal's reason and never counts toward
the verdict; a finding with a confirmed proof is never suppressed. `arbiter feedback list|rates` shows the store and
each agent's acted-on rate.

`arbiter rules mine [--max 5]` turns recurring accepted findings into candidate ast-grep rules (ledger T-79). It
counts one location once whatever agents or axes reported it, drops tool-emitted findings, groups locations with
similar claims, and asks the finder model for a rule plus a bad and a good snippet per group. A rule is kept only if
ast-grep (pinned, installed into `~/.cache/arbiter/bin`) shows it matching at least two accepted locations and none
of the good snippet or the dismissed findings' code; kept rules go to `$XDG_STATE_HOME/arbiter/rules/<owner__repo>/`.
Every review then scans the stored rules over base and head and lists, under `Rule candidates`, the matches on
changed lines only, so a pattern the repo already holds never fails a PR for its old matches. arbiter never adds a
rule to the reviewed repo: a human copies it. `arbiter rules list|show ID` prints them.

## Options

<!-- options:begin (arbiter options render) -->
Precedence: flag > environment > --preset > repo .arbiter.toml > your default preset > built-in default. Presets: balanced (built-in defaults), fast, thorough; arbiter preset list shows yours.

| Option | Flag | Env | Default | Values | Ledger | What |
|---|---|---|---|---|---|---|
| effort | `--effort` | `ARBITER_EFFORT` | `standard` | quick, standard, deep |  | review depth: finders, panel, proof rungs |
| decompose | `--decompose` | `ARBITER_DECOMPOSE` | `ocr` | ocr, hier, hier-split |  | how the diff is split into review units |
| harness | `--harness` | `ARBITER_HARNESS` | `omp` | omp, claude, fake, replay |  | agent harness |
| record_dir |  | `ARBITER_RECORD_DIR` | `""` |  | E-29 | record every agent reply here (key: role + prompt hash) |
| replay_dir |  | `ARBITER_REPLAY_DIR` | `""` |  | E-29 | replay recorded replies from here (harness replay) |
| model | `--model` | `ARBITER_MODEL` | `""` |  |  | finders, A0, SPEC (empty: omp role arbiter-finder, then smol, then Haiku) |
| verify_model | `--verify-model` | `ARBITER_VERIFY_MODEL` | `""` |  |  | verifier, proof agent, eval judge (empty: omp role arbiter-verify, then Sonnet) |
| blocked_models |  | `ARBITER_BLOCKED_MODELS` | `opus,fable` |  | M-04 | model-name parts refused (cost ceiling) |
| decide | `--decide` | `ARBITER_DECIDE` | `0` | 0, 1 |  | one capped Opus decision call at the end |
| decide_model |  | `ARBITER_DECIDE_MODEL` | `anthropic/claude-opus-5-5` |  |  | model of the decide call (Opus only) |
| decide_max_usd |  | `ARBITER_DECIDE_MAX_USD` | `1.00` |  |  | cost cap of the decide call, [0.01, 5] |
| mine_fix_max_usd |  | `ARBITER_MINE_FIX_MAX_USD` | `1` |  |  | cost cap of each evolve tick fix and review call, [0.01, 5] |
| finder_passes | `--finder-passes` | `ARBITER_FINDER_PASSES` | `2` | 1, 2 | T-03 | per-unit finder passes |
| state | `--state` | `ARBITER_STATE` | `enforce` | enforce, report, off |  | state-machine gate |
| state_max_targets | `--state-max-targets` | `ARBITER_STATE_MAX_TARGETS` | `20` |  | A-30 | state targets modelled by agents, likeliest stateful first; stateless modules do not count |
| gates | `--gates` | `ARBITER_GATES` | `enforce` | enforce, report | A-18 | gates with no result withhold a pass |
| jobs | `--jobs` | `ARBITER_JOBS` | `8` |  |  | agent calls at once |
| unit_budget |  | `ARBITER_UNIT_BUDGET` | `150` |  |  | churn per unit in hier modes |
| base_reads |  | `ARBITER_BASE_READS` | `0` | 0, 1 | T-19 | finders may read the base checkout |
| cochange |  | `ARBITER_COCHANGE` | `0` | 0, 1 | T-04 | co-change neighbour map |
| sast_candidates |  | `ARBITER_SAST_CANDIDATES` | `0` | 0, 1 | T-01 | unreported analyzer hits become verifier candidates |
| diffcov |  | `ARBITER_DIFFCOV` | `0` | 0, 1 | T-72 | changed lines no test runs |
| unslop |  | `ARBITER_UNSLOP` | `1` | 0, 1 | T-76 | unslop-anything UI detector on changed TS/JS |
| unslop_wiring |  | `ARBITER_UNSLOP_WIRING` | `0` | 0, 1 | T-76 | links, fields, handlers and ids the PR drops (unslop-anything) |
| uipbt | `--uipbt` | `ARBITER_UIPBT` | `0` | 0, 1 | T-77 | run e2e/bombadil UI specs on HEAD in the sandbox ([uipbt] serve, origin in .arbiter.toml) |
| preset | `--preset` | `ARBITER_PRESET` | `""` |  | A-29 | named preset; `none` disables presets |
| cache |  | `ARBITER_CACHE` | `~/.cache/arbiter` |  |  | tool cache; environment only |
| judge | `--judge` | `ARBITER_JUDGE` | `auto` | auto, sonnet |  | eval judge |
| clef_model |  | `ARBITER_CLEF_MODEL` | `clef` |  |  | Clef model name |
| clef_min_conf |  | `ARBITER_CLEF_MIN_CONF` | `0.8` |  |  | minimum Clef confidence |
| review_from | `--review-from` | `ARBITER_REVIEW_FROM` | `""` |  |  | arbiter checkout that reviews (A/B arm) |
<!-- options:end -->

Set up a preset with the arbiter-setup skill or `arbiter preset save`.

Three recall techniques measured in wave 2a are off by default ([benchmarks §3.9](docs/benchmarks.md)):
`ARBITER_BASE_READS=1` gives finders and the verifier the base checkout path, `ARBITER_COCHANGE=1` lists files
that often changed together with each unit's files, and `ARBITER_SAST_CANDIDATES=1` turns analyzer hits on added
lines that no agent reported into verifier candidates.

`ARBITER_DIFFCOV=1` reports changed lines no test runs (ledger T-72); it is off by default because its findings
lower precision ([benchmarks §3.16](docs/benchmarks.md)).

`--decompose` (or `ARBITER_DECOMPOSE`) picks how the diff is split into review units; `arbiter plan` and
`arbiter eval seeded|martian|swr|aacr run` take it too:
- `ocr` (default): hunk chunking with OCR's sizes.
- `hier`: Python split by package, module, definition, method and statement (budget 150 churn, `ARBITER_UNIT_BUDGET`), plus a change manifest and context map per unit, cross-unit acceptance and root-cause dedup, and one contract pass for signature changes, removals and renames.
- `hier-split`: the split alone (the ablation arm).

These two are experimental until the A/B in [roadmap.md](docs/roadmap.md) P4 passes ([methodology §3.1](docs/methodology.md#31-decomposition-arbiterdiffpy-arbiterunitspy-arbiterdecomposepy)).

Evaluation commands (results in `eval/results/`, reported runs copied to `eval/scores/`):

```bash
arbiter eval seeded build|run [--lang L] [--case TEXT]
arbiter eval martian fetch|run --repo sentry|grafana|cal_dot_com [--limit N] [--offset N] [--pr TEXT]...
arbiter eval swr fetch|sample|run [--limit N] [--skip-scored FILE]
arbiter eval aacr fetch|run [--lang python,ts,go,rust] [--pr TEXT]... [--limit N]
arbiter eval aacr rescore --runs TS TS... --label NAME --label NAME...
arbiter eval refactor rules|rb-fetch|rb-baseline|rb-run|mine|sample|labels [--filter TEXT] [--limit N] [--runs N] [--repo sentry] [--n N]
```

Every `run` takes `--effort`, `--harness`, `--model`, `--verify-model`, `--decompose`, `--review-from DIR`, `--decide` and `--state` (default `report` in evals, so every review reaches a verdict):
- `--pr TEXT` (repeatable, `martian` and `aacr`) keeps only PRs whose URL ends with the text, such as `sentry-greptile/pull/3`.
- `--review-from DIR` reviews with the arbiter checkout at `DIR` (its `.venv`), so an old and a new version run the same items on the same day.
- `aacr` reviews AACR-Bench v2 PRs from the dataset's pinned repository snapshots and scores them with its file-level semantic coverage.
- `aacr rescore` judges the main findings of several finished runs (folders under `eval/results/aacr/`) in one pass with one judge, and adds the union of the first two runs, raw and merged by location.
- `refactor` measures the python-refactor skill: `rules` refactors each `ast`-tier rule's `bad` example until its detector is silent; `rb-fetch`, `rb-baseline` and `rb-run` run RefactorBench pinned at `210b2d15` (pristine-passing tasks go to `eval/refactor/excluded.json`; a multi-run over all tasks needs `--yes`); `mine` measures how many real refactoring commits the detectors cover (no model); `sample` appends detector hits to `eval/refactor/labels.jsonl` for the owner to label `accept`, `reject` or `wrong-rule`, and `labels` reports precision per rule.
- `--judge auto` (the default for `martian` and `aacr`) asks Cloudflare's Clef decision model first whether a finding and a reference describe the same concern, and uses its answer only when its confidence is at least `ARBITER_CLEF_MIN_CONF` (default 0.8, [benchmarks §3.10](docs/benchmarks.md)). Clef runs only inside the account's free Workers AI allowance: arbiter keeps a per-UTC-day neuron ledger in `~/.cache/arbiter/clef-usage.json`, stops at 9,000 of the 10,000 free neurons, and stops for the day on Workers AI's daily-allocation error. Every other case (no credentials, allowance spent, API error or rate limit, low confidence) falls back to the LLM judge. Credentials come from `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_AUTH_TOKEN`, or `~/.config/arbiter/cloudflare.env` (mode 600). `--judge sonnet` skips Clef.

The decision ledger is `docs/decisions.jsonl`; `docs/decisions.md` is rendered from it. `arbiter ledger list
[--status S] [--area A] [--since DATE]`, `show ID`, `render` and `check` (rows valid and render current).

`arbiter behaviours list [PATH...] [--json]` prints every Rust, Go, TypeScript and Python test as feature › rule ›
case; `arbiter behaviours lint [--base REF] [--format text|github]` checks the tests a diff adds or changes (no ids in
names, a rule level, no "should") and exits 1 on a problem. `arbiter owner seed|record|prefer|show|lean|path` keeps the
owner model the plan-intent skill consults (`$XDG_STATE_HOME/arbiter/owner-model.json`).

| Exit | Meaning |
|---|---|
| 0 | no Block findings |
| 1 | Block findings present |
| 2 | usage/config error |
| 3 | empty diff |
| 4 | diff too large (cap 500 files / 8000 lines) |
| 5 | internal failure, or a passing verdict withheld (too many failed agent calls, an incomplete `--state enforce` step, or a build/type/test gate with no result under `--gates enforce`) |

| | quick | standard (default) | deep |
|---|---|---|---|
| Finders per unit | A1a A1b A2 A3 A6a | A1a A1b A1c A2 A3 A6a A6b A6c A6d | same as standard |
| Once per run | A0 | A0 SPEC | A0 SPEC |
| Conditional | none | triggered A4 A5 A5b A7 A8 A9 | same as standard |
| k passes | 2 | 2 | 3 for A1a A1b A2 A3 A4, 2 for the rest |
| Verifier | 1 vote | 3 lenses | 3 lenses |
| Proof rungs | E1 E3 | E1–E6 E8 | E1–E9 |
| Code judo | off | should-fix only | blockers with an E1 measured fact |

## Review techniques

Every technique the review applies today, on by default or behind a switch. The table is rendered from the decision
ledger by `arbiter ledger render`, and `arbiter ledger check` (part of `make check`) fails when it is stale. Proposed,
deferred and dropped ideas are in [docs/decisions.md](docs/decisions.md).

<!-- techniques:begin (arbiter ledger render) -->
| ID | Technique | Status |
|---|---|---|
| A-02 | Stdlib-only package | adopted |
| A-04 | Proof agent restricted to `arbiter sandbox exec` | adopted: open concern |
| A-05 | Hard proof gate: a functional finding blocks only with a confirmed proof at an accepted rung | adopted |
| A-07 | 3-lens disprove panel with a never-auto-dismiss CWE list | adopted |
| A-09 | Merge findings at one location under the highest-priority axis | adopted: open concern |
| A-10 | Fail closed when more than 25% of agent calls fail | adopted |
| A-11 | Proofs run one at a time | adopted |
| A-12 | bubblewrap sandbox: network off, `$HOME` hidden, env cleared | adopted: open concern |
| A-16 | omp advisor forced off on every arbiter call; one strictly capped Opus decision call per review (`--decide`) | adopted: opt-in, wave 2a |
| A-18 | A gate whose tool never ran is reported as `ran`, and a failed dependency install still marks the sandbox `ready` | adopted: fixed 2026-12-13: gates report no result, HEAD fetch failure makes the sandbox unavailable, no-result build/type/test gates withhold a pass under ARBITER_GATES=enforce |
| A-20 | An incomplete state step withholds a passing verdict (exit 5); a violation blocks only after the proof agent replays it | adopted |
| A-22 | visual-report skill: the agent writes a `*.vr.md` draft in a 19-directive language; `vr render` validates it and writes one offline HTML report (hash-pinned CSP, light and dark) plus a GitHub-markdown twin for PR bodies | adopted: a skill beside arbiter; arbiter's own report (A-17) is unchanged and the Python package stays stdlib-only (A-02) |
| A-23 | Report diagrams: ELK layered layout with orthogonal routing, painted by our own SVG painter (shapes per node kind, change marks, step-tour hooks, text twin); a layout wider than 1000 px with no `direction=` is redone top-down | adopted |
| A-24 | One tuning surface for the report look: `skills/visual-report/DESIGN.md` front matter (colours with dark twins, type, spacing, radius, diagram geometry, budgets) becomes CSS variables and validator budgets; `--design` renders with a variant | adopted: starting values; the owner tunes them |
| A-25 | PR recaps carry no verdict: verdict words (`safe`, `low risk`, `mergeable`, `no impact`, `verified pr`, `safe to merge`) and `@status` are validate errors in kind `pr` | adopted |
| A-26 | visual-report graphs are selectable: a node shows its links in both directions, its `@about` notes and questions in a side panel, and an Ask button that copies a grounded prompt | adopted: owner chose side panel, answered + open questions, Ask button (2026-12-13) |
| A-27 | visual-report node anatomy and PR marks: kind/change tag, name, mono path; changed nodes tinted and numbered to match a change list; nodes more than one link from a change fade | adopted |
| A-28 | Copy tells as visual-report validate warnings | adopted |
| A-29 | One option registry: help, `arbiter options`, skill tables; named presets, repo `.arbiter.toml`, arbiter-setup skill | adopted |
| A-30 | The state step's target cap is an option (`--state-max-targets`, default 20); stateless modules are classified for every target before the cap, and the rest are modelled likeliest-stateful first | adopted: keeps A-20: a target past the cap still makes the step incomplete |
| M-02 | Haiku finders, Sonnet verifier, proof agent and judge | adopted: confirmed 2026-11-24; enforced 2026-12-03: a Sonnet-class finder model is refused (owner rule, after a Sonnet-finder SWR run used most of the usage window) |
| M-03 | Resolve models from omp roles (`arbiter-finder` or `smol`; `arbiter-verify`) | adopted |
| M-04 | Cost ceiling `ARBITER_BLOCKED_MODELS` (default `opus,fable`) applied to the resolved model | adopted |
| M-05 | Preflight each model: read a file, answer JSON | adopted |
| U-01 | OCR-style units: at most 150 changed lines, hunk chunks, merge up to 10 files | adopted: default |
| U-02 | Hierarchical split: package → module → definition → method → statement (Python, `ast`) | switch: `--decompose hier` |
| U-05 | Changed-symbol manifest and signature map per unit, built with zero model calls | switch |
| U-06 | Accept findings in any changed hunk of the PR; cluster by changed symbol | switch |
| U-07 | One contract pass per PR for signature changes | switch |
| T-01 | SAST hits as verifier candidates, with a CWE-specific lens | switch: `ARBITER_SAST_CANDIDATES=1`, wave 2a |
| T-03 | Repeated cheap finder passes merged by location (k=2 per unit at quick and standard effort) | adopted: default, wave 2b; `ARBITER_FINDER_PASSES=1` for one pass |
| T-04 | Co-change neighbour map from `git log` | switch: `ARBITER_COCHANGE=1`, wave 2a |
| T-12 | Place a verified (panel TRUE_POSITIVE) but unproven finding in the main section as should-fix when the proof could not run for environment reasons (dependency fetch failed), instead of in Suspected; blocking still needs a proof | adopted: wave 1, 2026-11-24 |
| T-13 | Repair a finding with empty `evidence_lines` from its `file:line` instead of rejecting it | adopted: wave 1, 2026-11-24 |
| T-18 | Anchor a finding by its quoted code snippet (OCR `existing_code`: match the diff hunks, then the whole file, then one LLM relocation) instead of rejecting findings with a bad line or empty evidence | adopted: wave 1, 2026-11-24, merged with T-13; hunk match only |
| T-19 | Let finders read the base side (OCR #1915: `side: old` on read and search tools); today they see the base only as `-` lines in the diff | switch: `ARBITER_BASE_READS=1`, wave 2a |
| T-38 | State step in review: find implicit state machines in the changed code, write states, events, transitions and invariants down, enumerate the reachable states, and replay each violating event sequence as a proof | adopted: every effort, Python; TypeScript/JavaScript since T-48; `--state enforce\|report\|off` |
| T-39 | The model fills a JSON machine contract; arbiter renders the TLA+ and enumerates the states; the Rust checker everystate must agree, else the step is incomplete | adopted |
| T-40 | A judge agent (SJ) checks each model against the code before its results count; one repair round; rubric from SysMoBench's four metrics and the "see it fail" rule | adopted: 2026-12-03 SWR-Bench 20 PRs (Sonnet ST/SJ): SJ rejected 6 of 17 targets, mostly branch conditions marked as unenforced guards and state SJ wanted although no later call tests it; ST rule 3 and SJ items 1 and 11 were clarified, and on one re-run 4 of the 6 passed (2 still had real model errors); 2026-12-15 (#22): two judge repairs instead of one, after one repair left a two-branch class unfaithful in 4 of 8 runs |
| T-41 | Fully covered = every changed branch mapped to an action or marked stateless, and every changed branch and action executed by a test (stdlib tracer plugin) | adopted |
| T-42 | Split each machine into independent components and check each alone (exact: the reachable set is the product) | adopted |
| T-43 | Above the Python cap: everystate (workers, SQLite store) plus z3 BMC to its depth, else z3 k-induction, else one ST repair, else depth-limited (incomplete) | adopted |
| T-44 | Liveness from stated contracts, checked by arbiter (fair-SCC search) and everystate | adopted |
| T-45 | Collaborating changed classes share one model; concurrent targets split actions at await and lock boundaries | adopted: 2026-12-02: calls by builtin container method names and HTTP verbs no longer merge classes, after the first martian sentry run merged an endpoint's get() with an unrelated span buffer through dict.get |
| T-46 | Variables carry observe maps checked against the code's own comparisons; test runs are recorded and checked with `everystate conform` | adopted |
| A-21 | The author's intent is not the spec (preamble rule 12) | adopted |
| T-48 | State gate reads TypeScript and JavaScript through tree-sitter in a cache venv | adopted: every effort, Python and TypeScript/JavaScript |
| T-51 | Research: Golden and snapshot tests: when a recorded output is a valid oracle, and how review catches an approved-but-wrong golden | adopted: P1 done earlier (units.py language vote); P2 built (A1c golden contract rule, idioms rows, seeded ts/13 and ts/14); P3 built (P.md golden replay, cookbooks); P4 built with no grep gate (owner) (idioms rows, A8 item 12, seeded python/13); P5 built (e2e-judge step 3/4, adequacy.md); P5 planner/forge half out: devrem |
| T-52 | Research: Property-based tests: properties from requirements, generators, shrinking; review asks which invariant a change must keep | adopted: TBD-1 built (statecheck.render_hypothesis and render_fastcheck, run in state()); TBD-2 built (P.md 9b, cookbook seed flags); TBD-3 built (A1a item 6, Stateful property rows); TBD-4 built (e2e-design source_clause, e2e-judge property row) |
| T-53 | Research: Fuzzing: coverage-guided and structure-aware fuzzing of parsers and trust boundaries; when a review should ask for a fuzz target | adopted: TBD-1 built (P.md 9c, cookbook replay commands); TBD-2 done earlier (T-65); TBD-3 built (atheris, cargo-fuzz, jazzer in tools.EPHEMERAL, pins in docs/upstream.json); TBD-4 built as an A1b deep-effort E6 hint, no new agent (owner); TBD-5 built (A1b item 8, edge/nit); devrem/forge part out: devrem |
| T-54 | Research: Contract tests: API schemas and consumer-driven contracts; review flags a changed interface without a contract test | adopted: a built (A5 schema-diff hint, cookbook API break rows, oasdiff/buf/graphql-inspector in EPHEMERAL, seeded python/14 and 15); b built (oasdiff and buf analyzer specs and parsers, hits labelled api); c built (A5 item 3); d out: devrem; e built (contract layer, judge grades at most O1) |
| T-55 | Research: Mutation testing: test adequacy beyond line coverage; review and the state gate ask whether a mutant of the changed line survives | adopted: a built (statecheck.guard_mutants, arbiter-state-guard-mutant should-fix E7, owner); b built (E7 needs a `survived:` line from a wrapper that exits 1; cosmic-ray and gremlins --diff rows); c built (evidence.md, methodology.md: no score gate); d built (A1c deep mode, e2e-judge step 6 equivalence check) |
| T-56 | Research: TLA+: research file and owner review of the lessons deck, so the state gate's model rules have one written basis | adopted: TBD-1 built (Machine.steps action properties, validated, enumerated and rendered as PROPERTY Step_<name>); TBD-2 built (arbiter/tsobserve.mjs, TS conformance); TBD-3 built (transition_tests); TBD-4 built (plan-intent and state-check, arbiter half; forge/planner out: devrem); TBD-5 built (ST and SJ item 1); TBD-6 done earlier |
| T-57 | Research: Z3 and contracts: SMT-checked preconditions, postconditions and invariants (design by contract) beyond the state gate's bounded and k-induction use | adopted: TBD-1 built (CrossHair/Kani E6 signals and rows); TBD-2 built (behaviour(): crosshair diffbehavior on a no-behaviour-change claim, spec candidates); TBD-3 done earlier (T-65); TBD-4 built (plan-intent, e2e-design, arbiter half; planner/forge out: devrem); TBD-5 built (SJ contract weakness) |
| T-58 | Research: Lean and Coq (Rocq) proof assistants: where machine-checked proofs pay off, and what review can verify of them | adopted: P1 built (arbiter/proofcheck.py: Lean #print axioms and Rocq Print Assumptions gate proof-integrity, elan installed lazily on a changed .lean); P2 built (SPEC item 9); P3 built (disagree: E6 signal, techniques §4.4); P4 built (plan-intent option, arbiter half; devrem planner out: devrem); P5 built (roadmap open question); P6 built (render_lean writes state/<id>/<Machine>.lean, not fed to the proof gate) |
| T-59 | Research: Assertions and invariants in code: runtime checks that keep the model's invariants true in production, and their cost | adopted: TBD-1 built (A2 item 8, seeded NN-weakened-assert in python, ts, go, rust plus 2 clean); TBD-2 built (invariant_check icontract snippet in the candidate's fix text only, never applied); TBD-3 done earlier (T-67); TBD-4 built (plan-intent Invariants section, GAP-INVARIANT); TBD-5 done earlier |
| T-60 | Research: Deterministic simulation testing: seeded, replayable simulation of concurrency, time and faults | adopted: #1 built (concurrent idea names a controlled scheduler; P.md item 5); #2 built (Interleaving replay rows); #3 built as a docs note, option A (owner): seeded-interleaving tests a repo has are traced by _trace_tests; #4 built (unhappy.md §8, GAP-FLAKY); #5 built (P.md item 12) |
| T-61 | Research: Observability and rollout with traces: traces as review evidence and as the conformance source for runtime runs (would close TS conformance, T-48) | adopted: P1 done earlier; P2 built (TS observe via tsobserve.mjs, observe_spec and observe_ok for TS); P3 built: OpenTelemetry is not the conformance transport, OTel spans are only optional input when a repo already puts model variables in span attributes; P4 built (in-memory exporter E4 hints); P5 built (untested_guards, arbiter-guard-coverage); P6 built (plan-intent Signals, GAP-SIGNAL); planner/forge out: devrem |
| T-62 | Research: Metrics: SLOs and golden signals a change must emit or must not regress | adopted: TBD-1 built (A8 item 9); TBD-2 built (observability rungs E1 E4, P.md item 8); TBD-3 built (A8 item 10, Metric labels rows); TBD-4 built (e2e-design failure counters, judge R2); TBD-5 built (plan-intent Signals, arbiter half; planner/forge out: devrem); TBD-6 built (promtool check/test rules on changed rule files, untested-alert gate) |
| T-63 | Research: Feature flags: guarding risky changes, flag hygiene and removal, kill switches | adopted: a done earlier; b done earlier; c built (A8 item 11); d built (plan-intent Rollout, arbiter half; forge release step out: devrem); e built (arbiter/flagcheck.py, gate flag-registry on list-style and flagd registries) |
| T-64 | Research: Canary releases: staged rollout with automatic rollback on metric regressions; what review should require before merge | adopted: P1 built (A5 item 7); P2 built (A8 item 2); P3 built (A8 item 7); P4 built (plan-intent Rollout, DECIDE Rollout check; forge PR body out: devrem) |
| T-65 | E5 and E6 proofs count only with the checker's own output (sanitizer report, counterexample line); a tool's "proved" never clears a finding | adopted |
| T-66 | Golden, snapshot and other data files never decide a unit's language or agent set | adopted |
| T-67 | A traced test run that breaks an invariant (everystate conform exit 12) marks the matching candidate | adopted |
| T-68 | A8 fires on flag-evaluation calls; the state gate needs the flag-off side of a changed flag branch executed | adopted |
| T-69 | Bandit B101 hits are not E2 support for agent findings | adopted |
| T-72 | Changed executable lines no test runs | switch: kept off 2026-12-21: +1 reference, precision 0.14 per finding (§3.15, §3.16) |
| T-77 | Research: UI property fuzzing (Bombadil): random exploration of web and terminal UIs against properties; where e2e-design and e2e-judge carry it | adopted: P1 built (e2e-design UIPBT technique, harness rule 2b, exploration run; e2e-judge stability and O2 cap); P2 built (a violation is shrunk, replayed and rewritten as a frozen-suite test, e2e-design step 11); P3 built as opt-in --uipbt (default 0; a violation counts only when its trace replays, then E4 against a clean base replay); trial on seeded ts-29..31, n=1 per arm: recall 1.0 both arms (agents already found all 3), verdict pass→block on 2 of 3, precision 0.5→0.444 (invariant violations have no stack frame, placed on the first changed UI line); default-on awaits owner decision on more cases (research/examples/ui-fuzzing/uipbt-eval.out); P4 deferred (owner 2026-12-28: until real use); P5 deferred (same) |
| T-78 | Research: Verification map: a per-repo feature map an agent drives to prove app behaviour; how e2e-design builds and maintains it | adopted: P1 built (e2e-design reads e2e/features/ for extra map: entry points, never expected values); P2 built (e2e-design --map and references/feature-map.md); P3 built (e2e-judge step 8b map drift, reported, not graded); P4 rejected (owner 2026-12-28: the one A/B found the same 3 bugs with 57% more tokens with the map); P5 deferred (owner 2026-12-28: until real use) |
| T-27 | Reasoning before verdict: finders write `trigger` and `evidence_lines` before `claim` and `severity` | adopted: wave 2a |
| T-31 | Check linked tickets and specs for requirement gaps | adopted: existing |
| T-32 | Treat PR title, description, commits and tickets as untrusted | adopted: existing |
| T-34 | Runtime verifier that also lists what it could not observe | adopted: existing |
| T-35 | "Only post what could change a merge decision" | adopted: in part |
| T-49 | Decisions-aware review: check the diff against the decisions agreed while the change was planned (issue Decisions, frozen spec, planner state), not only the code and requirements | adopted: built 2026-12-15: Decisions sections of linked issues (commit refs, --issue, PR body), binding specs and accepted ADRs become D requirements; SPEC blocks a violated decision only with a proof |
| T-50 | Spec drift check: flag a diff that contradicts a checked-in design (`specs/`, `docs/designs/`) | adopted: built 2026-12-15: design docs that name a changed file are checked by SPEC with EGM's drift classes; drift is capped at should-fix |
| MA-01 | Maintainability is a first-class axis: it reduces future pain (user decision, 2026-11-24) | adopted |
| MA-03 | Deterministic maintainability facts (Python `ast`, base vs head): complexity, nesting, length, params, file crossing 1,000 lines | adopted: wave 1 |
| MA-04 | A6d readability agent: names, dead code, complexity, nesting, magic numbers, flag arguments | adopted: wave 1, open concern |
| MA-05 | Blocking policy: a maintainability finding may block only with a block-eligible measured fact or a repo rule heading marked `[block]`; otherwise should-fix (user decision, 2026-11-24) | adopted: wave 1 |
| MA-11 | python-refactor runs deslop-please and fixes in-scope diagnostics holistically | adopted |
| MA-12 | Fresh-context slop look after a refactor (unslop U11 / Hallmark) | adopted |
<!-- techniques:end -->

## Models

arbiter works with any model its harness can call: Haiku, Sonnet, DeepSeek, GPT and other cheap models. Pick the
harness with `--harness` or `ARBITER_HARNESS` (`omp`, the default, or `claude`). Each role resolves in this order:

| Role | 1. flag or environment | 2. omp role | 3. fallback (`omp` / `claude`) |
|---|---|---|---|
| Finders, A0, SPEC | `--model`, `ARBITER_MODEL` | `arbiter-finder`, then `smol` | `anthropic/claude-haiku-5-5` / `haiku` |
| Verifier, proof agent, eval judge | `--verify-model`, `ARBITER_VERIFY_MODEL` | `arbiter-verify` | `anthropic/claude-sonnet-5-5` / `sonnet` |

- A flag value may name an omp role (`--model @smol`). Role values are resolved the way omp does: first candidate, `@alias` followed, `:thinking` suffix dropped.
- omp's `default` and `slow` roles are never used: they are usually the premium model.
- To route arbiter without flags, add the roles to `~/.omp/agent/config.yml`. For example, to use DeepSeek for finders and Sonnet to verify:
  ```yaml
  modelRoles:
    arbiter-finder: deepseek/deepseek-v4.1
    arbiter-verify: anthropic/claude-sonnet-5-5
  ```
- **Cost ceiling.** A resolved model whose name contains an entry of `ARBITER_BLOCKED_MODELS` (default `opus,fable`) is refused with exit 2. The one exception is the `--decide` call above, capped per call.
- **Preflight.** Before any review work, each model must read a file with its tool and answer in JSON. A model the harness cannot call, or one without tool use, exits 2 with the reason instead of failing every agent call.

## Accuracy

Seeded corpus: 20 bug cases and 8 clean cases, 5 bug and 2 clean per language, at `standard` effort with the `omp` harness.
A main-section finding counts as a match when it is in the same file, within 3 lines of the expected line, and on one of
the expected axes. The targets were precision ≥ 0.80, recall ≥ 0.70 and no findings on clean cases.
Precision missed its target after the 2 allowed brief revisions.

| Run | Models (finder / verify) | Precision | Recall | Clean-case findings |
|---|---|---|---|---|
| round 0 (as built) | omp default `anthropic/claude-opus-5-5` (before the cost ceiling) / same | 0.40 | 0.83 | 1 |
| round 1 (A1c A6a A6b A6c tightened) | same | 0.585 | 0.83 | 0 |
| round 2 (final briefs) | same | 0.606 | 0.76 | 0 |
| cheap model, final briefs | `anthropic/claude-haiku-5-5` / same | 0.69 | 0.62 | 1 |

In round 2, 13 of the 33 main findings did not match the corpus:
- 5 are deterministic gate hits. staticcheck reports SA4006 and SA4017 on the shadowed `err`, and rustfmt diffs 3 files.
- 4 are real defects on an axis the corpus does not list. Examples: the missing `Cancelled` case as logic rather than idiom, and `Box<dyn Error>` as errors rather than idiom.
- 4 are judgment findings: 2 on tests, 1 on observability and 1 on docs.

Real PRs, current defaults (2026-11-23 matrix, Python and TypeScript; Go and Rust postponed). Each setup ran once at `standard` effort.
- **H+S:** Haiku finders with Sonnet verifier, proof agent and judge (the default).
- **S+S:** Sonnet in every role.

| Dataset | H+S precision / recall / F1 | S+S precision / recall / F1 |
|---|---|---|
| Seeded Python+TS, 14 cases | 0.56 / 0.69 / 0.61 | 0.48 / 0.81 / 0.60 |
| Martian sentry (Python), 10 PRs | 0.31 / 0.36 / 0.34 | 0.29 / 0.42 / 0.34 |
| Martian cal.com (TS), 10 PRs | 0.42 / 0.43 / 0.43 | 0.36 / 0.51 / 0.42 |
| SWR-Bench, 40 PRs (28 issue, 12 clean) | 0.67 / 0.26 / 0.38 | 0.38 / 0.24 / 0.29 |

- Sonnet finders trade precision for recall on seeded and Martian, and lose on every metric on SWR-Bench. Haiku finders stay the default.
- Neither setup blocked a clean SWR PR or reported anything on a clean seeded case.
- Martian scoring: `withmartian/code-review-benchmark`, Core categories, one LLM judge. Martian publishes 47.7 F2 Core for Claude Code CLI over the full set; arbiter's F2 here is 0.35–0.47.
- The earlier Opus runs (grafana included) were partial because of rate limits; [docs/benchmarks.md](docs/benchmarks.md) §3.4–§3.6 keeps them.

**Maintainability is scored separately in every benchmark.** Each eval summary reports maintainability recall next to functional recall: SWR-Bench `E.*` changes, Martian `style` comments, AACR "Maintainability and Readability" comments, and the seeded evolvability axes. Maintainability findings need a rule plus a repo precedent, a linter id or a fact arbiter measured (complexity, nesting, length, parameters, file size; Python only for now). Their severity is capped at `should-fix`. Three exceptions may block: a finding whose `measure` names a block-eligible fact arbiter measured, a finding whose `rule` names a repo rule heading marked `[block]`, and a deep-mode code-judo finding with a confirmed E1 measured fact.

Per-case and per-PR tables, the ground truth for each case, and threats to validity are in
[docs/benchmarks.md](docs/benchmarks.md). The score files are in [eval/scores/](eval/scores/).
