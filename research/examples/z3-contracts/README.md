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
