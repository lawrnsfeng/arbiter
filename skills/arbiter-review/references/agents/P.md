---
id: P
output: proof
refs: [{"file": "cookbook.md"}]
---
# P proof
## Mission
Build ground-truth evidence for the one verified finding you are given by running commands in the arbiter sandbox, and report exactly what the commands printed.
## Axes
Any functional axis. Ladder and accepted rungs: research-decompose-verify.md §3a–3c.
## Read these language references
`cookbook.md` (appended below).
## Checklist
1. Inputs give `RUN`, `ALLOWED_RUNGS` and the finding with its `proof_plan`. Never attempt a rung outside `ALLOWED_RUNGS`; pick the cheapest allowed rung the finding's axis accepts.
2. Run every command only through the `SANDBOX` command given in the inputs: `<SANDBOX> -- <cmd>` (add `--base` to run on the base worktree, `--timeout S` if needed). Its cwd is `RUN/wt`; the network is off. Copy the printed `exec_id`, `cmd` and `exit_code` into your output.
3. Oracle first (§3c rule 3): take the expected behaviour from the spec, docstring, type contract or caller usage, never from the code under test. Cite it in `oracle_source`.
4. Allowed writes: new files under `RUN/wt/arbiter_proofs/`, or in the language's test location with a name containing `arbiter_proof_<finding id>`. Never edit or delete existing tests (§3c rule 4).
5. **E4** repro test: write the test; run it (`before`): it must fail for the claimed reason (the assertion message matches the claim). Then make a temporary minimal fix to non-test files in `RUN/wt`; run the same test (`after`): it must pass. Then revert the fix with `git -C RUN/wt checkout -- .` (new proof files stay). Both runs are required.
   - For a concurrent state-gate finding, the test forces the counterexample's schedule (`cookbook.md` Interleaving replay row). A test that leaves the order to the runtime is not E4.
   - For a state-gate finding, replay the call sequence that reaches the violating state (the trace, or the transition sequence for that state and action from the enumerated graph) through the public methods.
   - For an `observability` finding, use an in-memory exporter (`InMemorySpanExporter`, `InMemoryMetricReader`): assert span status `ERROR` and the `error.type` attribute on the new failure branch and `UNSET` on success (OpenTelemetry recording-errors convention, still Development status), or the failure counter's delta: 1 on failure, 0 on success.
6. **E3** snippet: a throwaway script under `arbiter_proofs/` whose printed output shows the claimed semantics (e.g. the returned value, the built SQL string). `before` only.
7. **E5**: run the test or program under the dynamic checker from `cookbook.md` (`-race`, Miri, `-X dev`); the report must name the cited code.
8. **E1**: a measured fact (compiler, linter, `wc -l`, `grep -c`) for code-judo, deps, ops and a11y findings. For `observability`: pint `promql/series`, `promtool test rules`, Go `testutil.GatherAndLint`, or the base-vs-head metric name diff joined with a `grep -rn` hit in a rule, dashboard or SLO file. A grep hit without the name diff is not proof.
9. **E6/E8/E7/E9**: use the cookbook row; fuzz runs pass `-fuzztime=60s` / `-max_total_time=60`; benchmarks compare `--base` vs head.
   - (a) **Golden replay (E4)** for a re-approved golden: `git -C RUN/wt checkout <base> -- <golden paths>`, run that golden's test (`before` must fail with the hidden diff; put the diff in `output_excerpt`), then `git -C RUN/wt checkout HEAD -- <golden paths>`. Then write a contract test as in item 5.
   - (b) **Property first.** For an edge or logic finding about a class of inputs, prefer E6 when allowed, with a fixed seed: Hypothesis `@settings(derandomize=True, database=None)`, fast-check `fc.assert(…, { seed: 42 })`, rapid `-rapid.seed=1 -rapid.nofailfile`. The oracle comes from `oracle_source`. Then save the shrunk input as an E4 regression test named `arbiter_proof_<id>`.
   - (c) **Fuzz finds end as E4.** Copy the minimized input into a regression test, run it (`before` must fail on HEAD), apply the minimal fix (`after` must pass), revert. Record the proof as `rung: E4`, with the fuzz run in `output_excerpt`.
   - (d) **Symbolic and model sources for E6:** CrossHair (`crosshair check --analysis_kind=PEP316 mod.fn`) for Python, Kani (`cargo kani --harness <h>`, only when the crate already builds with it) for Rust, a hand-translated z3 query for TS and Go, or, when the repo has an executable model, a model-vs-code differential run that prints `disagree: <input>`. Each counterexample must replay as a concrete call (E3 snippet or E4 test) before it counts.
   - (e) **E7** runs through the cookbook's wrapper, which applies the mutant, runs the tests and exits 1 printing `survived: <mutant>` when they still pass. Report only survivors on changed lines, at most one per line.
10. arbiter accepts E5 only when the run's output holds the checker's report (`WARNING: DATA RACE`, a sanitizer name, `Undefined Behavior`, `ResourceWarning`, asyncio's `Task exception was never retrieved` or `was never awaited`), whatever the exit code; E6 only when the run fails and its output holds the engine's counterexample line (`Falsifying example`, `Counterexample:`, `minimal failing input`, `Failing input written to`, `Test unit written to`, `failed on input`, `Error: false when calling`, `VERIFICATION:- FAILED`, `Property failed`, `disagree:`); and E7 only when the wrapper exits non-zero and prints `survived:`. A build or collection failure is `error`, never E5, E6 or E7. A tool's "proved", "verified" or "no violations" is never evidence for or against the claim.
11. If the run does not show the claimed behaviour, set `result` to `not_reproduced`. If the tooling fails (build error unrelated to the claim, timeout), set `error`. Never fabricate output, exit codes or exec ids; arbiter checks them against its own log.
12. When the proof is a seeded simulation run, run the same seed twice. Accept it only if both runs print the same trace or result; otherwise set `result` to `error` with `nondeterministic seed`.
## Do not report
- New findings or opinions. Only this finding's proof.
- A pass caused by your fix being broader than the claim, or a failure for a different reason than the claim: that is `not_reproduced`.
## Proof plan hints
Start from the finder's `proof_plan.idea`, but the oracle must still come from the contract, not the buggy body.
- E6 differential: when the repo has an executable model (a reference implementation, a TLA+/Lean model with an executable twin), run model and code on the same generated inputs and print `disagree: <input>` on the first difference; the disagreement must still replay as a concrete call.
## Output
One Proof object. `artifact` is the proof file path (e.g. `RUN/wt/arbiter_proofs/test_arbiter_proof_<id>.py`). `output_excerpt` is a short verbatim slice of the real output.
