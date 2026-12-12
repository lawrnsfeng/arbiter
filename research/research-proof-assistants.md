# Lean and Coq (Rocq) proof assistants: where do machine-checked proofs pay off, and what can a review verify of them?

Date: 2026-12-12. Keys: `[PA-n]`. Ledger: T-58. Issue: #16.

## 1. Scope and reading depth

Read for this file:

- Lean reference manual, "Validating a Lean Proof" `[PA-1]`: full page. Lean tactic reference entries for `sorry` and
  `native_decide` `[PA-2]`: docs page (through Context7). *Theorem Proving in Lean 4*, §1.1 "Computers and Theorem
  Proving" `[PA-3]`: docs page (through Context7).
- Rocq Prover home and "About" pages `[PA-4]`: docs page. Rocq 9.1 reference manual entries for `Admitted`,
  `Print Assumptions` and `rocqchk` `[PA-5]`: docs page (through Context7).
- Cedar: the verification-guided development paper `[PA-6]` and the language paper `[PA-7]`: abstract (arXiv API,
  2026-12-12). The AWS Open Source blog post "Lean Into Verified Software Development" `[PA-8]`: full. The
  `cedar-spec` README `[PA-9]`: README.
- seL4: the Trustworthy Systems "Proof Statistics" page `[PA-10]`: full. seL4 FAQ `[PA-11]`: docs page (lines 1–423
  of 542, through the Verification section). Klein et al., SOSP 2009 `[PA-12]`: **not read**; only a search-result
  snippet was seen, so every seL4 number here comes from `[PA-10]` and `[PA-11]`.
- CompCert "Context and motivations" page `[PA-13]`: docs page. Yang et al., "Finding and Understanding Bugs in C
  Compilers" (PLDI 2011) `[PA-14]`: full text of §1–§3.4 (author preprint).
- LLM provers and benchmarks: AlphaProof (Nature) `[PA-15]`: abstract (PubMed Central). DeepSeek-Prover-V2 `[PA-16]`,
  miniF2F `[PA-17]`, PutnamBench `[PA-18]`, Lean Copilot `[PA-20]`, VERINA `[PA-21]`, CLEVER `[PA-22]`: abstract
  (arXiv API). PutnamBench README and leaderboard data file `results.json` `[PA-19]`: README plus data, read
  2026-12-12.
- Translators from arbiter's languages into proof assistants: Aeneas `[PA-23]` (abstract plus README), hax `[PA-24]`,
  rocq-of-rust `[PA-25]`, goose `[PA-26]` (README each), rocq-of-python `[PA-27]` (GitHub metadata only).
- Lean 4 and Mathlib repositories `[PA-28]`: GitHub metadata only (stars, last release). Mathlib's own documentation
  was not read.
- Tool maturity numbers in §4 are from the GitHub API on 2026-12-12.

Run here (§2, `research/examples/proof-assistants/`): Lean 4.36.0, Rocq 9.1.1, Node 24.19.0, Python 3.14.4.

## 2. What it is

