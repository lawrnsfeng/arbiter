# Deterministic simulation testing: can a seeded, replayable run of the real code confirm the concurrency and fault bugs arbiter's state gate predicts?

Date: 2026-12-12. Keys: `[DS-n]`. Ledger: T-60. Issue: #16.

## 1. Scope and reading depth

Read for this file, all on 2026-12-12:

- **FoundationDB**: the "Simulation and Testing" docs page `[DS-1]` (full); the SIGMOD 2021 paper `[DS-2]` (§4
  "Simulation Testing" and §6.2 read in full from the PDF; the rest skimmed); Will Wilson's Strange Loop 2014 talk
  `[DS-3]` (full, through YouTube's auto-generated captions, so quotes are from a machine transcript).
- **TigerBeetle**: `docs/internals/vopr.md` `[DS-4]` (full).
- **Antithesis**: "How Antithesis works" `[DS-5]` (docs page, full) and the deterministic hypervisor post `[DS-6]`
  (full).
- **Go**: `go doc testing/synctest` from go1.26.5 `[DS-7]` (full package doc); the Go blog post introducing synctest
  `[DS-8]` (first 300 of 431 lines: everything up to and including the I/O section); Go 1.25 release notes, synctest
  section `[DS-9]`.
- **Rust**: READMEs of turmoil `[DS-10]`, madsim `[DS-11]`, loom `[DS-12]` and shuttle `[DS-13]` (full READMEs, not
  the API docs).
- **TypeScript**: fast-check's "Race conditions" docs page `[DS-14]` (full) and its `Parameters` source and scheduler
  snippets through Context7 (`/dubzzz/fast-check`).
- **Python**: the frontrun README `[DS-15]` (first 300 of 590 lines plus the async sections) and Trio's testing docs
  `[DS-16]` (the time and inter-task ordering sections).
- **Overview**: Unmesh Joshi's "Deterministic Simulation Testing" on martinfowler.com `[DS-17]` (introduction,
  sources of nondeterminism, trade-offs, coding rules; the Tickloom code walkthrough skimmed).
- **Papers** (abstract only, arXiv API): Fray `[DS-18]`, REINS `[DS-19]`, model-based testing of actor systems
  `[DS-20]`.
- GitHub and registry metadata for every tool in §4, read on 2026-12-12.

Not read: the sled simulation guide and TigerBeetle's liveness blog post, both linked from the sources above. They
were not fetched, and nothing in this file relies on them. The Antithesis "sometimes assertions" page is cited
second-hand through `skills/e2e-design/references/current-practice.md` §6 and was not re-opened.

Six runnable examples are in `research/examples/deterministic-simulation/`. Their README lists each command, tool
version and output.

## 2. What it is

**The problem.** A concurrent or distributed program does not behave as a pure function of its inputs. The same test
can pass or fail depending on things the test does not control: which thread or task runs next, when a network
message arrives, what the clock reads, when a disk write becomes durable `[DS-17]`. Will Wilson's example: a packet
delayed in the network arrives after a retry, a non-idempotent handler applies it twice, and "you can never get it to
show up again" `[DS-3]`. A test that fails 5% of the time "is worse than a test that always fails": it "gets
retried until green" `[DS-15]`.

**The technique.** Deterministic simulation testing (DST) runs the real code inside a harness that owns every source
of nondeterminism. The harness decides:
- the clock: time only moves when the harness moves it;
- scheduling: which task, thread or process runs next;
- the network and the disk: when a message or write completes, and whether it fails;
- randomness: one pseudo-random generator, seeded.

All of those choices are drawn from one seed. So a seed becomes a complete description of a run: rerunning the seed
replays the run exactly, bug included `[DS-2]` `[DS-4]` `[DS-17]`.

DST has three parts `[DS-3]`:
1. "single-threaded pseudo-concurrency": many simulated actors on one real thread, so no real thread scheduler adds
   randomness;
2. a simulated implementation of everything the program talks to (network, disk, OS);
3. a program that is itself deterministic: no unseeded random numbers, no wall-clock reads, no iteration over
   unordered collections.

**How it finds bugs.** Run thousands of seeds. Each seed picks a different schedule and different faults. After each
run, check invariants: assertions in the code, plus checkers that compare the final state with the contract.
FoundationDB's "cycle test" keeps a ring of keys intact through concurrent transactions, so a broken ring proves an
atomicity or isolation failure `[DS-1]` `[DS-3]`. When a seed breaks an invariant, the seed is the bug report.

