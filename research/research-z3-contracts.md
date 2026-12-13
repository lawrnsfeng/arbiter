# Z3 and contracts: which solver-checked preconditions, postconditions and invariants can arbiter run on a diff, and what do they prove?

Date: 2026-12-12. Keys: `[ZC-n]`. Ledger: T-57. Issue: #16.

## 1. Scope and reading depth

- **Solver basics.** Z3 guide introduction `[ZC-1]`: docs page, read in full. de Moura and Bjørner, "Z3: An Efficient
  SMT Solver" (TACAS 2008) `[ZC-2]`: abstract only (Springer page); the chapter PDF was not fetched. Biere et al.,
  bounded model checking `[ZC-3]`, and Sheeran et al., k-induction with a SAT solver `[ZC-4]`: abstracts only
  (Springer pages).
- **Design by contract.** Eiffel's "Design by Contract and Assertions" `[ZC-5]`: docs page, the opening sections.
- **Python.** CrossHair docs `[ZC-6]` (introduction, kinds of contracts, how it works) and `[ZC-7]` (diffbehavior):
  docs pages, read in full. hypothesis-crosshair `[ZC-8]`: README. deal's verification page `[ZC-9]`: docs page, read
  in full. deal-solver `[ZC-10]`: README. Nagini `[ZC-11]`: README.
- **Rust.** Kani getting started `[ZC-13]` and contracts `[ZC-14]`: docs pages, read in full. verify-rust-std
  `[ZC-15]`: README (first 45 lines, challenge table). Prusti `[ZC-16]` and Verus `[ZC-17]`: README (first 45 lines).
- **Go.** Gobra `[ZC-18]`: README (first 45 lines).
- **TypeScript / JavaScript.** esverify `[ZC-19]`: README, full. theoremts `[ZC-20]`: README, lines 1-300 and "How it
  works". LemmaScript `[ZC-21]`: `second-hand` (search-result snippet only).
- **Multi-language.** Dafny `[ZC-12]`: README.
- **Industry.** Rungta, "A billion SMT queries a day" (2022) `[ZC-22]`: abstract, partial (the publication page
  truncates it); the PDF was not fetched.
- **LLMs and specifications.** arXiv API abstracts, read 2026-12-12: nl2postcond `[ZC-23]`, Clover `[ZC-24]`,
  AutoVerus `[ZC-25]`, Shefer et al. `[ZC-26]`, SWE-Proof `[ZC-27]`.
- **Maturity data.** GitHub REST API, 2026-12-12 `[ZC-28]`; npm registry for theoremts.
- **Not read.** The Z3 guide "Basic Commands" source file returned `404: Not Found` from
  `raw.githubusercontent.com/microsoft/z3guide/.../02 - basic commands.md`; the sat/unsat/model description in §2
  therefore rests on `[ZC-1]`, `[ZC-6]` and this repo's own runs.
- **Prior arbiter work.** `arbiter/statecheck.py` (`render_smt`, `_z3`, `_bmc`, `_induct`, `_ladder`), ledger T-43,
  `research/research-state-verification.md` `[SV-*]`, `research/research-decompose-verify.md` `[DV-*]`, and the
  already-run z3 queries in `research/examples/z3-contracts/`.

**Terms used below.** arbiter's evidence ladder (`docs/methodology.md` §3.4) ranks proof by *rungs*: **E3** a snippet
run, **E4** a repro test that fails before the fix and passes after, **E6** a property-test or fuzz counterexample.
Agents: **A0** lists the claims a change makes, **SPEC** checks those claims, **P** is the proof agent that builds
E3/E4/E6 evidence in the sandbox, **ST** writes a state model of a class and **SJ** judges that model. **Playback**
(Kani) turns a counterexample into a runnable unit test. A **solver model** is a satisfying assignment (below); a
**state model** is the `Machine` the state gate checks.

## 2. What it is

**An SMT solver answers one question: can these constraints all be true at once?** Z3 "can be used to check the
satisfiability of logical formulas over one or more theories" such as arithmetic, bit-vectors and arrays `[ZC-1]`
`[ZC-2]`. Its answer is one of three words:

- `sat`: yes, and it can print a **model** (a satisfying assignment): one concrete value per variable that makes every
  constraint true;
- `unsat`: no assignment exists, ever;
- `unknown`: it gave up (timeout, or a theory it cannot decide).

Z3 is "a low-level tool... best used as a component in the context of other tools" `[ZC-1]`. Users seldom write
SMT-LIB by hand. A tool translates their code into constraints instead.

**A contract is a promise written next to a function.** The precondition says what callers must guarantee. The
postcondition says what the function guarantees back. A class invariant says what holds between calls `[ZC-5]`. Eiffel
introduced these as `require` and `ensure` clauses. The Eiffel docs pitch them as a replacement for defensive `if`
checks, kept inside the code so they cannot drift from a separate document `[ZC-5]`.

**Checking a contract with a solver turns a bug hunt into one query.** Ask: "is there an input that satisfies the
precondition, runs the body, and breaks the postcondition?"

