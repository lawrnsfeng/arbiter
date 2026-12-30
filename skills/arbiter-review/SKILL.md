---
name: arbiter-review
description: Autonomous, evidence-gated code review of a git diff (base...HEAD) for Python, Go, Rust and TypeScript - correctness, edge cases, error handling, concurrency, security/privacy, API/data contracts, supply chain, performance, ops, a11y, plus idiom, design and clean code per each language's canon. Every blocking finding is proven by tool output, a test or a sandboxed run. Runs unattended with no questions; returns a verdict and exit code. Use for any code review request or as a CI/agent-workflow gate. Options and presets: `arbiter options`; set them up with the arbiter-setup skill.
argument-hint: "[base-ref] [--effort quick|standard|deep] [--lang L] [--preset NAME]"
---

# arbiter-review

arbiter is a deterministic pipeline (`arbiter run`). It splits the diff into small units, runs one-job agents per unit,
votes each candidate through a disprove panel, proves functional findings in a bubblewrap sandbox, and gates every
blocking finding on ground truth. This skill only launches it and relays the report.

1. Never ask the user anything. Never edit the reviewed repo.
2. Run, from the repository root:
   ```bash
   arbiter run --repo . $ARGUMENTS </dev/null
   ```
   If the shell says `arbiter: command not found`, report "arbiter is not installed: run `make install` in the
   arbiter checkout" and stop.
   The first stdout line is the RUN directory; the last line is `verdict PASS|BLOCK · report <path>`.
   If the request says quick or fast, add `--preset fast`. If it says thorough, deep or everything, add
   `--preset thorough`. A `--preset` or `--effort` already in `$ARGUMENTS` wins. Otherwise add nothing; the user's
   default preset applies.
3. Read `RUN/report.md`. Relay it verbatim, followed by one line with the verdict and the exit code.
4. Do not add, re-rank or soften findings. The report is the review.
5. If the exit code is 2–5, print the stderr line and stop.
6. If `RUN/report.json` has `refactor.needed: true` (clean-code findings on Python files) and you can launch agents,
   launch the `refactorer` agent with the repo, `--scope branch --base <refactor.base>` and the path of
   `RUN/report.json`, then relay its report after the review's. Otherwise the report's "Refactor needed" line is the
   handoff. The review itself never refactors.

Exit codes: `0` no Block findings · `1` Block findings present · `2` usage/config error · `3` empty diff ·
`4` diff too large · `5` internal failure.

Efforts: `quick` (5 finders, 1 vote, E1/E3 proofs) · `standard` (default: 8 finders + triggered specialists, 3-lens
panel, E1–E6/E8) · `deep` (k=3 passes on correctness/security/concurrency, E1–E9, code-judo blockers).

Models: any model the harness can call works (Haiku, Sonnet, DeepSeek, GPT and other cheap models). Finders use
`--model` / `ARBITER_MODEL`, else the omp role `arbiter-finder`, else `smol`, else Haiku. The verifier and proof agent
use `--verify-model` / `ARBITER_VERIFY_MODEL`, else the omp role `arbiter-verify`, else Sonnet. Models matching
`ARBITER_BLOCKED_MODELS` (default `opus,fable`) are refused with exit 2. A preflight checks each model can read a file
and answer in JSON before any review work; a model that cannot exits 2.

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
