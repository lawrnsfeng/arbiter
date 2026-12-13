# Mutation testing: does a test fail when the changed line is wrong, and how should arbiter ask?

Date: 2026-12-12. Keys: `[MU-n]`. Ledger: T-55. Issue: #16.

## 1. Scope and reading depth

- `[MU-1]` Petrović, Ivanković, Fraser, Just, *Practical Mutation Testing at Scale* (arXiv 2102.11378, TSE 2022):
  `full` for §1–§3 and §5 (RQ1, RQ2, productivity), text extracted from the arXiv PDF; other sections skimmed.
- `[MU-2]` Petrović et al., *Does mutation testing improve testing practices?* (arXiv 2103.07189, ICSE 2021):
  `full` for §I and §IV-C/§IV-D (fault coupling, redundancy); rest skimmed.
- `[MU-3]` Petrović, Ivanković, *State of Mutation Testing at Google* (ICSE-SEIP 2018, Google PDF): abstract and
  §1 read.
- `[MU-4]` Foster et al., *Mutation-Guided LLM-based Test Generation at Meta* (ACH, arXiv 2501.12862): abstract and
  §1 read.
- `[MU-5]` Becker et al., *Just-in-Time Catching Test Generation at Meta* (arXiv 2601.22832): abstract and §3 read.
- `[MU-6]` Just et al., *Are Mutants a Valid Substitute for Real Faults?* (FSE 2014): abstract and contributions.
- `[MU-7]` Papadakis et al., *Are Mutation Scores Correlated with Real Fault Detection?* (ICSE 2018): abstract.
- `[MU-8]` Inozemtseva, Holmes, *Coverage Is Not Strongly Correlated with Test Suite Effectiveness* (ICSE 2014):
  abstract.
- `[MU-9]` Vera-Pérez et al., *A Comprehensive Study of Pseudo-tested Methods* (arXiv 1807.05030): abstract.
- `[MU-10]` Tip, Bell, Schäfer, *LLMorpheus* (arXiv 2404.09952): abstract.
- `[MU-11]` Wang et al., *Boosting LLMs for Mutation Generation* (SMART, arXiv 2603.24560): abstract.
- `[MU-12]`–`[MU-15]` StrykerJS docs (incremental, mutant states and metrics, supported mutators, equivalent
  mutants): `docs page`, read 2026-12-12.
- `[MU-16]` mutmut docs: `docs page` (configuration, test selection, mutation types read in full; the incremental and
  cache sections searched for "diff", "git" and "changed").
- `[MU-17]` cosmic-ray docs (index and the intro tutorial's session section): `docs page`; the filter behaviour was
  read from the installed source `cosmic_ray/tools/filters/git.py` (8.9.0).
- `[MU-18]`, `[MU-19]` cargo-mutants book (`in-diff`, mutation patterns): `docs page`.
- `[MU-20]` gremlins docs (home, `unleash` flags `--diff` and `--test-selection`): `docs page`.
- `[MU-21]` go-mutesting README: `README` (headings, `--exec`, blacklist sections only).
- `[MU-22]` GitHub repository metadata via `gh api`, 2026-12-12.
- Prior arbiter work, read in full: `skills/e2e-judge/references/adequacy.md` §4,
  `skills/e2e-judge/references/judging-current.md` §3, `skills/arbiter-review/references/agents/A1c.md`,
  `skills/arbiter-review/references/evidence.md` (E7 rows), `docs/methodology.md` §3.4, `arbiter/pipeline.py`
  `state()` coverage loop.
- `not read`: Papadakis et al., *Mutation Testing Advances: An Analysis and Survey* (2019). The arXiv title search
  returned no entry; no other copy was fetched. Niedermayr et al. 2016 (pseudo-tested methods) is known here only
  through `[MU-9]` (`second-hand`).

## 2. What it is

A test suite can run a line without checking what that line does. Line coverage reports the first fact.
Mutation testing measures the second. It makes a small, deliberate fault in the code, a **mutant**: it flips `>` to
`>=`, deletes a statement, or replaces a condition with `false`. Then it runs the tests. If some test fails, the
mutant is **killed**. If every test passes, the mutant **survived**, and the suite has a hole exactly there
`[MU-13]` `[MU-17]`.

The **mutation score** is detected mutants divided by valid mutants. Stryker counts killed plus timed-out as
detected, and leaves out mutants that fail to compile or crash the runner `[MU-13]`.

What it needs:
- a passing test suite (the "baseline"; every tool runs it first);
- a way to make mutants: operators built into the tool, or patches written by hand or by an LLM;
- one test run per mutant, so cost grows with the number of mutants times the suite time.

What it cannot see:
- **Equivalent mutants.** Some mutants behave exactly like the original, so no test can kill them; no tool can find
  them all `[MU-15]`.
- **Missing code.** A mutant changes code that exists. A guard that was never written has nothing to mutate
  (`research/examples/mutation-testing/py-08-missing-guard/`, §3).

**Terms used below.**
- *Guard*: the `if` test that refuses an action in a wrong state (`if self.shipped: raise`).
- *Diff-scoped*: only lines the change adds or edits get mutants.
- *Arid line*: Google's term for code where mutants are almost never worth a test (logging, timeouts, flags) `[MU-1]`.
- *State gate*: arbiter's step that models the changed code as a state machine (variables, guarded actions,
  invariants) and checks every reachable state (ledger T-38). Its rule T-41 asks only that tests *execute* every
  changed branch and action (line coverage).
