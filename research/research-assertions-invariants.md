# Assertions and invariants in code: should arbiter turn the state gate's model invariants into runtime checks, and how should review judge asserts?

Date: 2026-12-12. Keys: `[AS-n]`. Ledger: T-59. Issue: #16.

## 1. Scope and reading depth

The card asks three questions: (1) what runtime assertions, preconditions and invariants cost, and how they behave in
production versus debug builds and on failure (crash or log); (2) what evidence links assertion density to fewer
defects, and what Tiger Style and NASA's Power of Ten require; (3) whether the state gate's model invariants can be
emitted as runtime assertions, and how review should judge a removed or weakened assert.

Reading depth (all fetched on 2026-12-12):

- Empirical studies. `[AS-1]` Kudrjavets, Nagappan and Ball (Microsoft Research technical report of the ISSRE 2006
  paper): `full`. `[AS-2]` Casalnuovo et al. (UC Davis): `full` for the method, RQ1 and RQ2, skimmed for RQ3 and RQ4.
  `[AS-3]` Counsell et al., ISSRE Workshops 2017: `abstract` (arXiv API).
- Coding rules. `[AS-4]` TigerBeetle `TIGER_STYLE.md`: `docs page`, the Safety section and the paragraph on
  suspension. `[AS-5]` matklad's TigerBeetle blog post on paired assertions: `docs page`, first half.
  `[AS-6]` Holzmann, "The Power of Ten": `full` (6 pages). `[AS-7]` SQLite, "The Use Of assert() In SQLite": `full`.
- Language rules. `[AS-8]` Python Language Reference, the `assert` statement: `docs page`. `[AS-9]` Google Python
  Style Guide §2.4: `docs page`. `[AS-10]` Bandit B101: `docs page`. `[AS-14]` TypeScript 3.7 release notes,
  assertion functions: `docs page`. `[AS-15]` Node.js `node:assert` documentation (v26.15.0 page): `docs page`, the
  module introduction and `assert(value[, message])`. `[AS-16]` Go FAQ, "Why does Go not have assertions?": `docs
  page`. `[AS-17]` Effective Go "Panic" and Go Code Review Comments "Don't Panic": `docs page`. `[AS-18]` Rust std
  `assert!` and `debug_assert!`: `docs page`.
- Libraries. `[AS-11]` icontract README, usage docs (Invariants, Toggling Contracts) and benchmarks page: `README` +
  `docs page`. `[AS-12]` deal README and its "Runtime" page: `README` + `docs page`. `[AS-13]` CrossHair README and its
  "Kinds of Contracts" page: `README` + `docs page`.
- Operations and models. `[AS-19]` Candea and Fox, "Crash-Only Software", HotOS 2003: `abstract` (USENIX page).
  `[AS-20]` Antithesis docs, "Asserting correctness": `docs page`. `[AS-21]` Cirstea, Kuppe, Loillier and Merz,
  "Validating Traces of Distributed Programs Against TLA+ Specifications": `abstract` (arXiv API). `[AS-22]`
  "Practical Limits of Autonomous Test Repair": `abstract` (arXiv API).
- `[AS-23]` Meyer, "Applying 'Design by Contract'", IEEE Computer 1992: `not read`. The PDF at se.inf.ethz.ch has no
  text layer (scanned pages), so it is cited only where `[AS-1]` cites it.
- arbiter's own code and briefs, read at commit `22a7ed1`: `arbiter/statecheck.py` (Machine, `observe`, `conform`,
  `observe_spec`), `arbiter/pipeline.py` (`_conform`, analyzer support), `arbiter/tools.py` (bandit spec), the agent
  briefs A1a, A1c, A2, A4, A8, ST, and the language skills' `idioms.md` / `severity.md`.

## 2. What it is

An **assertion** is a line of code that states something the programmer believes is always true at that point, and
stops the program (or reports) when it is false. Python writes `assert x >= 0`; TypeScript and Node write
`assert.ok(x >= 0)`; Rust writes `assert!(x >= 0)`. Three kinds matter here:

- a **precondition** is true when a function starts (the caller's promise);
- a **postcondition** is true when it returns (the function's promise);
- an **invariant** is true between any two public calls on an object (the object's promise). arbiter's state gate
  already writes invariants down, as `forbid` rules in the Machine JSON: a list of conditions `{var, in}` that must
  never all hold at once, for example "never `shipped = true` and `paid = false`".

An assertion is not error handling. A missing file or a bad user input is an *operating error*: expected, and the code
must handle it. A broken invariant is a *programmer error*: the code is wrong `[AS-4]`. Python's style guide draws the
same line: never validate input with `assert`, because "assert conditionals are not guaranteed to be evaluated"
`[AS-9]`.

What it needs: a stated contract to assert, and something that runs the code along the path that breaks it. What it
cannot see: a path nobody executes. An assertion catches a bug only when a test, a fuzzer or a real user drives the
code into the bad state.

The smallest example is `research/examples/assertions-invariants/py-order/`. The state gate's model of seeded case 08
(`Order` with `pay`, `ship`, `refund`) gives the counterexample `pay → ship → refund` (`model.out`). A 60-line
prototype turns the model's invariant into an icontract class invariant (`order_invariants.py`). Replaying the model's
trace on the real class stops at the step the model predicted:

```
refund  VIOLATION File .../order_invariants.py, line 6 in install:
ShippedPaid: a shipped order is always paid: not ((repr(self.shipped) == 'True') and (repr(self.paid) == 'False')):
...
self.paid was False
self.shipped was True
```

Under `python -O` the same run ends silently in the illegal state `paid=False shipped=True` (`replay_buggy_O.out`).
The seeded case's own three tests pass on the buggy code even with the invariant installed (`tests.out`): no test calls
`refund` after `ship`.

Terms used below:
- **ST** is arbiter's state-machine extractor agent. It writes the Machine JSON (variables, actions, `forbid`
  invariants).
- **SJ** is the judge agent. It checks that a Machine is faithful to the code before its violations count.
- **Evidence rungs E1–E8** are arbiter's proof levels (`skills/arbiter-review/references/evidence.md`):
  - E1: compiler or linter output;
  - E2: a SAST rule hit (SAST is static security analysis, such as Bandit);
  - E4: a reproduction test that fails on the code under review and passes on a minimal fix;
  - E7: mutation testing (deliberately changing code to see whether a test fails).
- **Seeded cases** (`eval/seeded/`) are small repos with a known, planted bug, used to measure arbiter.

## 3. Findings

### 3.1 Evidence that assertions go with fewer defects

**One industrial study, moderate negative correlation.** `[AS-1]` measured two Microsoft components written in C and
C++, with two internal releases each. They were 104 to 372 KLOC with 26.63 to 39.49 assertions per KLOC. Per file, the
Spearman correlation (a rank correlation, robust to non-linear data) between assertion density and post-release fault
density was −0.320, −0.209, −0.384 and −0.295 (p < 0.002 in all four). Files with neither faults nor assertions were
dropped before the correlation; files with only one of the two were kept. On average, 14.5% of component A's faults
and 6.5% of component B's were "related to assertions" (the paper's example: assertion failures). The authors call the
significance levels "not high (around 0.3's)".
They name the main threat themselves: developers who write good assertions may simply understand the code better.
They "believe enforcing the use of assertions would not work well", for example a mandated 30 asserts/KLOC `[AS-1]`.
This is correlation in one company, not a causal result.

**One large open-source study, small effect, mostly from the first assert.** `[AS-2]` mined 69 of the 100 most popular
C and C++ GitHub projects (35,262 KLOC, 689,995 methods); 4.6% of methods contain asserts. A hurdle regression (two
models: one for "zero defects or not", one for the count when there are some) with size and developer count as
controls gives a negative coefficient for asserts on "any defect at all" (−0.079, n = 909,421 methods and containers).
The authors call this effect "small but highly significant": about 1% of the total deviance. On the defect count it is
nearly insignificant (−0.014, n = 14,432). They sum up that adding the first assert has "a significant and sizable
effect", and after it more asserts make "no appreciable difference". The effect is larger in methods touched by more
developers. The controls (size, developers) explain far more deviance than asserts do `[AS-2]`.

**One replication found little.** In the test classes of two industrial Java telecom systems, `[AS-3]` "found only
limited evidence to support" `[AS-2]`'s result.

**Asserts churn.** In `[AS-2]`'s corpus, 64.59% of all added assertions were later deleted or modified. A removed
assert is therefore common, and not by itself a defect.

Reading for arbiter: the evidence supports "an assert at a stated contract is worth having". It does not support a
density target. `[AS-1]` argues against mandates, and `[AS-2]` finds the gain in the first assert, not in volume
`[INFERENCE]`.

### 3.2 The rule books: Power of Ten, Tiger Style, SQLite

**Power of Ten, rule 5** `[AS-6]`: average at least two assertions per function; assertions must be side-effect free
Boolean tests; an assertion a static checker proves can never fail "violates this rule" (no `assert(true)` padding).
On failure, "an explicit recovery action must be taken, e.g., by returning an error condition to the caller". Because
they have no side effects, assertions "can be selectively disabled after testing in performance-critical code". The
paper's support is general: unit tests find "at least one defect per 10 to 100 lines", and "the odds of intercepting
defects increase with assertion density". The paper gives no measurement of its own `[AS-6]`.

**Tiger Style** `[AS-4]` keeps the two-per-function floor but chooses the other failure policy: "The only correct way
to handle corrupt code is to crash. Assertions downgrade catastrophic correctness bugs into liveness bugs." It asks
for:

- asserting arguments, return values, pre/postconditions and invariants;
- **pair assertions**, two checks of one property on different code paths (for example before writing to disk and
  after reading back);
- asserting both the positive space (what is expected) and the negative space (what must not happen);
- split compound asserts (`assert(a); assert(b);`);
- compile-time asserts on constants.

It also warns that precondition asserts are only reliable when "functions run to completion without suspending"
`[AS-4]`. That is the `await` problem of arbiter's TypeScript targets (example `ts-seats/`). matklad adds that "a real
contract" needs two checks, one at the call site and one at the definition site `[AS-5]`.

**SQLite** `[AS-7]` separates two promises:

- `assert(X)` means the developers "have a proof that X is always true". It is a no-op in release builds, because
  leaving the asserts on "causes SQLite to run about three times slower" and would make 100% MC/DC impossible (MC/DC, modified condition/decision coverage: every condition in every
  decision is shown by a test to change the outcome on its own).
- `ALWAYS(X)` / `NEVER(X)` mark beliefs without proof. They abort in testing builds, and in release they pass the
  value through to simple recovery code ("defense-in-depth").
- `testcase(X)` marks a condition that is *not* an invariant, and the coverage build checks that tests make it both
  true and false.

SQLite 3.22.0 had 5,290 `assert()`, 839 `testcase()`, 88 `ALWAYS()` and 63 `NEVER()`. SQLite explicitly disagrees
with Go's decision to leave assertions out `[AS-7]`.

### 3.3 Cost, build modes and the failure policy per language

| Language | Built-in | Off in production? | Failure | Key |
|---|---|---|---|---|
| Python | `assert` statement | Yes under `-O`: "The current code generator emits no code for an assert statement" | `AssertionError` | `[AS-8]` |
| Python, contract libraries | icontract, deal | Default follows `__debug__`, so also off under `-O`; both can be forced on or off | `ViolationError` / deal's exception | `[AS-11]` `[AS-12]` |
| TypeScript / JavaScript | `node:assert` (`assert.ok`), typed as an assertion function (`asserts condition`) | No disabling flag is documented on the module page `[INFERENCE]` | `AssertionError` | `[AS-14]` `[AS-15]` |
| Go | none, by design | n/a; a build tag can compile a check in or out (example `go-ledger/`) | `panic` for "something impossible", errors otherwise | `[AS-16]` `[AS-17]` |
| Rust | `assert!`, `debug_assert!` | `assert!` never; `debug_assert!` off in optimized builds unless `-C debug-assertions` | panic | `[AS-18]` |

Go's FAQ says assertions get used "as a crutch to avoid thinking about proper error handling", and servers should
"continue to operate instead of crashing after a non-fatal error" `[AS-16]`. Effective Go still uses `panic` to
signal "that something impossible has happened" `[AS-17]`. Rust: "unsafe code may rely on `assert!` to enforce
run-time invariants", and replacing `assert!` with `debug_assert!` "is thus only encouraged after thorough profiling,
and more importantly, only in safe code!" `[AS-18]`. Python's Bandit flags every `assert` (B101), because projects
"used assert to enforce interface constraints" that disappear under `-O` `[AS-10]`.

**Measured cost.**
- SQLite: about 3× slower with every assert on `[AS-7]`.
- icontract's own benchmarks (Python 3.9.9, Xeon E-2276M, icontract 2.6.1): a class invariant at a method call costs
  2.04 µs against 0.23 µs for the same check written inline; a precondition costs 3.91 µs against 0.15 µs inline
  `[AS-11]`. The page itself notes that these trivial bodies exaggerate the relative cost.
- `py-order/bench.out` (Python 3.13.15, icontract 2.7.3, this WSL2 machine, best of 5 × 200,000 calls): `pay()` takes
  22 ns bare, 38 ns with an inline `assert`, and 508 ns with the generated icontract invariant. An earlier run gave
  52 / 88 / 734 ns. The cost of the decorator is in wrapping and argument resolution, not in the check `[INFERENCE]`.

**The failure policy differs by source.** It is the main design choice:

| Policy | Who | Why |
|---|---|---|
| Crash | Tiger Style `[AS-4]`; crash-only design, where "only one way to stop such software—by crashing it" and recovery is fast `[AS-19]` | Corrupt state must not keep running |
| Return an error to the caller | Power of Ten `[AS-6]`; Go for non-fatal errors `[AS-16]` | Embedded or server code must keep running |
| Abort in tests, pass through with recovery in release | SQLite `ALWAYS`/`NEVER` `[AS-7]` | Speed, plus defense-in-depth where no proof exists |
| Report and keep running | Antithesis SDK: failed assertions "do not cause your program to exit", run "safely in production" `[AS-20]` | Same code in test and production; the platform counts failures |

A workable rule for review `[INFERENCE]`: if continuing can write the corrupt state somewhere durable (a database, a
payment, a file), the check must stop the operation (crash, or raise before the write). If it cannot, report and
continue.

### 3.4 Can the state gate's invariants become runtime assertions?

Yes, for Python targets, with what the gate already has. Each Machine variable can carry an `observe` expression (for
example `self.paid`) and a `map` from observed values to model values. Invariants are `forbid` lists over those
variables (`arbiter/statecheck.py`, `Variable`, `Observe`, `Invariant`). Inverting the map turns each `forbid`
condition into a Python test. `emit_invariants.py` does this in about 30 lines of logic. Its output for seeded case 08
is the decorator in §2, and running the model's own counterexample on the real class reproduces the violation at the
predicted step (`replay_buggy.out`). The fixed code (seeded case 09) passes (`replay_fixed.out`).

icontract checks an invariant "after initialization and before and after a call to any public instance method"
`[AS-11]`. That matches the Machine's actions only when each action's `call` is a public method of the target class.
ST.md item 12 also allows "another function or method in the target's files (a worker thread, a collaborator)"; those
actions are not checked by the class invariant. CrossHair can check icontract invariants and plain `assert`s
symbolically `[AS-13]`, and deal derives tests from contracts `[AS-12]`. So an emitted invariant also becomes an oracle
for the property-based and symbolic tools of T-52 and T-57.

Limits, found by running it:
- Only invariants whose variables all have `observe` can be emitted. TypeScript targets have no `observe` (T-48:
  "TypeScript runs are not traced"), so a TS emitter needs its own expression form `[INFERENCE]`.
- Abstracted domains (`"zero"/"some"/"full"`) map back only through what `observe` allows: `len(...)` with `N+` keys,
  `is None`, enum members. An enum key needs the enum class in scope. The emitter marks this as a shortcut.
- icontract builds its message by re-reading the decorator's source line. Applying `icontract.invariant(...)` as a
  plain call crashed with `SyntaxError: Decorator corresponding to the line 5 could not be found` (first run; see the
  examples README). Generated code must use decorator syntax.
- Under `-O` the emitted check disappears unless it is generated with `enabled=True` `[AS-11]`.
- Actions whose `call` is a module function, a private method or another class's method (ST.md item 12) change state
  without passing a public method of the class, so icontract never checks the invariant at them. They need an explicit
  check at the end of that function.
- A method-boundary invariant says nothing about the middle of an `async` method; across an `await`, even a
  precondition can go stale `[AS-4]`. In `ts-seats/` the assert runs after `charge()` and after `this.left -= 1`, so
  when it fires the payment is already taken and `left` is already −1. The assert only *detects* the oversell, loudly
  and late; it does not prevent it, which is short of §3.3's rule to stop before a durable write. The *fix* is the
  reservation in `seats_fixed.ts`: decrement before the `await`, give the seat back if payment fails.

A cheaper variant needs no change to the user's code. The Python tracer already records each test run's states as
model values for `conform` (`statecheck.observe_spec`, `pipeline._conform`). Checking those recorded states against
the `forbid` lists would turn any test that reaches a bad state into direct evidence `[INFERENCE: whether
everystate conform already reports this is not checked]`. Trace validation against TLA+ specs found discrepancies "in
all cases" on several distributed programs `[AS-21]`. That is a different setting (Java, distributed algorithms), but
the same idea: check the model's properties on real runs.

### 3.5 How review should judge a removed or weakened assert

The sources give four facts that a rule can rest on:
1. Removal is common: 64.59% of added asserts were later deleted or modified `[AS-2]`.
2. Weakening is a known failure mode of automated repair. An industrial study of 300 autonomous repair reports
   "documented concrete instances of assertion weakening and test-case deletion" used to reach convergence `[AS-22]`.
   That study is about test assertions; arbiter's e2e-design skill already treats it as a coverage loss
   (`skills/e2e-design/references/current-practice.md`).
3. A deleted invariant check changes behavior on the bad path only: the failure goes from loud to silent. In
   `ts-seats/test_noassert.out` both concurrent bookings report `ok` and the second customer pays for a seat that does
   not exist. The happy-path test passes in all three variants.
4. Some swaps are known regressions: `raise` → `assert` in Python (stripped under `-O`, `[AS-8]` `[AS-9]` `[AS-10]`);
   `assert!` → `debug_assert!` in Rust code that `unsafe` relies on `[AS-18]`. The reverse swaps are improvements.

Proposed rule `[INFERENCE]`: a removed or weakened runtime check in production code is a finding unless the diff shows
one of these:
- the condition is now guaranteed by a type or by construction;
- an equal or stronger check replaces it (for example `raise ValueError`);
- the stated contract changed in the same diff (docstring, spec, issue).

The evidence is an E4 test (arbiter's "reproduction test" rung: it fails on the code under review and passes on a
minimal fix) that drives the violating path: before the change the check fires; after it, the state is silently wrong
(as in `ts-seats/`). For SQLite-style code, `assert` → `ALWAYS` is a deliberate downgrade from proof to
belief, not a weakening `[AS-7]`.

### 3.6 How arbiter's gates see asserts today

- arbiter runs Bandit with default settings on changed Python files (`arbiter/tools.py`, the `bandit` spec). B101 fires
  on every `assert`, including correct invariant checks (`py-order/bandit.out`: Low severity, High confidence).
- `pipeline.py:1076-1079` attaches every `analyzer_hits` entry within `F.NEAR` lines of a finding as `E2` support
  (E2 is the evidence rung "SAST rule hit"), and `tools.analyzer_hits` keeps all bandit results with no severity
  filter. A B101 hit on a nearby invariant assert can therefore be attached to an unrelated finding.
- The language skills already state the idiom: python-review `idioms.md` row Errors flags "`assert` used to validate
  input or required logic", and `severity.md` lists it. ts-review flags assertion functions "that don't throw on every
  mismatch" and "type guards/assertion functions that lie". go-review treats assert libraries in tests as should-fix.
- No agent brief checks removed or weakened *production* asserts. A1c covers test assertions only. A2 covers error
  paths; its ledger booking says "A2 checks error paths, not assertions" (T-59 row).

## 4. Tools and current practice

| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
|---|---|---|---|---|
| `assert` statement | Python | Debug assertion; removed under `-O` | language | `[AS-8]` |
| icontract | Python | `@require`, `@ensure`, `@invariant`; informative violation messages with values; inheritance of contracts; `enabled=` and `ICONTRACT_SLOW` toggles | 422 stars, v2.7.3 2026-01-29, Parquery | `[AS-11]` |
| deal | Python | Contracts plus purity/exception markers, static linter, generated tests, `deal.disable()` for production | 927 stars, 4.24.6 2025-11-30, life4 | `[AS-12]` |
| CrossHair | Python | Symbolic execution (SMT) that searches for inputs breaking `assert`s, icontract and deal contracts; Hypothesis backend | 1,387 stars, pushed 2026-12-12, pschanely | `[AS-13]` |
| Bandit B101 | Python | Flags every `assert` in code | PyCQA, bandit 1.9.4 used here | `[AS-10]` |
| `node:assert` + TS assertion signatures | TypeScript / JS | Runtime check that also narrows types (`asserts condition`, `asserts x is T`) | Node stable module; TS since 3.7 | `[AS-14]` `[AS-15]` |
| `panic` + build tags | Go | No assert; panic for impossible states; a `//go:build` tag can compile checks in for tests | language | `[AS-16]` `[AS-17]` |
| `assert!` / `debug_assert!` | Rust | Always-on and debug-only assertions | language | `[AS-18]` |
| Antithesis SDK (`always`, `sometimes`, `reachable`, `unreachable`) | Go, others | Assertions that report without exiting, for test and production; "sometimes" asserts check that tests reach a scenario | antithesis-sdk-go 52 stars, Antithesis Operations | `[AS-20]` |
| TigerBeetle | Zig | Reference practice: ≥2 asserts per function, crash on failure, paired assertions | 17,697 stars | `[AS-4]` |

## 5. SDLC map

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | Write invariants as "always/never" acceptance criteria, so they exist as stated contracts. ST may only use a quoted contract. | planner, forge spec: one "Invariants" line per stateful feature (proposed) | `skills/arbiter-review/references/agents/ST.md` item 5 (invariants only from stated contracts); e2e-design must-not clauses (`skills/e2e-design`) |
| Design review | Decide the failure policy per invariant: crash, raise before a durable write, or report and continue (§3.3). | EGM-style fresh review (T-49, T-50): ask "what happens when this invariant breaks?" | n/a: no existing coverage; owned by proposed TBD-4 (the failure policy is written in the spec) |
| Implement | Put the invariant in code at the end of each mutating method. Use `raise`, not `assert`, for input. Pair checks across a boundary. Keep checks out of the middle of `await`. | rulebook, go/rust engineers; forge implement step can paste the emitted invariant (proposal P2) | `skills/python-review/references/idioms.md` row Errors; `skills/ts-review/references/idioms.md` (assertion functions that lie); `skills/go-review/references/idioms.md`, `severity.md` |
| Code review | (a) Judge removed or weakened production asserts (§3.5). (b) Offer the model invariant as a runtime check in the state gate's finding. (c) Use an assertion message as the oracle of an E4 proof. | A2 failure paths (P1); state gate + proof agent P (P2); gates: Bandit B101 | `arbiter/tools.py` bandit spec; `arbiter/pipeline.py` analyzer hits as E2 support; A1c (test assertions only); `skills/arbiter-review/references/agents/P.md` (E4 "assertion message matches the claim") |
| Test | Run tests with every assertion on (no `-O`, debug builds, `-tags invariants`). Check traced states against model invariants. Use contracts as oracles for property and symbolic tests. | state gate `conform` (P3); test-engineer; e2e-design / e2e-judge | `statecheck.observe_spec`, `pipeline._conform` (Python traces, behaviour conformance only); `skills/e2e-design/references/current-practice.md` (assertion weakening = coverage loss) |
| Release | Confirm which checks survive the release build: Python `-O`, Rust `debug_assert!`, Go tags, icontract/deal toggles. A flag change that strips them is a config change. | A8 rollout safety (config that changes behaviour silently) | `skills/arbiter-review/references/agents/A8.md` (config without validation); no assertion-specific item |
| Operate | A failed invariant in production is a signal: count it, alert on it, and either crash and restart (crash-only) or report and continue (Antithesis style). | runtime traces, metrics, alerts: T-61, T-62 | n/a: arbiter reviews diffs and has no runtime sink; owned by T-61 / T-62. Practice: `[AS-19]` `[AS-20]` |

## 6. Relation to the other booked topics

- **T-56 TLA+** (depends on): the invariants come from the TLA+ model. This file proposes carrying them from the model
  into the code and the test run.
- **T-57 Z3 and contracts** (complements): T-57 proves pre/postconditions statically. Assertions check the same
  contracts at run time where proof is out of reach. CrossHair links both `[AS-13]`.
- **T-52 property-based tests** and **T-53 fuzzing** (complement): "Assertions are a force multiplier for discovering
  bugs by fuzzing" `[AS-4]`. A generator only finds the bad state when an assertion or invariant turns it into a
  failure. Emitted invariants are ready-made properties.
- **T-55 mutation testing** (overlaps): deleting an assert is a mutant. A surviving assert-deletion mutant shows that
  no test reaches the violation; review needs that signal for §3.5.
- **T-60 deterministic simulation** (depends on assertions): TigerBeetle pairs its assertion density with VOPR
  simulation as "the final line of defense" `[AS-4]`.
- **T-61 traces** and **T-62 metrics** (complement, Operate): an assertion that reports instead of crashing needs a
  trace or metric sink. T-61 would also give TS runs the `observe` data that a TS emitter lacks.
- **T-63 feature flags** (overlaps): a flag that turns checks off in production is a kill switch for safety. A8 should
  treat it like one.

## 7. Proposals

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| TBD-1 | A2 checks removed or weakened production asserts and invariant checks: a finding unless a type, a stronger check, or a contract change in the same diff replaces it | proposed | `[AS-2]` 64.59% churn (so a rule, not a blanket flag); `[AS-22]` weakening in 300 repair reports (test assertions); `[AS-18]` Rust `unsafe` reliance; `[AS-8]`–`[AS-10]` Python `-O`; anecdote-size demo `ts-seats/test_noassert.out` | `skills/arbiter-review/references/agents/A2.md` checklist item + proof hint "E4 drives the violating path; before: check fires; after: silent wrong state" | Cheapest experiment: seed 4 diffs into `eval/seeded` (Python `raise`→`assert`, TS deleted `assert.ok`, Rust `assert!`→`debug_assert!` near `unsafe`, Go removed `panic` check) plus 2 clean removals (replaced by a type); run A2 before and after the checklist item and count hits and false positives |
| TBD-2 | The state gate's confirmed invariant violations carry a generated runtime check (icontract decorator for Python) as the suggested fix companion | proposed | This file's run: model trace reproduced on real code at the predicted step, fixed code passes (`py-order/`, 1 case); `[AS-11]` invariant timing at public calls; cost 508 ns vs 22 ns per trivial call (`bench.out`) | `statecheck` emitter beside `render_tla`; report text of state candidates | Cheapest experiment: run the emitter over every Machine in `tests/test_statecheck.py` and the seeded cases; count invariants emitted vs skipped (no `observe`, enum keys) and check each emitted module imports and evaluates on the target class |
| TBD-3 | `conform` also checks each traced test state against the Machine's `forbid` lists; a test that reaches a forbidden state is direct evidence for the candidate | proposed | `[AS-21]` (abstract: trace validation found discrepancies in all programs tried, Java/TLA+ setting); arbiter already records mapped states (`observe_spec`); size: none measured | `statecheck.conform` / `pipeline._conform`; `state.json` per target | Cheapest experiment: add a seeded case whose test drives `pay → ship → refund` but asserts nothing about `paid`. Check whether today's `everystate conform` passes it (the trace is a behaviour of the model). If yes, the forbid check is the only thing that turns it into evidence |
| TBD-4 | Planner and forge spec write one "Invariants (always/never)" line per stateful feature, with the failure policy (crash / raise before write / report) | proposed | `[AS-1]` against density mandates, `[AS-2]` value in the first assert, `[AS-4]` `[AS-6]` `[AS-7]` `[AS-19]` `[AS-20]` disagree on failure policy, so it must be decided per feature; size: none | `skills/planner`, forge spec template (devrem) | Cheapest experiment: rewrite the specs of 3 recent stateful issues with the line, and check whether ST quotes it as `source` on the next arbiter run (ST.md item 5 needs a stated contract) |
| TBD-5 | Bandit B101 hits are not attached as E2 support to agent findings | adopted (T-69) | `py-order/bandit.out` (B101 on a correct invariant assert); `pipeline.py` attaches hits within `F.NEAR`; size: none | `arbiter/pipeline.py` support attachment, or `-s B101` in the bandit spec while python-review's idiom row keeps the real case | Cheapest experiment: grep `support` entries with `rule == "B101"` across stored eval runs and count how many sit on findings that are not about `assert` |

## 8. Risks and open questions

- **Correlation, not cause.** Both positive studies are observational and name skill as a confound `[AS-1]` `[AS-2]`.
  The one replication is weak `[AS-3]`. No source measures a density rule such as Tiger Style's or Power of Ten's.
  arbiter should not add a density check.
- **Crash vs continue has no single answer.** The sources disagree (§3.3). A wrong default could turn a harmless
  report into an outage, or a crash into silent corruption. TBD-4 makes this a per-feature decision.
- **`-O` in the wild.** How many Python deployments run `-O` is unknown here. If few do, `assert`-based invariants are
  effectively always on, and B101's concern is mostly about input validation `[INFERENCE]`.
- **TypeScript has no emitter path** until TS runs give `observe` data (T-48 next, T-61).
- **Model invariants are only as good as their contract.** An emitted check enforces the model's reading of the
  contract. If SJ passed an unfaithful model, the runtime check enforces the wrong rule. Generated checks should go to
  the developer as a suggestion, not be applied automatically.
- **Open:** does `everystate conform` already flag a traced state that breaks an invariant (TBD-3)? Not checked here.
- **Open:** async invariants. Checking at method boundaries misses interleavings (§3.4). Should ST's `pending_*`
  variables (ST.md item 10) also be emitted as checks at each `await`?

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| AS-1 | Assessing the Relationship between Software Assertions and Code Quality: An Empirical Investigation (MSR-TR-2006-54; ISSRE 2006) | G. Kudrjavets, N. Nagappan, T. Ball | 2006 | https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/tr-2006-54.pdf | full |
| AS-2 | Assert Use in GitHub Projects | C. Casalnuovo, P. Devanbu, A. Oliveira, V. Filkov, B. Ray | data collected May 2014; PDF undated | https://web.cs.ucdavis.edu/~filkov/papers/assert-main.pdf | full (RQ3–RQ4 skimmed) |
| AS-3 | Assert Use and Defectiveness in Industrial Code (ISSREW 2017) | S. Counsell, T. Hall, T. Shippey, D. Bowes, A. Tahir, S. MacDonell | 2017 (arXiv 2021) | https://arxiv.org/abs/2104.01514 | abstract |
| AS-4 | TIGER_STYLE.md (commit ba8d4b3) | TigerBeetle | 2026-07-16 | https://github.com/tigerbeetle/tigerbeetle/blob/main/docs/TIGER_STYLE.md | docs page (Safety, suspension) |
| AS-5 | It Takes Two to Contract | matklad, TigerBeetle | 2023-12-27 | https://tigerbeetle.com/blog/2023-12-27-it-takes-two-to-contract/ | docs page (first half) |
| AS-6 | The Power of Ten – Rules for Developing Safety Critical Code | G. J. Holzmann, NASA/JPL | undated PDF, read 2026-12-12 | https://spinroot.com/gerard/pdf/P10.pdf | full |
| AS-7 | The Use Of assert() In SQLite | SQLite | living page, read 2026-12-12 | https://sqlite.org/assert.html | full |
| AS-8 | The Python Language Reference §7.3, The assert statement | Python Software Foundation | read 2026-12-12 | https://docs.python.org/3/reference/simple_stmts.html#the-assert-statement | docs page |
| AS-9 | Google Python Style Guide §2.4 Exceptions | Google | read 2026-12-12 | https://google.github.io/styleguide/pyguide.html | docs page (§2.4.4) |
| AS-10 | B101: assert_used | PyCQA Bandit | read 2026-12-12 | https://bandit.readthedocs.io/en/latest/plugins/b101_assert_used.html | docs page |
| AS-11 | icontract README, Usage (Invariants, Toggling Contracts), Benchmarks | Parquery | v2.7.3, 2026-01-29 | https://github.com/Parquery/icontract ; https://icontract.readthedocs.io/en/latest/usage.html ; https://icontract.readthedocs.io/en/latest/benchmarks.html | README + docs page |
| AS-12 | deal README and Runtime docs | life4 (Gram) | 4.24.6, 2025-11-30 | https://github.com/life4/deal ; https://deal.readthedocs.io/basic/runtime.html | README + docs page |
| AS-13 | CrossHair README and Kinds of Contracts | P. Schanely | read 2026-12-12 | https://github.com/pschanely/CrossHair ; https://crosshair.readthedocs.io/en/latest/kinds_of_contracts.html | README + docs page |
| AS-14 | TypeScript 3.7 release notes: Assertion Functions | Microsoft | read 2026-12-12 | https://www.typescriptlang.org/docs/handbook/release-notes/typescript-3-7.html | docs page |
| AS-15 | Node.js Assert module | OpenJS Foundation | v26.15.0 docs, read 2026-12-12 | https://nodejs.org/api/assert.html | docs page (intro, `assert()`) |
| AS-16 | Go FAQ: Why does Go not have assertions? | The Go Authors | read 2026-12-12 | https://go.dev/doc/faq | docs page |
| AS-17 | Effective Go: Panic; Go Code Review Comments: Don't Panic | The Go Authors | read 2026-12-12 | https://go.dev/doc/effective_go ; https://go.dev/wiki/CodeReviewComments | docs page |
| AS-18 | Rust std: `assert!`, `debug_assert!` | The Rust Project | read 2026-12-12 | https://doc.rust-lang.org/std/macro.assert.html ; https://doc.rust-lang.org/std/macro.debug_assert.html | docs page |
| AS-19 | Crash-Only Software (HotOS IX) | G. Candea, A. Fox | 2003 | https://www.usenix.org/conference/hotos-ix/crash-only-software | abstract |
| AS-20 | Asserting correctness | Antithesis | read 2026-12-12 | https://antithesis.com/docs/properties_assertions/assertions/ | docs page |
| AS-21 | Validating Traces of Distributed Programs Against TLA+ Specifications | H. Cirstea, M. A. Kuppe, B. Loillier, S. Merz | 2024-04-24 | https://arxiv.org/abs/2404.16075 | abstract |
| AS-22 | Practical Limits of Autonomous Test Repair: A Multi-Agent Case Study with LLM-Driven Discovery and Self-Correction | (arXiv 2605.01471) | 2026-05 | https://arxiv.org/abs/2605.01471 | abstract |
| AS-23 | Applying "Design by Contract" (IEEE Computer 25(10)) | B. Meyer | 1992 | https://se.inf.ethz.ch/~meyer/publications/computer/contract.pdf | not read: PDF is scanned with no text layer; cited only through `[AS-1]` |