**What it needs.**
- Control over the sources of nondeterminism. Either the code is written against interfaces the harness can replace,
  or a hypervisor intercepts the OS (Antithesis) `[DS-6]` `[DS-17]`.
- Invariants. Like any property-based test, DST only finds what an assertion or a checker can see `[DS-5]`.

**What it cannot see.**
- Code outside the simulation: third-party libraries and dependencies `[DS-2]`.
- Performance problems such as imperfect load balancing `[DS-2]`.
- Misunderstood OS contracts. Several FoundationDB bugs came from "the true operating system contract being weaker
  than it was believed to be" `[DS-2]`.
- Any fault the simulator does not model. Wilson calls a simulation that is "not brutal enough" the nightmare case
  `[DS-3]`.

**The small example** (`research/examples/deterministic-simulation/`). The class is the check-then-act `Seats.book`:

```ts
async book(): Promise<void> {
  if (this.left === 0) throw new Error("sold out");
  await this.pay.charge();      // another book() can run here and pass the same check
  this.left -= 1;
}
```

A seeded simulation decides when each buyer arrives, when each pending charge settles and whether a charge is
declined. The three variants differ in setup: TypeScript runs 2 or 3 buyers with fast-check generating the declines;
Python runs 3 buyers with a 25% decline rate; Go runs 3 buyers and, having no `await`, releases the mutex between the
check and the charge instead. Every variant has one seat and checks the same contract.

- **TypeScript.** fast-check's scheduler with seed 42 finds the oversell on run 10 (`left=-1 sold=2`). Replaying
  seed 42 with path `9:0` reproduces it in one run. The fix passes 1,000 seeded schedules (`ts/01`, `02`, `04`).
- **Python.** A 119-line stdlib simulator finds the bug in 483 of 1,000 seeds. Seed 0 replays to an identical trace,
  checked by sha256 (`py/01`, `02`).
- **Go.** `testing/synctest` with a seeded generator finds it at seed 3, while `go test -race` stays silent (`go/01`,
  `03`).

## 3. Findings

**Terms used below.**
- *arbiter's agents*: A4 finds concurrency defects; ST writes a state machine from the code; SJ judges whether that
  model is faithful; V verifies a finding; P (the proof agent) runs commands to prove it.
- *Evidence rungs*: E4 is a reproduction test that fails before a fix and passes after it; E5 is a run under a
  dynamic checker (race detector, sanitizer) taken from each language cookbook's "Sanitizer / race" row.
- *`GAP-FLAKY`*: e2e-judge's label for a test whose outcome changes across runs.
- *DPOR* (dynamic partial order reduction): explores only interleavings that differ in the order of conflicting
  accesses. *PCT* (probabilistic concurrency testing): a randomized scheduler with a bound on how likely it is to hit a
  bug of a given depth.
- *C11 memory model*: the rules for which values a thread may read from atomic variables in C, C++ and Rust.
- *BMC / k-induction*: bounded model checking (search every run up to k steps) and its induction extension that proves
  an invariant for all lengths; the state gate runs both with z3.

**DST is the main testing method of two databases, and their owners credit it with their reliability.**
- *Scale.* FoundationDB runs "tens of thousands of simulations every night" and estimates "roughly one trillion
  CPU-hours" of simulation in total `[DS-1]`. In 2014 Wilson gave "5 to 10 million simulation runs per night" `[DS-3]`.
- *Results.* CloudKit ran FoundationDB "for more than 0.5M disk years without a single data corruption event" `[DS-2]`.
  The same paper credits simulation with letting the team attempt "ambitious, ground-up rewrites of major subsystems"
  `[DS-2]`. Bugs found "in the wild" were first reproduced in simulation, by improving the simulator, and only then
  debugged `[DS-2]`.
- *TigerBeetle.* Its simulator, the VOPR, stubs out "the clock, network, and disk operations", injects faults from a
  seed, and replays any failure from "the seed and Git commit hash" `[DS-4]`. TigerBeetle says one minute of VOPR time
  equals "days of real-world testing" `[DS-4]`.
- *What the evidence is.* These are self-reports from the projects that built the simulators. None is a controlled
  comparison with other testing methods.