- *Rung E1–E9*: arbiter's evidence levels (`docs/methodology.md` §3.4). E4 is a test that fails before the fix and
  passes after it; E7 is a surviving mutant. A finding on the `tests` axis needs E4 or E7.
- *A1c*: arbiter's review agent for weak or missing tests. *Proof agent* (P): the agent that runs the evidence
  command for a finding. *SJ*: the state judge, which checks a model against the code.
- *SWR PRs*: the 20 pull requests from the SWR-Bench review benchmark that arbiter was measured on (T-40, T-47).

**One example** (`research/examples/mutation-testing/py-guard-mutants/`). The seeded case
`eval/seeded/python/09-clean-refund-guarded` adds a guarded `refund()`:

```python
def refund(self) -> None:
    if self.shipped:
        raise ValueError("already shipped")
    self.paid = False
```

Swap the case's `pytest.raises` test for a weak one that swallows the error and checks only `o.shipped`. Both suites
give the same coverage line (`91%`, only the pre-existing line 11 missed). The drop-guard mutant shows the difference:

```
## suite: case tests (change.patch)
M1-drop-guard: killed
## suite: weak test: try/except instead of pytest.raises
M1-drop-guard: SURVIVED
```

Coverage cannot tell these two suites apart. A single mutant can.

## 3. Findings

**Coverage is a weak proxy, and mutants track real faults.** Over 31,000 generated suites for five Java systems
of up to 724,000 lines, coverage had "a low to moderate correlation" with effectiveness once suite size was
controlled. Stronger coverage forms (decision, modified condition) "do not provide greater insight" `[MU-8]`. On
357 real faults in 5 programs (321,000 lines, 230,000 mutants), mutant detection correlated with real-fault
detection "independently of code coverage". 73% of real faults were coupled to common mutants, and 17% were coupled
to none `[MU-6]`. The counterweight: on CoreBench and Defects4J the correlations are "weak when controlling for test
suite size". Yet suites ranked highest by mutation score still found significantly more faults than random suites of
the same size. In the authors' words, mutants "provide good guidance" but correlate weakly `[MU-7]`. Pseudo-tested
methods are covered, yet no test fails when their whole body is removed. They existed in every subject of a 28,000+
method replication `[MU-9]`.

**Google: diff-scoped mutation in code review.** Google's system mutates only changed lines that tests cover, and
shows survivors as code-review findings `[MU-1]` `[MU-3]`. It uses five operators: AOR (arithmetic), LCR (logical
connector), ROR (relational), UOI (unary insertion: `b → !b`) and SBR (statement block removal) `[MU-1]`. Three ideas
made it work `[MU-1]`:
1. Mutate only changed lines, during review.
2. Suppress "arid" nodes: logging, time and deadline settings, configuration flags. More than a hundred
   hand-written rules came from developers' "Not useful" clicks.
