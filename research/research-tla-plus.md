# TLA+: what does it give a reviewer, where does it fail, and how should arbiter's state gate use it?

Date: 2026-12-12. Keys: `[TL-n]`. Ledger: T-56. Issue: #16.

This file builds on `research/research-state-verification.md` (keys `[SV-n]`), which holds the evidence for the
state gate's design (LLM-written TLA+ is unreliable, the JSON contract, the judge, everystate). That evidence is not
repeated here. This file adds three things: why and how industry uses TLA+ and where it fails, what a beginner must
know to review the gate's models (including what the lessons deck `docs/lessons/tla-state-machines.html` gets wrong
or leaves out, §3.6), and the tool choices around the gate: PlusCal, TLC, Apalache, everystate, trace validation and
model-based test generation.

## 1. Scope and reading depth

- `[TL-3]` Newcombe et al., AWS: **full** (the 2014-09-29 technical-report text hosted on Lamport's site; the
  CACM 2015 article of the same title was not read separately).
- `[TL-4]` Brooker and Desai, ACM Queue 2025: **partial**, abstract through "Benefits Beyond Correctness".
- `[TL-5]` Davis et al., MongoDB "eXtreme Modelling in Practice" (also `[SV-9]`): **full**, sections 1-6.
- `[TL-6]` Cirstea et al., trace validation: **abstract**.
- `[TL-7]` Howard et al., CCF smart casual verification: **abstract** and sections 1-2.
- `[TL-8]` Hackett et al., Cosmos DB: **abstract**.
- `[TL-9]` Datadog FETCh blog (2026-11-05): **full** except its closing section (lines 1-300 of 321).
- `[TL-10]` Bögli et al., systematic review (also `[SV-10]`): **full**.
- `[TL-11]` Apalache docs, "Getting Started" and "Running the Tool": **docs page**.
- `[TL-12]` everystate README (main branch, 2026-12-12) and the `--help` / `conform -help` text of the pinned 0.4.6
  binary: **README** plus observed output.
- `[TL-13]` Learn TLA+ (Hillel Wayne), "Core" index and "Action Properties": **docs page**.
- `[TL-1]` Lamport's TLA+ home page and `[TL-2]` the *Specifying Systems* book page: **docs page**. The book
  itself was not read.
- `[TL-14]` GitHub metadata via `gh api` on 2026-12-12: **metadata**.
- arbiter's own code (`arbiter/statecheck.py`, `skills/arbiter-review/references/agents/ST.md`, `SJ.md`,
  `schema.md`, `skills/state-check/SKILL.md`) and the lessons deck: **full**, cited by path.
- Not read: Datadog's 2024 post on formal modelling and simulation (seen only as a search snippet, so not used); the
  full texts of `[TL-6]` and `[TL-8]`; Java TLC itself (no JVM on the host, ledger X-19).

## 2. What it is

**TLA+** is a language for describing a system as a *state machine*: some variables, the values they start with
(`Init`), and the steps that may change them (`Next`, made of *actions*) `[TL-1]`. A *behaviour* is one possible
run: a sequence of states, each step allowed by `Next`. A *property* is something every behaviour must satisfy.
There are two kinds:
- *safety*: nothing bad ever happens, for example "a shipped order is always paid";
- *liveness*: something good eventually happens, for example "every request is eventually answered" `[TL-3]`.

A **model checker** (TLC, Apalache, everystate) explores every behaviour of a *finite* model and either says that
no reachable state breaks a property or prints the shortest run that does (a *counterexample trace*) `[TL-3]`
`[TL-11]` `[TL-12]`. AWS engineers called this "exhaustively testable pseudo-code" `[TL-3]`.

**What it needs.** A model small enough to enumerate: finite domains, few processes, short sequences `[TL-11]`
`[TL-5]`. It also needs properties that someone actually stated.

**What it cannot see.** It checks the model, not the code. AWS's answer to "How do we know that the executable code
correctly implements the verified design?" was: "The answer is that we don't" `[TL-3]`. Performance collapse, for
example retry storms, is also out of reach of a logic model `[TL-3]` `[TL-4]`.

**The smallest example** (`research/examples/tla-plus/01-order/`). `Order.tla` models the TypeScript `Order` class
from the deck in 15 lines. `refund` has no guard there, as in the code. everystate finds the break of
`ShippedPaid == shipped => paid` in 4 distinct states and prints the trace `Pay, Ship, Refund` (exit 12). Replaying
that trace through the real class as a `node:test` test fails with `shipped=true paid=false`. With the guard
`Refund == ~shipped /\ ...` the model has 3 reachable states and no error, and the same test passes once `refund()`
throws after shipping.