**Seed and replay are the point; finding the bug is only half.** Live fault injection (chaos testing, Jepsen) finds
bugs, but the next run may take a different path. Two things change between runs: the fault schedule, if it is not
seeded, and the execution itself (thread scheduling, network and disk timing), even when the faults are the same
`[DS-17]`. A seeded fault generator alone fixes only the first `[DS-17]`. Antithesis wraps the whole system in a
deterministic hypervisor for the same reason: a bug you can replay supports "destructive analysis", and you can prove
a fix `[DS-6]`. Determinism also makes plain logging useful. Adding logs "generally does not affect the deterministic
ordering of events, so an exact reproduction is guaranteed" `[DS-2]`.

**Nondeterminism creeps back in, so mature users check for it.**
- *FoundationDB.* About 1% of runs are executed twice with the same inputs, and the next random number is compared;
  a mismatch is a "determinism failure" `[DS-3]`.
- *Coding rules.* Joshi lists six rules for the deterministic core: no system clock, no unseeded randomness, no
  threads or standard futures, no direct I/O, no iteration over unordered collections, no cross-thread callbacks. He
  enforces them with ArchUnit tests and a runtime owner-thread check, because "relying on developer discipline or
  code reviews to enforce these rules does not scale" `[DS-17]`.
- *Our own Go example hit this.* With `testing/synctest`, seed 3 replayed identically 10 out of 10 times. But the
  number of failing seeds out of 1,000 varied from 577 to 584 across 9 identical runs (`go/01-search.out` and the 8 runs in `go/05-repeatability.out`).
  The cause is visible in seed 86 (`go/06-tie-seed86.out`): at 40ms of fake time, buyer 0's check and buyer 1's
  commit happen at the same instant, and the seed passed 3 times and failed 3 times. synctest fakes time and detects
  when every goroutine is blocked `[DS-7]`. Its documentation says nothing about choosing the order of goroutines that
  wake at the same fake time, and our run shows that order varies. [INFERENCE] synctest is a deterministic clock, not
  a deterministic scheduler. A Go harness needs distinct event times, or its own ordering, to make every seed
  replayable.

**DST makes rare states common on purpose.**
- *Buggification.* FoundationDB lets the simulator inject "unusual (but not contract-breaking) behavior" at marked
  points in the code: return an error from an operation that usually succeeds, add a delay, choose an unusual tuning
  value `[DS-2]`.
- *Swarm testing.* Each run picks a random cluster size, workload, fault rate and subset of buggification points
  `[DS-2]`.
- *Higher fault rates.* Faults are made far more frequent than in production. Wilson: disks that fail "every two or
  three years" in the field fail "every two or three minutes" in simulation `[DS-3]`.
- *Coverage of situations, not lines.* The `TEST(buffer.is_full())` macro counts how many runs reached a condition.
  When the count is zero, the developer adds faults or workloads until it is not `[DS-2]`. This matches the
  Antithesis "sometimes assertion" already recorded in e2e-design's current-practice notes.
- *Our TypeScript example.* Injecting declined charges caught a half fix that the scheduler alone would not have
  caught. `SeatsNoRollback` takes the seat before the await but keeps it when the card is declined
  (`ts/03-find-norollback.out`, `left=0 sold=0`).

**A simulator teaches its users to beat it.** Wilson: a bug the simulator catches gives instant negative feedback, and
a bug it misses gives none, so "I am slowly but surely being trained to write the kinds of bugs that slip through our
simulation framework" `[DS-3]`. FoundationDB's answer was real hardware with power cycling ("sinkhole"), which found
no database bugs but did find bugs in Zookeeper and in a package manager that did not fsync `[DS-3]`. [INFERENCE] For
review, a passing simulation is evidence about the faults the simulator models, and nothing more. A reviewer should
ask which faults and interleavings the harness can produce.

**A data-race detector does not find these bugs.** `Seats.Book` in Go holds the mutex for every access to `Left`, so
`go test -race` reports nothing. The seeded simulation fails on the invariant (`go/03-race-detector.out`). Shuttle's
README opens with the same kind of bug: every access holds a `Mutex`, yet there is "an obvious race condition" that a
plain test only finds if it gets lucky `[DS-13]`. [INFERENCE] arbiter's current concurrency evidence (E5, through the cookbooks' "Sanitizer / race" rows: `-race`,
Miri, TSan, `python -X dev`) catches memory-level data races. It cannot confirm a check-then-act logic race, which is exactly what the
state gate's concurrent models predict.