A **proof assistant** is a program that checks mathematical proofs step by step. You write three things in its
language: definitions (a model of your code), a **theorem** (the property you claim, for example "a shipped order is
always paid"), and a **proof** (the argument). A small core called the **kernel** accepts the proof only if every
step follows from the definitions and a fixed set of axioms `[PA-3]`. *Theorem Proving in Lean 4* contrasts this with
automated tools: automated reasoning systems "strive for power and efficiency, often at the expense of guaranteed
soundness", while interactive theorem proving requires "that every claim is supported by a proof in a suitable
axiomatic foundation" `[PA-3]`. Lean and Rocq are the two the topic card names. Rocq is the new name of Coq: "The
Rocq Prover was formerly known as the Coq Proof Assistant" `[PA-4]`.

**Compared with what arbiter already runs:**

| | What it proves | Needs from a person | arbiter today |
|---|---|---|---|
| Model checking (TLA+) | Every reachable state of a *finite* model satisfies the invariant | A model with small finite domains | `statecheck.enumerate_` and everystate (`research-state-verification.md`) |
| SMT (z3) | A formula has no counterexample in a decidable theory. Bounded model checking (BMC) checks every run up to N steps; k-induction proves that k steps that keep the property true are always followed by one more that keeps it true, which covers runs of any length | A formula; no proof | `statecheck.render_smt`, z3 BMC and k-induction (ledger T-43) |
| Proof assistant | The theorem holds for *all* inputs, unbounded, by a kernel-checked argument | The theorem statement *and* the proof (or an AI that writes it) | none |

The gain is "all inputs": no bound, no finite abstraction. The cost is the proof. The kernel checks a proof; it does
not find one. Automation (tactics such as `simp`, `omega`, `decide`) finds the easy steps.

**What it cannot see.** The proof is about the model, not the shipped code, unless a translator connects them (§4).
And the kernel checks that the theorem is proved, not that the theorem is the right one: "Lean can establish that a
statement has been proven, but not whether it is the intended statement" `[PA-1]`.

**Small example** (`research/examples/proof-assistants/01-order-invariant/`). The state gate's `Order` fixture is a
TypeScript class with `paid` and `shipped` and an unguarded `refund()`. `OrderBug.lean` models one method call as a
function `step : Order → Act → Option Order` (`none` means the method threw), defines `Reachable` as "any sequence of
successful calls from the initial state", and tries to prove `ShippedPaid` for every reachable state by induction:
show it holds in the initial state, then show that any one successful call from a state where it holds keeps it
true. A *tactic* is a command such as `simp` or `cases` that does one proof step for you.
Lean 4.36.0 rejects the proof with exactly one open case:

```
OrderBug.lean:33:33: error: unsolved goals
case step.true.true.refund
o : Order
a✝ : Reachable { paid := true, shipped := true }
⊢ False
```

The case name reads as "a `refund` call from the state paid = true, shipped = true". The same file proves the
counterexample `pay → ship → refund` as a theorem; replayed as a `node:test` test, it fails on `order.ts` with
`shipped=true paid=false` and passes on the guarded version. With `refund` guarded, the unchanged proof script is
accepted (`exit 0`) in 0.65 s. Example `04-rocq-order/` repeats this in Rocq 9.1.1: the open goal is
`true = true -> false = true` after the step to `{| paid := false; shipped := true |}`.

## 3. Findings

**A passing build is not a proof; the axiom list is.** Lean warns on `sorry`, but its exit code stays 0; the manual
says to run `#print axioms thm` and accept only `propext`, `Classical.choice` and `Quot.sound`. `sorryAx` marks an
incomplete proof, an axiom with `_native` marks native evaluation, and "any other axiom means that a custom axiom was
declared and used" `[PA-1]`. `native_decide` "adds the entire lean compiler to the trusted part" `[PA-2]`. Rocq is the
same: `Admitted` "can be used to turn an asserted statement into an axiom", and `Print Assumptions` lists the axioms a
theorem relies on `[PA-5]`. Example `03-proof-gate/` measures this on Lean 4.36.0: a `sorry` proof, a proof that
cites a declared `axiom trust_me`, and a proof of a weakened statement all exit 0; only `sorry` prints a warning. A
33-line gate that adds `#print axioms` and checks it against the allowlist fails the first two and passes the
correct proof. In Rocq 9.1.1, the `Admitted` file exits 0 and `Print Assumptions` shows `inv_reachable` as an axiom
(`04-rocq-order/rocq.out`).

**The statement is the trusted part, and no tool checks it.** The gate's fifth file, `Cheat3Vacuous.lean`, adds
`a ≠ .refund` to the `Reachable` rule. The bug is still in the model, but the theorem no longer covers it. The proof
is real, `lean` exits 0, and the axioms are `[propext]`, so the gate passes (`gate.out`). The manual draws this line
itself: honest checks protect against incomplete proofs, but "it matters a lot whether one is dealing with an honest
proof attempt … or a possibly-malicious proof attempt", where malicious "includes un-reviewed AI-generated proofs and
programs" `[PA-1]`. For that case it recommends `lake comparator --paranoid`, which compares a trusted *challenge*
file of statements against the solution and checks proofs with several kernels. Even then, the challenge's statements
"must be correct and trusted" `[PA-1]`. For a reviewer, then, the theorem statements and the definitions they use are
the part to read. The proof body is the part a machine can check.

**Cost per verified line is high, but falling where the model is small.** seL4 (Isabelle/HOL, not Lean or Rocq):
8,700 lines of C plus 600 of assembly, 7,500 lines of C verified, about 200,000 lines of proof script, and "about 25
person years" for design, documentation, implementation and verification. That is roughly 27 lines of proof per line
of C (computed from `[PA-10]`). The team estimates "less than 10 person years" to redo it. Of 160 bugs found in the C
code, 144 were found during the C verification phase `[PA-10]`. Cedar (Lean), measured in lines: Lean models 1,673,
Lean proofs 5,714, Rust production code 24,915. The validator soundness proof is 4,686 lines and "took 18
person-days"; of the whole effort the post says "Over the past 6 months, we built a formal model of Cedar in Lean"
`[PA-8]`. So Cedar proved properties of a model about
one-fifteenth the size of the code, not the code itself.

**Proofs find bugs before and outside the proof itself.** In Cedar, "while carrying out proofs, we found and fixed 4
bugs in Cedar's policy validator, and DRT and PBT helped us find and fix 21 additional bugs" `[PA-6]`. DRT is
differential random testing: the same random inputs go to the model and to the production code, and any difference
in output is a bug in one of them. PBT is property-based testing: random inputs checked against a stated property.
The paper says
these "evade code reviews and unit testing" `[PA-6]`. In seL4, most bugs were found while doing the proof `[PA-10]`.
Example 01 shows the same effect in small: the failing case name *is* the defect.

**Differential random testing connects a proven model to real code.** Cedar was "modeled … in the Lean programming
language", with Lean used "to prove important properties of Cedar's design", and implemented in Rust `[PA-7]`. The
process: write an executable model in Lean and prove properties about it; write production code in Rust; "use
differential random testing (DRT) to check that the production code matches the model"; use property-based tests
for unmodelled parts `[PA-6]`. In practice
they generate "millions of random inputs" nightly, and "a new version of Cedar isn't released unless its model,
proofs, and differential tests are up to date". The Lean model evaluates an input in 5 µs on average against 7 µs for
Rust, and checking all proofs takes 185 s `[PA-8]`. The DRT harness is `cargo fuzz` targets in `cedar-spec`
`[PA-9]`. Example `02-cedar-drt/` does this in miniature for Python: a Lean model of half-open range overlap with a
theorem that it means "some integer lies in both ranges", then 2,000 seeded random cases. The closed-interval version
disagrees on 318 cases; the "obvious" fix still disagrees on 99, all with an empty range such as `[0,0)`; the third
version agrees on all 2,000. The theorem is what settled the empty-range meaning; tests alone would need someone to
decide it.

**A verified core still needs testing at its edges.** Csmith, a random C program generator used for differential
testing, found more than 325 bugs across compilers; "every compiler we tested was found to crash and also to silently
generate wrong code" `[PA-14]`. In CompCert, the Coq-verified compiler, it found wrong-code bugs only in unverified
parts: six in the front end and a PowerPC stack-frame encoding the semantics did not constrain. "The middle-end bugs
we found in all other compilers are absent", after "about six CPU-years" of testing `[PA-14]`. The same paper warns:
"a verified compiler is only as good as its specification", and parsers, libraries and I/O "usually remain in the
trusted computing base" `[PA-14]`. CompCert's own page states the goal as ruling out miscompilation "with
mathematical certainty" for the verified passes `[PA-13]`.

**LLM provers: competition mathematics is close to solved; program proofs are not.** In 2021 miniF2F offered 488
Olympiad-level statements `[PA-17]`. In 2024 PutnamBench reported that existing provers "can only solve a handful" of
its problems `[PA-18]`. AlphaProof solved three of the five non-geometry problems at IMO 2024, "achieved with
multi-day computation" `[PA-15]`. DeepSeek-Prover-V2-671B reached 88.9% on miniF2F-test and 49 of 658 PutnamBench
problems `[PA-16]`. The PutnamBench leaderboard data now lists several Lean entries at 672 of 672. One example is
"NEAR AI (w/ DeepSeek V4)", with a mean cost of $0.17 per problem (added 2026-09-04). Another is "AxProverBase", 365
of 672 with "Claude Opus 4.5 in a minimal agent", average $12.60 `[PA-19]`. These entries are submitted by their
authors. For code, the picture differs. On VERINA (189 Lean tasks), the best model, OpenAI o3, reached 72.6% code
correctness, 52.3% specification soundness and completeness, and "a mere 4.9% proof success rate (based on one trial
per task)" `[PA-21]`. CLEVER (161 problems) reports that all evaluated methods "struggle to achieve full verification"
`[PA-22]`. Both are 2025 papers; newer results were not checked. Lean Copilot, a human-in-the-loop tool, automated
74.2% of proof steps against 40.1% for the `aesop` tactic on *Mathematics in Lean* `[PA-20]`. `[INFERENCE]` Math
statements are fixed by the benchmark; program verification needs the model to write the *specification* too, and
specs are the weak link VERINA measures.