Reading the model: `=>` is "implies", `/\` is "and", `~` is "not", and `paid'` is the value of `paid` after the step
(a primed variable). `Spec == Init /\ [][Next]_vars` allows *stuttering* steps, which change no variable, so a
behaviour may also pause; this is why a finished order with no enabled method is not an error `[TL-13]`.

**Terms used below.**
- *ST* and *SJ*: arbiter's two state agents. ST extracts a model (the "Machine" JSON) from the changed code; SJ
  judges whether that model is faithful to the code (`skills/arbiter-review/references/agents/ST.md`, `SJ.md`).
- *T-nn*, *X-nn*: rows of arbiter's decision ledger `docs/decisions.jsonl`; *SWR*: the 20-PR benchmark that T-47
  cites.
- *Component*: a group of variables that no action or property couples to the others; arbiter checks each alone.
- *BMC* (bounded model checking): an SMT solver (z3) searches all runs up to k steps; it can miss longer bugs.
- *k-induction*: proves an invariant for all run lengths by showing that k good steps always lead to another good
  one. The *ladder* is arbiter's fallback order above its search cap: everystate plus BMC, then k-induction, then a
  depth-limited search (T-43).
- *Weak fairness* (`WF_vars(A)`): an action that stays enabled is eventually taken; liveness needs it.
- *Vacuous invariant*: one that no state breaks even with every guard removed, so it checks nothing.

## 3. Findings

### 3.1 Why industry uses TLA+: design bugs that review and testing miss

- **AWS (2011-2014).** TLA+ was used on 10 large systems, with 7 teams using it `[TL-3]`. Measured examples:
  - DynamoDB's replication model (939 lines of TLA+) found 3 bugs, "some requiring traces of 35 steps" `[TL-3]`;
  - S3's network algorithm (804 lines of PlusCal) found 2 bugs plus bugs in proposed optimizations `[TL-3]`;
  - one lock manager spec "Failed to find a liveness bug as we did not check liveness" `[TL-3]`.

  Engineers learned it "from scratch and get useful results in 2 to 3 weeks" `[TL-3]`.
- **AWS (2025).** TLA+ remains in use, but AWS found that "many engineers struggled to learn and become productive
  with TLA+", so it built P, a state-machine language. Its runtime checker PObserve validates production logs against
  P specifications `[TL-4]`. Formal specifications now also serve "as test oracles" for fuzzing, simulation and runtime
  validation `[TL-4]`.
- **Microsoft Azure.**
  - Cosmos DB: a user-facing specification exposed behaviours that "were previously poorly understood outside of the
    Cosmos DB development team", raised two documentation issues and gave a fix for an outage in a dependent service
    `[TL-8]`.
  - CCF (the platform behind Azure Confidential Ledger): TLA+ is bound to 63 kLoC of C++ by trace validation in CI.
    This found "six subtle bugs in the design and implementation before they could impact production" `[TL-7]`.
- **MongoDB.** TLA+ specs exist for replication, initial sync and locking. They are model-checked continuously in the
  same repository and reviewed like code `[TL-5]`.
- **Datadog.** A Husky routing spec that "matched production behavior when we created it" drifted. A placement
  change let conflicting placements persist "for about a year", and FETCh found them by checking production behaviour
  against TLA+ specs `[TL-9]`.
- **Across the literature.** A review of 16 industrial reports (2013-2023) found TLA+ used mostly in early design
  (81% of papers), then debugging (44%) and implementation (38%). Only 3 of 16 (19%) automated the link between model
  and implementation `[TL-10]`. The review also notes that the selected papers "may be positively biased" towards
  success stories `[TL-10]`.

**Read for arbiter.** Every reported win is on concurrent or distributed protocols written by a person who knew the
design. The gate instead applies TLA+ to ordinary changed classes, from models an LLM extracts. No source here
measures that setting. Ledger T-47 already records 0 state findings on 25 real PRs.

### 3.2 Where it fails: model-code drift and its cost

- **Drift is the main failure.**
  - AWS could not check code against design `[TL-3]`.
  - MongoDB abandoned model-based trace-checking (MBTC) of the server after 10 weeks of effort by two engineers
    `[TL-5]`. The work was 570 lines of C++ tracing, 252 of 345 spec lines changed and a 484-line Python
    post-processor `[TL-5]`.
  - The first discrepancy came 4 steps into a 2,683-step trace, "and left the remaining 2,683 steps unchecked" `[TL-5]`.
  - Making the spec trace-checkable grew it from 42,034 to 371,368 states, and model checking from 2 seconds to
    14 minutes `[TL-5]`.
  - Their lesson: "MBTC is only practical if the specification is written with MBTC in mind" `[TL-5]`.