**Controlled concurrency testing is an active research area, and agents now steer it.**
- *Fray.* Runs JVM tests under a controlled scheduler. With random search it finds "70% more bugs than JPF and 77%
  more bugs than RR's chaos mode" on 53 benchmark programs. It found 18 real bugs in Kafka, Lucene and Guava across
  2,655 tests `[DS-18]`.
- *REINS.* Has an agent form hypotheses about a concurrency bug and turn them into "constraints on event orders and
  variable states" that guide a controlled scheduler. It "detects more bugs within the same time budget" on three
  benchmarks and found six unknown bugs `[DS-19]`.
- *Model-based testing.* Generates an exhaustive test suite from a finite-state model to close the gap between a
  model-checked specification and its implementation `[DS-20]`.
- Only the abstracts were read. The numbers come from the authors' own benchmarks (JVM for Fray).

**The model and the simulation found the same interleaving.** arbiter's state gate already models an `await` as a
boundary (ST checklist items 4 and 10; `Target.awaits`). On the Seats model (two in-flight calls `a` and `b`),
`statecheck.enumerate_` reports `a_check, b_check, a_commit1, b_commit0` reaching `left=-1`
(`model/01-enumerate.out`).

The seeded runs found the same shape in real code:
- TypeScript seed 42: both arrivals before either charge (`ts/01`);
- Python seed 0: three checks before any charge (`py/01`);
- Go seed 3 (`go/01`).

fast-check's `fc.schedulerFor([1, 2, 3, 4])` turns the model's trace into one fixed schedule. As a `node:test` it
fails on `Seats` and passes on `SeatsFixed` (`ts/06-trace-test.out`). [INFERENCE] This is the missing link between a
model counterexample and an E4 proof: the proof agent writes a regression test that forces the model's interleaving
on the real code, with no timing and no flakiness.

**The model and the simulation miss different bugs.** The model above has no "charge declined" action, so it cannot
find the `SeatsNoRollback` bug, which fault injection found (`ts/03`). In the other direction, the simulation
sampled schedules: 483 of 1,000 Python seeds hit the oversell, so a single seed can miss it. The model enumerates
every reachable state of its abstraction. [INFERENCE] Neither replaces the other. The model says which interleavings
and faults matter, and the simulation confirms them on the real code.

**Adopting DST costs a lot for systems and little for one class.**
- *Systems.* For a whole service, DST "cannot be added as an afterthought". It needs a single-threaded core and
  asynchronous I/O interfaces designed in from the start `[DS-17]`. FoundationDB built a C++ extension (Flow) for it
  `[DS-2]` `[DS-3]`, and madsim needs patched crates, including `getrandom` `[DS-11]`. The hypervisor route
  (Antithesis) avoids changing the code, at the cost of a commercial platform `[DS-6]` `[DS-17]`.
- *One class with an `await`.* The cost is small. fast-check's scheduler wraps a promise-returning dependency
  (`scheduleFunction`) and releases tasks in a seeded order `[DS-14]`. frontrun explores interleavings at `await`
  points with no code change `[DS-15]`. synctest needs no change to the code under test `[DS-8]`. Each example here is
  under 120 lines of harness. [INFERENCE] For review, the relevant unit is the target the state gate already isolates:
  one class or module and its awaits. Whole-system DST stays the owning team's investment.

## 4. Tools and current practice

| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
|---|---|---|---|---|
| `testing/synctest` | Go | Runs a test in a "bubble" with a fake clock that jumps when every goroutine is durably blocked; `Wait` for quiescence. Does not choose goroutine order (our `go/06`) | standard library since Go 1.25 (experiment in 1.24); Go team | `[DS-7]` `[DS-8]` `[DS-9]` |
| `go test -race` | Go | Data-race detector on executed paths; silent on mutex-protected check-then-act (our `go/03`) | standard toolchain | cookbook, `go/03` |
| fast-check `fc.scheduler` / `schedulerFor` | TypeScript, JavaScript | Wraps promises or async functions; a seeded scheduler decides resolution order; `seed` + `path` replay; `scheduledModelRun` for model-based tests | 5,420 stars, v4.11.0 on npm (modified 2026-12-11), Nicolas Dubien | `[DS-14]` |
| frontrun | Python | Controlled scheduling of threads, asyncio tasks or processes: DPOR (default), random, marker schedules; virtual clock; replayable counterexamples | 6 stars, v0.8.0 2026-11-25, personal repository (MPL-2.0) | `[DS-15]` |
| Trio `MockClock`, `Sequencer`, `wait_all_tasks_blocked` | Python (Trio only) | Fake clock with autojump; explicit task ordering | 7,369 stars, v0.35.0 2026-10-31, python-trio | `[DS-16]` |
| Hand-written seeded asyncio harness | Python | ~120 lines of stdlib: a fake dependency whose futures a seeded driver settles (`py/sim.py`) | this research, not a library | `py/` |
| loom | Rust | Exhaustively permutes thread interleavings under the C11 memory model, with state reduction; known unsoundness for load buffering and `SeqCst` treated as `AcqRel` | 2,902 stars, v0.7.3 2026-11-08, tokio-rs | `[DS-12]` |
| shuttle | Rust | Randomized controlled scheduling (PCT); not sound but "scales to much larger test cases than Loom"; replaces `std::sync` and `thread` imports | 1,151 stars, v0.9.12 2026-12-11, AWS Labs | `[DS-13]` |
| turmoil | Rust | Multiple hosts on one thread with simulated network and filesystem; latency, drops, partitions, crashes, torn writes from a seeded RNG | 1,351 stars, v0.7.2 2026-04-24, tokio-rs | `[DS-10]` |
| madsim | Rust | tokio-like async runtime with deterministic simulation; drop-in `madsim-tokio`, `madsim-tonic`; `RUSTFLAGS="--cfg madsim"` | 1,196 stars, crate 0.2.34 2025-10-11, madsim-rs; used by RisingWave | `[DS-11]` |
| Antithesis | any (Linux containers) | Deterministic hypervisor runs the whole system with fault injection and guided exploration; property assertions | commercial platform | `[DS-5]` `[DS-6]` |
| FoundationDB simulator, TigerBeetle VOPR | C++ (Flow), Zig | In-house whole-system simulators; reference designs | FoundationDB 16,922 stars, release 7.4.8; TigerBeetle 17,697 stars, release 0.18.1 | `[DS-1]` `[DS-2]` `[DS-4]` |

**Current practice, by language.**
- *Rust* has the most tools of the four languages [INFERENCE, from this table]. loom checks low-level synchronization exhaustively, shuttle samples larger tests,
  and turmoil and madsim simulate networks of async services `[DS-10]`–`[DS-13]`.
- *Go* got first-party fake time in 1.25 `[DS-9]`. Scheduling stays with the Go runtime (our `go/06`).
- *TypeScript*: fast-check's scheduler controls promise ordering and is actively maintained `[DS-14]`; other TypeScript
  options were not surveyed.
- *Python* [INFERENCE]: no mature asyncio DST library was found. frontrun is the most capable we found, but it has 6 stars and
  lives in a personal repository. A web search on 2026-12-12 also listed simloom (1 star) and several PyPI packages
  dated within the last year (seedloop, detloop, detangle, askew-dst, faultbed; not opened). None
  has a track record. For a review gate, a short stdlib harness like `py/sim.py` is the safer default.

