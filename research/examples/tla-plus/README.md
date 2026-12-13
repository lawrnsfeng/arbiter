# TLA+ examples (T-56)

Run on 2026-12-12 on Linux (WSL2). Every `*.out` file is the verbatim output of the command, with the exit status
appended as a last line `exit N`.

Tools:
- everystate 0.4.6 (`~/.cache/arbiter/bin/everystate`, installed by `arbiter prefetch`; prints
  `TLC2 Version 2.19 ... (everystate 0.4.6)`).
- Node v24.19.0 (TypeScript files run directly with type stripping).
- Python 3.14.4 (system) for the stand-alone scripts; Python 3.13.15 from arbiter's own `.venv` (`uv run --offline`)
  for `04-action-property/arbiter_history.py`, which imports `arbiter.statecheck`. Nothing was installed.
- Java TLC was not run: no JVM on the host (`java: command not found`), the reason ledger X-19 dropped it.

`E=~/.cache/arbiter/bin/everystate` below. Commands run from the example's folder unless said otherwise.

| Folder | Command | What the output shows |
|---|---|---|
| `01-order` | `$E Order.tla` → `Order.out`; `$E -json Order.tla` → `Order.json.out` | A hand-written TLA+ model of `order.ts` (refund has no guard) breaks `ShippedPaid` after `Pay, Ship, Refund`: 4 distinct states, exit 12. |
| `01-order` | `$E OrderFixed.tla` → `OrderFixed.out` | With `Refund == ~shipped /\ ...` the model has 3 reachable states and no error, exit 0. |
| `01-order` | `node --test order.test.ts` → `replay-bug.out`; `FIXED=1 node --test order.test.ts` → `replay-fixed.out` | The checker's trace, replayed through the public TS methods, fails on the code (`shipped=true paid=false`) and passes once `refund()` throws after ship. |
| `02-seats` | `$E pcal Seats.tla` → `pcal.out`, then `$E Seats.tla` → `Seats.out` | PlusCal model of check-then-act across `await`, translated by everystate's PlusCal translator: two buyers oversell (`left = -1`) in 7 states of trace, exit 12. |
| `02-seats` | `$E pcal SeatsLocked.tla` → `pcal-locked.out`, `$E SeatsLocked.tla` → `SeatsLocked.out` | Holding one lock from the check to the decrement: 16 distinct states, no error, exit 0. |
| `02-seats` | `python3 seats.py` / `FIXED=1 python3 seats.py`; `node seats.ts` / `FIXED=1 node seats.ts` → `seats-{py,ts}-{bug,fixed}.out` | The same interleaving in real asyncio and real TS promises: both `book()` calls succeed and `left: -1` (exit 1); with the lock or a promise chain the second call gets "sold out" and `left: 0` (exit 0). |
| `03-conform` | `python3 order.py > trace-bug.jsonl`; `$E conform -trace trace-bug.jsonl Order.tla` → `conform-bug.out` (and `-json` → `conform-bug.json.out`); same with `FIXED=1` → `conform-fixed.out` | Trace validation. `Order.tla` is the intended design (refund refused after ship). A scenario that never asserts the contract is recorded as JSON Lines; the drifted code's run does not conform (line 4, `Refund cannot happen here`, exit 20); the fixed code's run conforms (exit 0). |
| `04-action-property` | `$E -config Action.cfg X.tla` and `$E -config Temporal.cfg X.tla` for X in `Subscription`, `SubscriptionFixed`, `SubscriptionReopen` → `X.Action.out`, `X.Temporal.out` | "Never active again" without a history variable. The buggy `Resume` breaks both the one-step action property (exit 13) and the temporal property (exit 12). With the fix both pass. A later `Reopen` (cancelled → trial → active) passes the one-step action property but breaks the temporal one (exit 12): a one-step property misses multi-step histories. |
| `04-action-property` | from the arbiter-ts root: `uv run --offline python research/examples/tla-plus/04-action-property/arbiter_history.py` → `arbiter_history.out` | The deck's history-variable answer through arbiter's own `render_tla` and `enumerate_`: 0 violations in 3 states; adding `reopen` gives `NoReactivation` with trace `cancel, reopen, activate`. arbiter's contract has no action or temporal properties, so the history variable is how it says "again". |
| `05-mbt` | `$E -dump dot,actionlabels Order.dot Order.tla` → `dump.out`, `Order.dot`; `python3 gen_tests.py Order.dot > test_generated.py`; `python3 -m unittest test_generated -v` → `unittest-bug.out`, `FIXED=1 ...` → `unittest-fixed.out` | Model-based test generation: one unittest per (reachable state, action), 9 tests from 3 states x 3 actions. On the drifted code `test_from_pay_ship_then_refund` fails (`ValueError not raised`); on the fixed code 9 of 9 pass. |
| `06-gate` | from the arbiter-ts root: `uv run --offline python research/examples/tla-plus/06-gate/gate_outputs.py` → `gate_outputs.out` | arbiter's own `render_tla`, `enumerate_` and `crosscheck` (everystate 0.4.6) on variants of the case 08/09 machine, for the deck: the rendered cfg with `CHECK_DEADLOCK FALSE`; the fixed order passing (3 states) but failing at the initial state once `init` holds every stored value; the liveness property `PaidShips` under `WF_vars(ship)` failing with `pay, refund` (and passing without `refund`); a model with a dead value `lost`, a dead action `recover` and a vacuous invariant `NeverLost`. Every case: `crosscheck: agrees`. |
| `06-gate` | from the arbiter-ts root: `uv run --offline python research/examples/tla-plus/06-gate/answer.py` → `answer.out` | The deck's exercise answer (Subscription with history variable `everCancelled`) through `render_tla` and `enumerate_`: with `resume()` unguarded, `NoReactivation` breaks via `cancel, resume` in 4 states; with the guard, 3 states and no violation. |