**Reach into arbiter's languages is uneven.** Rust has real translators: Aeneas translates safe Rust (no interior
mutability, no `unsafe`) into a pure functional form for Lean, Coq, F* or HOL4 `[PA-23]`. hax translates "a large
subset of Rust" to Lean (through Aeneas), F* or Rocq `[PA-24]`. rocq-of-rust targets Rocq `[PA-25]`. For Go, goose
converts "a subset of Go" to Rocq for the Perennial framework, used to verify "concurrent storage systems"; the
repository is archived and development "has moved to" `mit-pdos/perennial` `[PA-26]`. For Python, rocq-of-python
describes itself as "WIP, in pause" (48 stars) `[PA-27]`. No TypeScript translator was found. `[INFERENCE]` For Python
and TypeScript, the realistic route is Cedar's: a hand-written model plus DRT, not a proof about the source.

**Toolchain weight.** The Lean 4.36.0 toolchain takes 3.1 GB on disk here (`du -sh`, WSL2). The Rocq 9.1 Docker image
is 1.06 GB by `docker image inspect` and 4.59 GB by `docker images` (`examples/proof-assistants/sizes.out`).
Single-file checks in the examples take under 1 s, without Mathlib. Lean moves fast: 4.36.0 was released
2026-11-16 `[PA-28]`, and the native-evaluation trust machinery changed between 4.28 and 4.35 `[PA-1]`. `[INFERENCE]`
A review gate would need to use each repository's pinned toolchain (`lean-toolchain` file), not one global version.