## 5. SDLC map

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | A requirement on shared state names the contract a simulation checks ("a seat is never sold twice", "a seat is never lost"), the concurrent callers, and the faults the environment can produce (declines, timeouts, restarts). | planner and forge spec: for a story with concurrent callers, add an acceptance criterion stating the invariant under interleaving and the fault list (proposed) | e2e-design names "concurrent access scenarios" through Kiro's analysis and has an invariant oracle for races: `skills/e2e-design/references/current-practice.md` §1, `references/unhappy.md` §8 |
| Design review | Ask whether the design has a deterministic seam: clock, randomness, I/O and scheduling behind interfaces a test can replace `[DS-17]`. Whole-system DST is a design decision, not a test added later. | EGM-style fresh review (T-49, T-50): one question in the design checklist for services with consensus, replication or money movement (proposed) | none |
| Implement | Write against injected clock and RNG; keep the six determinism rules `[DS-17]`; add buggification points on rare paths `[DS-2]`. | rulebook and the go/rust engineers: a rule "no wall clock or unseeded randomness inside a simulated core" only for repos that adopt DST (proposed, low priority) | none |
| Code review | When the state gate finds an invariant violation on a concurrent target (`Target.concurrent`, `awaits`), the counterexample is an interleaving. A forced-schedule test turns it into an E4 proof on the real code (`ts/06`). A4 races get the same replay. A diff that adds a check-then-act across an `await` without a test that controls the schedule gets a missing-test finding. | state gate (`statecheck.candidates` → V → P), A4 brief, P brief E4/E5, language cookbooks (proposed: an interleaving-replay row) | `skills/arbiter-review/references/agents/ST.md` items 4 and 10; `arbiter/statecheck.py` `awaits`, `MAX_ACTIONS`; A4 item 7 "Show the interleaving"; the "Sanitizer / race" rows (used by E5) in `skills/{go,python,rust,ts}-review/references/cookbook.md` cover data races only, and the TS row (`node --trace-warnings`, `--unhandled-rejections=strict`) has no race detector at all |
| Test | Seeded schedule and fault exploration of the changed class, with the contract as the oracle and seed replay for failures. e2e-judge counts a test whose outcome varies across runs as flaky; a seeded harness makes it fail every time instead. | e2e-design (a concurrency obligation is met by a seeded schedule test or a forced-schedule test), e2e-judge (accepts seed + replay as evidence), test-engineer | `skills/e2e-design/references/techniques.md` (fast-check `scheduledModelRun`, `seed`/`path` replay); `skills/e2e-judge/SKILL.md` `GAP-FLAKY`; `unhappy.md` §8 holds a request in `page.route` to force a race |
| Release | Run many more seeds before a release, as FoundationDB does `[DS-2]`; record the seed count with the release. | forge release step, A8 (only for repos with a simulator) | none |
| Operate | A production incident on shared state becomes a seed: improve the simulator until it reproduces the incident, then debug `[DS-2]`. Traces give the event order to reproduce. | runtime traces (T-61): an observed interleaving from a trace becomes a forced schedule | none in arbiter; Python conformance (`pipeline._conform`) checks sequential test traces only |

## 6. Relation to the other booked topics

- **T-56 TLA+ (depends on each other).** TLA+ and the state gate enumerate an abstract model's interleavings. DST runs
  the real code under chosen schedules. The state gate's counterexample tells DST which schedule to force, and a
  forced schedule confirms the model on the code (`model/01` → `ts/06`). DST also finds faults the model left out
  (`ts/03`).
- **T-52 property-based tests (DST builds on it).** fast-check's scheduler is a property-based arbitrary with seed,
  path and shrinking `[DS-14]`. Antithesis calls its method "a form of property-based testing" `[DS-5]`. DST is
  property-based testing whose generated input includes the schedule and the faults.
- **T-59 assertions and invariants (complementary).** DST finds only what assertions catch. TigerBeetle keeps its
  assertions on in production and calls them "a force multiplier" with simulation `[DS-4]`. FoundationDB's coverage
  macros measure whether a situation was reached at all `[DS-2]`.
- **T-55 mutation testing (complementary).** "Introduce bugs and see if they make it through simulation" was
  Wilson's proposed check of the simulator itself `[DS-3]`. That is mutation testing aimed at the harness.
- **T-53 fuzzing (overlaps).** Antithesis describes its input generation as fuzzing plus fault injection `[DS-5]`. A
  simulation seed acts like a fuzz input.
- **T-61 traces (complementary).** Traces supply observed event orders. DST replays them. Python runtime conformance
  could check interleaved runs produced by a simulation (proposal 3).
- **T-57 Z3 and contracts (weak link).** BMC/k-induction prove properties of the model. DST tests the code. No direct
  dependency.
- **T-64 canary releases (separate).** A canary samples real traffic in production. DST samples simulated
  environments before merge.

