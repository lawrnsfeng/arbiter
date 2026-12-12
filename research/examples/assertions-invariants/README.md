# Examples for research-assertions-invariants.md

All runs on 2026-12-12, Linux x86-64 (WSL2). Each folder has a `run.sh` that regenerates its `*.out` files. Outputs are
verbatim except where `run.sh` says it masks something (Go: timings and absolute paths).

Tools: Python 3.13.15 in a scratch venv `/tmp/assertions-invariants-venv` (`uv venv`, then
`uv pip install icontract==2.7.3 pytest bandit`; resolved pytest 9.2.0, bandit 1.9.4, see `py-order/versions.out`);
arbiter at commit `22a7ed1` (branch `docs/research-backlog`) for `statecheck.enumerate_`; node v24.19.0; TypeScript 5.9.3 with
`@types/node` 24.19.5 in scratch dir `/tmp/tscchk`; go 1.26.5.

| Folder / file | Command | Tool, version, date | What the output shows |
|---|---|---|---|
| `py-order/order.machine.json` | `uv run python -c "...order()..."` in arbiter (the `order()` machine of `tests/test_statecheck.py`, paths renamed to `order.py`) | arbiter 22a7ed1 (uv, Python 3.13), 2026-12-12 | The state gate's Machine for seeded case `eval/seeded/python/08-refund-after-ship`, with its invariant `ShippedPaid` and `observe` maps. |
| `py-order/model.out` | `uv run python -c "statecheck.enumerate_(m)['violations']"` in arbiter | arbiter 22a7ed1 statecheck, 2026-12-12 | arbiter's own model check: the trace `pay → ship → refund` ends in `{paid: false, shipped: true}`, breaking `ShippedPaid`. |
| `py-order/order_invariants.py` | `python emit_invariants.py order.machine.json` | Python 3.13.15, icontract 2.7.3, 2026-12-12 | A prototype emitter turns the model invariant plus the `observe` maps into an icontract class invariant. |
| `py-order/replay_buggy.out` | `python replay.py order_buggy` | Python 3.13.15, icontract 2.7.3, 2026-12-12 | The generated invariant stops the buggy `refund()` at the exact step the model predicted, with the values of `self.paid` and `self.shipped`. Exit 1. |
| `py-order/replay_buggy_O.out` | `python -O replay.py order_buggy` | Python 3.13.15, icontract 2.7.3, 2026-12-12 | Under `-O` the same run finishes silently in the illegal state `paid=False shipped=True`: icontract's default follows `__debug__`. Exit 0. |
| `py-order/replay_fixed.out` | `python replay.py order_fixed` | Python 3.13.15, icontract 2.7.3, 2026-12-12 | The guarded `refund()` (seeded case 09) refuses the call; the invariant holds. Exit 0. |
| `py-order/tests.out` | `pytest test_order.py` | Python 3.13.15, pytest 9.2.0, icontract 2.7.3, 2026-12-12 | The seeded case's own three tests pass on the buggy code even with the invariant installed: an assertion only fires when something drives the bad call order. |
| `py-order/bench.out` | `python bench.py` | Python 3.13.15, icontract 2.7.3, 2026-12-12 | Cost per `pay()` call (best of 5 × 200,000 on this machine): bare 22 ns, inline `assert` 38 ns, icontract invariant 508 ns. An earlier run on the same machine gave 52 / 88 / 734 ns: the ratio is stable (about 1.7× and 14-23×), the absolute numbers are not. |
| `py-order/bandit.out` | `bandit -q order_with_assert.py` | Python 3.13.15, bandit 1.9.4, 2026-12-12 | Bandit B101 flags the invariant `assert` the same way it flags input validation by `assert` (Low severity, High confidence). |
| `ts-seats/test_buggy.out` | `node --test seats.test.ts` | node v24.19.0, 2026-12-12 | Check-then-act across `await`: two concurrent `book()` calls on the last seat. The postcondition `assert.ok(this.left >= 0, "NeverOversold…")` turns the oversell into a rejected promise, but only after the payment and the decrement: it detects, it does not prevent. |
| `ts-seats/test_noassert.out` | `env SEATS=./seats_noassert.ts node --test seats.test.ts` | node v24.19.0, 2026-12-12 | The same code with the assert line deleted: both bookings report `ok`, so a second customer pays for a seat that does not exist. The test's check on the results (`assert.deepEqual(reasons.sort(), ["ok", "sold out"])`, seats.test.ts:12) notices; nothing in the code does. |
| `ts-seats/test_fixed.out` | `env SEATS=./seats_fixed.ts node --test seats.test.ts` | node v24.19.0, 2026-12-12 | Reserve before the `await`, give the seat back on payment failure: both tests pass. |
| `ts-seats/tsc.out` | `tsc -p tsconfig.json` (strict) | node v24.19.0, TypeScript 5.9.3, 2026-12-12 | All three variants type-check; `assert.ok` from `node:assert` is typed as an assertion function. |
| `go-ledger/buggy_off.out` | `go test -v ./buggy` | go 1.26.5, 2026-12-12 | Default build (invariant check compiled out): the self-transfer bug creates money (`alice:75 bob:85`, total 150) and the test passes. |
| `go-ledger/buggy_on.out` | `go test -v -tags invariants ./buggy` | go 1.26.5, 2026-12-12 | The `invariants` build tag compiles the check in: `panic: invariant MoneyConserved broken: sum of balances 160 != total 150` at the bad transfer. |
| `go-ledger/fixed_on.out` | `go test -v -tags invariants ./fixed` | go 1.26.5, 2026-12-12 | The fix rejects `from == to` with a returned error (an operating error), and the invariant holds. |

Notes found while running:
- icontract renders its violation message by re-reading the decorator's source line, so a contract built by calling
  `icontract.invariant(...)(cls)` outside decorator syntax crashed with `SyntaxError: Decorator corresponding to the line
  5 could not be found` (first attempt, not kept). The emitter therefore writes decorator syntax.
- `py-order/bench.out` timings are one machine's numbers for a trivial method; they show the order of magnitude, not a
  general overhead.