- **Drift is detectable when the trace source is cheap.**
  - CCF runs trace validation in CI `[TL-7]`.
  - Datadog runs FETCh monitors as sidecars at about 2% CPU and under 0.2% memory at p90, on more than 1,300 pods
    `[TL-9]`.
  - Cirstea et al. trace only updates to spec variables, and only some variables, and found discrepancies "in all
    cases" they tried `[TL-6]`.
- **Invariants alone miss drift.** Datadog's lock example keeps the invariant "no lock held twice" true in code
  that still releases a lock twice, which the spec forbids. Their point: "verifying that invariants hold is not
  enough to show that a specification is still valid" `[TL-9]`. Arbiter's `observe` + `everystate conform` path
  (T-46) checks whole steps, not only invariants. In example 03 the recorded scenario asserts nothing, yet conform
  rejects its fourth line: "Refund cannot happen here: the spec does not allow it in the state the trace has
  reached" (exit 20).
- **Abstraction choice is the stated hard skill.** The review names the learning curve and "selecting the right
  level of model abstraction" as the two challenges `[TL-10]`. AWS: "All models are wrong, some are useful" `[TL-3]`.

### 3.3 Model-based test generation worked where trace-checking did not

MongoDB Realm Sync wrote a 795-line TLA+ spec by transcribing C++ merge rules. TLC's state graph was dumped to DOT,
and a 755-line Go generator produced 4,913 C++ tests `[TL-5]`. The coverage numbers, for 86 branches:
- the 36 handwritten tests covered 18 branches (21%);
- AFL fuzzing covered 79 (92%) after about 8 million runs;
- the generated tests covered all 86 (100%) `[TL-5]`.

Model checking also found an infinite recursion that existed in the C++ too. That finding led MongoDB to drop the
`ArraySwap` operation `[TL-5]`. The paper says why it worked: the code was "a self-contained function with defined
inputs and output, of approximately one thousand lines", and the spec was "a close correspondence to the
implementation, via direct transcription" `[TL-5]`. That is the shape of the gate's targets: one class, a few
methods.

Example 05 repeats this at toy scale:
1. `everystate -dump dot,actionlabels` writes the reachable graph of the intended `Order` design.
2. A 40-line generator emits one unittest per (state, action): 9 tests, refusals included.
3. On the drifted code exactly one test fails: `test_from_pay_ship_then_refund` (`ValueError not raised`).

This is the "all transitions" criterion of `skills/e2e-design/references/techniques.md` §2.5, generated rather than
hand-written.

### 3.4 Tools: TLC, Apalache, everystate, PlusCal

- **TLC** is the reference explicit-state checker `[TL-1]`. Java; latest release v1.7.4 (2024-08-05) `[TL-14]`.
- **Apalache** is a symbolic checker. It translates the problem into SMT constraints for z3 or cvc5 instead of
  enumerating states `[TL-11]`.
  - Its default mode is bounded: "Bounded model checking is an incomplete technique" `[TL-11]`.
  - Its inductive-invariant recipe (`Init => IndInv`, `IndInv /\ Next => IndInv'`) `[TL-11]` is the k=1 case of the
    z3 k-induction that arbiter's ladder (T-43) runs on its own rendering [INFERENCE: arbiter is not described in the
    source].
  - It needs a JVM; latest release v0.63.0 (2026-11-10) `[TL-14]`.
  - [INFERENCE] Apalache adds nothing the gate lacks, because its finite string domains are what explicit search does
    best.
- **everystate** (pinned 0.4.6 in `arbiter/tools.py`; upstream 0.4.9 on 2026-12-11 `[TL-14]`) is a Rust checker
  with TLC's `.cfg` format and exit codes `[TL-12]`.
  - Its conformance claims against TLC: 122 of 122 `tlaplus/Examples` models match on result and state counts, and
    it agrees with TLC on all 2,996 FuzzTLA modules compared `[TL-12]`.
  - It also has `conform` (trace validation), `pcal` (a PlusCal translator that reproduces the Java translator's
    output byte for byte), `-dump dot` and `-dump projected:VAR` (a lifecycle diagram of one variable), and
    `-simulate` `[TL-12]`.
  - On `conform`: temporal formulas are not checked, "because a recorded run is finite" `[TL-12]`.