## 7. Proposals

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| T-? | The proof agent confirms a state-gate violation on a concurrent target with a forced-schedule test: the counterexample's action order is replayed on the real code with a controlled scheduler (TS `fc.schedulerFor`, Python a fake dependency whose futures the test settles in order, Go `synctest` with distinct fake times, Rust loom/shuttle), and the test must fail before the fix and pass after | proposed | `[DS-14]` `[DS-15]` `[DS-7]` `[DS-12]`; measured on one case: `model/01-enumerate.out` → `ts/06-trace-test.out` (fails on `Seats`, passes on `SeatsFixed`) | P brief (E4 rung), V brief, `statecheck.candidates` `proof_plan.idea` text for concurrent targets | Cheapest decider: add a concurrent TS seeded case (`Seats.book`) to `eval/seeded/ts/` and compare P's E4 success rate on it with and without a cookbook row naming the forced-schedule recipe |
| T-? | Cookbook row "Interleaving replay" in every language cookbook, separate from the data-race row: data-race tools (`-race`, TSan, Miri) are silent on mutex-protected check-then-act | proposed | `go/03-race-detector.out` (race detector silent, invariant fails), `[DS-13]`; one case | `skills/{go,python,rust,ts}-review/references/cookbook.md` | Cheapest decider: run A4 on the seeded concurrent case with and without the row; count E5 proofs that name the interleaving and whether any `-race`-only proofs are wrongly accepted as confirmation |
| T-? | Concurrent targets feed runtime conformance with interleaved runs: for a Python target with `concurrent: true`, the tracer records a seeded simulation's runs (its fake dependency settles futures in a seeded order) as well as the sequential tests, so `everystate conform` checks the model against at least one interleaving | proposed | `py/02-replay-seats.out` (identical replay), `[DS-2]` (exact reproduction); none measured in arbiter | `pipeline._trace_tests`, `pipeline._conform`, `statecheck.observe_spec` | Cheapest decider: on one Python seeded case, count how many model actions conformance exercises with sequential tests only versus with 20 seeded interleavings |
| T-? | e2e-design / e2e-judge: a concurrency obligation (shared state with two or more callers) is met only by a test that controls the schedule (seeded or forced) and checks the contract invariant; a `Promise.all` test whose interleaving is left to the runtime counts as `GAP-FLAKY` risk | proposed | `[DS-17]` (two runs, same faults, different executions), `[DS-14]`, `unhappy.md` §8; no arbiter measurement | `skills/e2e-design/references/unhappy.md` §8, `skills/e2e-judge/references/rubric.md` | Cheapest decider: give e2e-judge the Seats case with a plain `Promise.all` test and with `ts/sim.ts`; check whether the rubric tells them apart today |
| T-? | A determinism check for simulation evidence: a seed counts as proof only if two replays give the same trace (FoundationDB reruns about 1% of runs to compare) | proposed | `[DS-3]`; measured: Go seed 86 passed 3 times and failed 3 times (`go/06`), Python seed 0 identical twice (`py/02`) | P brief (when the proof is a seeded run), cookbook rows above | Cheapest decider: none needed beyond the cookbook text; validate on the Go example that a double replay flags seed 86 |

Not proposed: whole-system DST, a simulator inside arbiter, and buggification rules for reviewed repos. These are
architecture choices for the owning team `[DS-17]`. Review can ask whether a seam exists (§5 design review), but
cannot add one.

## 8. Risks and open questions

- **Evidence size.** The industrial claims `[DS-1]`–`[DS-4]` are self-reports from the teams that built the
  simulators. The research numbers `[DS-18]` `[DS-19]` come from the authors' own
  benchmarks (JVM for Fray), read from abstracts only. Our own evidence is one defect in three languages. Nothing here measures whether DST helps an LLM reviewer.
- **False confidence.** A harness passes for every fault it cannot produce `[DS-3]`. A proof that uses a forced
  schedule confirms one interleaving. It does not show that the fix covers all interleavings. The model checker covers
  those, within its abstraction.
- **Determinism leaks.** synctest left goroutine order at equal fake times unforced (`go/06`). [INFERENCE] Python's harness is
  deterministic only because the asyncio ready queue is FIFO and the test does no real I/O. Any real
  socket, thread or wall-clock read in the code under test breaks replay silently. A double-replay check (proposal 5)
  catches that.
- **Python tooling risk.** frontrun is young (v0.8.0, 6 stars) and lives in a personal repository. Its opcode-level schedules "are not
  stable across Python versions" (its await-level schedules are) `[DS-15]`. arbiter should not depend on it without
  a trial.
- **Sandbox cost.** A proof run must fit the P agent's sandbox budget. The examples run in seconds (1,000 Python seeds
  in 0.23 s of wall time on this host, `py/05-timing.out`). A real service's test fixture may not.
- **Open: abstraction gap.** The model's actions (`a_check`, `a_commit1`) must map to scheduled tasks in the harness
  (arrival, charge settlement). The ST machine already cites `code` lines, but a mechanical mapping from action to
  scheduling point is not designed. How much can P derive without help?