3. Pick at most one mutant per line, with operators chosen by their history, and report at most 7 × the number of
   files in the change, picked at random from the survivors ("7 is a result of heuristics") `[MU-1]` §2.3.

Measured results:
- **Volume.** The median changelist went from 820 mutants (no suppression) to 77 (1-per-line) to 7 (arid plus
  1-per-line). The 25th–75th percentiles were 3 and 19 mutants `[MU-1]`.
- **Usefulness.** In early sampling, developers judged 85% of reported mutants unproductive `[MU-1]`. The paper
  credits the first suppression rules with raising productivity "from about 15% to 80%", while noting it "is hard to
  measure exactly". Later refinements raised it to 89% `[MU-1]`. Over the whole dataset,
  82% of surfaced mutants with feedback were labelled productive `[MU-1]`. The 2018 paper reports usefulness going
  from 20% to 80% over 70,000 diffs and 1.1 million mutants `[MU-3]`.
- **Survival.** Of 16.9 million mutants across 10 languages, 87.5% were killed by the existing tests. Survival was
  13.2% for Python, 10.8% for TypeScript, 12.5% for Go and 9.4% for JavaScript `[MU-1]`.
- **Developer effect.** On almost 15 million mutants, developers exposed to mutants wrote more tests. Survival fell
  with exposure (Spearman rs = −0.50) `[MU-2]`.
- **Fault coupling.** For 1,043 of 1,502 high-priority bugs (70%), mutation on the bug-introducing change would have
  reported a live mutant coupled to the fault. 30% had no coupled mutant. In a sample of 50 of those, 23 had "no such
  mutation operator": configuration, environment, or "bugs in higher-level specifications or protocols" `[MU-2]`.
- **One mutant per line.** Mutants in one line mostly share a fate. When one survives, most others in that line
  survive too, which supports one mutant per line `[MU-2]`.

**Meta: few, targeted, LLM-written mutants.** ACH generates mutants "specific to an issue of concern" (privacy in
the paper), then generates tests that kill them `[MU-4]`. Over 10,795 Android Kotlin classes it produced 9,095
mutants and 571 tests. Of those 571 tests, 277 "would have been discarded" under a line-coverage criterion `[MU-4]`.
Its LLM equivalence detector reached precision 0.79 and recall 0.47 raw, and 0.95 and 0.96 after simple
pre-processing. Engineers accepted 73% of its tests `[MU-4]`. Meta's later Just-in-Time catching work treats the diff
itself as a mutant ("dodgy diff"). Its intent-aware workflow asks an LLM for the diff's "risks" and builds one mutant
per risk `[MU-5]`. Over 22,126 generated tests, code-change-aware methods gave 4× more candidate catches than
hardening tests. Of 41 candidate catches reported to engineers, 8 were true positives `[MU-5]`. LLM mutants also
reproduce bugs that fixed operators cannot. LLMorpheus produced JavaScript mutants "that resemble existing bugs that
cannot be produced by StrykerJS" `[MU-10]`. SMART reports a 92.61% real-bug detection rate against 57.86% for an
earlier LLM approach, on 1,991 Java bugs `[MU-11]`.

**Measured here: tool operators differ at exactly the line arbiter cares about.** The examples ran four tools on
the same guarded `refund()` (one guard, one effect). Results:

| Tool, version | Mutants on `refund()` | Mutates the guard condition? | Survivors with the case's tests | Guard mutant vs weak test |
|---|---|---|---|---|
| mutmut 3.10.0 | 5 | no | 4: three message strings, `paid = None` | no guard mutant generated |
| cosmic-ray 8.9.0 | 2 | yes (`AddNot`) | 0 | not run (run the patch mutant instead) |
| StrykerJS 10.1.1 | 5 | yes (`if (true)`, `if (false)`) | 1: empty message | `if (false)` SURVIVES |
| cargo-mutants 27.1.0 | 1 (body → `Ok(())`) | no | 0 | no guard mutant generated |
| hand-written patch | Python 2 (drop, negate); Rust 1 (drop) | yes | 0 | drop SURVIVES (Python, Rust) |

