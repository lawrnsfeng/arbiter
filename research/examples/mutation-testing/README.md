# Mutation-testing examples (T-55)

Run 2026-12-12 on Linux (WSL2). Every `*.out` file is verbatim tool output written by the `run.sh` next to it.
`prepare.sh <python|ts> <case> <dest>` copies a seeded case's `base/` into `/tmp`, commits it, applies the case's
`change.patch` and commits again, so `HEAD~1` is the base.

Tool installs (scratch only, nothing in arbiter's dependencies):
- Python: `uv venv /tmp/mutation-testing-venv --python 3.13` (Python 3.13.15), then
  `uv pip install --python /tmp/mutation-testing-venv/bin/python mutmut pytest pytest-cov cosmic-ray`
  (mutmut 3.10.0, cosmic-ray 8.9.0, pytest 9.2.0, pytest-cov 7.1.0, coverage 7.18.0).
- TypeScript: `npm i -D @stryker-mutator/core@10.1.1` inside the `/tmp` copy; Node v24.19.0 runs the `.ts` tests directly.
- Rust: `cargo install --locked --root /tmp/mu-cargo cargo-mutants` (27.1.0); rustc 1.97.1.

| Dir | Command | Input | What the output shows |
|---|---|---|---|
| `py-mutmut/` | `./run.sh` | `eval/seeded/python/09-clean-refund-guarded` | mutmut makes 20 mutants of `shop/order.py`, 12 survive (`results.out`; `run.out` holds the run log with its speed line). Of the 5 refund mutants, 4 survive: three change the error message, one sets `paid = None` (`refund-mutants.out`). No mutmut operator touches the guard `if self.shipped:` itself. |
| `py-cosmic-ray/` | `./run.sh` | same case | cosmic-ray makes 9 mutants (`AddNot` negates each `if`), all killed (`mutants-all.out`). Filtered to the diff with `cr-filter-git`, 2 run (refund's `AddNot` and `False→True`), 7 are skipped (`mutants-diff.out`). `baseline.out` is empty: the unmutated suite passed. |
| `py-guard-mutants/` | `./run.sh` | same case | Two hand-written guard mutants (`M1` drop the guard, `M2` negate it) applied with `git apply`. With the case's tests both are killed. With a weak test (`weak-test.patch`: `try/except` instead of `pytest.raises`) line and branch coverage is unchanged (91%, only pre-existing line 11 missed) but `M1-drop-guard` SURVIVES (`guard-mutants.out`). |
| `py-08-missing-guard/` | `./run.sh` | `eval/seeded/python/08-refund-after-ship` | The buggy case: `refund()` has no guard. Diff-scoped cosmic-ray runs 1 mutant on the changed lines and kills it: 0% survive, yet the refund-after-ship bug is still there (`run.out`). Mutation cannot see code that is missing. |
| `ts-stryker/` | `./run.sh` | `eval/seeded/ts/09-clean-refund-guarded` | StrykerJS with the command runner (`node --test`). Whole file: 18 mutants, 14 killed, 4 survive (`full.out`), including `if (false)` on `pay()`'s pre-existing guard. Range `src/order.ts:16-19` (the diff): 5 mutants, only the empty-message mutant survives (`refund-range.out`, `refund-range-mutants.out`). With the weak test (`weak-test.patch`) the `if (false)` guard mutant on line 17 survives too (`refund-range-weak-test.out`). Exercise answer: `exercise-test.patch` adds a "pay after ship throws" test; the whole-file run then kills both line-7 guard mutants, 16 killed and 2 message survivors (`full-exercise-test.out`). |
| `rust-cargo-mutants/` | `./run.sh` | Rust twin of the case (`base/`, `change.patch`) | `cargo mutants --in-diff` generates 1 mutant for `refund` (body → `Ok(())`) and it is caught with both the weak and the fixed test. A hand-written drop-guard mutant SURVIVES the weak test and is caught after `fix-test.patch` (`run.out`). cargo-mutants 27.1.0 has no operator that removes or negates a bare `if self.shipped` guard. |