- `sat` means yes, and the solver model is the failing input: a counterexample.
- `unsat` means no such input exists. Within the tool's translation of the language, that is a proof.

Hoare logic gives the foundation: preconditions, postconditions and loop invariants are enough to verify a program's
correctness, but not to show that it stops `[ZC-9]`.

**Worked example (all in `research/examples/z3-contracts/`).** `page_bounds(page, size, total)` returns the slice
`[start, end)` of one page:

```python
def page_bounds(page: int, size: int, total: int) -> tuple[int, int]:
    """
    pre: page >= 1
    pre: size >= 1
    pre: total >= 0
    post: 0 <= __return__[0] <= __return__[1] <= total
    post: __return__[1] - __return__[0] <= size
    """
    start = (page - 1) * size
    end = start + size
    return start, min(end, total)
```

CrossHair finds the input in 0.20 s (`crosshair/bug.out`, `timings.out`):

```
page_bug.py:7: error: false when calling page_bounds(2, 1, 0) (which returns (1, 0))
```

A page past the end gives `start = 1 > end = 0`. Clamping `start` to `total` fixes it. After the fix, CrossHair
reports nothing within its budget (`crosshair/fixed.out` is empty, exit 0). The same function, with the same bug and
the same fix, was checked in TypeScript with theoremts and with a hand-written z3 query, and in Rust with Kani (§3.3,
§3.4).

**What it needs.**

1. A contract. Without one, the tool can only look for crashes.
2. Code inside the subset the tool models.
3. Bounded effort: a per-condition timeout, a loop unwinding bound, or a solver time limit.

**What it cannot see.**

- Code outside the modelled subset. Tools skip it, warn about it, or, as §3.2 shows, sometimes pass it silently.
- A wrong contract. If the postcondition says the wrong thing, the proof proves the wrong thing.
- Non-termination: Hoare logic leaves it out `[ZC-9]`.
- For CrossHair, anything non-deterministic: only "deterministic behavior can be analyzed" `[ZC-7]`.

**Bounded model checking (BMC) and k-induction** apply the same solver to a state machine rather than a function.

- **BMC** unrolls the transition relation k steps and asks for a run that breaks the invariant. A `sat` answer is a
  counterexample "of minimal length" `[ZC-3]`.
- **k-induction** adds a step query: "can k good states in a row be followed by a bad one?" `unsat` there, plus an
  `unsat` base case, proves the invariant at every depth `[ZC-4]`.

arbiter already does both for the state gate (§3.1).

## 3. Findings

### 3.1 arbiter already runs z3, but only over finite state machines

The state gate renders each extracted `Machine` (state model) as QF_LIA, linear integer arithmetic without quantifiers
(`statecheck.render_smt`). Each variable at step t becomes an `Int` that indexes its finite domain. The gate runs a
base query (BMC) and a step query (k-induction). z3 runs as a subprocess with `-T:60` (`statecheck._z3`). The gate
replays every z3 solver model through arbiter's own interpreter before it counts (`_bmc`: "z3 trace did not replay"). z3 is
used above the Python enumeration cap: after everystate, as its cross-check, then as k-induction (`_ladder`, ledger
T-43).

The existing examples show both answers on the `Order` machine:

- `order3.smt2`: `sat`, the pay, ship, refund trace;
- `gstep.smt2`: `unsat` at k = 1 for the guarded version;
- `odd_step.smt2` / `even_step.smt2`: a true invariant can still fail the induction step until it is strengthened.

Nothing in arbiter checks a **function's** contract today. The T-57 row names this gap: "beyond the state gate's
bounded and k-induction use" (`docs/decisions.jsonl`).

### 3.2 Counterexamples are trustworthy; "proved" from a young tool is not

This is the most important result of this run. Of the four contract checkers tried here (CrossHair, deal-solver,
theoremts, Kani; the hand-written z3 query is not a checker), two reported success on code that breaks its contract.

- **deal-solver 0.1.2 gives a false proof.** `deal prove` says `proved! post-condition` for the buggy `page_bounds`
  (`deal/page.out`). The probe in `deal/probe2.out` isolates the cause. The chained comparison
  `0 <= result <= total` is "proved" for `start_chained`, which returns `(page - 1) * size` and so breaks it at
  CrossHair's input `page=2, size=1, total=0` (1 > 0). In the same file, the non-chained postcondition
  `result[0] <= result[1]` on `bounds_tuple` fails with a counterexample.

  [INFERENCE] deal-solver probably evaluates the chain as `(0 <= result) <= total`, a bool compared to an int, which
  always holds when `total >= 0`. Rewriting the contract with `and` gives the right answer: a counterexample for the
  bug, `proved!` for the fix (`deal/unchained.out`).

  deal's docs warn that the verifier is "experimental and always will be", "will work for only 1% of your code", and
  is "more proof-of-concept rather than something that will be a part of your day-to-day tooling" `[ZC-9]`.
  deal-solver's last release is 0.1.2, from 2023-09-28 `[ZC-28]`.