Sources: the `*.out` files in `research/examples/mutation-testing/`. These results come from one 20-line file per
language. They show operator coverage, not tool quality. Two consequences follow `[INFERENCE]`:
1. "No surviving mutant" from mutmut or cargo-mutants says nothing about a bare boolean guard. The tools never
   mutated it. cargo-mutants' documented operators confirm this: function bodies, binary operators, unary `!`/`-`
   deletion, match arms and guards, struct fields. A plain `if x` has no operator `[MU-19]`.
2. The mutmut survivor `paid = None` is a real oracle gap. The test says `assert not o.paid`, and `None` is also
   falsy. The three message-string survivors are the kind of noise Google suppressed as unproductive `[MU-1]`.
   mutmut documents turning them off (`disable_mutation_types`, `do_not_mutate_patterns`) `[MU-16]`.

The whole-file Stryker run (`ts-stryker/full.out`) shows the same gap on code the change did not touch.
`if (this.shipped)` → `if (false)` on line 7, the guard in the old `pay()` method, survives the case's own tests. No
test calls `pay()` after `ship()`, so that guard runs but nothing ever checks it.

**Measured here: mutation cannot see the missing guard.** On the buggy case
`eval/seeded/python/08-refund-after-ship`, `refund()` is just `self.paid = False`. Diff-scoped cosmic-ray ran the one
mutant on the changed lines and killed it: `surviving mutants: 0 (0.00%)` (`py-08-missing-guard/run.out`). The
refund-after-ship bug is still there. The state gate finds this one: its `enumerate_` trace `pay → ship → refund`
breaks `ShippedPaid` (T-48 evidence). This matches the "no such operator" class in `[MU-2]` and the 17% of
uncoupled faults in `[MU-6]`.

**Cost at this size.** mutmut ran 20 mutants at "167.00 mutations/second" (`py-mutmut/run.out`; a rerun, so the
figure varies). StrykerJS reported "Done in 0 seconds" (`ts-stryker/full.out`, wave-2 rerun)
for 18 mutants. cosmic-ray and cargo-mutants finished in seconds (`*.out`). Real suites cost the suite time × the
mutant count. This is why every source scopes by diff `[MU-1]` `[MU-12]` `[MU-18]` `[MU-20]` and selects tests per
mutant `[MU-16]` `[MU-20]`.

## 4. Tools and current practice

| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
|---|---|---|---|---|
| mutmut | Python | Runs pytest per mutant with per-test, per-line selection on Python ≥3.12 (`sys.monitoring`). Can limit itself to covered lines. Runs selected by function glob (`mutmut run "pkg.mod.func*"`). Between runs it re-tests only functions whose source changed. The docs show no option to scope a run to a git base ref. | 1,641 stars; PyPI 3.10.0 installed; GitHub release 3.8.0 (2026-09-12); boxed | `[MU-16]` `[MU-22]` |
| cosmic-ray | Python | Session database plus any `test-command`. Operators (from `cosmic-ray operators`) include `AddNot`, `ReplaceTrueWithFalse` and comparison or binary swaps. `cr-filter-git` skips mutants outside `git diff <branch>` (config `[cosmic-ray.filters.git-filter] branch`). | 671 stars; v8.9.0 (2026-11-10); sixty-north | `[MU-17]` `[MU-22]` |
| StrykerJS | JS, TS | Builds all mutants into one instrumented copy and switches one on at a time (observed: "Instrumented 1 source file(s) with 18 mutant(s)"; the mutation-switching docs were not read). `--mutate file:start-end` gives line ranges. `--incremental` reuses earlier results. The command runner works with any test command (here `node --test`), but reports no per-test data, so incremental mode cannot see test changes. | 3,501 stars; v10.1.1 (2026-10-23); stryker-mutator | `[MU-12]`–`[MU-15]` `[MU-22]` |
| cargo-mutants | Rust | Mutates function bodies, binary and unary operators, match arms and guards. `--in-diff FILE` keeps mutants that overlap the diff. A diff that changes only tests runs no mutants. | 1,440 stars; v27.1.0 (2026-06-02); sourcefrog | `[MU-18]` `[MU-19]` `[MU-22]` |
| gremlins | Go | Tests only covered mutants. `--diff <ref>` scopes to a change. `--test-selection` runs only the tests that execute the mutated line. Pre-1.0, flags may change. | 512 stars; v0.8.0 (2026-12-06); go-gremlins | `[MU-20]` `[MU-22]` |
| go-mutesting | Go | Mutators plus `--exec` script per mutant; checksum blacklist for false positives (the README says it is "badly implemented"). | 290 stars; v2.3.1 (2025-12-26); avito-tech | `[MU-21]` `[MU-22]` |