## 4. Tools and current practice

| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
|---|---|---|---|---|
| Lean 4 | Lean | Proof assistant and programming language; `#print axioms`, `lean4checker`, `lake comparator` | 10,886 stars; v4.36.0 (2026-11-16); Lean FRO / leanprover | `[PA-1]` `[PA-28]` |
| Mathlib | Lean | Community mathematics library | 4,829 stars; tag v4.36.0 (2026-11-16); leanprover-community | `[PA-28]` |
| Rocq (Coq) | Rocq | Proof assistant; `Print Assumptions`, `rocqchk` | 5,709 stars; V9.3.0 (2026-09-19); Inria / rocq-prover | `[PA-4]` `[PA-5]` |
| cedar-spec | Lean, Rust | Lean model of Cedar plus DRT harness (`cargo fuzz`) against the Rust code | 244 stars; pushed 2026-12-11; AWS / cedar-policy | `[PA-9]` |
| Aeneas | Rust → Lean, Coq, F*, HOL4 | Functional translation of safe Rust | 1,443 stars; no GitHub release; AeneasVerif | `[PA-23]` |
| hax | Rust → Lean, F*, Rocq | Translation of a large subset of Rust | 525 stars; cargo-hax-v0.5.0 (2026-11-09); Cryspen (repo now `pereq-dev/hax`) | `[PA-24]` |
| rocq-of-rust | Rust → Rocq | Translation of Rust via THIR | 1,217 stars; no GitHub release; Formal Land | `[PA-25]` |
| goose / Perennial | Go → Rocq | Go subset semantics for verified concurrent storage | 143 stars, archived; moved to mit-pdos/perennial | `[PA-26]` |
| rocq-of-python | Python → Rocq | Translation, "WIP, in pause" | 48 stars; last push 2026-03-29; Formal Land | `[PA-27]` |
| LeanCopilot | Lean | LLM proof-step suggestions inside Lean | 1,358 stars; v4.36.0 (2026-11-16); lean-dojo | `[PA-20]` |

## 5. SDLC map