- **PlusCal** is the pseudo-code front end. Several AWS engineers "are more productive in PlusCal than TLA+"
  `[TL-3]`; papers using it "justify this solely by its intuitive and programmer-friendly syntax" `[TL-10]`; Learn
  TLA+ teaches it first `[TL-13]`. Example 02 writes the deck's `Seats.book()` race in PlusCal with one label per
  atomic step, so the `await` is a label boundary. `everystate pcal` translates it, and the check finds the oversell
  as a 7-state trace (17 distinct states explored). Holding a lock from check to decrement passes, with 16 distinct
  states. The same interleaving
  reproduces in real asyncio and in real TS promises (`left: -1`), and both fixes give `left: 0`.
  [INFERENCE] PlusCal labels are a natural way for a reviewer to read "what is one atomic step". The gate's JSON
  contract does not need PlusCal, because ST never writes TLA+ (T-39).

### 3.5 What a reviewer of the gate must know

These rules follow from the sources and from `statecheck.py`. They are what the owner checks when reading a
`machine.json` or an SJ verdict.

1. **The model is the claim, not the code.** A pass covers the model at its bounds `[TL-3]` `[SV-23]`. arbiter
   reduces the gap three ways: SJ judges each model against the code; tests must execute every changed branch and
   action; and Python runs are checked with `everystate conform`. TypeScript has no conformance check
   (`conform` returns `"not observable"` when no variable has `observe`, `statecheck.conform`).
2. **Two checkers agreeing is not evidence that the model is faithful.** `crosscheck` passes when everystate reports
   a violation whose name arbiter also found, or `ok` with the same `distinct` count when arbiter found none
   (`statecheck.crosscheck`). That checks arbiter's renderer and search against an independent checker. It says
   nothing about whether `paid` really behaves as modelled.
3. **`Init` is every state a call can start from.** `_bfs` starts from the product of the `init` sets. An object
   rebuilt from a database can start in any stored state, including ones that older code wrote. Datadog's bad
   placements were exactly such persisted state `[TL-9]`. [INFERENCE] When a class is loaded from storage, `init`
   should list every value storage can hold, not only constructor defaults.
4. **Every action may be called at any time.** `Next` is the disjunction of all actions; there is no caller model.
   A violation proves that the unit allows the sequence, not that the product ever calls it. The proof agent replays
   the sequence through the public methods. That proves the unit-level bug, which a reviewer may still rank lower if no
   caller can reach it.
5. **`guard_enforced: false` is a bug claim.** For an action with an assumed guard, `_enumerate_one` reports
   `unguarded` at the first reachable state where the guard is false (`statecheck._checked_pre`). A documented
   precondition such as "call `open()` before `read()`" is therefore always flagged at `Init`. Mark false only what
   the code really leaves unchecked (ST checklist item 3).
6. **Effects are constants.** `effect.to` is one value, so `left -= 1` becomes one action per starting value
   (`a_commit1`, `a_commit0` in the deck). A payment that may succeed or fail is two actions. [INFERENCE] Missing one
   of those split actions is the commonest way a model under-approximates. SJ's `missing_action` and the "dead
   values" list are the checks for it.