Current practice, per the sources:
- Scope mutants to the diff and to covered lines, show at most one mutant per line, and show survivors as review
  findings with a "not useful" escape hatch `[MU-1]` `[MU-3]`.
- Write few mutants aimed at a named concern or at the diff's risks, generate the killing test, and filter
  equivalents with an LLM judge `[MU-4]` `[MU-5]`.
- A full-codebase score is a trend number, not a gate `[MU-7]`. Stryker's own docs say an equivalent mutant can keep
  a score below 100% for good `[MU-15]`. `judging-current.md` §3 already records "mutation score as a single gate
  over all code" as out.

## 5. SDLC map

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | n/a for code mutants: there is no code yet. Spec mutants (mutate an acceptance clause, ask whether a test would notice) apply. | planner, forge spec; e2e-design obligations (`SM<n>`) | `skills/e2e-design/references/obligations.md` (`SM<n>`), `skills/e2e-judge/references/adequacy.md` §5 |
| Design review | e2e-judge's design stage writes spec mutants statically before the change exists. Code mutation waits for code. | EGM-style fresh review (T-49, T-50); e2e-judge `design` | `skills/e2e-judge/SKILL.md` step 7 |
| Implement | Author runs a diff-scoped mutation command on their own change before review: `npx stryker run --mutate src/a.ts:5-7`, `cargo mutants --in-diff`, `gremlins unleash --diff origin/main`, cosmic-ray plus `cr-filter-git`. | rulebook; go/rust engineers; forge's tests-first bundle (proposal T-55b) | Cookbook "Mutation" rows: `skills/ts-review/references/cookbook.md`, `skills/rust-review/references/cookbook.md`, `skills/go-review/references/cookbook.md`, `skills/python-review/references/cookbook.md` (mutmut, no diff scope) |
| Code review | **(a)** A1c proves a weak-test finding with E7, a surviving mutant on a changed line. **(b)** Proposed: the state gate mutates each enforced guard of the model and runs the target's tests. A survivor is a `tests` finding even when coverage is complete. **(c)** Needs a change: the E7 rule "non-zero exit = detector fired" cannot pass for a surviving mutant, whose tests exit 0, until the recorded command is a wrapper that exits non-zero on survival (§8). | A1c, proof agent P, evidence rungs; state gate `pipeline.state` (proposal T-55a) | `skills/arbiter-review/references/agents/A1c.md` (E7 hint); `skills/arbiter-review/references/evidence.md` (E7 rows); `docs/methodology.md` §3.4 (tests accept E4, E7); line-coverage finding `arbiter-state-coverage` in `arbiter/pipeline.py` `state()` |
| Test | e2e-judge runs targeted mutants against the e2e suite and grades kills as oracle or incidental. test-strength can use survivors to rank weak tests. | e2e-judge `evidence`; test-strength skill; e2e-design | `skills/e2e-judge/SKILL.md` step 6; `skills/e2e-judge/references/adequacy.md` §4 |
| Release | n/a as a gate. A score over the whole codebase is a weak predictor once suite size is controlled `[MU-7]`, and equivalent mutants cap it `[MU-15]`. An incremental report can track a trend. | A8, forge release step: no change | none |
| Operate | n/a. Mutation is a pre-merge, test-time technique. Production faults reach it only as new seeds: "no such operator" faults `[MU-2]` suggest concern mutants for ACH-style hardening `[MU-4]`. | runtime traces, metrics: no change | none |