- **theoremts 0.11.0 passes code it did not check.** When `pageBounds` returns a tuple, theoremts prints
  "contracts are NOT being checked". It then prints "No contract violations found" and exits 0, even with `--strict`
  (`theoremts/tuple.out`). Returning an object instead lets it find `page = 2, size = 1, total = 0` and prove the fix
  (`theoremts/obj.out`).

  A CI gate that reads only the exit code would pass the buggy function. [INFERENCE]: the README presents `--strict`
  as the CI flag ("exit 1 on failure, for CI") `[ZC-20]`.

The counterexamples, by contrast, all break the contract when worked through by hand:

- deal: `page=15, size=1, total=7`;
- theoremts: `page = 2, size = 1, total = 0`;
- CrossHair: `(2, 1, 0)`;
- z3 on the hand translation: `(11, 16, 5)`;
- Kani: the playback values.

Each is an input you can run. Only the z3 one was replayed as code here: `ts/replay.out` ran z3's model on the real
TypeScript function and got `[160, 5] post BROKEN`. The deal, theoremts and Kani inputs were not run as code.

CrossHair builds this check in: "CrossHair then calls the function again with these concrete values, and only reports
the counterexample if it reproduces" `[ZC-6]`. esverify does the same for JavaScript: it "runs counter-example as
JavaScript code to reproduce errors in dynamic context and differentiate incorrect programs from false negatives"
`[ZC-19]`.

**This asymmetry is the design rule for arbiter.** A `sat` answer comes with a witness that a sandbox can replay. An
`unsat` answer comes with nothing but trust in the translator. The state gate already applies this rule to its own z3
traces (`_bmc` replays them). It is also the "agents propose, solvers verify" loop `[SV-6]`. [INFERENCE] arbiter
should take counterexamples from contract tools as evidence and never take a third-party "proved" as a reason to clear
or downgrade a finding.

### 3.3 CrossHair fits Python review best, and `diffbehavior` matches a claim arbiter already checks

**How it works.** CrossHair "repeatedly calls your functions with symbolic inputs". It uses Z3 "to explore viable
execution paths" `[ZC-6]`. It reads four contract styles: leading `assert`s, PEP 316 docstrings, icontract, and deal
`[ZC-6]`. The assert style needs "no library to import and no syntax to learn" `[ZC-6]`.

**Cost on this example.** CrossHair 0.0.118 found the bug in 0.20 s and passed the fix in 0.22 s
(`timings.out`).

**Limits that matter for a review bot.**

- CrossHair "will actually run your code and may apply any arguments to it" `[ZC-7]`. icontract users are told to
  keep it away from "code that uses the disk or network" `[ZC-6]`. arbiter's sandbox already runs with the network
  off (`docs/methodology.md` §3.6).
- "The absence of an example difference does not guarantee that the functions are equivalent" `[ZC-7]`. Floats are
  sometimes modelled approximately as SMT reals `[ZC-6]`.
- An empty `fixed.out` is "no counterexample within the budget", not a proof.

**`diffbehavior` compares two versions of a function.** "Use `git worktree` to create an unmodified source tree, and
then use `crosshair diffbehavior` to compare your local version to head" `[ZC-7]`. The docs pitch it for refactors:
"use diffbehavior to make sure it's safe" `[ZC-7]`.

That maps directly onto A0, which turns "no behaviour change" promises into claims, and SPEC checklist item 5, which
reports a refactor claim that is false (`skills/arbiter-review/references/agents/SPEC.md`).

On the example, a "refactor: simplify page_bounds, no behaviour change" commit was caught in 0.37 s:

```
Given: (page=2, size=1, total=0),
  refactor.base_in_domain : returns (0, 0)
  refactor.head_in_domain : returns (1, 0)
```

