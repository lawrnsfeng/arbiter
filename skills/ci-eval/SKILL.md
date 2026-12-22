---
name: ci-eval
description: Design, build or audit continuous evaluation (CI evals) for any repository whose behaviour comes from a model, prompt, agent brief or other non-deterministic component - LLM apps, agents, code reviewers, classifiers. Builds the case set from real failures with should-not cases and a held-out split, grades with the cheapest reliable rung (end state, deterministic check, pinned and calibrated model judge, human), measures run-to-run noise before any gate blocks, reports (and, once the noise is measured, gates) on the paired 95% CI against a baseline plus fail-on-any critical cases, and wires tiered CI (deterministic checks every push, path-filtered smoke on PRs, nightly full run, release benchmarks) with fork-safe secrets. Every rule is tagged Observed, Guidance or Design choice. Ships a stdlib gate script (report-only by default) and GitHub Actions or GitLab CI templates. Two modes - design (build it) and audit (judge an existing setup, SOUND / GAPS / UNSOUND). Use when asked to add evals to CI, gate prompt or model changes, catch AI regressions, or check whether an eval setup can be trusted.
argument-hint: "design|audit [--forge github|gitlab] [--repo PATH] [--sut \"<what is evaluated>\"] [--budget \"<$ or minutes per PR>\"] [--out DIR]"
---

# ci-eval

A CI eval is a test suite for behaviour that varies between runs. It must answer one question per change - did it get worse? - and only block when the answer is clear. Everything here serves that: cases that measure the right thing, graders that do not lie, a gate that knows its own noise, and a pipeline that does not leak its key.

**Ground rules.**
- The gate reports only by default. It blocks only with `--block` and a measured noise file (`references/gates.md` §3-§4).
- An infra failure is never a quality result (`references/graders.md` §2).
- An eval job that holds a model key never runs untrusted code with it (`references/pipeline.md` §3).

References, read in this order:
- `references/suite.md`: the case set: sources, should-not cases, splits, versioning.
- `references/graders.md`: the grader ladder, rules for every grader, model judges, finding matching.
- `references/gates.md`: results format, noise floor and sizing, gate rules, pass@k / pass^k, baseline, overrides.
- `references/pipeline.md`: tiers, triggers, job settings, cost, caching, security, reporting.
- `references/replay.md`: record and replay of model traffic for T0.
- `references/audit.md`: the checklist with severities; the audit mode's output format.

Every rule in these files ends with its evidence: `[Observed: <project>]`, `[Guidance: Rn]` or `[Design choice]`.

Templates (copy into the target repository, then adapt):
- `templates/gate.py`: the regression gate (`compare`, `noise`), stdlib only, Python 3.10+. Report-only unless `--block --noise <file>`.
- `templates/github/eval-ci.yml`: a GitHub Actions workflow with T0-T2.
- `templates/gitlab/eval-ci.gitlab-ci.yml`: the same tiers for GitLab CI.

Evidence for every rule: `research/research-ci-evals.md` (keys `[Rn]`, §5). Worked example: `examples/tiny-llm-app/`, a small classifier with cases, a fake-model runner, both pipelines instantiated, and a recorded confident drop that the gate reports.

**Forge.** Resolve it once, first match wins: `--forge` if given; `.github/workflows/` exists → github; `.gitlab-ci.yml` exists → gitlab; the host of `git remote get-url origin` contains `gitlab` → gitlab; otherwise github.

## Mode: design

1. **Name the SUT and the decision.** What component's behaviour is evaluated (prompt, agent brief, model choice, retrieval, the whole pipeline), which changes should trigger an eval (paths), and the smallest drop worth blocking. Read the repository: its entry point for the SUT, existing tests, existing eval scripts or score files, its CI files. Reuse what exists: a repository with a runner and scores needs a gate and a pipeline, not a new framework.
2. **Build or extend the case set** (`suite.md`). Start from real failures (20-50 is a good start), add the should-not side of each behaviour, mark `critical` cases, tag strata, draw a stratified held-out split. Write the case schema the runner reads.
3. **Choose graders** (`graders.md` §1) per property. Write oracle and null runs. If a judge is used: pin it, write its rubric, and plan the calibration set (a few dozen human-labelled cases).
4. **Make the runner emit the results format** (`gates.md` §1): one line per (case, rep) with `status`, `pass`, `critical`, served model, attempts and usage; trajectories beside it. The runner calls the app's real entry point with production settings.
5. **T0 first** (`pipeline.md` §1): deterministic tests for runner, graders and gate on recorded outputs. Copy `templates/gate.py` and its tests.
6. **Measure the noise** (`gates.md` §3): ≥3 runs of the unchanged system at CI settings, `gate.py noise`. Size cases × reps so the noise floor is below the smallest drop worth blocking, or record that it is not and what the gate can still catch.
7. **Wire the pipeline** from the forge's template (`templates/github/eval-ci.yml` or `templates/gitlab/eval-ci.gitlab-ci.yml`): path filter, same-repository PRs/MRs only (forks after a maintainer's review), a masked or environment-held key, pinned actions or images, least-privilege token, cost cap, summary and PR comment or MR note, nightly baseline refresh, workflow lint in T0.
8. **Turn blocking on** only now: `--block --noise <the file from step 6>` (GitHub: repository variable `EVAL_GATE_BLOCK=true`; GitLab: CI/CD variable `EVAL_GATE_BLOCK=true`), and write the override path into the repository's contributing guide or PR template.
9. **Run `audit`** on the result before handing it over.

Ask the owner only what the repository cannot answer: the smallest drop worth blocking, the cost budget per PR, which behaviours are `critical`, and who approves fork runs. Running as an agent with no one to ask: choose the conservative default (report-only gate, same-repo PRs only, smoke set ≤ 30 cases × 2 reps) and list each choice under "Owner decisions" in the final message.

## Mode: audit

Read-only. Apply every item of `references/audit.md` to the repository's actual files. Run the suite on a few cases, or read a recent score file, before judging. If three or more score files of the same setup exist, run `gate.py noise` on them (after converting to the results format if needed) to measure the noise floor instead of asking for it.

## Final message

```
## ci-eval <design|audit>: <repo or SUT>
Verdict: <SOUND | GAPS | UNSOUND> (audit) · Suite: n cases (c critical, s should-not, h held-out) · Reps: R
Noise floor: ±x pp at n × R (measured on <date>, k runs) | not measured
Gate: <checks enabled, --min-effect> · Tiers: T0 <file> · T1 <file> · T2 <file>
### Findings (audit) / Changes (design)
- <ID or file>: <what> — <fix or done>
### Owner decisions
- <decision>: <default taken and why>
```