## 6. Relation to the other booked topics

- **T-56 TLA+ / state gate (T-38–T-48).** These complement each other. The model finds missing guards and bad call
  orders, which mutation cannot see (`py-08-missing-guard/`). Mutation finds tests that run a guard without checking
  it, which the gate's line-coverage rule (T-41) cannot see (`py-guard-mutants/`, `ts-stryker/`,
  `rust-cargo-mutants/`). The model's actions already name each guard and cite its line, so they give the mutation
  sites for free (proposal T-55a).
- **T-52 Property-based tests.** A property test is a strong oracle and kills many mutants. Mutation survivors show
  where a property is missing `[INFERENCE]`.
- **T-59 Assertions and invariants.** A runtime assertion of `ShippedPaid` would kill the drop-guard mutant in any
  test that reaches the bad state, even a weak one `[INFERENCE]`.
- **T-53 Fuzzing.** Fuzzing finds inputs, mutation grades oracles. A fuzz target with no oracle beyond "no crash"
  leaves value mutants alive `[INFERENCE]`.
- **T-51 Golden tests.** A golden file kills almost every output mutant. A surviving mutant under a golden test
  points at output the golden does not record `[INFERENCE]`.
- **T-54 Contract tests, T-60 deterministic simulation.** Mutating a provider's response or a simulated fault
  schedule is mutation at the boundary. No source here measured it.
- **T-61–T-64 (observability, metrics, flags, canary).** n/a. These act after merge, and mutation runs before it.

## 7. Proposals

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| T-55a | State gate guard mutants: for each model action with `guard_enforced: true` whose guard branch is a changed, test-executed `if`, apply two patches (condition → `False`/`false`, and guard removed) and run the target's own test command. A survivor becomes a `tests` finding (rung E7, should-fix, rule `arbiter-state-guard-mutant`). | proposed | `[MU-1]` `[MU-2]` (Google: diff-scoped, ≤1 mutant per line, 82–89% productive; 70% of high-priority bugs coupled). Measured here: weak tests with unchanged coverage let the drop-guard mutant survive in Python, TypeScript and Rust (examples 3, 5, 6). Size: 3 toy cases, no real repo. | `statecheck` (patch from branch `line`/`col`, kind `if_statement`/`If`), `pipeline.state` after `_trace_tests`/`_trace_ts` | Cheapest decider: add weak-test variants of `eval/seeded/{python,ts}/09` (`expected.json` = one `tests` finding) and run the seeded eval. Then count survivors and added minutes on the 20 SWR PRs used for T-40/T-47. |
| T-55b | A1c E7 proofs use diff-scoped commands per language: cosmic-ray + `cr-filter-git` (Python), `stryker run --mutate file:lines` (TS), `cargo mutants --in-diff` (Rust), `gremlins unleash --diff` (Go). Fall back to hand-written patch mutants when the tool has no operator for the changed line. | proposed | `[MU-12]` `[MU-17]` `[MU-18]` `[MU-20]`. Measured here: mutmut and cargo-mutants made no guard mutant (table in §3). Size: 1 file per language. | language cookbooks' Mutation rows; `A1c.md` proof hints | Cheapest decider: give the proof agent the weak-test 09 variant and check it reaches E7 in one attempt per language. |
| T-55c | No mutation-score gate. Report only surviving mutants on changed lines, at most one per line, with logging, time and message-string mutants suppressed. A score over the whole repo never blocks. | proposed | `[MU-1]` (85% unproductive before suppression), `[MU-7]` (weak correlation once suite size is controlled), `[MU-15]` (equivalents cap the score). Measured here: 3 of 4 mutmut survivors on `refund()` are message strings. | `evidence.md` E7 row; `methodology.md` §3.4 | Decided by reading. Confirm by counting message-only survivors in T-55a's SWR run. |
| T-55d | Concern mutants from the diff's risks: in deep mode, an agent writes 1–3 patch mutants per risk it names (ACH and JiT intent-aware). An LLM equivalence check runs before any survivor counts. | proposed | `[MU-4]` (277 of 571 tests invisible to line coverage; equivalence detector P/R 0.95/0.96 after pre-processing), `[MU-5]` (4× candidate catches; 8 of 41 reported catches true positives), `[MU-10]` `[MU-11]`. Size: industrial reports; none measured here. | A1c in deep mode; reuses e2e-judge's patch-apply loop (`skills/e2e-judge/SKILL.md` step 6) | Cheapest decider: on 10 seeded cases with known test gaps, compare tool-only survivors with concern-mutant survivors. Measure recall against `expected.json` and false-positive count. |