Terms used in this table and in §7. arbiter's proof agent ranks evidence on a ladder (`docs/methodology.md`, E1–E9).
**E1** is a compiler, linter or measured fact; **E4** a repro test that fails before the fix and passes after; **E6**
a property-test or fuzz counterexample. The **SPEC agent** (`skills/arbiter-review/references/agents/SPEC.md`) checks
each claim and acceptance criterion of a change against the code. The **SJ agent** judges whether a state-gate model
is a faithful abstraction of the code.

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | For a small critical core (authorization, money, a lifecycle contract), state the property as a theorem over an executable model before code is written. This is Cedar's first step `[PA-6]` `[PA-8]`. | planner, forge spec: optional "verified core" section in the issue template (proposed, §7 P4) | none. Nearest: acceptance criteria in `skills/planner`; spec drift ledger row T-50 |
| Design review | Read the theorem statements and the definitions they use, not the proofs. Statements are the trusted part `[PA-1]`; example 03's Cheat 3 shows a real proof of a wrong statement. | EGM-style fresh review (T-49, T-50) of the statement file; arbiter SPEC agent for statement changes in a diff (proposed, §7 P2) | `skills/arbiter-review/references/agents/SJ.md` judges a model's faithfulness to code, for state machines only |
| Implement | For Rust crates with a verified core, Aeneas or hax can translate the code itself `[PA-23]` `[PA-24]`. For Python, TypeScript and Go application code there is no maintained path (§3). | rulebook, go/rust engineers: n/a by default; per-project opt-in only | none |
| Code review | (a) When a diff touches `.lean` or `.v` files: the proof must check, and the axiom list must hold only the standard axioms (no `sorryAx`, custom axioms, `Admitted`) `[PA-1]` `[PA-5]`. This is an E1 "compiler fact". (b) A changed theorem statement or model definition is flagged for a person. (c) When the repo has an executable model, DRT against it is valid proof evidence (E6). | A new deterministic gate beside the state gate, run in `arbiter sandbox` (proposed P1); SPEC agent (P2); proof agent ladder rung E6 (P3) | `arbiter/statecheck.py` proves invariants of *finite* LLM-written models (enumeration, everystate, z3 BMC and k-induction). The proof agent ladder in `docs/methodology.md` (E1–E9) has no proof-assistant rung. |
| Test | DRT: random inputs, model output against code output `[PA-6]` `[PA-9]`; example 02 found two bugs in turn. | e2e-design / test-engineer: DRT as a named technique when a model exists (proposed P3) | `skills/e2e-design/references/techniques.md` §4 (property-based and stateful testing), no model-vs-code differential |
| Release | Cedar ships only when "model, proofs, and differential tests are up to date" `[PA-8]`. seL4's proofs are updated "whenever a pull request is merged into the master branch" `[PA-11]`. | A8, forge release step: check that proof and DRT jobs ran on the release commit (proposed under P1) | none |
| Operate | n/a: proofs are static. What matters at run time are the proof's assumptions, which runtime checks or operations can watch. seL4 assumes "the few lines of in-kernel assembly code are correct, hardware behaves correctly, in-kernel hardware management (TLB and caches) is correct, and boot code is correct", with DMA "off or … trusted" `[PA-11]`. | T-59 (assertions and invariants in code), T-61 (traces) | none |

## 6. Relation to the other booked topics

