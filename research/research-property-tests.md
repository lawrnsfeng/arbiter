# Property-based tests: which properties find bugs, and how should arbiter ask for, run and derive them?

Date: 2026-12-12. Keys: `[PB-n]`. Ledger: T-52. Issue: #16.

## 1. Scope and reading depth

- Studies of practice and effect:
  - Goldstein et al., ICSE 2024 `[PB-4]`: read in full through §5.2 (results, observations, research opportunities).
  - Ravi and Coblenz, OOPSLA 2025 `[PB-5]`: abstract and §1–§3 read from the authors' PDF. The ACM DL page returned
    HTTP 403 (Cloudflare), so the per-category tables in §4–§6 were not read.
  - Hughes, "How to Specify It!" `[PB-3]`: §1, §5 (bug hunting) and §7 (discussion) read.
- Industrial and origin papers:
  - Hughes, "Experiences with QuickCheck" `[PB-2]`: read in full (6 pages).
  - Claessen and Hughes, ICFP 2000 `[PB-1]`: abstract only. The PDF's text layer has no spaces and could not be
    read reliably beyond the abstract.
- LLM-written properties: `[PB-12]` `[PB-14]` `[PB-15]` `[PB-16]` `[PB-17]` are abstracts from the arXiv API.
  `[PB-13]` (Anthropic's write-up of `[PB-12]`) was read in full.
- Tool docs:
  - full pages: Hypothesis stateful testing `[PB-7]`, fast-check model-based testing `[PB-9]`, proptest's state-machine
    chapter `[PB-10]`, rapid README `[PB-11]`;
  - Context7 reference extracts: Hypothesis settings profiles and ghostwriter `[PB-8]`;
  - landing page only: the Hypothesis JOSS paper `[PB-6]`.
- Repository metadata: `gh api` on 2026-12-12 `[PB-18]`.
- Not read: the proptest-book URL `altsysrq.github.io/proptest-book/proptest/state-machine.html` (HTTP 404). The
  same chapter was read at its new home `[PB-10]`.
- Run here: four example sets in `research/examples/property-tests/` (§2), with outputs saved verbatim.

## 2. What it is

A **property-based test (PBT)** states a rule that must hold for *every* valid input. The framework then generates many
inputs and checks the rule on each `[PB-1]`. When it finds an input that breaks the rule, modern tools **shrink** it to a
small failing input before reporting it `[PB-4]`. A PBT has four parts: the code under test, a property, a **generator**
(Hypothesis calls it a *strategy*, fast-check an *arbitrary*), and a **shrinker** `[PB-4]`.

A small example from arbiter's own seeded case `python/01-pagination-off-by-one`. The docstring says "return the items
on 1-based `page`". One property follows from it: the pages, put back together in order, give back the list, and no
page holds more than `per_page` items.

Trimmed from `py-pagination/test_paginate.py`; the run also has a `@ci` decorator, `settings(derandomize=True,
database=None)`, so the seed is fixed and the output reproduces:

```python
@given(st.lists(st.integers()), st.integers(1, 10))
def test_pages_partition_the_list(items, per_page):
    pages = [paginate(items, p, per_page) for p in range(1, len(items) // per_page + 2)]
    assert all(len(pg) <= per_page for pg in pages)
    assert [x for pg in pages for x in pg] == items
```

On the buggy slice `items[start:end + 1]`, Hypothesis reports `items=[0, 0], per_page=1`. That is a two-item list split
into one-item pages, the smallest input that shows the bug. The example test that came with the change still passes
(`py-pagination/buggy.out`). On the fixed slice, both tests pass (`fixed.out`).

**Stateful (model-based) PBT** generates *sequences of calls*, not single inputs. You give it:
- the actions (methods);
- for each action, a precondition saying when it may run;
- a small model of the expected state;
- invariants checked after every step.

The framework searches for a call sequence that breaks the model or an invariant, then shrinks the sequence
`[PB-7]` `[PB-9]` `[PB-10]` `[PB-11]`. Hughes calls the property "if all operation preconditions hold during a test
run, then so do the postconditions" `[PB-2]`.

This is the same shape as a state-gate `Machine`: variables with finite domains, actions with `guard` and `effect`, and
invariants as `forbid` lists. `py-order-stateful/machine_test.py` takes the gate's `order()` machine from
`tests/test_statecheck.py` as JSON and turns it into a Hypothesis `RuleBasedStateMachine` with no hand-written rules.
On the seeded case 08 code it fails with `ShippedPaid (a shipped order is always paid) broken in {'paid': 'false',
'shipped': 'true'}`, after the shrunk program `state.pay()`, `state.ship()`, `state.refund()` (`buggy-08.out`). That
is the same trace the gate's own `enumerate_` reports for the same machine (`gate-enumerate.out`).

**What it cannot see:**
- A passing PBT only means the generator found no counterexample. It is not proof `[PB-4]`.
- A property can only be as right as the spec it was read from. "Errors are often in the model, rather than the code"
  `[PB-2]`.
- An **oracle property** compares the result with what the spec says it should be: "a booking is kept exactly when
  from <= day <= to". A **metamorphic property** compares two runs without knowing either right answer: "widening the
  period never drops a booking". A metamorphic property is necessary but not sufficient. In `ts-date-range/buggy.out`
  the metamorphic property passes on the buggy `< to`. Only the oracle property drawn from the doc comment fails.

## 3. Findings

**Which properties practitioners write.**
- At Jane Street, 30 interviews `[PB-4]`:
  - *differential* or model-based properties were the most common (17/30): compare the code with "a reference
    implementation of the same functionality" or an abstract model of it;
  - then *round-trip* (11/30): `decode(encode(x)) == x`; *classical* algebraic or invariant properties (11/30):
    `sort(sort(xs)) == sort(xs)`, a tree stays ordered after `insert`; and *catastrophic-failure* properties (7/30):
    "no valid input makes it crash or raise";
  - users apply PBT "opportunistically", where a property is easy to see, and rarely write subtle specifications.
- Python corpus, 426 Hypothesis projects: Ravi and Coblenz defined 12 structural categories that cover 94% of
  property assertions. Unit tests remain 98.4% of all tests `[PB-5]`.
- Hughes's guide sorts properties into validity/invariant, postcondition, metamorphic, inductive and model-based
  `[PB-3]`.

**Measured bug-finding.**
- Mutation testing on 40 Python projects (mutmut, 100 sampled mutants per project, Hypothesis defaults): each PBT
  killed about 50 times as many mutants as the average unit test, also when controlling for coverage `[PB-5]`.
  - Exception, inclusion and type-check properties were over 19 times more effective than the other categories
    `[PB-5]`.
  - 55% of the mutants a PBT found fell to its first input, and 76% within 20 inputs `[PB-5]`.
  - The authors warn that the study is a corpus study, so it cannot show causation: better testers may simply choose
    PBT `[PB-5]`.
- Hughes planted 8 bugs in a binary search tree and tested them with Haskell QuickCheck, 1,000 seeds per property
  `[PB-3]`:
  - validity properties missed 5 of the 8 bugs;
  - every bug was found by at least one postcondition, one metamorphic and one model-based property;
  - mean number of tests before a failure: model-based 5.8 (range 3.1–9.8), metamorphic 56 (2.4–714), postcondition 77
    (7.1–245).
- At Jane Street, 10/30 said PBT found bugs that other methods had missed `[PB-4]`.
- Industrial stateful case `[PB-2]`:
  - a QuickCheck model of AUTOSAR basic software for Volvo Cars took 20,000 lines;
  - it tested a million lines of C from 6 suppliers and found more than 200 problems;
  - "well over 100" of these were ambiguities or inconsistencies in the standard itself.

**Shrinking is what makes the counterexample usable.**
- Users called shrinking "necessary". They disliked writing shrinkers by hand, and a hand-written shrinker can break
  the input's invariants `[PB-4]`.
- Hypothesis, fast-check and rapid shrink automatically:
  - Hypothesis prints a copy-pasteable program for stateful failures `[PB-7]`;
  - fast-check's `commands` shrinks only the commands that actually ran, and prints a `replayPath` `[PB-9]`;
  - rapid minimizes "without any user code" `[PB-11]`.
- proptest's state-machine shrinker first deletes transitions from the back, then shrinks each transition, then the
  initial state `[PB-10]`.
- Every stateful run here ended on the 3-step trace `pay, ship, refund`. The input runs shrank to `items=[0, 0],
  per_page=1` (pagination) and to a single booking on the `to` day (date range).

**Passing is the weak spot.**
- 11/30 Jane Street users said they did not check whether a passing property tested enough; only 7/30 used mutation
  testing on their properties `[PB-4]`.
- Vikram et al. measure "property coverage" by mutating the *property*. They report that GPT-4 wrote correct PBTs for
  21% of the properties stated in API docs (40 Python API methods) `[PB-14]`.
- Etna exists because "the PBT literature, though long on creativity, is short on rigorous comparisons" of tools and
  generation strategies `[PB-16]`.

**Properties serve code review.**
- 18/30 Jane Street users named code review as a use of PBT, and 12/30 named documentation `[PB-4]`.
- One user said a short property gives "much more confidence" than reading "10,000 lines of tests" `[PB-4]`.
- When no property was there, reviewers sometimes asked the author for one `[PB-4]`.
- Speed matters: users set budgets from 50 ms to 30 s per property, inside the normal unit-test run `[PB-4]`.
- Hypothesis's built-in `ci` profile sets `derandomize=True`, `database=None` and `deadline=None`. It turns on when a
  `CI` variable is present `[PB-8]`.

**LLM agents can write properties, with review.**
- An agent wrote Hypothesis tests for 100 Python packages `[PB-12]` `[PB-13]`:
  - of 984 reports, 50 were reviewed by hand: 56% were valid bugs, and 32% were worth reporting;
  - a ranking rubric raised the 21 top-scored reports to 86% valid;
  - 5 bugs were reported, and 3 patches were merged;
  - one report was rejected: python-dateutil's `easter()` behaved as intended. "Only the library maintainers can
    decide what the correct property to test is" `[PB-13]`.
- PBT-Bench (100 problems, 365 injected bugs, 8 LLMs): bug recall ranged from 42.1% to 83.4% with a PBT-guided prompt,
  and from 31.4% to 76.7% without one `[PB-15]`.
- Outside Python libraries (10 programs in 5 domains), 180 reports led to 65 confirmed and 23 fixed `[PB-17]`.

**Bridge to the state gate (this file's own evidence).** Vocabulary: the *state gate* is arbiter's step that has an
agent (ST) write a `Machine` for changed stateful code, a judge agent (SJ) check it against the code, and then
enumerates every reachable model state (`arbiter/statecheck.py`). *Conformance* (`statecheck.conform`) checks that
the model matches what the real code did in recorded test runs; *drift* means the model and the code disagree.
- Each gate `Machine` already holds everything a stateful PBT needs:
  - `init` is the initial model;
  - `guard` with `guard_enforced` says whether a call must succeed or must raise;
  - `effect` gives the model update;
  - `forbid` gives the invariant;
  - `observe` (Python) reads the real state.
- The generic converter (`machine_test.py`) is 76 lines, and it ran unchanged on machines 08 and 09:
  - 08 on buggy code fails `ShippedPaid`;
  - 09 on fixed code passes 200 programs (`fixed-09.out`);
  - machine 08 run against the *fixed* code fails with `ValueError: already shipped` (`drift-08-on-fixed.out`). That
    is drift: the model says refund is always allowed, the code refuses it.
- The drift run checks the model against the code, which is what the gate's `conform` does today from recorded test
  traces (`arbiter/pipeline.py` `_conform`). Hypothesis also printed "These lines were always and only run by failing
  test cases: … order.py:21", which points at the guard the model lacks.
- The TypeScript twin (fast-check `commands`) and the Go twin (rapid `t.Repeat`) are **hand-written** from the same
  machine: `order.test.ts` switches on `MACHINE === "09"`, and `order_test.go` hard-codes the machine. No automatic
  TS or Go converter exists yet. Both found `[pay, ship, refund]` and passed on the guarded code
  (`ts-order-model/*.out`, `go-order-rapid/*.out`). A TS drift run failed the same way (`drift-08-on-fixed.out`).
- **[INFERENCE]** A derived stateful PBT could give TypeScript targets a runtime conformance check. Today T-48 (the
  ledger row that added TS to the gate) reports TS conformance as `not observable`, because TS test runs are not
  traced. A derived PBT runs real code over generated call orders, not only the orders the project's tests make.
- **[INFERENCE]** What the PBT adds to the gate's exhaustive search: the gate already visits every reachable *model*
  state, so the PBT finds no new *model* violations. Its value is on the *code* side:
  - it confirms a model violation on real code, with a shrunk counterexample. On arbiter's evidence ladder
    (`skills/arbiter-review/references/evidence.md`, rungs E1–E9) that is **E6**, "property test / fuzz with a
    minimized counterexample"; E4 is a repro test that fails before a fix and passes after;
  - it catches a model that does not match the code.

## 4. Tools and current practice

| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
|---|---|---|---|---|
| Hypothesis | Python | `@given` strategies; `RuleBasedStateMachine` with `rule`, `precondition`, `invariant`, `Bundle`; automatic shrinking; example database; `ci` profile; `hypothesis write` ghostwriter (`--roundtrip`, `--equivalent`, `--idempotent`, `--binary-op`) | 9,455 stars; v6.173.2 on 2026-12-11; HypothesisWorks | `[PB-7]` `[PB-8]` `[PB-18]` |
| fast-check | TypeScript, JavaScript | arbitraries; `fc.commands` with `modelRun`, `asyncModelRun`, `scheduledModelRun` ("for a better detection of race conditions"); seed/path/`replayPath` replay | 5,420 stars; pushed 2026-12-11; npm 4.11.0 used here; dubzzz | `[PB-9]` `[PB-18]` |
| proptest + proptest-state-machine | Rust | strategies with value-tree shrinking; `ReferenceStateMachine` / `StateMachineTest`; sequential only ("a concurrent strategy is planned") | 2,322 stars; pushed 2026-10-10; GitHub releases stale (0.9.6, 2020), crates publish separately; proptest-rs | `[PB-10]` `[PB-18]` |
| rapid | Go | generics-based generators, automatic minimization, `t.Repeat` state machines, fail-file persistence, `MakeFuzz` bridge to `go test -fuzz` | 946 stars; v1.3.0 on 2026-04-30; flyingmutant | `[PB-11]` `[PB-18]` |
| testing/quick | Go | standard library; rapid's README says it "lacks both convenient data generation facilities and any form of test case minimization" | stdlib | `[PB-11]` |
| gopter | Go | QuickCheck-style with commands | 640 stars; v0.2.8 (2020); leanovate | `[PB-11]` `[PB-18]` |
| quickcheck (Rust) | Rust | QuickCheck port | 2,819 stars; no GitHub releases; BurntSushi | `[PB-18]` |

arbiter's language cookbooks already have a property-testing row for all four languages: `rapid.Check` (Go),
Hypothesis `@given` (Python), `proptest!`/quickcheck (Rust) and `fc.assert(fc.property(...))` (TypeScript)
(`skills/*-review/references/cookbook.md`, line 11). Each row is marked `†` or `V`. None has a stateful/model-based row.

## 5. SDLC map

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | Turns a contract sentence ("a shipped order is always paid", "both days included") into a named invariant or oracle *before* the code exists. Round-trip and model-based properties are the high-leverage ones `[PB-4]` `[PB-3]`. | planner, forge spec: acceptance criteria that name invariants. Proposed: TBD-4. | `skills/e2e-design/SKILL.md` step 4 ("one stateful property test per stateful feature", "≥2 metamorphic relations"); `skills/e2e-design/references/techniques.md` §4 |
| Design review | Asks: which state outlives a call, and which call orders are legal? That is the input of both the state gate and a stateful PBT. | EGM-style fresh review (T-49, T-50) | none for properties; the state gate's ST/SJ briefs cover modelling (`skills/arbiter-review/references/agents/ST.md`, `SJ.md`) |
| Implement | Properties written next to unit tests, within a few-second budget `[PB-4]`; derandomized, no database in CI `[PB-8]`. | rulebook, go/rust engineers; language cookbooks | `skills/python-review/references/cookbook.md`, `skills/go-review/references/cookbook.md`, `skills/rust-review/references/cookbook.md`, `skills/ts-review/references/cookbook.md` (PBT rows, line 11; none stateful) |
| Code review | (a) Proof: E6, a shrunk counterexample for a logic/edge candidate. (b) Question: "which invariant must this change keep?", and is there a property for it? (c) State gate: a modelled machine becomes a runnable stateful PBT that confirms violations on real code and detects model/code drift, including for TS. | arbiter agents A1a/A1b (E6 already named), proof agent P (E6 cookbook row), state gate (`arbiter/statecheck.py`, `pipeline._conform`), verifier V. Proposed: TBD-1, TBD-2, TBD-3. | `docs/methodology.md` §3.4 (E6 accepted for logic/edge); `skills/arbiter-review/references/evidence.md` E6 row; `skills/arbiter-review/references/agents/A1a.md`, `A1b.md` ("E6: a property test…"); `P.md` step 9 |
| Test | Judges a property test's strength: a passing property may be a weak generator `[PB-4]`. Mutation of code (T-55) and of the property `[PB-14]` measure it. | e2e-design, e2e-judge, test-engineer. Proposed: TBD-4. | `skills/e2e-judge/SKILL.md` (smell cap exception for `property`/`metamorphic`); `skills/e2e-judge/references/evidence.md` (`property`, `metamorphic` obligations need E4) |
| Release | Longer runs of the same properties (more examples, more steps) as a nightly job, like the out-of-band fuzzing Jane Street describes `[PB-4]`. The CI run stays short. | A8, forge release step | n/a today. [INFERENCE] Release gates do not need PBT beyond what the Test stage ran. |
| Operate | n/a. PBT runs before deploy. A property becomes a runtime check only as an assertion (T-59), and a production trace only as observability (T-61). | runtime traces, metrics, alerts | n/a |

## 6. Relation to the other booked topics

- **T-56 TLA+ / state gate (depends on, complements).** The gate enumerates the model exhaustively. A derived stateful
  PBT replays the same machine against real code, on many call orders. TBD-1 needs the gate's `Machine` contract as is.
- **T-55 mutation testing (complements).** Mutation is how both studies measured PBT strength `[PB-5]` `[PB-4]`.
  Mutating the *property* is a separate measure `[PB-14]`.
- **T-53 fuzzing (overlaps).** Same input-generation roots. Fuzzing runs for hours "out of band" and looks for crashes;
  PBT runs in seconds and checks logic `[PB-4]` `[PB-5]`. rapid's `MakeFuzz` turns a property into a Go fuzz target
  `[PB-11]`.
- **T-60 deterministic simulation (complements).** fast-check's `scheduledModelRun` interleaves async commands
  `[PB-9]`. Hughes's Klarna race came from parallel QuickCheck tests `[PB-2]`. proptest-state-machine is sequential
  only `[PB-10]`.
- **T-59 assertions/invariants (complements).** The same `forbid` list can be a PBT invariant before deploy and a
  runtime assertion after.
- **T-61 traces (alternative).** It would close TS conformance from real runs. TBD-1 closes it from generated runs.
- **T-57 Z3 contracts (complements).** SMT proves a property for all inputs in a bounded model. PBT samples it on real
  code.
- **T-51 golden tests (contrast).** A golden test records one output. A property states a rule over many.
- **T-54 contract tests (overlap).** A round-trip property over a schema's encoder and decoder is a cheap contract
  check. [INFERENCE]

## 7. Proposals

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| TBD-1 | State gate derives a stateful property test from every modelled machine and runs it on the code (Python: Hypothesis, TS: fast-check) | proposed | `[PB-7]` `[PB-9]` `[PB-3]` (model-based properties fail after 5.8 tests on average, 8 planted bugs); this file's examples: one machine pair; the Python converter reads the Machine JSON, the TS and Go twins are hand-written; violation and drift both caught (measured, n=1 case pair) | `arbiter/statecheck.py` (render a test from `Machine`; a TS converter does not exist yet and must be written), `pipeline.state` (run it in the sandbox); a confirmed violation counts as E6 for the candidate; a code/model mismatch feeds `_conform`'s repair loop; for TS it replaces `not observable` | Cheapest experiment: run `machine_test.py` on seeded python 08/09 and ts 08/09 with the gate's ST machines, then count agreements with `enumerate_` and false drift reports. Decide by zero false drifts on the clean cases. |
| TBD-2 | Proof agent P prefers E6 (a shrunk property counterexample) for logic/edge candidates about a class of inputs, with a fixed recipe | proposed | `[PB-5]` (≈50× mutants per test, 40 projects, corpus study); `[PB-8]` (`ci` profile); examples `py-pagination`, `ts-date-range` (n=2, both shrank to minimal inputs) | `skills/arbiter-review/references/agents/P.md` step 9 and the language cookbooks: Hypothesis `@settings(derandomize=True, database=None)`, fast-check `{ seed }`, rapid `-rapid.seed -rapid.nofailfile`; oracle from the docstring (`oracle_source`); save the shrunk input as an E4 regression | Run P on seeded python/01 and ts/04, forced to E4 and then to E6, and compare proof success and seconds. |
| TBD-3 | Review asks "which invariant must this change keep?" and flags round-trip pairs or lifecycles changed without a property | proposed | `[PB-4]` (18/30 use properties in review; reviewers ask for them; anecdote-level, one company) | A1a/A1b checklist (advice/should-fix only, never block); the four language cookbooks gain a stateful row (Hypothesis `RuleBasedStateMachine`, fast-check `commands`, rapid `t.Repeat`, proptest-state-machine) | Add the question to A1a on the seeded set. Measure new true findings against noise over one eval run. |
| TBD-4 | e2e-design/e2e-judge: property obligations name their source clause, and the judge checks generator strength (property mutants, discard counts) | proposed | `[PB-4]` (11/30 never checked passing properties); `[PB-14]` (property coverage via property mutants); `[PB-3]` (validity properties alone missed 5/8 bugs) | `skills/e2e-design/SKILL.md` step 4; `skills/e2e-judge/references/evidence.md` `property` row | On one existing e2e suite with properties, mutate each property's assertion and count the mutants the suite fails to kill. |

## 8. Risks and open questions

- **Model shares the code's blind spot.** fast-check warns to "avoid testing the code by comparing it to itself"
  `[PB-9]`. A machine ST derived from the code may share its mistake. The invariant must come from a stated contract,
  as ST already requires.
- **Generator weakness passes silently.** A green PBT is weak evidence unless its distribution is checked `[PB-4]`.
  The gate's machines are finite and take no parameters, so the derived test only explores call orders. Data-dependent
  bugs need hand-written strategies. [INFERENCE]
- **Cost and flakiness.**
  - Jane Street budgets are seconds `[PB-4]`.
  - Hypothesis's default deadline is 200 ms per example, and 50 steps per stateful run `[PB-8]`.
  - The sandbox needs derandomized seeds, or verdicts will vary between runs. [INFERENCE]
- **Converter limits** (from `machine_test.py`; no source):
  - it takes the first `init` value only;
  - it skips steps whose guard is unenforced and fails;
  - it needs a no-argument constructor;
  - for TS, it needs a way to read state, because `observe` is Python-only (T-48).
- **Concurrency.** Hypothesis and proptest stateful runs are sequential `[PB-10]`. Async interleavings need fast-check's
  scheduler `[PB-9]` or T-60.
- **LLM-written properties.** Wrong properties are common: 56% of an agent's reports were valid bugs `[PB-12]`. Keep
  PBT results as candidates, verified like any other.
- **Open question.** Is Ravi and Coblenz's 50× per test a property effect or a tester effect? The authors cannot tell
  `[PB-5]`.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| PB-1 | QuickCheck: A Lightweight Tool for Random Testing of Haskell Programs | Claessen, Hughes (ICFP) | 2000 | https://www.cs.tufts.edu/~nr/cs257/archive/john-hughes/quick.pdf | abstract (PDF text layer unreadable beyond it) |
| PB-2 | Experiences with QuickCheck: Testing the Hard Stuff and Staying Sane | Hughes | 2016 | https://www.cs.tufts.edu/~nr/cs257/archive/john-hughes/quviq-testing.pdf | full |
| PB-3 | How to Specify It! A Guide to Writing Properties of Pure Functions | Hughes (TFP, LNCS 12053) | 2020 | https://research.chalmers.se/publication/517894/file/517894_Fulltext.pdf | §1, §5, §7 |
| PB-4 | Property-Based Testing in Practice | Goldstein, Cutler, Dickstein, Pierce, Head (ICSE) | 2024 | https://andrewhead.info/assets/pdf/pbt-in-practice.pdf | full through §5.2 |
| PB-5 | An Empirical Evaluation of Property-Based Testing in Python | Ravi, Coblenz (OOPSLA, PACMPL 9) | 2025 | https://cseweb.ucsd.edu/~mcoblenz/assets/pdf/OOPSLA_2025_PBT.pdf | abstract, §1–§3 (ACM DL https://dl.acm.org/doi/10.1145/3764068: not read, HTTP 403) |
| PB-6 | Hypothesis: A new approach to property-based testing | MacIver, Hatfield-Dodds et al. (JOSS 4(43)) | 2019 | https://joss.theoj.org/papers/10.21105/joss.01891 | landing page only |
| PB-7 | Stateful tests | Hypothesis docs | 2026-12-12 | https://hypothesis.readthedocs.io/en/latest/stateful.html | docs page, full |
| PB-8 | API reference: settings profiles; ghostwriter CLI | Hypothesis docs (via Context7) | 2026-12-12 | https://hypothesis.readthedocs.io/en/latest/reference/api.html | docs page (extracts) |
| PB-9 | Model based testing | fast-check docs | 2026-12-12 | https://fast-check.dev/docs/advanced/model-based-testing/ | docs page, full |
| PB-10 | State Machine testing | proptest book | 2026-12-12 | https://proptest-rs.github.io/proptest/proptest/state-machine.html | docs page, full |
| PB-11 | rapid README | flyingmutant | 2026-12-12 | https://github.com/flyingmutant/rapid | README, full |
| PB-12 | Agentic Property-Based Testing: Finding Bugs Across the Python Ecosystem | Maaz, DeVoe, Hatfield-Dodds, Carlini | 2025-10-10 | https://arxiv.org/abs/2510.09907 | abstract |
| PB-13 | Finding bugs across the Python ecosystem with Claude and property-based testing | Anthropic Frontier Red Team | 2026-01-14 | https://www.anthropic.com/research/property-based-testing | full |
| PB-14 | Can Large Language Models Write Good Property-Based Tests? | Vikram, Lemieux, Sunshine, Padhye | 2023-07-10 (v2) | https://arxiv.org/abs/2307.04346 | abstract |
| PB-15 | PBT-Bench: Benchmarking AI Agents on Property-Based Testing | Jing, Wang, Zhang, Du | 2026-05-13 | https://arxiv.org/abs/2605.15229 | abstract |
| PB-16 | Etna: An evaluation platform for property-based testing | Keles et al. | 2026-03-27 | https://arxiv.org/abs/2603.27002 | abstract |
| PB-17 | A Multi-Domain Study on the Effectiveness of LLMs at Writing Property-Based Tests | Naziri, Qin, Patel, d'Amorim | 2026-10-25 | https://arxiv.org/abs/2610.34487 | abstract |
| PB-18 | GitHub repository metadata (stars, last push, latest release) for hypothesis, fast-check, proptest, rapid, gopter, BurntSushi/quickcheck | GitHub API | 2026-12-12 | https://api.github.com/repos/HypothesisWorks/hypothesis (and siblings) | measured |