**Measured caveat.** `diffbehavior` searches every `int`. It does not apply PEP 316 `pre:` lines: with them in both
docstrings, it still reports `page=0, total=-2` (`crosshair/diff_pre.out`; run by hand on 2026-12-12, outside
`contracts.sh`'s timed run, so it has no `timings.out` line). That is a difference no caller is allowed to trigger.

Wrapping both versions in the precondition (`base_in_domain`, `head_in_domain` in `crosshair/refactor.py`) gives an
in-domain difference. [INFERENCE] An agent using `diffbehavior` must write that wrapper from the documented
precondition, or a verifier will rightly reject the out-of-domain input.

**Plugging into property tests.** hypothesis-crosshair lets existing Hypothesis tests use CrossHair as a backend with
one setting: `@settings(backend="crosshair")` `[ZC-8]`. This links T-57 to T-52.

### 3.4 Per-language tools: Rust is mature, Python is usable, TypeScript is young, Go is a prototype

**Rust: Kani.** Kani "uses model checking". It "automatically checks panics..., arithmetic overflows, and custom
correctness properties", either as assertions or as function contracts `[ZC-13]`. Contracts are
`#[kani::requires]` / `#[kani::ensures]` checked by a `#[kani::proof_for_contract]` harness under
`-Z function-contracts` `[ZC-14]`. They are documented under "experimental" `[ZC-14]`.

On the example, Kani 0.68.0 (CBMC 6.11.0) found three failures in 0.46 s wall time on a warm build (Kani's own
"Verification Time" line says 0.17 s; `kani/bug.out`):

- the `ensures` clause;
- `attempt to multiply with overflow` at `(page - 1) * size`;
- `attempt to add with overflow` at `start + size`.

The overflows exist only because Rust uses `u32`. Python ints and the TypeScript integer encoding cannot overflow
there. The fixed crate (saturating arithmetic, clamped `start`) gives `VERIFICATION:- SUCCESSFUL` in 1.11 s wall time
(0.76 s "Verification Time") for every `u32` input (`kani/fixed.out`). That is a proof over the whole bounded input
space.

`--concrete-playback=print` turns each failure into a ready-to-paste Rust unit test (`kani/bug_playback.out`). That is
exactly the E4 artefact arbiter's proof agent writes. The run took 48 s, against under 2 s for the plain check.

Kani "will either prove the property, disprove the property (with a counterexample), or may run out of resources",
and it does not support concurrency `[ZC-13]`. Its scale is shown by the Rust-Foundation-backed challenge to verify
the standard library. Several challenges are resolved with Kani proofs, among them transmutation, `NonNull`, `NonZero`
and `Duration` `[ZC-15]`.

**Installation cost is real.** `cargo install kani-verifier` took 6 s. The first `cargo kani` run downloaded a release
bundle into `~/.kani/kani-0.68.0` and a pinned `nightly-2026-08-21` toolchain, about 55 s here. Verus `[ZC-17]` and
Prusti `[ZC-16]` are deductive alternatives that need written proofs or loop invariants. Prusti's latest GitHub
release is from 2023-08-22 `[ZC-28]`.

**Python, beyond CrossHair.**

- deal's verifier is a proof of concept (§3.2) `[ZC-9]`.
- Nagini is a deductive verifier on Viper. It needs Java 11+ `[ZC-11]`. It now ships an MCP server for "AI agents"
  `[ZC-11]`.

**TypeScript.** No mature option was found.

| Tool | Approach | Status |
|---|---|---|
| esverify | z3 over a JavaScript subset with `requires`/`ensures` pseudo-calls | "Alpha: ... research prototype"; TypeScript input is on its to-do list; last release 2021 `[ZC-19]` `[ZC-28]` |
| theoremts | ts-morph to z3 (WASM) | 9 stars, first commit 2026-04-10 `[ZC-20]` `[ZC-28]`; it found the bug once the return was an object, and passed the tuple version silently (§3.2) |
| LemmaScript | translates annotated TypeScript to Dafny or Lean | "Tech Preview" `[ZC-21]` (second-hand) |
| Dafny | compiles verified Dafny "to C#, Go, Python, Java, or JavaScript" `[ZC-12]` | mature language, but code must be written in Dafny |

The approach that worked without a TS verifier was a hand translation of the function into SMT-LIB plus a replay:

- `ts/page_bug.smt2`: `sat` with `page 11, size 16, total 5`;
- `ts/replay.ts`: runs that model on the real TS, `post BROKEN`;
- `ts/page_fixed.smt2`: `unsat` for the fix.

[INFERENCE] The translation is where errors hide: JavaScript numbers are floats, and the query assumes integers. So
only the `sat` side is evidence, and only after the replay.

**Go: Gobra** is "a prototype verifier for Go programs" on Viper. It needs Java and SBT `[ZC-18]`. It was not run:
this host has no Java.

### 3.5 Writing the contract is the hard part, and LLM-written contracts fail by being too weak

- **nl2postcond** turned natural-language docs into postconditions with LLMs. The generated postconditions "were
  able to catch 64 real-world historical bugs from Defects4J" `[ZC-23]`.
- **Clover** checks code, docstrings and formal annotations against one another. On its textbook-level Dafny set it
  accepts up to 87% of correct instances "while maintaining zero tolerance for adversarial incorrect ones" `[ZC-24]`.
- **AutoVerus** generated Verus proofs for "more than 90%" of 150 tasks `[ZC-25]`.
- **Shefer et al.** test LLMs on Dafny, Nagini and Verus with HumanEval-derived sets. The abstract states no numbers
  `[ZC-26]`.

**SWE-Proof is closest to arbiter's setting:** 500 real SWE-bench Verified issues `[ZC-27]`.

- "Nearly a third of test-passing patches admit counterexamples".
- A correct formal specification lifts Claude Opus 4.8's resolution "from 85% to 95%".
- An agent that writes its own specification "gains nothing over an unaided baseline".
- "Only 56% of those specifications pass our audit".
- "The usual failure is faithfulness, where a specification constrains part of the required behavior and leaves the
  rest free" `[ZC-27]`.

This is the contract-level twin of the state gate's finding: "the specification contract, not the language, governs
fidelity" `[SV-4]`.

[INFERENCE] If arbiter's agents write contracts, two rules follow:

1. Take the contract from a source outside the code under review (docstring, spec, caller). That is already rule 3
   of the proof agent (`agents/P.md`: "Oracle first").
2. Have someone other than the writer check it for weakness, as SJ checks machines.

**Industry use is broad when the specification is cheap.** AWS built "abstractions and eliminated specifications" so
that Zelkova, its SMT-based policy verifier, is usable across AWS. The title's figure is a billion SMT queries a day
`[ZC-22]`.

### 3.6 What a diff-time contract check costs

Measured here (`timings.out`, wall time of the whole command), each on one small function, 2026-12-12, WSL2 x86-64:

| Tool | Bug found | Fix passed | Install |
|---|---|---|---|
| CrossHair 0.0.118 | 0.20 s | 0.22 s | one `uv pip install` |
| deal-solver 0.1.2 | 0.23 s for buggy and fixed together (contract without chains) | `proved!` in the same run | same |
| theoremts 0.11.0 | 0.54 s, both functions together | — | 17 npm packages |
| z3 5.3.3 on a hand translation | 0.03 s | 0.03 s | already in `~/.cache/arbiter` |
| Kani 0.68.0 | 0.46 s warm | 1.11 s | 6 s install plus a 55 s first-run download; playback 48 s |

These are single-function numbers. [INFERENCE] Real functions with loops, containers or I/O will hit the tools'
limits: unwinding bounds for Kani, and "the smallest piece of logic possible" for CrossHair `[ZC-7]`. So the cost is
better described as "seconds per pure function, with skips". It cannot be stated per diff.

## 4. Tools and current practice

Maturity from the GitHub API on 2026-12-12 `[ZC-28]`.

| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
|---|---|---|---|---|
| Z3 | any (via API or SMT-LIB) | SMT solver: sat/unsat/model | 13,099 stars; z3-5.5.0, 2026-12-05; Microsoft Research (arbiter pins 5.3.3) | `[ZC-1]` `[ZC-2]` |
| CrossHair | Python | symbolic execution on Z3; checks asserts, PEP 316, icontract, deal; `diffbehavior`, `cover` | 1,387 stars; v0.0.118, 2026-12-11; one maintainer (pschanely) | `[ZC-6]` `[ZC-7]` |
| hypothesis-crosshair | Python | CrossHair as a Hypothesis backend | 30 stars; no GitHub release (0.0.33 in its changelog) | `[ZC-8]` |
| deal + deal-solver | Python | runtime contracts; experimental z3 prover | deal 927 stars, 4.24.6, 2025-11-30; deal-solver 20 stars, 0.1.2, 2023-09-28 | `[ZC-9]` `[ZC-10]` |
| Nagini | Python | deductive verifier (Viper); needs Java | 318 stars; v1.3.1, 2026-07-06; ETH Zurich | `[ZC-11]` |
| Kani | Rust | model checker (CBMC 6.11.0 in the run here); UB, panics, overflow, contracts (experimental) | 3,874 stars; 0.68.0, 2026-09-16; AWS (model-checking org) | `[ZC-13]` `[ZC-14]` `[ZC-15]` |
| Verus | Rust | deductive verifier with specs and proofs in Rust | 4,134 stars; release 2026-12-07 | `[ZC-17]` |
| Prusti | Rust | deductive verifier (Viper) | 1,852 stars; last release 2023-08-22 | `[ZC-16]` |
| Creusot | Rust | [INFERENCE] deductive verifier (README not read) | 2,015 stars; v0.16.0, 2026-12-02 | `[ZC-28]` |
| Gobra | Go | deductive verifier (Viper), "prototype"; needs Java and SBT | 264 stars; v26.09, 2026-10-13; ETH Zurich | `[ZC-18]` |
| esverify | JavaScript | z3 contracts on a JS subset, replays counterexamples | 127 stars; v0.26.6, 2021-06-14; "Alpha" | `[ZC-19]` |
| theoremts | TypeScript | z3 (WASM) contracts: `requires`/`ensures`/`invariant`, `scan`, `infer` | 9 stars; 0.11.0 on npm, 2026-08-25 | `[ZC-20]` |
| LemmaScript | TypeScript | translates to Dafny or Lean | 238 stars; "Tech Preview" | `[ZC-21]` |
| Dafny | Dafny, compiled to C#, Go, Python, Java, JS | verification-aware language; uses Z3 `[ZC-9]` | 3,699 stars; v4.11.0, 2025-08-25 | `[ZC-12]` |

## 5. SDLC map

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | Acceptance criteria for a pure function are written as a precondition and a postcondition, so review and tests get an oracle that is not the code. SWE-Proof shows a faithful formal spec lifts resolution 85% to 95%, and a self-written one gains nothing `[ZC-27]` | planner and forge spec: an optional "contract" line per function-level criterion (proposed, row 4) | none: `skills/e2e-design/references/techniques.md` names "specified (specs, contracts, state models)" oracles but has no contract step |
| Design review | Check that a contract is not too weak: it leaves no required behaviour free (`[ZC-27]` faithfulness failure; Clover's consistency check `[ZC-24]`) | EGM-style fresh review (T-49, T-50); a contract judge in the style of SJ (proposed with row 1) | `skills/arbiter-review/references/agents/SJ.md` does this for machines only |
| Implement | Contracts as runtime assertions (deal, icontract, Eiffel `require`/`ensure`) `[ZC-5]` `[ZC-9]`; Kani harnesses beside Rust code `[ZC-13]` | rulebook, go/rust engineers; runtime side belongs to T-59 | none |
| Code review | (a) Solver counterexample as evidence for `logic`/`edge` findings: CrossHair (Python), Kani (Rust, when the repo has harnesses), z3 on a hand translation plus replay (TS, Go), always replayed as a concrete call. (b) `crosshair diffbehavior` base vs HEAD for "no behaviour change" claims. (c) Never let a third-party "proved" clear a finding (§3.2) | proof agent P and the "Property testing" rows of its cookbooks (`skills/*-review/references/cookbook.md`), SPEC agent, gate rules in `skills/arbiter-review/references/evidence.md` (proposed rows 1-3) | z3 BMC/k-induction for machines: `arbiter/statecheck.py` `render_smt`, `_bmc`, `_induct`, `_ladder` (T-43); E6 "property test or fuzz counterexample": `docs/methodology.md` §3.4 |
| Test | A counterexample becomes a regression test: Kani concrete playback writes it `[ZC-13]`, and CrossHair `diffbehavior` "finds inputs to test" `[ZC-7]`; hypothesis-crosshair runs existing property tests with a solver `[ZC-8]` | e2e-design, e2e-judge, test-engineer; T-52 property tests | `skills/python-review/references/cookbook.md` lists Hypothesis `@given` as the property-test command; nothing solver-backed |
| Release | n/a: contract checks run before merge; nothing release-specific was found in the sources | A8, forge release step | n/a |
| Operate | Runtime contract checks (deal/icontract assertions) report violations in production; out of scope here and owned by T-59 | runtime traces, metrics, alerts (T-59, T-61) | n/a |

## 6. Relation to the other booked topics

- **T-56 TLA+ / state gate.** This topic shares z3 and the replay rule with it. The state gate checks call orders
  across a class; contracts check one function's input-output. They complement each other: an invariant in a
  `Machine` is a class invariant `[ZC-5]` checked over traces, while a postcondition is checked per call.
- **T-52 property tests.** This is the closest sibling. A property test with random inputs and a contract with
  solver inputs check the same kind of oracle. hypothesis-crosshair joins them `[ZC-8]`. Both land on rung E6.
- **T-53 fuzzing.** Also E6. Fuzzing finds inputs by mutation; a solver finds them by deduction. Both need a replay.
- **T-58 proof assistants (Lean, Rocq).** These are the far end of the same spectrum: Dafny, Verus, Nagini and Gobra
  need proofs or invariants that a human or LLM writes. SWE-Proof uses Lean as one backend `[ZC-27]`.
- **T-59 assertions and invariants in code.** The same contract text can be checked statically (this topic) and at
  runtime (T-59): deal and icontract do both `[ZC-9]` `[ZC-6]`.
- **T-55 mutation testing.** [INFERENCE] A contract kills mutants that change the result outside it. A surviving
  mutant on a function with a contract points at a weak contract. This is unmeasured.
- **T-54 contract tests.** These share the name only: consumer-driven API contracts are not design-by-contract. Keep
  the two words apart in the deck.
- **T-60 deterministic simulation.** Shares the "only deterministic behaviour" limit `[ZC-7]`; there is no direct
  overlap.

## 7. Proposals

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| TBD-1 | Solver counterexample counts as E6 for `logic` and `edge` findings: P may run CrossHair (Python), Kani (Rust, only if `cargo kani` already works for the repo) or z3 on a hand translation (TS, Go); the counterexample must replay as a concrete call (E3 snippet or E4 test) in the sandbox to count | proposed | measured here: 4 contract checkers plus one hand-written z3 query gave 5 counterexamples on one seeded bug, each under 1 s except Kani playback (48 s); the z3 one replayed on the real TS (`ts/replay.out`), the rest checked by hand; `[ZC-6]` and `[ZC-19]` replay their own models; `[ZC-27]`: nearly a third of test-passing patches admit counterexamples (500 issues) | E6 definition in `docs/methodology.md` §3.4, the "Property testing" rows of `skills/*-review/references/cookbook.md`, `agents/P.md`, `crosshair-tool` added to `tools.EPHEMERAL` as a `uv` tool | cheapest experiment: run P with CrossHair allowed on the Python `logic`/`edge` cases in `eval/seeded/py`; count proofs gained over E4 alone and the time added |
| TBD-2 | "No behaviour change" claims on Python diffs get a `crosshair diffbehavior` run, base worktree vs HEAD, for each changed pure function, with the documented precondition as a wrapper; a reported in-domain difference becomes a `spec` candidate for SPEC and the verifiers | proposed | measured here: one false refactor caught in 0.37 s; measured caveat: docstring `pre:` is not applied (`diff_pre.out`); `[ZC-7]` documents the worktree workflow and "no difference does not guarantee equivalence" | A0 claims, `agents/SPEC.md` checklist item 5, `arbiter/pipeline.py` (a step beside the state gate) | cheapest experiment: three seeded refactor cases (one equivalent, two not) in `eval/seeded/py`; check that the step flags exactly the two and adds under 10 s per case |
| TBD-3 | Evidence rule: a contract tool's "proved", "verified" or "no violations" never clears, downgrades or blocks a finding; only replayed counterexamples are evidence | adopted (T-65) | measured here: deal-solver 0.1.2 false proof on a chained comparison (`deal/page.out`, `probe2.out`); theoremts 0.11.0 exit 0 under `--strict` with "contracts are NOT being checked" (`theoremts/tuple.out`); `[ZC-9]` "experimental and always will be" | `skills/arbiter-review/references/evidence.md`, `docs/methodology.md` §3.4 | decided by the measured cases; integrator check: confirm no current gate path reads a "proved" result from outside `statecheck` |
| TBD-4 | Planner and forge may write a function-level acceptance criterion as a precondition and postcondition in the repo's contract style (PEP 316 docstring, `kani::requires/ensures`, or a JSDoc `@pre/@post`), taken from the issue text, never from the code | proposed | `[ZC-27]`: a correct formal spec lifts resolution 85% to 95%; a self-written one gains nothing, and only 56% pass audit; `[ZC-23]`: LLM postconditions caught 64 Defects4J bugs; size: published benchmarks, no arbiter measurement | planner and forge skills (devrem), `skills/e2e-design` obligations | cheapest experiment: one forge issue with a pure-function change; write the contract in the issue, run CrossHair or Kani on the implementation, and record whether it caught anything the tests missed |
| TBD-5 | Contract judge: when P or a planner writes a contract, a fresh agent checks it for weakness (required behaviour left free) against the cited source before its counterexamples count, as SJ does for machines | proposed | `[ZC-27]`: faithfulness is "the usual failure"; `[ZC-24]`: consistency checking rejected all adversarial incorrect instances on CloverBench; `[SV-4]` for the state gate; size: benchmarks only | new brief beside `agents/SJ.md`, or an SJ checklist extension | cheapest experiment: hand 10 contracts (5 deliberately weak) to an SJ-style prompt; measure how many weak ones it names |

## 8. Risks and open questions

- **Translation trust.** Every `unsat` rests on the tool's translation of the language. Two of four checkers passed a
  known bug here (§3.2). Arbiter's own z3 use is safe only because it renders a state model it defined itself and
  replays every `sat`.
- **Side effects.** CrossHair calls the code with arbitrary arguments `[ZC-7]`, so it must run only in the sandbox.
  [INFERENCE] Functions that touch the network or disk must be skipped, which CrossHair's deal support already does
  for marked functions `[ZC-6]`.
- **Domain mistakes.** Solver inputs outside the precondition are noise. `diffbehavior` does not apply docstring
  preconditions (`diff_pre.out`), so an agent must write the domain wrapper. A forgotten wrapper produces findings no
  caller can trigger.
- **Coverage of real code.** deal says its verifier works for "only 1% of your code" `[ZC-9]`. CrossHair is aimed at
  "the smallest piece of logic possible" `[ZC-7]`. No source measures what share of real diff functions these tools
  can analyse. That is the open number for TBD-1.
- **TypeScript and Go have no dependable checker.** theoremts is months old with 9 stars; esverify has had no release
  since 2021; Gobra needs Java. The hand-translation route works but costs an agent's effort per function, and only
  its `sat` side counts.
- **Kani footprint.** Kani installs a nightly toolchain and a bundle under `~/.kani` on first run. Inside arbiter's
  cache this needs `KANI_HOME` or a similar redirect, which was not tested here.
- **Open question for the owner.** Should "no counterexample within budget" ever be shown in a report, for example as
  a note on a verified claim? This file proposes no, to avoid reading it as a proof.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| ZC-1 | Online Z3 Guide: Introduction | Microsoft (z3guide) | 2026 (site) | https://microsoft.github.io/z3guide/docs/logic/intro | full (docs page) |
| ZC-2 | Z3: An Efficient SMT Solver (TACAS 2008, LNCS 4963, pp. 337-340) | L. de Moura, N. Bjørner | 2008 | https://link.springer.com/chapter/10.1007/978-3-540-78800-3_24 | abstract |
| ZC-3 | Symbolic Model Checking without BDDs (TACAS 1999) | A. Biere, A. Cimatti, E. Clarke, Y. Zhu | 1999 | https://link.springer.com/chapter/10.1007/3-540-49059-0_14 | abstract |
| ZC-4 | Checking Safety Properties Using Induction and a SAT-Solver (FMCAD 2000) | M. Sheeran, S. Singh, G. Stålmarck | 2000 | https://link.springer.com/chapter/10.1007/3-540-40922-X_8 | abstract |
| ZC-5 | Design by Contract and Assertions | Eiffel Software (eiffel.org) | page dated 2026-05-05 | https://www.eiffel.org/doc/solutions/Design_by_Contract_and_Assertions | docs page (opening sections) |
| ZC-6 | CrossHair docs: Introduction; Kinds of Contracts; How Does It Work? | P. Schanely (CrossHair) | 2026 (latest) | https://crosshair.readthedocs.io/en/latest/introduction.html, https://crosshair.readthedocs.io/en/latest/kinds_of_contracts.html, https://crosshair.readthedocs.io/en/latest/how_does_it_work.html | docs pages, full |
| ZC-7 | CrossHair docs: The Details: diffbehavior | P. Schanely (CrossHair) | 2026 (latest) | https://crosshair.readthedocs.io/en/latest/diff_behavior.html | docs page, full |
| ZC-8 | hypothesis-crosshair README | P. Schanely | 2026 | https://github.com/pschanely/hypothesis-crosshair | README |
| ZC-9 | deal docs: Formal verification | life4 (deal) | 2025 | https://deal.readthedocs.io/basic/verification.html | docs page, full |
| ZC-10 | deal-solver README | orsinium-labs | 2023 | https://github.com/orsinium-labs/deal-solver | README |
| ZC-11 | Nagini README | ETH Zurich Programming Methodology Group | 2026 | https://github.com/viperproject/nagini | README |
| ZC-12 | Dafny README | dafny-lang | 2026 | https://github.com/dafny-lang/dafny | README |
| ZC-13 | The Kani Rust Verifier: Getting started | model-checking (AWS) | 2026 | https://model-checking.github.io/kani/ | docs page, full |
| ZC-14 | The Kani Rust Verifier: Contracts | model-checking (AWS) | 2026 | https://model-checking.github.io/kani/reference/experimental/contracts.html | docs page, full |
| ZC-15 | Rust standard library verification (verify-rust-std) README | model-checking (AWS), Rust Foundation | 2026 | https://github.com/model-checking/verify-rust-std | README (challenge table) |
| ZC-16 | Prusti README | ETH Zurich (prusti) | 2026 | https://github.com/prusti/prusti | README (first 45 lines) |
| ZC-17 | Verus README | verus-lang | 2026 | https://github.com/verus-lang/verus | README (first 45 lines) |
| ZC-18 | Gobra README | ETH Zurich (viperproject) | 2026 | https://github.com/viperproject/gobra | README (first 45 lines) |
| ZC-19 | esverify README | C. Schuster (UC Santa Cruz) | 2021 (last release) | https://github.com/levjj/esverify | README, full |
| ZC-20 | Theorem (theoremts) README | theoremts | 2026 | https://github.com/theoremts/theorem | README (lines 1-300, "How it works") |
| ZC-21 | LemmaScript | midspiral | 2026 | https://github.com/midspiral/LemmaScript | second-hand (search snippet) |
| ZC-22 | A billion SMT queries a day | N. Rungta (AWS) | 2022 | https://www.amazon.science/publications/a-billion-smt-queries-a-day | abstract (partial, page truncates it) |
| ZC-23 | Can Large Language Models Transform Natural Language Intent into Formal Method Postconditions? (arXiv 2310.01831) | M. Endres, S. Fakhoury, S. Chakraborty, S. K. Lahiri | 2023-10-03 | https://arxiv.org/abs/2310.01831 | abstract |
| ZC-24 | Clover: Closed-Loop Verifiable Code Generation (arXiv 2310.17807) | C. Sun, Y. Sheng, O. Padon, C. Barrett | 2023-10-26 | https://arxiv.org/abs/2310.17807 | abstract |
| ZC-25 | AutoVerus: Automated Proof Generation for Rust Code (arXiv 2409.13082) | C. Yang et al. | 2024-09-19 | https://arxiv.org/abs/2409.13082 | abstract |
| ZC-26 | Can LLMs Enable Verification in Mainstream Programming? (arXiv 2503.14183) | A. Shefer et al. (JetBrains Research) | 2025-03-18 | https://arxiv.org/abs/2503.14183 | abstract |
| ZC-27 | SWE-Proof: Can Language Models Resolve Real-World Issues with Machine-Checked Proofs? (arXiv 2609.21190) | G. Ma et al. | 2026-09-18 | https://arxiv.org/abs/2609.21190 | abstract |
| ZC-28 | GitHub REST API repository and latest-release metadata for the tools in §4; npm registry for theoremts | GitHub, npm | 2026-12-12 | https://api.github.com/repos/{owner}/{repo} | API data |
| SV-4, SV-6 | as listed in `research/research-state-verification.md` | — | — | — | per that file |