- **T-56 TLA+**: model checking of finite state machines. It complements this topic. TLA+ finds the counterexample
  automatically when domains are small; a proof assistant covers unbounded domains but needs a proof. In example 01,
  the state gate would find the same `pay → ship → refund` trace with no proof effort (`research-state-verification.md`).
  `[INFERENCE]` A proof assistant adds value to the gate only where z3 k-induction gives up (T-43's "depth-limited
  (incomplete)" outcome).
- **T-57 Z3 and contracts**: overlaps. SMT discharges decidable goals automatically. Lean's `omega` and `decide` do
  the same inside proofs, and `bv_decide` uses native evaluation, which Lean counts as an extra axiom `[PA-1]`. Z3
  contracts are the cheaper first step for Python and TypeScript.
- **T-52 property-based tests** and **T-53 fuzzing**: DRT *is* a property test whose oracle is the proven model.
  Cedar runs it through `cargo fuzz` `[PA-9]` and uses PBT for unmodelled parts `[PA-6]`. Both depend on good
  generators.
- **T-55 mutation testing**: the cheapest way to measure whether a DRT harness can catch a bug is to seed mutants
  into the production code (experiment in P3).
- **T-54 contract tests** and **T-51 golden tests**: an executable model is a stronger oracle than a recorded golden
  output, because a theorem constrains it. `[INFERENCE]`
- **T-59 assertions**: runtime checks can keep a proof's assumptions honest in production.
- **T-50 spec drift**: a checked-in Lean model is a design document that a machine can run; drift shows up as DRT
  disagreement.

## 7. Proposals

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| P1 | Proof-integrity gate: when a diff touches `.lean` or `.v` files, build with the repo's pinned toolchain in the sandbox, then fail on a build error, `sorryAx`, `Admitted`, or any axiom outside `propext`, `Classical.choice`, `Quot.sound` (Rocq: `Print Assumptions` not closed). Recorded as an E1 fact. | proposed | `[PA-1]` `[PA-2]` `[PA-5]`; measured: example 03, 5 Lean files, gate right on 4 of 4 integrity cases, blind to the wrong-statement case by design; Rocq `Admitted` exits 0 (example 04) | new `arbiter/proofcheck.py` beside `statecheck.py`; `tools.EPHEMERAL` entry for elan (cache install, like `tsparse`) | Cheapest experiment: run `gate.py` (generalised to every theorem in a changed file) over the last 50 merged PRs of a public Lean-plus-Rust repo (`cedar-spec`). Count PRs where any theorem gained `sorryAx` or a custom axiom, and the runtime per PR. Adopt if the count is above 0 and median runtime is under the 900 s test budget. |
| P2 | Statement-change rule: a diff that changes a `theorem`/`lemma` statement, or a `def` it depends on, is a spec change. SPEC (or SJ) must show the old and new statement side by side and say whether the property got weaker; it never blocks alone. | proposed | `[PA-1]` ("Lean can establish that a statement has been proven, but not whether it is the intended statement"); measured: example 03 Cheat 3 passes every mechanical check | `skills/arbiter-review/references/agents/SPEC.md` checklist item; statement extraction in the P1 gate | Cheapest experiment: seed 3 weakened-statement cases (like Cheat 3) and 3 harmless proof-only refactors into `eval/seeded`, run SPEC with and without the item, and count correct flags. |
| P3 | Model-vs-code DRT as proof evidence: when a repo has an executable model (Lean `def` with a `main`, or a `cedar-spec`-style harness), the proof agent may run it and cite a disagreement as an E6 counterexample. e2e-design names DRT as a technique when a model exists. | proposed | `[PA-6]` (21 bugs by DRT and PBT in Cedar), `[PA-8]` (millions of inputs nightly, 5 µs per input), `[PA-14]` (differential testing found wrong-code bugs in every compiler tested); measured: example 02, 2,000 cases, 318 and then 99 disagreements, 0 after the fix | `skills/arbiter-review/references/agents/P.md` ladder note; `skills/e2e-design/references/techniques.md` §4 | Cheapest experiment: in a scratch clone of `cedar` plus `cedar-spec`, apply 10 single-line mutants to the Rust authorizer and run the existing DRT target for 10 minutes each. Record how many it kills. |
| P4 | Verified-core option in planning: the planner offers "model + theorem + DRT" for a small, critical core named by the owner (authorization, money, lifecycle contract), never by default. | proposed | `[PA-8]` (Cedar: 1,673 model lines and 5,714 proof lines for 24,915 Rust lines; 18 person-days for the largest proof); `[PA-10]` (seL4: about 25 person-years); anecdotal for devrem: none | `skills/planner` issue template, forge spec step | Cheapest experiment: pick one remedy or remembrance issue with a pure core under 200 lines. Write the Lean model, one theorem and a DRT harness. Record person-hours and bugs found against the forge baseline for a similar issue. |
| P5 | Keep LLM-written Lean proofs of reviewed code out of arbiter's review loop for now; revisit when a program-verification benchmark (VERINA or CLEVER) reports proof success above 50% at one trial. | proposed | `[PA-21]` (o3: 4.9% proof success, 52.3% specification), `[PA-22]`; contrast `[PA-19]` (math statements saturated, self-reported); `[PA-1]` (AI proofs count as "malicious" input) | ledger only; `docs/roadmap.md` trigger | Cheapest experiment: rerun VERINA's proof task with the review model (Sonnet) on 20 tasks at pass@1 and record the success rate and cost. |
| P6 | Lean export for state-gate models that end "depth-limited (incomplete)": render the Machine JSON as Lean (as `render_tla` does for TLA+) and try `decide`/`simp` induction automatically. Build it only if the depth-limited count in the experiment is non-zero. | proposed | `[INFERENCE]`; measured only that a hand-written Lean model of the `Order` machine proves in 0.65 s (example 01) | `arbiter/statecheck.py` beside `render_tla`, `_induct` | Cheapest experiment: count state-gate targets whose outcome was depth-limited across the stored eval runs (`eval/` run directories). Stop if the count is 0. |

## 8. Risks and open questions

- **Wrong statement, right proof.** Every mechanical check passes a proof of the wrong property (example 03). Any
  adoption needs a person, or a judge agent with a contract, to read statements `[PA-1]`.
- **Malicious or careless AI proofs.** The Lean manual counts "un-reviewed AI-generated proofs" as malicious, which
  needs `lake comparator --paranoid` and a sandbox for the build `[PA-1]`. Lean metaprograms "can perform arbitrary
  actions when run" `[PA-1]`, so a P1 gate must build inside `arbiter sandbox` with the network off.
- **Native evaluation.** `native_decide` and `bv_decide` extend the trusted base to the compiler `[PA-2]`. Since Lean
  4.29.0 each such computation adds its own axiom, and the manual says external checkers (`lean4checker`,
  `comparator`) cannot check proofs that depend on the compiler `[PA-1]`. The allowlist in P1 would reject them; a
  project may need a per-repo allowance.
- **Toolchain size and churn.** 3.1 GB for one Lean toolchain here; Lean 4.36.0 shipped 2026-11-16 `[PA-28]`, and the
  native-evaluation rules changed twice between 4.28 and 4.35 `[PA-1]`. `[INFERENCE]` Mathlib-based projects also
  need the Mathlib build cache, and that cost was not measured.
- **The model is not the code.** Without a translator, a proof covers the model; DRT gives evidence, not proof, that
  code and model agree `[PA-6]`. Coverage depends on the generator. Example 02 used uniform small integers; Cedar
  keeps a separate generator crate for schemas, entities, policies and requests `[PA-9]`.
- **Unverified edges.** CompCert's bugs were in unproved parts and in an under-constrained semantics `[PA-14]`. A
  verified core says nothing about parsing, I/O or configuration around it.
- **Open:** how often arbiter's target repos (Python, TypeScript, Go, Rust) contain Lean or Rocq files at all. This
  decides whether P1 is worth building; the P1 experiment answers it for one repo only.
- **Open:** whether PutnamBench saturation `[PA-19]` carries over to program proofs in 2026. VERINA and CLEVER numbers
  are from 2025.
- **Open:** Mathlib, named on the topic card, was not read beyond GitHub metadata. Its relevance to program proofs
  (ready-made lemmas, build cache size, version pinning against the toolchain) is unmeasured here.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| PA-1 | Validating a Lean Proof (Lean Language Reference) | Lean FRO | read 2026-12-12 | https://lean-lang.org/doc/reference/latest/ValidatingProofs/ | full |
| PA-2 | Tactic reference: `sorry`, `native_decide`; Axioms chapter | Lean FRO | read 2026-12-12 | https://lean-lang.org/doc/reference/latest/Tactic-Proofs/Tactic-Reference/ | docs page (Context7) |
| PA-3 | Theorem Proving in Lean 4, §1.1 Computers and Theorem Proving | Avigad, de Moura, Kong, Ullrich | read 2026-12-12 | https://lean-lang.org/theorem_proving_in_lean4/Introduction/ | docs page (Context7) |
| PA-4 | The Rocq Prover: home and About | Rocq team, Inria | read 2026-12-12 | https://rocq-prover.org/about | docs page |
| PA-5 | Rocq 9.1 reference manual: Admitted, Print Assumptions, rocqchk | Rocq team | read 2026-12-12 | https://rocq-prover.org/doc/V9.1.0/refman/proof-engine/vernacular-commands.html | docs page (Context7) |
| PA-6 | How We Built Cedar: A Verification-Guided Approach (arXiv 2407.01688) | Disselkoen et al., AWS | 2024-07-01 | https://arxiv.org/abs/2407.01688 | abstract |
| PA-7 | Cedar: A New Language for Expressive, Fast, Safe, and Analyzable Authorization (arXiv 2403.04651) | Cutler et al., AWS | 2024-03-07 | https://arxiv.org/abs/2403.04651 | abstract |
| PA-8 | Lean Into Verified Software Development | Hietala, Torlak (AWS Open Source Blog) | 2024-04-08 | https://aws.amazon.com/blogs/opensource/lean-into-verified-software-development/ | full |
| PA-9 | cedar-spec README | cedar-policy (AWS) | read 2026-12-12 | https://github.com/cedar-policy/cedar-spec | README |
| PA-10 | seL4 Proof Statistics | Trustworthy Systems, UNSW | read 2026-12-12 | https://trustworthy.systems/projects/OLD/l4.verified/numbers | full |
| PA-11 | seL4 Frequently Asked Questions | seL4 Foundation | read 2026-12-12 | https://sel4.systems/About/FAQ.html | docs page (lines 1–423 of 542) |
| PA-12 | seL4: Formal Verification of an OS Kernel (SOSP 2009) | Klein et al. | 2009 | https://www.sigops.org/s/conferences/sosp/2009/papers/klein-sosp09.pdf | not read: only a search snippet seen; no claim rests on it |
| PA-13 | CompCert: Context and motivations | Leroy et al., Inria | read 2026-12-12 | https://compcert.org/motivations.html | docs page |
| PA-14 | Finding and Understanding Bugs in C Compilers (PLDI 2011) | Yang, Chen, Eide, Regehr | 2011 | https://users.cs.utah.edu/~regehr/papers/pldi11-preprint.pdf | full §1–§3.4 |
| PA-15 | Olympiad-level formal mathematical reasoning with reinforcement learning (Nature 651) | Hubert et al., Google DeepMind | 2025-11 | https://pmc.ncbi.nlm.nih.gov/articles/PMC12999475/ | abstract |
| PA-16 | DeepSeek-Prover-V2 (arXiv 2504.21801) | Ren et al., DeepSeek | 2025-04-30 | https://arxiv.org/abs/2504.21801 | abstract |
| PA-17 | MiniF2F (arXiv 2109.00110) | Zheng, Han, Polu | 2021-08-31 | https://arxiv.org/abs/2109.00110 | abstract |
| PA-18 | PutnamBench (arXiv 2407.11214) | Tsoukalas et al. | 2024-07-15 | https://arxiv.org/abs/2407.11214 | abstract |
| PA-19 | PutnamBench README and leaderboard `results.json` | trishullab | read 2026-12-12 | https://trishullab.github.io/PutnamBench/leaderboard.html | README plus data |
| PA-20 | Lean Copilot (arXiv 2404.12534) | Song, Yang, Anandkumar | 2024-04-18 | https://arxiv.org/abs/2404.12534 | abstract |
| PA-21 | VERINA: Benchmarking Verifiable Code Generation (arXiv 2505.23135) | Ye et al. | 2025-05-29 | https://arxiv.org/abs/2505.23135 | abstract |
| PA-22 | CLEVER: A Curated Benchmark for Formally Verified Code Generation (arXiv 2505.13938) | Thakur et al. | 2025-05-20 | https://arxiv.org/abs/2505.13938 | abstract |
| PA-23 | Aeneas: Rust Verification by Functional Translation (arXiv 2206.07185) and README | Ho, Protzenko | 2022-06-14 | https://github.com/AeneasVerif/aeneas | abstract plus README |
| PA-24 | hax README | Cryspen | read 2026-12-12 | https://github.com/cryspen/hax | README |
| PA-25 | rocq-of-rust README | Formal Land | read 2026-12-12 | https://github.com/formal-land/rocq-of-rust | README |
| PA-26 | goose README | goose-lang (MIT PDOS) | read 2026-12-12 | https://github.com/goose-lang/goose | README |
| PA-27 | rocq-of-python | Formal Land | read 2026-12-12 | https://github.com/formal-land/rocq-of-python | GitHub metadata only |
| PA-28 | lean4 and mathlib4 repositories | leanprover, leanprover-community | read 2026-12-12 | https://github.com/leanprover/lean4 | GitHub metadata only |