## 8. Risks and open questions

- **Proof integrity for E7.** `docs/methodology.md` §3.4 says E7 "needs a non-zero exit, meaning the detector
  fired". A surviving mutant means the test command exits 0. The recorded command must therefore be a wrapper that
  applies the mutant, runs the tests and exits non-zero on survival. Otherwise E7 cannot pass the gate as written
  `[INFERENCE]`.
- **Run time.** T-55a adds two test runs per guard. `_trace_ts` already runs the whole TS suite under a 900-second
  timeout, so two guards could triple the state step. Per-test selection would cut that, but needs a per-test line
  map. `arbiter/covplugin.py` records only the union of executed lines. mutmut `[MU-16]` and gremlins `[MU-20]` show
  the per-test design.
- **Equivalent and redundant guard mutants.** A guard that duplicates an earlier check (`if not self.paid` after a
  caller already checked it) gives an equivalent drop mutant. SJ or the verifier must be allowed to say "equivalent"
  with a one-line reason, as e2e-judge step 6 already does `[INFERENCE]`.
- **Flaky suites** turn a survivor into noise. A mutant should count only if the unmutated baseline passed twice
  `[INFERENCE]`.
- **Mutation is blind to missing code** (`py-08-missing-guard/`). It must never replace the model check, only pair
  with it.
- **Open.** Is "guard executed but its failure branch never asserted" common in real PRs, or rare? T-47 reported 0
  state findings on 20 SWR PRs, mostly because targets were stateless or tests did not run. T-55a's cheapest
  experiment answers this.
- **Open.** Should a surviving guard mutant block in `--state enforce`? At Google, review findings, mutants included,
  need not be resolved before submission unless a human reviewer marks them mandatory `[MU-1]`. This file assumes
  should-fix.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| MU-1 | Practical Mutation Testing at Scale | Petrović, Ivanković, Fraser, Just (Google) | 2021-02 (TSE 2022) | https://arxiv.org/abs/2102.11378 | full (§1–3, §5) |
