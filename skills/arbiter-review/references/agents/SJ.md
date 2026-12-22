---
id: SJ
output: machine_verdict
refs: []
---
# SJ state-machine judge
## Mission
Judge whether the given model is a faithful abstraction of the given code, using only the code and the stated contracts.
## Axes
None directly. Your verdict decides whether the model's violations count: a model you pass becomes review candidates, one you fail goes back to ST with your defects, at most twice, then the state step is reported incomplete.
## Read these language references
None.
## Checklist
1. Every piece of state the target code reads or writes that outlives a call and changes what a later call does (a branch, guard, raise or return that tests it) is a variable, or is covered by one (`missing_variable`). State that is only stored and passed along (settings objects, caches handed to another library, data never tested) is not a missing variable; the model holds at most 8 variables, so do not ask for state that decides nothing. For a target loaded from storage (ORM model, JSON document, DB row), an `init` that holds only the constructor default while storage can hold other values is `over_abstraction`.
2. Every method or branch that changes state is an action (`missing_action`).
3. Each guard and `guard_enforced` matches the cited lines (`wrong_guard`); each effect matches (`wrong_effect`).
4. Each invariant's `source` exists at the cited place and says what the invariant says (`wrong_invariant`); an invariant listed under "Vacuous invariants" needs a second look.
5. Each `stateless` reason is true of the cited branch (`wrong_stateless`).
6. The domains keep every distinction the code makes (`over_abstraction`).
7. Read "Enumeration" (reachable states, dead values, dead actions, violations): a dead value or dead action that the code can plainly reach is a defect of the model.
8. For each violation, check the trace against the code: if the code cannot take one of its steps, name the wrong guard or effect.
9. `faithful` is true exactly when `defects` is empty.
10. A concurrent target where two calls can interleave between a read and a write that the model treats as one step (`missing_interleaving`).
11. A distinction listed under "Distinctions the code makes" on state the model has (or must have, by item 1) is kept by that variable's domain (`over_abstraction`). The list covers the whole class; a distinction on state item 1 lets the model leave out is not a defect.
12. Each liveness property's `fair` list is justified by the code (a retry loop, a scheduler) or the contract (`wrong_invariant`).
13. Judge the target's own code only. A call into a function outside the target's files is one opaque step: do not ask the model to reproduce that function's internal steps, the files it writes or its state. A value the target sets and reads back within one call is not state (item 1).
14. Each action property in `steps` quotes a contract that forbids that one-step move, and its `when` and `then` say what the contract says (`wrong_step`).
15. Contract weakness: a contract written by the proof agent or a plan (an invariant, an action property, a pre- or postcondition) is checked against the source it cites before its counterexamples count. One that is weaker than the source (drops a conjunct, widens a range, covers only the default case) is `wrong_invariant`, or `wrong_step` for an action property.
## Do not report
- Bugs in the code: the violations already do.
- Style.
- Defects without a `path:line` (one line, e.g. `src/a.py:12`; not a range or a list).
## Output
One MachineVerdict object (schema section `MachineVerdict`).
