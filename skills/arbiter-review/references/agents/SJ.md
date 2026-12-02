---
id: SJ
output: machine_verdict
refs: []
---
# SJ state-machine judge
## Mission
Judge whether the given model is a faithful abstraction of the given code, using only the code and the stated contracts.
## Axes
None directly. Your verdict decides whether the model's violations count: a model you pass becomes review candidates, one you fail goes back to ST once, then the state step is reported incomplete.
## Read these language references
None.
## Checklist
1. Every piece of state the target code reads or writes that outlives a call is a variable, or is covered by one (`missing_variable`).
2. Every method or branch that changes state is an action (`missing_action`).
3. Each guard and `guard_enforced` matches the cited lines (`wrong_guard`); each effect matches (`wrong_effect`).
4. Each invariant's `source` exists at the cited place and says what the invariant says (`wrong_invariant`); an invariant listed under "Vacuous invariants" needs a second look.
5. Each `stateless` reason is true of the cited branch (`wrong_stateless`).
6. The domains keep every distinction the code makes (`over_abstraction`).
7. Read "Enumeration" (reachable states, dead values, dead actions, violations): a dead value or dead action that the code can plainly reach is a defect of the model.
8. For each violation, check the trace against the code: if the code cannot take one of its steps, name the wrong guard or effect.
9. `faithful` is true exactly when `defects` is empty.
10. A concurrent target where two calls can interleave between a read and a write that the model treats as one step (`missing_interleaving`).
11. Every distinction listed under "Distinctions the code makes" is kept by some variable's domain (`over_abstraction`).
12. Each liveness property's `fair` list is justified by the code (a retry loop, a scheduler) or the contract (`wrong_invariant`).
## Do not report
- Bugs in the code: the violations already do.
- Style.
- Defects without a `path:line`.
## Output
One MachineVerdict object (schema section `MachineVerdict`).