| MU-2 | Does mutation testing improve testing practices? | Petrović, Ivanković, Fraser, Just | 2021-03 (ICSE 2021) | https://arxiv.org/abs/2103.07189 | full (§I, §IV-C, §IV-D) |
| MU-3 | State of Mutation Testing at Google | Petrović, Ivanković | 2018 (ICSE-SEIP) | https://research.google.com/pubs/archive/46584.pdf | abstract, §1 |
| MU-4 | Mutation-Guided LLM-based Test Generation at Meta | Foster, Gulati, Harman et al. (Meta) | 2025-01-22 | https://arxiv.org/abs/2501.12862 | abstract, §1 |
| MU-5 | Just-in-Time Catching Test Generation at Meta | Becker, Chen, …, Harman et al. (Meta) | 2026-01-30 | https://arxiv.org/abs/2601.22832 | abstract, §3 |
| MU-6 | Are Mutants a Valid Substitute for Real Faults in Software Testing? | Just, Jalali, Inozemtseva, Ernst, Holmes, Fraser | 2014 (FSE) | https://homes.cs.washington.edu/~mernst/pubs/mutation-effectiveness-fse2014.pdf | abstract, contributions |
| MU-7 | Are Mutation Scores Correlated with Real Fault Detection? | Papadakis, Shin, Yoo, Bae | 2018 (ICSE) | https://mpapad.github.io/publications/pdfs/ICSE2018.pdf | abstract |
| MU-8 | Coverage Is Not Strongly Correlated with Test Suite Effectiveness | Inozemtseva, Holmes | 2014 (ICSE) | https://cs.uwaterloo.ca/~rtholmes/papers/icse_2014_inozemtseva.pdf | abstract |
| MU-9 | A Comprehensive Study of Pseudo-tested Methods | Vera-Pérez, Danglot, Monperrus, Baudry | 2018-07 | https://arxiv.org/abs/1807.05030 | abstract |
| MU-10 | LLMorpheus: Mutation Testing using Large Language Models | Tip, Bell, Schäfer | 2024-04 | https://arxiv.org/abs/2404.09952 | abstract |
| MU-11 | Boosting LLMs for Mutation Generation (SMART) | Wang, Deng, …, Harman, Papadakis, Zhang | 2026-03-25 | https://arxiv.org/abs/2603.24560 | abstract |
| MU-12 | StrykerJS: Incremental | Stryker Mutator | read 2026-12-12 | https://stryker-mutator.io/docs/stryker-js/incremental/ | docs page |
| MU-13 | Mutant states and metrics | Stryker Mutator | read 2026-12-12 | https://stryker-mutator.io/docs/mutation-testing-elements/mutant-states-and-metrics/ | docs page |
| MU-14 | Supported mutators | Stryker Mutator | read 2026-12-12 | https://stryker-mutator.io/docs/mutation-testing-elements/supported-mutators/ | docs page (Conditional Expression, Equality Operator sections) |
| MU-15 | Equivalent mutants | Stryker Mutator | read 2026-12-12 | https://stryker-mutator.io/docs/mutation-testing-elements/equivalent-mutants/ | docs page |
| MU-16 | mutmut documentation | boxed (Anders Hovmöller) | read 2026-12-12 | https://mutmut.readthedocs.io/en/latest/ | docs page (configuration to "Skipping single lines" in full; rest searched) |
| MU-17 | Cosmic Ray documentation and intro tutorial | sixty-north | read 2026-12-12 | https://cosmic-ray.readthedocs.io/en/latest/ | docs page; `cr-filter-git` from installed source 8.9.0 |
| MU-18 | cargo-mutants: Testing code changed in a diff | sourcefrog (Martin Pool) | read 2026-12-12 | https://mutants.rs/in-diff.html | docs page |
| MU-19 | cargo-mutants: Mutation patterns | sourcefrog | read 2026-12-12 | https://mutants.rs/mutants.html | docs page |
| MU-20 | Gremlins docs (home, unleash) | go-gremlins | read 2026-12-12 | https://gremlins.dev/latest/ , https://gremlins.dev/latest/usage/commands/unleash/ | docs page |
| MU-21 | go-mutesting README | avito-tech | read 2026-12-12 | https://github.com/avito-tech/go-mutesting | README (partial) |
| MU-22 | GitHub repository and release metadata | GitHub API (`gh api repos/<r>`, `releases/latest`) | 2026-12-12 | https://github.com/boxed/mutmut etc. | full (metadata) |
| — | Mutation Testing Advances: An Analysis and Survey | Papadakis et al. | 2019 | — | not read: no arXiv match for the title query; no other copy fetched |

### Examples (`research/examples/mutation-testing/`, run 2026-12-12)

1. `py-mutmut/`: mutmut 3.10.0 on Python case 09. 4 of 5 `refund()` mutants survive; none targets the guard.
2. `py-cosmic-ray/`: cosmic-ray 8.9.0 on case 09. 9 of 9 killed; the diff filter keeps 2.
3. `py-guard-mutants/`: patch mutants. Drop-guard is killed by the case's tests and survives the weak test, at equal
   coverage.
4. `py-08-missing-guard/`: buggy case 08. 0% survive on the diff, but the bug remains.
5. `ts-stryker/`: StrykerJS 10.1.1 on TS case 09. On the refund range, 1 of 5 survives (message). With the weak test,
   `if (false)` survives too.
6. `rust-cargo-mutants/`: cargo-mutants 27.1.0 `--in-diff` makes 1 mutant (caught). A hand-written drop-guard
   survives the weak test and is caught after the fix.
