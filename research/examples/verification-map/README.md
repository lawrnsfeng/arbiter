# Verification map examples (T-78)

Date: 2026-12-28. Tools: Python 3.13 (stdlib), git, tiktoken (via `uv run --with tiktoken`, `cl100k_base`), omp
`task` subagents (anthropic/claude-opus-5-5, medium effort) driving omp's headless Chromium.

- `features/`: a hand-written map of the T-77 fixture page (`research/examples/ui-fuzzing/app/`): `README.md` with
  `## Areas` (`| area | file | source paths |`, globs relative to the fixture root) and `## Sweep order`; `counter.md`
  and `list-detail.md`, each with `## What exists`, `## How a user reaches it`, `## How to drive it`,
  `## What usually lies`, `## Evidence`. Written by the agent that planted the T-77 bugs, after the T-77 runs: its "What usually lies"
  bullets point near Bugs A and B, which biases the arm experiment toward arm A.
- `app-regressed/index.html`: the fixture with one planted regression (the detail view's Back link goes to `#detail`
  instead of `#list`) and the bug-describing comments removed, so the arms get no hint from the page source. T-77's
  Bugs A and B are still present.

| File | Command | What the output shows |
|---|---|---|
| `arms.out` | two fresh subagents against `app-regressed/` served on :8934 (prompts at the top of the file); `python3 arm_tokens.py <session>/ArmAMap.jsonl <session>/ArmBNoMap.jsonl` for the token totals | both arms found all 3 defects; the map arm used 220,586 tokens in 42.6 s, the arm without the map 140,148 in 31.4 s. n=1 per arm |
| `drift.out` | `./drift-demo.sh` (a scratch git repo with the fixture app and `features/`; `drift.py --map features --base <base>` three times) | `none`; then both areas after `app/index.html` changes; `none` after both area files are touched |
| `token-cost.out` | `uv run --with tiktoken python token_cost.py <Atlas features dir> features` (the Atlas map downloaded from github.com/poteto/verification-skill-example to `/tmp/vm/atlas`) | README + one area vs the whole map: 1,713 vs 11,623 tokens on Atlas (34 areas), 736 vs 1,145 on the fixture map |
| `judge-drift-dry-use.out` | `./judge-drift-dry-use.sh` (e2e-judge step 8b by hand: the map at `e2e/features/` in a scratch repo with the fixture app) | the `### Map drift` listing names both areas after `app/index.html` changes, and `none` after both area files are touched |
