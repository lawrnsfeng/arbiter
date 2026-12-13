# Property-based test examples (T-52)

Run on 2026-12-12. Every `*.out` is the verbatim output of the command on its first line. Absolute paths in
stack traces are the scratch directories the commands ran in.

Tools, all outside arbiter's dependencies:
- Python 3.13.15, Hypothesis 6.173.2, pytest 9.2.0 in a scratch venv:
  `uv venv /tmp/property-tests-venv --python 3.13 && uv pip install --python /tmp/property-tests-venv/bin/python hypothesis pytest`.
- Node v24.19.0 (runs `.ts` directly), fast-check 4.11.0 in a scratch dir: `/tmp/property-tests-npm` with
  `npm i fast-check@4` and `"type": "module"`; the example `.ts` files were copied there and run (no `node_modules` here).
- Go 1.26.5, `pgregory.net/rapid` v1.3.0 (`go.mod`/`go.sum` here; `go test` fetches it).
- arbiter's own `statecheck.enumerate_` (`uv run` from the repo root) for `gate-enumerate.out`.

The defects come from arbiter's seeded cases: `eval/seeded/python/01-pagination-off-by-one`,
`eval/seeded/ts/04-date-range-boundary`, `eval/seeded/python/08-refund-after-ship` and its clean twin `09`.
Seeds are fixed (`derandomize=True`, `seed: 42`, `-rapid.seed=1`) so the outputs reproduce.

| Dir / file | Command (in that dir) | Shows |
|---|---|---|
| `py-pagination/buggy.out` | `IMPL=pager_buggy pytest -q -p no:cacheprovider test_paginate.py` | Round-trip property "pages concatenated give back the list, none over-full" fails; Hypothesis shrinks to `items=[0, 0], per_page=1`. The example test shipped with the change passes. |
| `py-pagination/fixed.out` | `IMPL=pager_fixed pytest ...` | Both tests pass. |
| `py-order-stateful/machine-08.json`, `machine-09.json` | dumped from `tests/test_statecheck.py` `order()` and `order(GUARDED)` | The state gate's Order machines, unchanged. |
| `py-order-stateful/machine_test.py` | — | Generic: turns any such Machine JSON into a Hypothesis `RuleBasedStateMachine` (one rule per action; guard decides "must succeed" or "must raise"; after every step, observed state = model state and no invariant's `forbid` holds). |
| `py-order-stateful/buggy-08.out` | `MACHINE=machine-08.json CODE=shop_08 pytest -q -p no:cacheprovider machine_test.py` | Fails `ShippedPaid` with the shrunk program `pay(); ship(); refund()`. |
| `py-order-stateful/fixed-09.out` | `MACHINE=machine-09.json CODE=shop_09 pytest ...` | Guarded refund (case 09) against its machine: passes 200 programs. |
| `py-order-stateful/drift-08-on-fixed.out` | `MACHINE=machine-08.json CODE=shop_09 pytest ...` | Wrong model for the code: machine 08 says refund is always allowed, the code raises `already shipped`. The run checks the model against the code (runtime conformance), not only the code against the invariant. |
| `py-order-stateful/gate-enumerate.out` | `uv run python research/examples/property-tests/py-order-stateful/gate_enumerate.py <machine-08> <machine-09>` (repo root) | The state gate's exhaustive search on the same machines (one trace step per line; regenerated 2026-12-13): one `ShippedPaid` violation with trace `pay, ship, refund` for 08, none for 09. Same trace as the random search. |
| `ts-date-range/buggy.out` | `IMPL=./report_buggy.ts node --test report.test.ts` | Oracle property "kept exactly when from <= day <= to" fails, shrunk to one booking on the `to` day (`2026-01-03`, period `2026-01-01`..`2026-01-03`). The metamorphic property "widening never drops a booking" passes on the buggy code. |
| `ts-date-range/fixed.out` | `IMPL=./report_fixed.ts node --test report.test.ts` | Both pass. |
| `ts-order-model/buggy.out` | `MACHINE=08 IMPL=./order_buggy.ts node --test order.test.ts` | fast-check `commands` + `modelRun`, one command per machine action: counterexample `[pay,ship,refund]` with a `replayPath`. |
| `ts-order-model/fixed.out` | `MACHINE=09 IMPL=./order_fixed.ts node --test order.test.ts` | Passes; machine 09 adds `refund(rejected)`, which must throw when shipped. |
| `ts-order-model/drift-08-on-fixed.out` | `MACHINE=08 IMPL=./order_fixed.ts node --test order.test.ts` | Model/code drift on TypeScript: `Error: already shipped` from `Order.refund`. |
| `go-order-rapid/buggy.out` | `go test -count=1 . -rapid.seed=1 -rapid.nofailfile` | rapid `t.Repeat` state machine: `pay`, `ship`, `refund` then `ShippedPaid broken`. |
| `go-order-rapid/fixed.out` | `go test -tags=fixed -count=1 -v . -rapid.seed=1 -rapid.nofailfile` | `[rapid] OK, passed 100 tests`. |
