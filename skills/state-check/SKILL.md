---
name: state-check
description: Find the implicit state machines in changed Python code, model-check every reachable state and explain the result; use for 'state machine check', 'TLA', 'which states are reachable', or to read a review's State machines section.
---

# state-check

arbiter's state gate models each changed Python class or module as a finite state machine (agent ST, JSON only),
enumerates every reachable state itself, cross-checks the rendered TLA+ with the Rust checker `everystate`, and has
agent SJ judge the model against the code. Tests are traced to show which changed branches and transitions run.

## 1. Run

```bash
arbiter run --repo <repo> --base <ref> --state enforce
```

Note the RUN path printed first. `--state report` keeps the verdict when the step is incomplete; `--state off` skips it.

## 2. Read

- `RUN/state.json`: mode, checker version, one row per target (status, states, actions, invariants, violations,
  dead values and actions, vacuous invariants, untested lines), the test-trace status and `incomplete` reasons.
- Per target `RUN/state/<id>/`: `machine.json` (the model), `<Name>.tla` and `<Name>.cfg` (rendered by arbiter),
  `enumeration.json` (reachable states, violations with shortest traces), `checker.out`, `verdict.json` (SJ).

## 3. Explain each violation

Retell the trace as a call sequence in the code's own names (`pay()`, then `ship()`, then `refund()`), ending in the
state that breaks the quoted contract. Then check each step against the code: can the code really take it from
that state? Only a trace that survives that check is a bug; otherwise name the guard or effect the model got wrong.

## 4. Report

Say what was checked (targets, variables and their domains, number of reachable states), which contracts the
invariants came from, what the model leaves out (numbers and collections abstracted to a few values, concurrency
beyond interleaved actions, liveness), and which changed lines no test executes.
