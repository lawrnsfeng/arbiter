# Deterministic simulation examples: the `Seats.book` oversell

Run on 2026-12-12 (Linux x64, WSL2). Every `*.out` file is verbatim tool output; Go test durations are replaced by `Ns`, except `go/06-tie-seed86.out`, which keeps the raw `(0.00s)` per run.

The defect in every language: `book()` checks `left`, awaits a payment (or charges with the lock released), then
decrements `left`. Two calls can both pass the check while the first payment is in flight, so one seat is sold twice.
The contract every harness checks: "a seat is never sold twice" (`left >= 0`), and with fault injection also "a seat
is never lost" (`left + sold == capacity`).

| Example | Command | Tool and version | Output | What it shows |
|---|---|---|---|---|
| `ts/seats.ts`, `ts/sim.ts` | `node sim.ts find Seats 42` | Node v24.19.0 (type stripping), fast-check 4.11.0 `fc.scheduler()` | `ts/01-find-seats.out` | Seed 42 finds the oversell on run 10 (`left=-1 sold=2`); the counterexample is the release order of the scheduled tasks |
| same | `node sim.ts replay Seats 42 9:0` | same | `ts/02-replay-seats.out` | Seed + path replays only the minimal counterexample (`runs=1`), same schedule |
| same | `node sim.ts find SeatsNoRollback 42` | same | `ts/03-find-norollback.out` | Fault injection (a declined card) catches a half fix that loses a seat (`left=0 sold=0`) |
| same | `node sim.ts find SeatsFixed 42` | same | `ts/04-find-fixed.out` | The fix passes 1,000 seeded schedules with faults |
| same | `node sim.ts find Seats 7` | same | `ts/05-find-seats-seed7.out` | Another seed reaches the same bug by a different run number |
| `ts/trace.test.ts` | `node --test trace.test.ts`; `IMPL=SeatsFixed node --test trace.test.ts` | Node v24.19.0 `node:test`, fast-check 4.11.0 `fc.schedulerFor` | `ts/06-trace-test.out` | The state gate's counterexample (`model/01-enumerate.out`) as one fixed schedule: fails on `Seats`, passes on `SeatsFixed` |
| `py/seats.py`, `py/sim.py` | `python3 sim.py find Seats 1000` | CPython 3.14.4, stdlib `asyncio` + `random` only | `py/01-find-seats.out` | 483 of 1,000 seeds oversell; seed 0's trace has 3 buyers pass the check before any charge settles |
| same | `python3 sim.py replay Seats 0` | same | `py/02-replay-seats.out` | Two replays of seed 0 give identical traces (same sha256) |
| same | `python3 sim.py find SeatsFixed 1000` | same | `py/03-find-fixed.out` | 0 of 1,000 seeds break the contract, declines included |
| `py/frontrun_seats.py` | `/tmp/deterministic-simulation-venv/bin/python frontrun_seats.py` | frontrun 0.8.0 (DPOR over `await` points), CPython 3.13.15 in a scratch venv | `py/04-frontrun.out` | A library finds the same race in 2 explored interleavings and proves the fix at that granularity |
| `go/seats.go`, `go/seats_test.go` | `go test -count=1 -v -run TestSeatsSimulation` | go1.26.5, `testing/synctest` (fake time), `math/rand/v2` PCG seed | `go/01-search.out` | Seed 3 oversells; 577 of 1,000 seeds fail; simulated milliseconds cost no wall time |
| same | `... -seed 3` | same | `go/02-replay-seed3.out` | One seed replays the same trace |
| same | `... -race -seed 3` | same, race detector on | `go/03-race-detector.out` | The race detector reports nothing: every access holds the mutex, so this is a logic race, not a data race; only the invariant catches it |
| same | `... -fixed` | same | `go/04-fixed.out` | `BookFixed` passes 1,000 seeds |
| same | repeated search and replay | same | `go/05-repeatability.out` | Seed 3 replays identically 10/10, but the 1,000-seed count varies 577-584 across 9 runs (8 here plus `go/01`) |
| same | `... -seed 86`, 6 times | same | `go/06-tie-seed86.out` | Why: at 40ms of fake time buyer 0's check and buyer 1's commit happen at the same instant; synctest fakes time but does not choose goroutine order, so seed 86 passes 3 times and fails 3 times |
| `model/seats_model.py` | `uv run python research/examples/deterministic-simulation/model/seats_model.py` (from the arbiter repo root) | arbiter `statecheck.enumerate_` on branch `docs/research-backlog` | `model/01-enumerate.out` | The state gate's model of the same code finds `a_check, b_check, a_commit1, b_commit0` reaching `left=-1` |

## Setup (scratch only; nothing here touches arbiter's dependencies)

- TypeScript: `mkdir /tmp/dst-ts && cd /tmp/dst-ts && npm init -y && npm pkg set type=module && npm install fast-check@4`,
  then copy `ts/*.ts` there and run the commands above. `node_modules` is not committed.
- Python: `sim.py` needs only the standard library. frontrun: `uv venv /tmp/deterministic-simulation-venv && uv pip
  install --python /tmp/deterministic-simulation-venv/bin/python frontrun`.
- Go: `cd go && go test ...` (module `seats`, go 1.25+ for `testing/synctest` and `sync.WaitGroup.Go`).

Timing: `py/05-timing.out` records `time python3 -B sim.py find Seats 1000` (1,000 seeds, wall time on this host).
