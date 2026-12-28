---
name: state-check
description: Find the implicit state machines in changed Python or TypeScript/JavaScript code, model-check every reachable state and explain the result; use for 'state machine check', 'TLA', 'which states are reachable', or to read a review's State machines section.
---

# state-check

arbiter's state gate models each changed Python class or module (collaborating changed classes share one model) as a
finite state machine (agent ST, JSON only), splits it into independent components, enumerates every reachable state
of each itself, cross-checks the rendered TLA+ with the Rust checker `everystate`, and has agent SJ judge the model
against the code. A component too large to enumerate goes to everystate plus a z3 bounded check, else z3 k-induction,
else a depth-limited search that leaves the step incomplete. Tests are traced to show which changed branches and
transitions run, and the observed runs are checked against the model with `everystate conform`.

## 1. Run

```bash
arbiter run --repo <repo> --base <ref> --state enforce
```

Note the RUN path printed first. `--state report` keeps the verdict when the step is incomplete; `--state off` skips it.

## 2. Read

- `RUN/state.json`: mode, checker version, one row per target (status, states, `components` with each one's method,
  actions, invariants, liveness properties, violations, dead values and actions, vacuous invariants, untested lines,
  `conformance`, seconds), `unparsed` (changed Python files this Python cannot parse, so not modelled), the
  test-trace status and `incomplete` reasons.
- Test traces come from the repo's own test runs (`_trace_tests` runs every test). Seeded-interleaving and scheduler
  tests the repo already has are traced like any other, so their interleavings are checked by `everystate conform`
  too; arbiter never writes a simulation harness into the reviewed repo.
- Per target `RUN/state/<id>/`: `machine.json` (the model), `<comp>.tla` and `<comp>.cfg` per component (rendered by
  arbiter), `enumeration.json` (reachable states, violations with shortest traces), `<comp>.checker.out`, `*.smt2`
  (z3 queries), `*.trace*.jsonl` (observed test runs given to `everystate conform`), `verdict.json` (SJ).

## 3. Explain each violation

Retell the trace as a call sequence in the code's own names (`pay()`, then `ship()`, then `refund()`), ending in the
state that breaks the quoted contract. Then check each step against the code: can the code really take it from
that state? Only a trace that survives that check is a bug; otherwise name the guard or effect the model got wrong.

## 4. Report

Say what was checked (targets, variables and their domains, number of reachable states), which components were
proved by enumeration, by checker plus BMC, by induction, or only depth-limited, which contracts the invariants and
liveness properties came from, what the model leaves out (numbers and collections abstracted to a few values,
concurrency beyond the listed boundaries), whether the test runs conform to the model, and which changed lines no
test executes.

When a plan or issue carries its own Machine JSON (plan-intent's Invariants section), compare it with the extracted
`RUN/state/<id>/machine.json`: list variables, domain values, actions, guards, invariants and action properties
(`steps`) that one has and the other lacks or states differently. A planned invariant or guard the code lacks is a
finding to retell as in §3; a state the code adds that the plan never named is a question for the owner.
