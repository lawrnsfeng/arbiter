# z3 examples (T-57)

Run on 2026-12-10 with `~/.cache/arbiter/bin/z3 -smt2 <file>` (Z3 5.3.3, installed by `arbiter prefetch`); outputs
regenerated verbatim into `<name>.out` on 2026-12-12.

| File | Shows |
|---|---|
| `puzzle.smt2` | sat with a model: x > 10 and 3x = 42 gives x = 14 |
| `nope.smt2` | unsat: x > 10 and x < 5 |
| `branch.smt2` | an input that reaches a branch: total 50, coupon 51, member false |
| `counter_step.smt2` | induction step for a guarded counter: unsat, so count >= 0 always holds |
| `counter_bug.smt2` | the same step without the guard: sat, c0 = 0 to c1 = -1 |
| `odd_step.smt2` | a true but non-inductive invariant (x != 3 with x += 2): the step is sat from the unreachable x = 1 |
| `even_step.smt2` | the strengthened invariant (x even): unsat |
| `seats.smt2`, `seats_base.smt2`, `seats_fixed.smt2` | 0 <= s <= 10 with an unguarded cancel (sat at s = 10 to 11) and the guarded fix (unsat) |
| `order3.smt2` | arbiter's `render_smt(order(), 3, "base")` for the Order machine; sat, the pay, ship, refund trace |
| `gstep.smt2` | arbiter's k-induction step (k = 1) for the guarded Order; unsat, so `induct()` proves it at k = 1 |
| `order_smt.py` | regenerates `order3.smt2` and `gstep.smt2` from the test fixtures (`uv run python research/examples/z3-contracts/order_smt.py` from the repo root) |

## Design-by-contract checkers (added 2026-12-12)

One function, four languages of tooling. `page_bounds(page, size, total)` returns the slice `[start, end)` of one
page. Contract: given `page >= 1`, `size >= 1`, `total >= 0`, it returns `0 <= start <= end <= total` and
`end - start <= size`. The bug: a page past the end (`page = 2, size = 1, total = 0`) gives `start = 1 > end = 0`.
The fix clamps `start` to `total`. Every output below was produced by `./contracts.sh` on 2026-12-12 (WSL2 Linux,
x86-64); `timings.out` holds each command's exit code and wall time from that run.

Tools: CrossHair 0.0.118 (`crosshair-tool`), deal 4.24.6 with deal-solver 0.1.2 and z3-solver 5.5.0.0, all in
`uv venv /tmp/z3-contracts-venv`; Z3 5.3.3 from `~/.cache/arbiter/bin/z3`; Node v24.19.0 (runs `.ts` directly);
theoremts / theoremts-cli 0.11.0 (`npm install -D` in a scratch dir); Kani 0.68.0 with CBMC 6.11.0
(`cargo install --locked --root /tmp/zc-kani kani-verifier`; its first run downloads a release bundle to
`~/.kani/kani-0.68.0` and a `nightly-2026-08-21` rustup toolchain, outside any scratch dir: delete both to undo).

| File | Command | Exit | What the output shows |
|---|---|---|---|
| `crosshair/page_bug.py` | `crosshair check --analysis_kind=PEP316 page_bug.py` | 1 | `bug.out`: postcondition false for `page_bounds(2, 1, 0)`, which returns `(1, 0)` |
| `crosshair/page_fixed.py` | `crosshair check --analysis_kind=PEP316 --per_condition_timeout=10 page_fixed.py` | 0 | `fixed.out` is empty: no counterexample found within the budget (not a proof) |
| `crosshair/refactor.py` | `crosshair diffbehavior refactor.page_bounds_base refactor.page_bounds_head` | 1 | `diff_raw.out`: a "no behaviour change" refactor differs, but at `page=0, total=-2`, outside the contract, because the two functions state no precondition and CrossHair searches every `int` |
| `crosshair/refactor_pre.py` | `crosshair diffbehavior refactor_pre.base refactor_pre.head` | 1 | `diff_pre.out`: the same pair with a PEP 316 `pre:` line in each docstring: the difference is still reported at `page=0, total=-2`, so `diffbehavior` does not apply docstring preconditions (run by hand on 2026-12-12; not in `timings.out`) |
| `crosshair/refactor.py` | `crosshair diffbehavior refactor.base_in_domain refactor.head_in_domain` | 1 | `diff_domain.out`: wrapping both versions in the precondition gives an in-domain difference: `(2, 1, 0)` returns `(0, 0)` on base and `(1, 0)` on HEAD |
| `deal/deal_page.py` | `python -m deal prove deal_page.py` | 0 | `page.out`: **false proof**: deal-solver reports `proved!` for the buggy function |
| `deal/deal_probe2.py` | `python -m deal prove deal_probe2.py` | 1 | `probe2.out`: isolates the cause: the chained comparison `0 <= result <= total` is "proved" for a function that breaks it; a non-chained postcondition on the same code fails with a counterexample |
| `deal/deal_page_unchained.py` | `python -m deal prove deal_page_unchained.py` | 1 | `unchained.out`: the same contract written with `and` instead of a chain: counterexample `page=15, size=1, total=7` for the bug, `proved!` for the fix |
| `ts/page_bug.smt2` | `z3 -smt2 page_bug.smt2` | 0 | `page_bug.out`: `sat` with a model `page 11, size 16, total 5`: a hand translation of `ts/page.ts` `pageBounds` plus "not postcondition" |
| `ts/page_fixed.smt2` | `z3 -smt2 page_fixed.smt2` | 0 | `page_fixed.out`: `unsat` for `pageBoundsFixed`: no input breaks the contract (for integer inputs, as the `@pre` states) |
| `ts/replay.ts` | `node replay.ts 11 16 5` | 0 | `replay.out`: z3's model run on the real TypeScript: `pageBounds` returns `[160, 5]`, post `BROKEN`; `pageBoundsFixed` returns `[5, 5]`, post holds |
| `theoremts/page_obj.ts` | `theorem verify --strict page_obj.ts` | 1 | `obj.out`: theoremts proves `pageBoundsFixed` and gives the counterexample `page = 2, size = 1, total = 0` for `pageBounds` |
| `theoremts/page_tuple.ts` | `theorem verify --strict page_tuple.ts` | 0 | `tuple.out`: the same functions returning a tuple `[start, end]`: "contracts are NOT being checked", yet "No contract violations found" and exit 0 even with `--strict` |
| `kani/page_bug/` | `cargo kani -Z function-contracts --output-format=terse` | 1 | `bug.out`: the `ensures` clause fails, plus two u32 overflows (`(page - 1) * size`, `start + size`) the Python and TS versions cannot have |
| `kani/page_bug/` | `cargo kani -Z function-contracts -Z concrete-playback --concrete-playback=print --output-format=terse` | 1 | `bug_playback.out`: each failed check as a ready-to-paste Rust unit test with concrete inputs (48 s; the plain check takes under 2 s) |
| `kani/page_fixed/` | `cargo kani -Z function-contracts --output-format=terse` | 0 | `fixed.out`: `VERIFICATION:- SUCCESSFUL` with saturating arithmetic and a clamped `start`: a proof for every u32 input |

`contracts.sh` regenerates every `*.out` above and `timings.out`; it expects the tools at the paths in its header.
Go has no example: Gobra needs Java 11+ and SBT, and this host has no Java.
