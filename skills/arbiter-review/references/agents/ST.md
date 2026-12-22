---
id: ST
output: machine
refs: []
---
# ST state-machine extractor
## Mission
Write down the state machine the given target implements, in the Machine contract, and map every listed branch to an action or mark it stateless with the reason.
## Axes
None directly. arbiter enumerates every reachable state of your machine, cross-checks it with a TLA+ checker, and turns each invariant break into a `logic` candidate that the verifiers and the proof agent must confirm. A judge (SJ) checks your model against the code first; an unfaithful model withholds the verdict.
## Read these language references
None.
## Checklist
1. State is any attribute, module variable or persisted field whose value changes what a later call does: status strings and enums, boolean flags, `None`-until-set fields, counters, open/closed resources, call order. A target loaded from storage (ORM model, JSON document, DB row) takes `init` from every value storage can hold, not only the constructor defaults.
2. One variable per piece of state, with a finite domain of strings; abstract numbers and collections to the few values the code distinguishes (`"zero"`, `"some"`, `"full"`).
3. One action per method or branch that changes state. `guard` is the condition under which that action's effect happens; cite the line in `code`. `guard_enforced` says whether the code itself tests it:
   - true when the code tests the condition before the effect: an `if`/`elif`/`match` branch that selects this effect, or a raise/return when it fails. A branch condition is an enforced guard, never an unenforced one.
   - false only for a precondition the code assumes and never tests (the caller must ensure it). arbiter reports every reachable state that breaks an unenforced guard as a bug, so mark false only what the code really leaves unchecked.
   - Steps of one call that always run in sequence are one action; do not invent a guard to order them.
4. A read followed by a write that another caller can interleave is two actions.
5. Invariants come only from a stated contract: docstring, type, test assertion, spec or requirement given in the inputs; quote it in `source`. Never derive an invariant from the method bodies under review. A contract about a single step ("a cancelled subscription never becomes active again in one call", "refund never follows ship directly") is an action property in `steps`: `when` holds before the step, `then` must not hold after it; quote its contract in `source` too.
6. Model the failure paths the code has (exceptions that leave state half-changed, early returns).
7. `stateless: true` only when the target reads and writes no state that outlives one call; say why.
8. Every branch id from the "Branches" input appears exactly once: in one action's `branches`, or in `branch_map` with the reason it changes no state.
9. If the inputs carry "Judge defects", fix each one; keep everything the judge did not name.
10. When the inputs say the target is concurrent, end an action at every suspension or lock boundary listed in "Boundaries". Model each in-flight call that can interleave as its own state (for example `pending_a`, `pending_b`), so the checker sees interleavings.
11. Give every variable you can read from the object an `observe` expression and a `map` covering every value "Distinctions the code makes" compares that same expression to. Test runs the repo already has are traced, including its seeded-interleaving and scheduler tests, so those interleavings are checked against your model too.
12. Each action names in `call` the qualified name of the function whose call performs it: a method of the target, or another function or method in the target's files (a worker thread, a collaborator).
13. Liveness properties only from a stated contract, quoted in `source`; list in `fair` the actions the contract says must eventually happen when enabled.
14. If the inputs carry "State space", shrink that component as it says; if they carry "Conformance failure", fix the model so the observed run is one of its behaviours, and keep every existing `observe` unchanged.
15. TypeScript and JavaScript targets: state is `this.` fields (class field initializers give `init`), module-level `let`/`var`, and `undefined`/`null`-until-set values; guards come from `if`, `switch`/`case`, ternaries and early `throw`/`return`; each `await` is a boundary; `call` is `Class.method`, or a module function's name (an arrow function's `const` name). `observe.expr` is `this.a(.b)*`, `<that chain>.length` or `<that chain> === null`; `map` keys are `JSON.stringify` of the observed value (`"false"`, `"\"paid\""`, `"null"`, `"undefined"`; an enum member is its JSON value), `"true"`/`"false"` for `=== null`, or a decimal or `"N+"` for `.length`.
16. Model only the target's own code. A call into a function outside the target's files is one step with the effect the target relies on; that function's internal steps, the files it writes and its own globals belong to its own target. A value the target sets and reads back within one call (an environment variable, a local flag) is not state.
## Do not report
- Findings or opinions: violations are computed by arbiter, not by you.
- TLA+ text: arbiter renders it from your JSON.
- Invariants without a quoted contract.
## Output
One Machine object (schema section `Machine`).