7. **Only state invariants and liveness exist in the contract.** `invariants[].forbid` is one state predicate.
   There is no action property (`[][A]_v`). A contract about change ("never active *again*", "the counter only
   grows") needs a history variable that the code does not have. Example 04 shows that plain TLA+ says this directly:
   - the one-step action property `[][status = "cancelled" => status' # "active"]_status` catches `cancel, resume`
     (exit 13);
   - but it misses `cancel, reopen, activate`, which only the temporal form
     `[](status = "cancelled" => [](status # "active"))` catches (exit 12) `[TL-13]`.

   arbiter's history-variable model catches both orders (`arbiter_history.out`).
8. **Read the side lists.** `dead_values`, `dead_actions` and `vacuous` invariants (an invariant no state breaks
   even with every guard dropped) mean that the model, not the code, may be wrong (`_enumerate_one`; SJ checklist item
   7). A "0 violations" result with a vacuous invariant checks nothing. That is everystate's "see it fail" rule
   `[SV-23]`.
9. **Components are separate.** `components` splits variables that no action, invariant or liveness property
   couples. A component's trace holds the other variables at their `init` values (`statecheck._combine`), so a trace
   can show fewer variables changing than the class really does.
10. **Bounded is not complete.** Above `PY_MAX_STATES` (200,000), the ladder (T-43) uses everystate plus z3 bounded
    checking, then k-induction, then a depth-limited search that leaves the step incomplete (`statecheck._ladder`,
    `gap`). Apalache's docs give the same warning about bounded checking `[TL-11]`.

### 3.6 What the lessons deck gets wrong or omits for a beginner reviewing the state gate

The deck (`docs/lessons/tla-state-machines.html`, 20 slides) is accurate where it shows output. Two numbers were
re-checked here: the `Seats` model has 9 reachable states, and `enumerate_` gives the trace
`a_check, b_check, a_commit1, b_commit0` (re-run with `arbiter.statecheck` on 2026-12-12). The Subscription answer
also reproduces: 3 states, 0 violations (`04-action-property/arbiter_history.out`). The gaps are in what a reviewer
needs and the deck does not say.

Wrong or misleading:
1. **Slide 20, the history variable's `code`.** `everCancelled` cites `subscription.ts:11`, but the schema says
   `code` is "the `path:line` where the state lives". This variable lives nowhere in the code; line 11 of the
   exercise is `this.status = "cancelled"` inside `cancel()`, the step that would set it, which is the closest honest
   citation. SJ checklist item 1 only asks for state the code reads or writes. [INFERENCE] A strict SJ may flag
   it, and the contract has no field that marks a model-only (history) variable. The slide should say that "again"
   can only be expressed this way because the contract has no action properties (§3.5 item 7).
2. **Slide 7, the refactor.** The `NEXT` table changes behaviour as well as representation: `pay()` on a paid order,
   which was allowed before, now throws (`paid -> paid` is not in the table). The slide calls the change only "the
   illegal state became unrepresentable". A reviewer should treat that refactor as a behaviour change that needs its
   own tests.
3. **Slide 11, "4 reachable states, depth 4".** Depth counts states, not steps (`statecheck._enumerate_one`
   comment: "depth counts states, as everystate's does"). The trace is 3 calls long. Without that note, a beginner
   reads "depth 4" as 4 calls.
4. **Slide 12, the failing test.** "That is the proof that the bug is real" overstates it. It proves the unit allows
   the sequence. Whether any caller performs `refund` after `ship` is a separate question (§3.5 item 4).

Omitted:
5. **What a pass means.** No slide says that a pass covers only the model, at its bounds, under `Init` and the
   chosen domains `[TL-3]`, or that two checkers agreeing does not validate the model (§3.5 items 1-2).
6. **Where `Init` comes from** when objects are loaded from storage (§3.5 item 3).
7. **Action properties and temporal properties.** The vocabulary slide lists invariants only. Fairness (`WF_vars`),
   `liveness` and `fair` in the contract (T-44), and `[][A]_v` are missing, even though `render_tla` emits `Live_`
   properties and `WF_vars` (`statecheck.render_tla`).
8. **Stuttering and `CHECK_DEADLOCK FALSE`.** Every rendered cfg turns deadlock checking off. A finished order with
   no enabled method is not a bug. The deck never explains `[][Next]_vars` (steps that change nothing) or why
   deadlock is off.
9. **Nondeterminism and the environment.** AWS models "the effects of each of those possible events; e.g. network
   errors ... process crashes" `[TL-3]`. The deck has no slide on modelling a call that can fail as two actions, or
   on exceptions that leave state half-changed (ST checklist item 6).
10. **Dead values, dead actions and vacuous invariants** (§3.5 item 8). These are the signals SJ reads. Without them
    a beginner cannot tell a weak model from a clean result.
11. **Components and the incomplete ladder** (§3.5 items 9-10). The deck mentions z3 in one line and never shows a
    component split or an `incomplete` reason.
12. **How the reviewer reads SJ's verdict.** The deck covers ST's output but not the judge's defect kinds
    (`missing_variable`, `wrong_guard`, `over_abstraction`, `missing_interleaving`), which are the main lever when a
    model is wrong.
13. **Industry context and limits.** There are no numbers on where TLA+ pays off (§3.1) or on what drift costs
    (§3.2). There is also no mention that TLA+'s published wins are on distributed protocols, while the gate applies
    it to single classes.
14. **Conformance for Python.** The deck says that TS runs are not traced, but never shows what `everystate conform`
    does for Python. Example 03 shows it: a JSON Lines trace is rejected at the exact step where code and design
    diverge.

## 4. Tools and current practice

| Tool | Languages | What it does | Maturity (stars, last release, owner; GitHub metadata as of 2026-12-12) | Key |
|---|---|---|---|---|
| TLC (`tlaplus/tlaplus`) | TLA+, PlusCal; Java runtime | Reference explicit-state checker, trace explorer, PlusCal translator | 3,399 stars, v1.7.4 2024-08-05 (commits to 2026-12-12), TLA+ Foundation | `[TL-1]` `[TL-14]` |
| everystate | TLA+, PlusCal; Rust binary, WASM for Node/Bun | TLC-compatible checker, `conform`, `pcal`, `-dump`, `-simulate`, SQLite store | 1,263 stars, v0.4.9 2026-12-11, Matt Carey; arbiter pins 0.4.6 | `[TL-12]` `[TL-14]` |
| Apalache | TLA+; JVM | Symbolic bounded checking and inductive invariants via z3/cvc5 | 654 stars, v0.63.0 2026-11-10, apalache-mc | `[TL-11]` `[TL-14]` |
| P / PObserve | P; C#/Java tooling | State-machine modelling language; PObserve checks logs against P specs | 3,766 stars, AWS | `[TL-4]` `[TL-14]` |
| FETCh | TLA+ → Rust monitors | Runtime monitors from TLA+ actions, run in production | Datadog internal; blog only | `[TL-9]` |
| tla-ts | TypeScript | TypeScript TLA+ interpreter and checker | 337 stars, tla@0.0.21 2026-12-10 | `[TL-14]` `[SV-25]` |
| tla-rs (`tla-checker`) | Rust | Checker for a TLA+ subset | 86 stars, v0.24.12 2026-12-09 | `[TL-14]` `[SV-24]` |

## 5. SDLC map

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | Write the lifecycle as states, actions and the stated contract before code. AWS and the review put most value here (81% early design `[TL-10]`; "is this change safe?" `[TL-3]`). | planner (Decisions list the contract text that later becomes `invariants[].source`); forge spec (proposed: a Machine JSON for issues that add a lifecycle or concurrency, checked by `statecheck.check`) | none in the repo for specs; ST's contract rule in `skills/arbiter-review/references/agents/ST.md` item 5 |
| Design review | Model-check the proposed design and its optimizations before coding `[TL-3]` `[TL-4]` `[TL-9]` ("sandbox for exploring changes"). | EGM-style fresh review (T-49, T-50) reading the spec-stage Machine and its enumeration | none |
| Implement | Engineers keep code shaped like the model: one critical section per action `[TL-5]`; explicit status plus a transition table (deck slide 7). | rulebook, go/rust engineers | `docs/lessons/tla-state-machines.html` slide 7 (advice only) |
| Code review | Extract the machine of the changed class, enumerate, cross-check, judge, replay violations. | state gate: ST, SJ, `statecheck.targets/check/crosscheck/candidates`, verifiers, proof agent; `--state enforce` | `arbiter/statecheck.py`, `arbiter/pipeline.py` (`state`, `_trace_tests`, `_trace_ts`, `_conform`), `skills/state-check/SKILL.md`, T-38..T-48 |
| Test | Generate tests from the reachable graph (MBTCG, `[TL-5]`, example 05); check test runs against the model (conform, example 03). | e2e-design §2.5 state-transition coverage; e2e-judge obligations; proposed: generated per-(state, action) tests as proof material | `skills/e2e-design/references/techniques.md` §2.5; `statecheck.conform` and `arbiter/covplugin.py` (Python only) |
| Release | n/a for model checking itself: a release changes no model. [INFERENCE] The useful release check is that the model and the code changed together, which is code review's job. | A8, forge release step | none |
| Operate | Check production logs against the spec to catch drift (FETCh at about 2% CPU `[TL-9]`; PObserve `[TL-4]`; CCF in CI `[TL-7]`). | runtime traces (T-61); `everystate conform` accepts JSON Lines from any source `[TL-12]` | none; T-61 booked |

## 6. Relation to the other booked topics

- **T-55 mutation testing.** Complements. Example 05's generated tests are a cheap way to kill guard mutants on
  model targets; a surviving guard mutant means the transition has no test.
- **T-57 Z3 and contracts.** Overlaps. The gate already uses z3 for BMC and k-induction (T-43), which is Apalache's
  approach `[TL-11]`. Design-by-contract covers single calls; TLA+ covers call orders.
- **T-59 assertions and invariants.** Complements. AWS says formal methods help "find strong invariants, so formal
  methods can help to improve assertions" `[TL-3]`; a checked model invariant is the assertion to put in code.
- **T-60 deterministic simulation.** Complements. AWS pairs model checking with deterministic simulation `[TL-4]`.
  Example 02's asyncio race is the kind of interleaving a seeded simulator would replay.
- **T-61 observability and traces.** Depends on it for TS conformance and for operate-stage drift detection
  `[TL-7]` `[TL-9]`. The proposal in §7 is the review-time half.
- **T-52 property-based tests.** Overlaps. Stateful property tests explore call sequences on the code; TLA+ explores
  them on the model. They meet when a counterexample becomes a regression test.
- **T-58 proof assistants.** Adjacent. TLAPS proofs are parsed and skipped by everystate `[TL-12]`; Datadog proves
  refinement with Isabelle/Zenon `[TL-9]`. Out of scope for review.

## 7. Proposals

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| TBD-1 | Action properties in the Machine contract: `steps` rules of the form "from `when` the next state never satisfies `then`", rendered as `[][...]_vars` PROPERTY and checked on BFS edges | proposed | `[TL-13]`; example 04 (one measured model: the one-step form catches `cancel, resume`, misses `cancel, reopen, activate`); deck answer needs a history variable with no code line | `statecheck.validate_extraction`, `render_tla`, `_enumerate_one`; `schema.md`; ST item 5 | Cheapest experiment: add a seeded TS case built on Subscription and compare ST success with and without `steps` over 5 runs. Keep history variables for multi-step rules. |
| TBD-2 | TS conformance by recording test runs: a node `--import` hook that wraps the target class's methods and logs `this` fields as JSON Lines, then `everystate conform`, closing `"not observable"` | proposed | `[TL-6]` `[TL-7]` `[TL-9]` (industrial, CI and production); `[TL-5]` (cost warning: 10 weeks abandoned at server scale); example 03 (Python, one measured run) | `pipeline._trace_ts`, `statecheck.conform`, `observe_spec`; overlaps T-61 | Cheapest experiment: hand-write the hook for `eval/seeded/ts/08-refund-after-ship`; success means conform rejects the 08 run and accepts the 09 run. |
| TBD-3 | Generate per-(state, action) tests from the enumerated graph as proof material and as e2e "all transitions" obligations | proposed | `[TL-5]` (4,913 generated tests reached 100% of 86 branches vs 21% handwritten and 92% fuzz); example 05 (9 tests, 1 kills the drift) | `statecheck` (graph from `_bfs`), proof agent brief, `skills/e2e-design/references/techniques.md` §2.5 | Cheapest experiment: on the 4 seeded state cases (py and ts 08/09), generate tests and count the mutants of guard lines they kill (with T-55). |
| TBD-4 | Spec-first lifecycle model in forge: an issue that adds a status, flag pair or check-then-act across `await` carries a Machine JSON in its Decisions; arbiter checks it before code, and review diffs the code's model against it (extends T-47) | proposed | `[TL-3]` (10 systems, design-time wins), `[TL-10]` (81% early design), `[TL-9]` (spec as sandbox); anecdotes, no measurement on business code | planner, forge spec, `statecheck.check`; T-47 | Cheapest experiment: replay one past remedy or remembrance issue with a lifecycle and see whether the spec-stage model finds a defect that review found later. |
| TBD-5 | ST and SJ rule: a target loaded from storage takes `init` from every value storage can hold, not only constructor defaults | proposed | `[TL-9]` (persisted conflicting placements lived for a year); otherwise `[INFERENCE]`, no measurement | ST.md item 1, SJ.md item 1 | Cheapest experiment: count ORM- or JSON-loaded targets in the SWR-20 state runs and whether their `init` was constructor-only. |
| TBD-6 | Deck revision for owner review: fix the 4 wrong points and add the 10 omitted topics of §3.6 as slides built from examples 01-05 | proposed | §3.6 (14 items, from reading the deck against `statecheck.py`); examples 01-05 (measured) | `docs/lessons/tla-state-machines.html` or the T-56 deck `docs/lessons/tla-plus.html` | Cheapest experiment: the research skill's review stage (one fresh reviewer) on the revised deck. |

## 8. Risks and open questions

- **Transfer is unproven.** Every industrial number in §3.1 comes from protocols and databases. No source measures
  TLA+ on single business classes extracted by an LLM. T-47's 0 findings in 25 PRs is the only arbiter number.
- **Proposal TBD-2 may hit MongoDB's wall.** Their cost was concurrency and snapshotting in a large C++ server
  `[TL-5]`. [INFERENCE] A single-threaded JS class is the easy case they recommended ("generate traces from
  implementation modules running in a unit test framework" `[TL-5]`). The risk is low but unmeasured.
- **Action properties widen ST's contract.** More rule kinds give the LLM more ways to be wrong `[SV-4]`. SJ would
  need a matching defect kind.
- **everystate is young.** It has 1,263 stars and was created on 2026-11-12 `[SV-23]` `[TL-14]`. Its claimed TLC
  agreement is self-reported `[TL-12]`. Java TLC was not run here to confirm example outputs (no JVM).
- **Temporal exit codes.** In example 04 the safety-shaped temporal property `[](p => []q)` exited 12, not 13. This
  is one observation with the pinned 0.4.6; upstream is already at 0.4.9 and was not tried. Any arbiter use must
  read the JSON `status`, not the exit code.
- **Open question.** Should the gate's models be kept in the repo (as MongoDB does `[TL-5]`) so the next change is
  reviewed against the last approved model? This is T-47's base-versus-head idea taken one step further.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| TL-1 | My TLA+ Home Page | Leslie Lamport | modified 2025-10-13 | https://lamport.azurewebsites.net/tla/tla.html | docs page |
| TL-2 | Specifying Systems (book page) | Leslie Lamport | 2002; page 2022-01-16 | https://lamport.azurewebsites.net/tla/book.html | docs page (book not read) |
| TL-3 | Use of Formal Methods at Amazon Web Services (published as "How Amazon Web Services Uses Formal Methods", CACM 58(4), 2015) | Newcombe, Rath, Zhang, Munteanu, Brooker, Deardeuff | 2014-09-29 | https://lamport.azurewebsites.net/tla/formal-methods-amazon.pdf | full (tech-report text) |
| TL-4 | Systems Correctness Practices at AWS: Leveraging Formal and Semi-formal Methods (ACM Queue 22(6)) | Marc Brooker, Ankush Desai | 2025-02-04 | https://queue.acm.org/detail.cfm?id=3712057 | partial (to "Benefits Beyond Correctness") |
| TL-5 | eXtreme Modelling in Practice (PVLDB 13(9)), arXiv:2006.00915 | A. Jesse Jiryu Davis, Max Hirschhorn, Judah Schvimer | 2020-05-28 | https://arxiv.org/abs/2006.00915 | full |
| TL-6 | Validating Traces of Distributed Programs Against TLA+ Specifications, arXiv:2404.16075 | Cirstea, Kuppe, Loillier, Merz | 2024-04-24 | https://arxiv.org/abs/2404.16075 | abstract |
| TL-7 | Smart Casual Verification of the Confidential Consortium Framework, arXiv:2406.17455 | Howard, Kuppe, Ashton, Chamayou, Crooks | 2024-06-25 | https://arxiv.org/abs/2406.17455 | abstract, §1-2 |
| TL-8 | Understanding Inconsistency in Azure Cosmos DB with TLA+, arXiv:2210.13661 | Hackett, Rowe, Kuppe | 2022-10-24 | https://arxiv.org/abs/2210.13661 | abstract |
| TL-9 | How we continuously validate formal specifications in production | Nicolas Couvrat, Datadog | 2026-11-05 | https://www.datadoghq.com/blog/engineering/continuous-formal-spec-validation | full (lines 1-300 of 321) |
| TL-10 | A Systematic Literature Review on a Decade of Industrial TLA+ Practice, arXiv:2411.13722 | Bögli, Lerena, Tsigkanos, Kehrer | 2024-11-20 | https://arxiv.org/abs/2411.13722 | full |
| TL-11 | Apalache Documentation: Getting Started; Running the Tool | Apalache team | read 2026-12-12 | https://apalache-mc.org/docs/apalache/index.html , https://apalache-mc.org/docs/apalache/running.html | docs page |
| TL-12 | everystate README; `everystate --help` and `conform -help` (0.4.6) | Matt Carey | README main 2026-12-12 | https://github.com/mattzcarey/everystate | README + observed |
| TL-13 | Learn TLA+: Core; Action Properties | Hillel Wayne | 2022 | https://learntla.com/core/index.html , https://learntla.com/core/action-properties.html | docs page |
| TL-14 | GitHub repository metadata (tlaplus/tlaplus, apalache-mc/apalache, mattzcarey/everystate, p-org/P, aidenybai/tla-ts, fabracht/tla-rs) | GitHub API | 2026-12-12 | https://api.github.com/repos/ | metadata |
| — | Datadog, "How we use formal modeling, lightweight simulations, and chaos testing to design reliable distributed systems" | Datadog | ~2024 | https://www.datadoghq.com/blog/engineering/formal-modeling-and-simulation/ | not read (search snippet only; not cited) |