- **Open: Go scheduling.** Is there a maintained Go tool that controls goroutine order (as loom and shuttle do for
  Rust), or must Go proofs rely on distinct fake times? Not searched beyond the standard library.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| DS-1 | Simulation and Testing (FoundationDB 8.0.1 docs) | Apple / FoundationDB project | updated 2026-11-17 | https://apple.github.io/foundationdb/testing.html | docs page, full |
| DS-2 | FoundationDB: A Distributed Unbundled Transactional Key Value Store (SIGMOD 2021) | J. Zhou, M. Xu, A. Shraer, B. Namasivayam, W. Wilson, B. Collins, D. Scherer, et al. | 2021 | https://www.foundationdb.org/files/fdb-paper.pdf | full for §4 and §6.2; rest skimmed |
| DS-3 | Testing Distributed Systems w/ Deterministic Simulation (Strange Loop) | Will Wilson | 2014-09-20 | https://www.youtube.com/watch?v=4fFDFbi3toc | full, auto-generated captions |
| DS-4 | Deterministic Simulation Testing (`docs/internals/vopr.md`) | TigerBeetle | main branch, read 2026-12-12 | https://github.com/tigerbeetle/tigerbeetle/blob/main/docs/internals/vopr.md | full |
| DS-5 | How Antithesis works | Antithesis | read 2026-12-12 | https://antithesis.com/docs/introduction/how_antithesis_works/ | docs page, full |
| DS-6 | So you think you want to write a deterministic hypervisor? | Alex Pshenichkin, Antithesis | 2024-03-20 | https://antithesis.com/blog/deterministic_hypervisor/ | full |
| DS-7 | Package `testing/synctest` (`go doc`, go1.26.5) | The Go Authors | go1.26.5 | https://pkg.go.dev/testing/synctest | full package doc (local `go doc`; pkg.go.dev returned no body) |
| DS-8 | Testing concurrent code with testing/synctest | Damien Neil, Go blog | 2025-02-19 | https://go.dev/blog/synctest | lines 1-300 of 431 |
| DS-9 | Go 1.25 Release Notes, "New testing/synctest package" | The Go Authors | 2025-08 | https://go.dev/doc/go1.25 | section read |
| DS-10 | turmoil README | tokio-rs | v0.7.2, 2026-04-24 | https://github.com/tokio-rs/turmoil | README |
| DS-11 | MadSim README | madsim-rs | crate 0.2.34, 2025-10-11 | https://github.com/madsim-rs/madsim | README |
| DS-12 | Loom README | tokio-rs | v0.7.3, 2026-11-08 | https://github.com/tokio-rs/loom | README |
| DS-13 | Shuttle README | AWS Labs | v0.9.12, 2026-12-11 | https://github.com/awslabs/shuttle | README |
| DS-14 | Race conditions (fast-check docs) and `Parameters` source | Nicolas Dubien, fast-check | v4.11.0 | https://github.com/dubzzz/fast-check/blob/main/website/docs/advanced/race-conditions.md | docs page, full; Parameters via Context7 |
| DS-15 | Frontrun README | Lucas Wiman | v0.8.0, 2026-11-25 | https://github.com/lucaswiman/frontrun | README, lines 1-300 and async sections |
| DS-16 | Testing made easier with trio.testing | python-trio | v0.35.0 | https://trio.readthedocs.io/en/stable/reference-testing.html | docs page, time and ordering sections |
| DS-17 | Deterministic Simulation Testing | Unmesh Joshi, martinfowler.com | 2026-11-17 | https://martinfowler.com/articles/deterministic-simulation-testing.html | introduction, nondeterminism and trade-off sections full; code walkthrough skimmed |
| DS-18 | Fray: An Efficient General-Purpose Concurrency Testing Platform for the JVM (arXiv 2501.12618) | Ao Li, Byeongjee Kang, Vasudev Vikram, et al. | 2025-01-22 (v2 2025-08-27) | https://arxiv.org/abs/2501.12618 | abstract |
| DS-19 | REINS: Agent-guided Thread Scheduling for Concurrency Bug Detection and Reproduction (arXiv 2610.13421) | Yu Zhang, Corina S. Pasareanu, Guowei Yang | 2026-10-09 | https://arxiv.org/abs/2610.13421 | abstract |
| DS-20 | Model-based Testing of Practical Distributed Systems in Actor Model (arXiv 2512.08698) | Ilya Kokorin, Evgeny Chernatskiy, Vitaly Aksenov | 2025-12-09 | https://arxiv.org/abs/2512.08698 | abstract |
