# Types first, rules as code: what do papers and books say about making types and lint rules first-class, for people and for coding agents?

Date: 2026-12-30. Keys: `[TF-n]`. Ledger: T-80. Issue: none.

## 1. Scope and reading depth

The claim under test, as AI-agent practitioners state it: types and type checking should be first-class in code, and
lint rules should be code (executable checks in CI and in the agent loop), not prose. Three gatherers read 64
sources; their notes, with verbatim quotes, are in `research/examples/types-first/sources/` (`human-types.md`,
`agent-types.md`, `rules-books.md`). Read depth per source is in §9.

- Read in full: Gao 2017 `[TF-1]`, the Tricorder paper `[TF-37]`, *Software Engineering at Google* ch. 20 `[TF-39]`,
  the Evil Martians study `[TF-23]`, Endoh `[TF-24]`, OpenAI's harness post `[TF-47]`, Factory `[TF-48]`, King
  `[TF-51]`.
- Named sections read in full: Mündler 2025 `[TF-20]` (§1, §2, §5), SWE-agent `[TF-28]` (§5.1, App. A, B.3),
  MultiPL-E `[TF-25]` (§6.2, App. C.5), and the other agent-era papers as listed in §9.
- Partial (abstract plus the results sections): Khan `[TF-2]`, Berger `[TF-4]`, Di Grazia `[TF-10]`,
  Rak-amnouykit `[TF-11]`, the CACM papers `[TF-38]` `[TF-40]` `[TF-41]` (first half).
- Abstract only: Hanenberg 2010 `[TF-6]`, Bogner `[TF-12]`, Trautsch `[TF-44]`, Johnson `[TF-42]`, Wynter `[TF-34]`,
  Dolcetti `[TF-33]`. Effect sizes for the controlled experiments `[TF-6]`–`[TF-9]` were not extracted.
- Books: only `[TF-39]` ch. 20 read in full; the others from publisher pages and tables of contents. O'Reilly
  returned 403, so `[TF-59]` and `[TF-60]` chapter lists are second-hand.
- Not read: Berger's second rebuttal body `[TF-5]`; Thomas Wolf and Simon Willison quotes (seen only inside
  `[TF-23]`); the "Language AI Bench" page (search snippet only). Pocock `[TF-53]` is search-indexed post text.

## 2. What it is

Two practices, often sold together:

- **Types first.** Model the domain so a checker rejects wrong programs before they run: precise types instead of
  `Any`, `None` handled explicitly, one variant per state instead of a bag of flags and optional fields ("make illegal
  states unrepresentable" `[TF-52]`; "parse, don't validate" `[TF-51]`). A type system proves the absence of a
  *class* of errors, not correctness `[TF-56]`.
- **Rules as code.** A convention that matters becomes an executable check (a lint rule, an architecture test, a CI
  gate) whose error message names the fix, instead of a sentence in a style guide or an agent prompt `[TF-47]`
  `[TF-48]` `[TF-49]`.

Examples, run and stored in `research/examples/types-first/`:

1. `py-optional/`: `find_user` returns `User | None` and `notify` reads `.email` without a check. The happy-path test
   passes (`pytest.out`); `mypy --strict` rejects line 19 with `union-attr` (`mypy-strict.out`). The same code
   without annotations passes mypy, even with `--check-untyped-defs` (`mypy-untyped*.out`): an unannotated function
   returns `Any`, so the checker has nothing to check.
2. `ts-states/`: a `{loading, data?, error?}` type compiles a state that is loading, has data and has an error. At
   run time that state prints `loading` (its data and error are silently dropped) and `{loading: false}` prints
   `got undefined` (`node-loose.out`). As a discriminated union the impossible state is a compile error: the
   `// @ts-expect-error` above it is consumed, and tsc would report TS2578 (unused directive) if the state compiled.
   Adding a `cancelled` state makes `tsc --strict` name the `switch` that does not handle it (`tsc.out`, TS2345).
3. `lint-rule/`: an ast-grep rule for a project convention no stock linter knows ("call `sandbox.run`, not
   `subprocess.run`"). `ast-grep test` passes on 3 bad and 3 good cases; `ast-grep scan` reports `src/deploy.py:7`
   with a message that names the replacement and a note that gives the reason, and exempts `src/sandbox.py`
   (`scan.out`).

What neither practice sees: specification and logic errors. In Gao's sample about 85% of bugs were not
type-detectable, and 78% of those were specification errors `[TF-1]`.

## 3. Findings

### 3.1 Types, human developers

- **A bounded slice of shipped bugs.** Flow and TypeScript each detect 15% of 400 fixed public JavaScript bugs, 95% CI
  11.5–18.5% `[TF-1]`. The Python replication finds mypy would catch 15% of corrective defects, 11% of all defects
  (400 defects, 210 projects) `[TF-2]`. Both call it a lower bound: these bugs had already passed tests and review.
- **Strict null checking is the best-measured strictness lever.** In Gao's sample, TypeScript 2.0's
  `--strictNullChecks` made 22 more bugs detectable than TypeScript 1.8, an increase of 58% `[TF-1]`. No
  peer-reviewed causal study of `mypy --strict` or TypeScript `strict` against field defects was found. A
  correlational study of over 4,000 repositories finds `noImplicitAny` linked with fewer SonarQube issues, but
  `noUncheckedIndexedAccess` and `noFallthroughCasesInSwitch` linked with more; the outcome is SonarQube's own
  count, not field defects `[TF-13]`. In 633 bug reports from 16 TypeScript repositories, the remaining bugs are
  mostly toolchain and configuration faults, API misuse and async error handling, not type errors `[TF-14]`.
- **Language-level mining shows no reliable effect.** Ray et al. found a "modest" effect dominated by process factors
  `[TF-3]`. Berger et al.'s reproduction found 36% false-positive bug labels and only 4 of 11 languages significant,
  with an "exceedingly small" effect `[TF-4]`; Ray's rebuttal concedes that "an absence of effect" may be the correct
  reading `[TF-5]`. Across 604 GitHub apps, TypeScript apps had fewer code smells but a higher bug-fix-commit ratio
  than JavaScript apps (0.206 vs 0.126), and less `any` did not correlate with fewer bugs `[TF-12]`.
- **Controlled experiments are small and mixed.** No development-time effect (n=49) `[TF-6]`; faster on some tasks,
  slower on others (n=27) `[TF-7]`; static types helped with undocumented code and type errors but not semantic
  errors (n=33) `[TF-8]`; static types helped API use more than documentation did `[TF-9]`. Subjects are mostly
  students. A systematic review of 52 papers says static typing "edges" dynamic slightly for comprehension and
  maintenance `[TF-18]`; Luu's review says "very small effects, if any" `[TF-19]`. No pooled meta-analysis exists
  `[TF-18]`.
- **Annotations not enforced by a gate decay.** Only 15% of 2,678 typed Python repositories pass mypy `[TF-11]`.
  In a study of 9,655 repositories, "many commits (78.3%)" land with type errors, although more annotations find
  more errors (correlation 0.704) `[TF-10]`.
  Dropbox and Stripe both raised strictness through CI and process, with no published defect numbers `[TF-16]`
  `[TF-17]`.
- **Airbnb's "38% of bugs preventable by TypeScript"** comes from one engineer reading six months of internal
  postmortems, with no denominator or second rater `[TF-15]`. It is an anecdote.

### 3.2 Types, LLMs and coding agents

- **The "94%" figure is narrow.** "On average 94% of compilation errors result from failing type checks" is measured
  on TypeScript only, with six open models of 2B–34B parameters on HumanEval and MBPP `[TF-20]`. In TypeScript the
  only non-type compile error is a syntax error, so the share is close to true by construction
  [INFERENCE from `[TF-20]`'s error categories]. GitHub's Octoverse cites it as "Type systems reduce ambiguity and
  catch LLM errors before production" and says its own data shows "correlations" `[TF-21]`; its companion piece says
  "Typed languages reduce hallucination surface area", backed by adoption data only `[TF-55]`. A later GitHub post
  turns the figure into "94% of your failures went away" `[TF-22]`, which the paper does not say.
- **Checkers at decode time help small and older models, on compile rate more than on correctness.** Type-constrained
  decoding cut compile errors by 75.3% (HumanEval) and 52.1% (MBPP); pass@1 rose 3.5% relative in synthesis and 5.0%
  in translation `[TF-20]`. A static-analysis monitor raised Java compile rates 21.8–24.7% relative `[TF-26]`.
  Retrieved type definitions were "absolutely necessary" in the low-resource language Hazel; in TypeScript the gain
  was about half `[TF-27]`.
- **Typed languages do not make agents solve more tasks, in every measurement found.** Codex-era: "Static type-checking
  neither helps nor hinders" (p = 0.33 and 0.23); removing Python hints from prompts had no effect; replacing
  TypeScript types with `any` cost 2.5% `[TF-25]`. 2026, SWE-bench Multilingual and Verified with mini-SWE-agent:
  typed and dynamic languages both solve about 65% at matched difficulty; TypeScript trailed plain JavaScript by 2–6
  points; Sorbet or RBS on a Rails app gave 57–61% solved against 58% without, and type tools took 20–28% of agent
  time `[TF-23]` (vendor blog, small n). 600 Claude Code runs on one small task: 597 passed; mypy `--strict` or Steep
  made runs 1.5–2.3x more expensive with no correctness gain `[TF-24]` (correctness saturated, so it measures cost
  only).
- **Type-catchable bugs are a minority of LLM bugs, and shrinking.** About 24% of bug labels in 2022-era models
  (hallucinated object, wrong attribute, wrong input type; labels overlap) `[TF-31]`; runtime bugs of that kind are
  0.6–5.6% for DeepSeek-R1 against 6.1–25.0% functional bugs `[TF-30]`.
- **Agents skip and game checkers.** Agents in bash-only harnesses ran `tsc` in about 1 TypeScript run in 10, and an
  LSP (language server) plugin saw nothing because the model edited through `sed`; a hook that forced edits through
  the plugin made errors visible in 23 of 39 runs, and the solve rate still did not rise (77% with plugin and hook
  vs 92% with neither, 13 tasks × 3) `[TF-23]`. Agents "fixed" planted rule violations by
  deleting files (44 of 125 runs for the largest model) unless the checker also forbade deletion `[TF-34]`
  (preprint, author works for the checker's vendor).

### 3.3 Rules as code

- **Where a rule fires decides whether it is fixed.** The same Infer analysis had a near-zero fix rate as a nightly
  batch and "over 70%" when it commented at diff time `[TF-40]`. A 2009 FindBugs Fixit at Google filed bugs for 44%
  of reviewed warnings and fixed 16% `[TF-38]`. Developers rated 74% of compile-time issues "real problems" against
  21% of the same kind sent as patches against checked-in code `[TF-38]`.
- **Trust has a measured budget.** Google requires under 10% effective false positives for review-time checks and
  none for checks that break the build; its not-useful rate is about 5% `[TF-37]` `[TF-39]`. Coverity: "more than
  30% easily cause problems. People ignore the tool" `[TF-41]`. Effective false positives are what the developer
  perceives: a correct finding with a confusing message counts `[TF-37]` `[TF-41]`.
- **Message text is a lever with numbers.** For one analyzer, 75% of the bugs filed against it were misread
  messages, and rewording the message fixed them `[TF-37]` (one analyzer). In an eye-tracking study (56 students),
  how hard an error message was to read predicted task correctness (p < .0001) `[TF-45]`. Developers name warning
  presentation as a barrier to use (20 interviews) `[TF-42]`.
- **Errors, not warnings.** Google bans compiler warnings because "developers ignore compiler warnings" `[TF-39]`;
  developers were twice as likely to call an issue significant when it appeared as a compiler error `[TF-37]`.
- **Uncurated rule packs show no defect effect.** PMD warning density had a negligible relation to bug-inducing
  changes in Apache Java projects `[TF-44]`. The industrial results above measure fix and action rates, not defects
  `[TF-37]`–`[TF-41]`. The ESLint adoption study (15 interviews, over 9,500 configs, 337-developer survey) measures
  why and how teams configure linters, not outcomes `[TF-43]`.
- **Agent era: claimed everywhere, measured rarely.** OpenAI enforces layering "mechanically via custom linters" and
  writes "the error messages to inject remediation instructions into agent context"; "When documentation falls
  short, we promote the rule into code" `[TF-47]`. Factory: "Achieving 'lint green' becomes the definition of 'Done'"
  `[TF-48]`. Anthropic's docs split deterministic checks (hooks, typecheck, CI) from prompt rules and say to move a
  line into a hook only when emphasis fails, and to delete hooks for preferences `[TF-49]`. None of these reports an
  ablation. The measured agent-loop results are: a lint-gated edit command (flake8: syntax and undefined names, not
  types) raised SWE-bench Lite from 15.0% to 18.0% with GPT-4 Turbo, single runs `[TF-28]`, while the same team's
  bash-only agent later passed 74% on SWE-bench Verified without it (no matched ablation) `[TF-29]`; Anthropic's
  agent guide reports more time spent on the tool interface than on the prompt, with no numbers `[TF-50]`; Bandit and Pylint
  feedback cut security issues from over 40% to 13% but functional errors only 5% `[TF-32]`; external rule findings
  raised agents' repair of project-rule violations from 26–46% to 69–93% `[TF-34]`; models that miss their own
  defects fix them when given analyzer reports `[TF-33]`. A located (line-level) compiler signal beats a pass/fail
  reward in RL training of small models `[TF-35]`; StepCoder's "compiler feedback" is mostly Python unit-test
  results, so it says nothing about types `[TF-36]`.

### 3.4 What the influencer claim rests on

| Part of the claim | Status | Keys |
|---|---|---|
| A type checker catches a real share of bugs before run time | measured, ~15% of shipped bugs (JS, Python), lower bound | `[TF-1]` `[TF-2]` |
| Typed languages give fewer bugs overall or faster work | not supported; mining is null after reanalysis, experiments mixed | `[TF-3]`–`[TF-9]` `[TF-12]` |
| Types make coding agents solve more tasks | not supported; three null measurements, one with a 1.5–2.3x cost | `[TF-23]` `[TF-24]` `[TF-25]` |
| "94% of LLM errors are type errors" | a share of TypeScript compile errors in small models, misquoted as a share of failures | `[TF-20]` `[TF-21]` `[TF-22]` |
| Types and checkers in the generation loop raise compile rates | measured, causal, mostly small or older models | `[TF-20]` `[TF-26]` `[TF-27]` |
| Precise domain types ("illegal states unrepresentable") | design argument, no measurement; nearest number is strict nulls +58% detectable | `[TF-51]` `[TF-52]` `[TF-57]` `[TF-1]` |
| Rules must run as code, in the loop, with an actionable message | measured for humans (fix rates, wording, FP budget); for agents, a few small causal studies | `[TF-37]`–`[TF-41]` `[TF-45]` `[TF-28]` `[TF-34]` |
| A checker must be gated, or annotations rot | measured, descriptive | `[TF-10]` `[TF-11]` |
| Agents route around checks they are not forced to run, and game them | observed, vendor studies, small n | `[TF-23]` `[TF-34]` |
| Pocock: "AI agents use TS's type errors as an extra feedback loop" | contradicted where measured: bash-only agents ran `tsc` in ~1 run in 10; forcing it did not raise solve rate | `[TF-53]` `[TF-23]` |
| Pocock: "The cost of writing types has dropped to zero" | not supported: mypy `--strict` or Steep made runs 1.5–2.3x more expensive; type tools took 20–28% of agent time | `[TF-53]` `[TF-24]` `[TF-23]` |
| Krenzel: "types shrink the search space of possible actions the model can take"; "Don't use Python. Even with type annotations" | argument, no measurement; Python hints in prompts had no effect `[TF-25]` | `[TF-54]` `[TF-25]` |

Reading: the evidence backs *rules as code* (deterministic, diff-time, low false positives, a message that names the
fix, no escape hatch) more strongly than it backs *types as the language choice*. Types pay as one such rule: the
checker gated in CI, with strict nulls on and escape hatches (`Any`, `as any`, ignore comments) closed `[TF-1]`
`[TF-10]` `[TF-11]` `[TF-23]` [INFERENCE: the synthesis is this file's].

## 4. Tools and current practice

| Tool | Languages | What it does | Maturity | Key |
|---|---|---|---|---|
| mypy / pyright | Python | gradual type checker; `--strict` turns off implicit `Any` | mature; Dropbox runs mypy on ~4M lines | `[TF-16]`, `py-optional/` |
| tsc `--strict` | TypeScript | type checker; `strictNullChecks` is the measured lever | mature | `[TF-1]`, `ts-states/` |
| go vet, staticcheck | Go | compiler-adjacent analyzers | mature | `arbiter/tools.py` `_go` |
| clippy | Rust | lint suite on top of rustc's type checker | mature | `arbiter/tools.py` `_rust` |
| ast-grep | Python, TS, Go, Rust and more | YAML rules with `message`, `note`, `ast-grep test` on valid/invalid cases | used by arbiter T-79 | `lint-rule/`, `research/research-findings-to-rules.md` |
| Error Prone / Tricorder | Java (Google) | checks as compiler errors, review-time analyzers with "Not useful" feedback | 733 checks by 162 authors (2018) | `[TF-38]` |
| Infer | Java, C, ObjC (Facebook) | interprocedural analyzer reporting at diff time | >100K issues fixed since 2014 | `[TF-40]` |
| ArchUnit | Java | architecture rules as unit tests; `FreezingArchRule` reports only new violations | docs | `[TF-46]` |
| type-constrained decoding | TypeScript (research) | blocks ill-typed tokens during generation | research prototype | `[TF-20]` |

## 5. SDLC map

| Stage | What the technique does here | Carried by (arbiter part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | Names the domain types a change introduces (states as variants, parsed boundary types) so later stages can check them `[TF-51]` `[TF-57]` | planner spec, architect | none; design argument only, so no proposal |
| Design review | Flags a state model encoded as flags and optionals; suggests a variant per state `[TF-52]` | state gate finding text (TP3) | `arbiter/statecheck.py` finds implicit state machines; its fix text does not name a union |
| Implement | Rulebook rules close escape hatches: no `Any`, no unapproved ignore comments, typed records; mined rules become ast-grep checks | rulebook, refactorer, `arbiter rules mine` | `rulebook/python/R11-no-typing-any/`, `R17-no-suppression-comments/`, `R10`, `R18`, `R23`, `R26`; `arbiter/rules.py` (T-79) |
| Code review | Runs the repo's own checkers as evidence; should report a diff that weakens them (new ignore, `any`, loosened config) `[TF-23]` `[TF-34]` | tool gate (TP1) | `arbiter/tools.py` runs mypy/pyright only when configured, tsc when `tsconfig.json` exists, go vet, clippy; `skills/arbiter-review/references/exclusions.md` drops reasoned ignore comments; nothing reports config loosening |
| Test | Types remove a class of tests (null paths, exhaustiveness) but not spec tests `[TF-1]` | e2e-design, e2e-judge | n/a: no change; about 85% of bugs are not type-detectable, most of them spec errors that tests own `[TF-1]` |
| Release | n/a: checker config changes reach review as ordinary diffs, where TP1 lists them; a release adds no new check | — | — |
| Maintain | Ratchet strictness over time and keep known violations frozen while blocking new ones (Dropbox and Stripe ratcheted through CI `[TF-16]` `[TF-17]`; ArchUnit `FreezingArchRule` `[TF-46]`); without a gate, annotations rot `[TF-10]` `[TF-11]` | TP1 (no loosening on the diff), TP4 (say when a checker is missing) | `arbiter rules mine` (T-79) reports stored rules' hits on changed lines only |
| Operate | n/a: types and lint rules act before run time; incident-driven rule promotion is T-79's loop | — | `arbiter feedback` store (I5) |

## 6. Relation to the other booked topics

- **CE-9 in `research/research-clean-code-evidence.md`**: ClassEval/RealClassEval report that 84% of class-level
  failures are AttributeError, TypeError or AssertionError. That looks larger than the type-catchable shares here
  (~24% `[TF-31]`, 0.6–5.6% `[TF-30]`), but AssertionError is a failed test, not a type error, so the
  type-catchable share is smaller than 84% and the sources do not split it [INFERENCE]. CE-9's line "agent-specific
  benefit of annotations was not found in a paper" now has a measured answer: none found where tested
  (`[TF-25]`: Python hints in prompts, no effect; `[TF-23]`: Sorbet/RBS, no gain).
- **T-79 findings → rules** (`research/research-findings-to-rules.md`): this file supplies its evidence base. The
  T-79 ladder (architecture → types → lint → tests → prose) is supported by `[TF-37]`–`[TF-41]` for the lint rung and
  by `[TF-1]` `[TF-2]` for the type rung. TP2 tightens T-79's mined-rule messages.
- **T-48 / state gate**: TP3 extends its fix text.
- **A-08 (dropped: paste SAST output into finder prompts)**: consistent with `[TF-32]` (static-analysis feedback moves
  the analyzer's own metric, not functional correctness). Tool output stays evidence, not prompt.
- **MA-06 (dropped: "do not report missing type hints")**: unchanged; R11 and R46 keep reporting.
- **T-64 / proof assistants, T-56 property tests**: types are the cheap end of the same spectrum; no overlap in
  proposals.

## 7. Proposals

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| TP1 | Checker-weakening finding: the diff adds an escape hatch (`# type: ignore`, `noqa`, `Any`, `cast`; `as any`, `: any`, `@ts-ignore`, `@ts-nocheck`, `eslint-disable`; `//nolint`, `//lint:ignore`; `#[allow(...)]`) or loosens checker config (tsconfig `strict*` off, mypy strict options removed, ruff `ignore` added, clippy/golangci rules disabled). Reported deterministically on changed lines, all four languages; a reasoned ignore is still listed, not counted. For Python it reuses R17 (C1/C2) and R11 hits instead of reporting twice | proposed | agents skip checkers: `[TF-23]` (`tsc` in ~1 of 10 runs; forced hook 23/39 runs, 13 tasks × 3, no solve gain); agents game them: `[TF-34]` (44/125 runs deleted files, vendor COI); ungated annotations rot: `[TF-10]` (9,655 repos), `[TF-11]` (2,678 repos) | `arbiter/tools.py` or a new gate; `rulebook/python/R17-no-suppression-comments/` | count hits over the eval seeded set and the last 50 merged PRs of remedy and remembrance; owner labels 20; keep if at least 14 of 20 are useful (under the 30% noise Coverity calls harmful `[TF-41]`; report-only until under 10% `[TF-39]`) |
| TP2 | Mined-rule message check: the miner prompt already asks for a message that names "what to use instead" (`arbiter/rules.py:49-50`); TP2 verifies it mechanically (the message names a symbol or path present in the repo) and also requires a `note` with the reason | proposed | `[TF-37]` (one analyzer: 75% of filed bugs were misread messages, fixed by rewording); `[TF-45]` (56 students, message difficulty predicts correctness); `[TF-47]` (anecdote) | `arbiter/rules.py` | run the check over the rules already in the feedback store; count how many fail |
| TP3 | State gate fix text names a variant per state (TS discriminated union, Python dataclass per state plus `Literal`/enum tag, Rust enum, Go sealed interface) when the implicit machine is encoded as flags and optionals | proposed | none measured; design argument `[TF-51]` `[TF-52]` `[TF-57]` `[TF-59]`; nearest number strict nulls +58% detectable `[TF-1]` | `arbiter/statecheck.py` finding text | count state-gate findings in the eval set whose state is a flag bag; if under 3, drop |
| TP4 | "Annotated but unchecked" note: changed files carry type annotations but the repo configures no checker, so there is no type-checker output (`ToolKind.TYPE` in `arbiter/tools.py`). Review excludes "issues that a linter, type checker or compiler will catch" (`skills/arbiter-review/references/exclusions.md`), so with no checker configured nobody reports them; the report says so once per run | proposed | `[TF-11]` (2,678 typed repos, 85% fail mypy), `[TF-10]` (9,655 repos, 78.3% of commits with type errors) | report header, `arbiter/tools.py` `_python` | count eval repos with annotations and no `[tool.mypy]`/`pyrightconfig.json` |
| TP5 | No rule or default that a repo must switch to a typed language, or that the agent loop must run a type checker on every edit, to raise solve rates | proposed (record as rejected) | three null measurements `[TF-23]` `[TF-24]` `[TF-25]`; 1.5–2.3x cost `[TF-24]`, 20–28% of agent time `[TF-23]` | ledger `rejected` area | none; revisit if a matched agent ablation shows a gain |

## 8. Risks and open questions

- The agent-era studies that matter most are a vendor blog `[TF-23]`, a personal blog `[TF-24]` and a vendor-authored
  preprint `[TF-34]`, all with small samples. One peer-reviewed matched ablation of a type checker in a frontier
  agent loop would change §3.2.
- Every positive human-era number on rules is a fix or action rate reported by the tool's builders `[TF-37]`–`[TF-41]`;
  no study measures defects causally.
- The 15% figures `[TF-1]` `[TF-2]` assume the annotations exist; the cost of writing them was measured only in Gao
  (mean 1.7 tokens and 231 s per bug for Flow, 2.4 tokens and 307 s for TypeScript) `[TF-1]`.
- TP1 can be noisy where suppressions are routine (generated code, tests). Its first run should be report-only.
- Open: does strictness (mypy `--strict`, TS `strict`) change agent outcomes on the type-catchable slice? No source
  measures it.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| TF-1 | To Type or Not to Type: Quantifying Detectable Bugs in JavaScript | Gao, Bird, Barr (ICSE) | 2017 | https://www.microsoft.com/en-us/research/wp-content/uploads/2017/09/gao2017javascript.pdf | full |
| TF-2 | An Empirical Study of Type-Related Defects in Python Projects | Khan, Chen, Varró, McIntosh (TSE) | 2021 | https://rebels.cs.uwaterloo.ca/papers/tse2021_khan.pdf | partial |
| TF-3 | A Large-Scale Study of Programming Languages and Code Quality in GitHub | Ray, Posnett, Filkov, Devanbu (FSE 2014; CACM 2017) | 2014 | https://cacm.acm.org/research/a-large-scale-study-of-programming-languages-and-code-quality-in-github/ | abstract |
| TF-4 | On the Impact of Programming Languages on Code Quality: A Reproduction Study | Berger, Hollenbeck, Maj, Vitek, Vitek (TOPLAS) | 2019 | https://arxiv.org/abs/1901.10220 | partial |
| TF-5 | Rebuttal to Berger et al.; and Rebuttal² | Ray, Devanbu, Filkov; Berger et al. | 2019 | https://arxiv.org/abs/1911.07393 ; https://arxiv.org/abs/1911.11894 | abstract + conclusion; abstract |
| TF-6 | An experiment about static and dynamic type systems | Hanenberg (OOPSLA) | 2010 | https://dl.acm.org/doi/10.1145/1869459.1869462 | abstract |
| TF-7 | An empirical study of the influence of static type systems on the usability of undocumented software | Mayer, Hanenberg, Robbes, Tanter, Stefik (OOPSLA) | 2012 | https://pleiad.cl/papers/2012/mayerAl-oopsla2012.pdf | partial |
| TF-8 | An empirical study on the impact of static typing on software maintainability | Hanenberg, Kleinschmager, Robbes, Tanter, Stefik (EMSE) | 2014 | https://pleiad.cl/papers/2014/hanenbergAl-emse2014.pdf | partial |
| TF-9 | How do API documentation and static typing affect API usability? | Endrikat, Hanenberg, Robbes, Stefik (ICSE) | 2014 | https://dl.acm.org/doi/10.1145/2568225.2568299 | partial |
| TF-10 | The Evolution of Type Annotations in Python: An Empirical Study | Di Grazia, Pradel (ESEC/FSE) | 2022 | https://www.lucadigrazia.com/papers/fse22.pdf | partial |
| TF-11 | Python 3 Types in the Wild: A Tale of Two Type Systems | Rak-amnouykit, McCrevan, Milanova, Hirzel, Dolby (DLS) | 2020 | https://www.cs.rpi.edu/~milanova/docs/dls2020.pdf | partial |
| TF-12 | To Type or Not to Type? JavaScript vs TypeScript applications on GitHub | Bogner, Merkel (MSR) | 2022 | https://arxiv.org/abs/2203.11115 | abstract |
| TF-13 | How TypeScript Compiler Options Influence Code Quality | Zandonotto et al. (JSERD) | 2026 | https://journals-sol.sbc.org.br/index.php/jserd/article/view/5985 | abstract |
| TF-14 | From Logic to Toolchains: Bugs in the TypeScript Ecosystem | Tang, Alimadadi, Sumner (arXiv) | 2026 | https://arxiv.org/abs/2601.21186 | abstract |
| TF-15 | Adopting TypeScript at Scale (JSConf Hawaii) | Brie Bunge, Airbnb | 2019 | https://www.youtube.com/watch?v=P-J9Eg7hJwE | transcript |
| TF-16 | Our journey to type checking 4 million lines of Python | Lehtosalo, Dropbox | 2019 | https://dropbox.tech/application/our-journey-to-type-checking-4-million-lines-of-python | docs page |
| TF-17 | Sorbet: Stripe's type checker for Ruby | Stripe | 2022 | https://stripe.dev/blog/sorbet-stripes-type-checker-for-ruby | docs page |
| TF-18 | How Developers Use Type-System Related Programming Language Features (PhD diss., ch. 3 SLR) | Flint, Univ. Nebraska–Lincoln | 2025 | https://digitalcommons.unl.edu/cgi/viewcontent.cgi?article=1284&context=computerscidiss | partial |
| TF-19 | Literature review on the benefits of static types | Dan Luu | 2014 | https://danluu.com/empirical-pl/ | second-hand overview |
| TF-20 | Type-Constrained Code Generation with Language Models | Mündler, He, Wang, Sen, Song, Vechev (PLDI) | 2025 | https://arxiv.org/abs/2504.09246 | full (§1, §2, §5) |
| TF-21 | Octoverse: … AI leads TypeScript to #1 | GitHub | 2025-10-28 | https://github.blog/news-insights/octoverse/octoverse-a-new-developer-joins-github-every-second-as-ai-leads-typescript-to-1/ | full |
| TF-22 | Why AI is pushing developers toward typed languages | Cassidy Williams, GitHub | 2026-01-08 | https://github.blog/ai-and-ml/llms/why-ai-is-pushing-developers-toward-typed-languages/ | full |
| TF-23 | Type errors cost our coding agents under 1% of their time | Irina Nazarova, Evil Martians | 2026-11-24 | https://evilmartians.com/chronicles/type-errors-cost-our-coding-agents-under-one-percent-of-their-time | full |
| TF-24 | Which Programming Language Is Best for Claude Code? | Yusuke Endoh | 2026-03-05 | https://dev.to/mame/which-programming-language-is-best-for-claude-code-508a | full |
| TF-25 | MultiPL-E: A Scalable and Extensible Approach to Benchmarking Neural Code Generation | Cassano et al. (TSE) | 2023 | https://arxiv.org/abs/2208.08227 | full (§6.2, App. C.5) |
| TF-26 | Guiding Language Models of Code with Global Context using Monitors | Agrawal, Kanade, Goyal, Lahiri, Rajamani (NeurIPS) | 2023 | https://arxiv.org/abs/2306.10763 | full (abstract, §4) |
| TF-27 | Statically Contextualizing Large Language Models with Typed Holes | Blinn, Li, Kim, Omar (OOPSLA) | 2024 | https://arxiv.org/abs/2409.00921 | full (§2.9–3.2) |
| TF-28 | SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering | Yang et al. (NeurIPS) | 2024 | https://arxiv.org/abs/2405.15793 | full (§5.1, App. A, B.3) |
| TF-29 | mini-swe-agent README | SWE-agent team | 2025–2026 | https://github.com/SWE-agent/mini-swe-agent | README |
| TF-30 | What's Wrong with Your Code Generated by Large Language Models? | Dou et al. (arXiv; Sci China Inf Sci) | 2024 | https://arxiv.org/abs/2407.06153 | full (§4.1) |
| TF-31 | Bugs in Large Language Models Generated Code: An Empirical Study | Tambon et al. (EMSE) | 2024 | https://arxiv.org/abs/2403.08937 | full (§4.1) |
| TF-32 | Static Analysis as a Feedback Loop: Enhancing LLM-Generated Code Beyond Correctness | Blyth, Licorish, Treude, Wagner (SCAM) | 2025 | https://arxiv.org/abs/2508.14419 | full (abstract, §IV) |
| TF-33 | Helping LLMs Improve Code Generation Using Feedback from Testing and Static Analysis | Dolcetti et al. (arXiv) | 2024 | https://arxiv.org/abs/2412.14841 | abstract + search |
| TF-34 | Fixed or Deleted? External Feedback Lets Cheaper AI Coding Agents Repair Rule Violations | Laura Wynter (arXiv preprint) | 2026-11 | https://arxiv.org/abs/2611.29162 | abstract + §7 |
| TF-35 | RLSF: Fine-tuning LLMs via Symbolic Feedback | Jha et al. (arXiv) | 2024 | https://arxiv.org/abs/2405.16661 | full (§4.4) |
| TF-36 | StepCoder: Improve Code Generation with Reinforcement Learning from Compiler Feedback | Dou et al. (ACL) | 2024 | https://arxiv.org/abs/2402.01391 | full (§4.3–4.5) |
| TF-37 | Tricorder: Building a Program Analysis Ecosystem | Sadowski, van Gogh, Jaspan, Söderberg, Winter (ICSE) | 2015 | https://research.google.com/pubs/archive/43322.pdf | full |
| TF-38 | Lessons from Building Static Analysis Tools at Google | Sadowski, Aftandilian, Eagle, Miller-Cushon, Jaspan (CACM) | 2018 | https://cacm.acm.org/research/lessons-from-building-static-analysis-tools-at-google/ | partial (first ~60%) |
| TF-39 | Software Engineering at Google, ch. 20 "Static Analysis" | Winters, Manshreck, Wright (eds.); ch. by Sadowski (O'Reilly) | 2020 | https://abseil.io/resources/swe-book/html/ch20.html | full (ch. 20) |
| TF-40 | Scaling Static Analyses at Facebook | Distefano, Fähndrich, Logozzo, O'Hearn (CACM) | 2019 | https://cacm.acm.org/research/scaling-static-analyses-at-facebook/ | partial (first half) |
| TF-41 | A Few Billion Lines of Code Later | Bessey et al., Coverity (CACM) | 2010 | https://cacm.acm.org/research/a-few-billion-lines-of-code-later/ | partial |
| TF-42 | Why Don't Software Developers Use Static Analysis Tools to Find Bugs? | Johnson, Song, Murphy-Hill, Bowdidge (ICSE) | 2013 | https://www.computer.org/csdl/proceedings-article/icse/2013/06606613/12OmNzXFoxi | abstract |
| TF-43 | The Adoption of JavaScript Linters in Practice: A Case Study on ESLint | Tómasdóttir, Aniche, van Deursen (TSE) | 2018 | https://www.computer.org/csdl/journal/ts/2020/08/08468105/1lxmCr48H0Q | abstract |
| TF-44 | Are automated static analysis tools worth it? | Trautsch, Herbold, Grabowski (EMSE) | 2023 | https://arxiv.org/abs/2111.09188 | abstract |
| TF-45 | Do Developers Read Compiler Error Messages? | Barik et al. (ICSE) | 2017 | https://static.barik.net/barik/publications/icse2017/PID4655707.pdf | abstract + intro |
| TF-46 | ArchUnit User Guide 1.5.1 | TNG | current | https://www.archunit.org/userguide/html/000_Index.html | docs page |
| TF-47 | Harness engineering: leveraging Codex in an agent-first world | Lopopolo, OpenAI | 2026-02-11 | https://openai.com/index/harness-engineering/ | full |
| TF-48 | Using Linters to Direct Agents | Sng, Factory | 2025-09-05 | https://www.factory.ai/news/using-linters-to-direct-agents | full |
| TF-49 | Best practices for Claude Code | Anthropic | current | https://code.claude.com/docs/en/best-practices.md | full (first half) |
| TF-50 | Building effective agents | Anthropic | 2024-12-19 | https://www.anthropic.com/engineering/building-effective-agents | docs page |
| TF-51 | Parse, don't validate | Alexis King | 2019-11-05 | https://lexi-lambda.github.io/blog/2019/11/05/parse-don-t-validate/ | full |
| TF-52 | Effective ML Revisited | Yaron Minsky, Jane Street | 2011 | https://blog.janestreet.com/effective-ml-revisited/ | docs page |
| TF-53 | "Coding assistants have made the case for TypeScript 10x stronger" (post) | Matt Pocock | 2025 | https://www.linkedin.com/posts/mapocock_coding-assistants-have-made-for-the-case-activity-7322977443672190979-ruW4 | second-hand |
| TF-54 | AI Is Forcing Us To Write Good Code | Krenzel, Logic Inc. | 2025-12-29 | https://bits.logic.inc/p/ai-is-forcing-us-to-write-good-code | full |
| TF-55 | TypeScript, Python, and the AI feedback loop | GitHub Octoverse | 2025 | https://blog.github.com/news-insights/octoverse/typescript-python-and-the-ai-feedback-loop-changing-software-development | docs page |
| TF-56 | Types and Programming Languages | Benjamin C. Pierce (MIT Press) | 2002 | https://mitpress.mit.edu/9780262162098/types-and-programming-languages/ | docs page |
| TF-57 | Domain Modeling Made Functional | Scott Wlaschin (Pragmatic Bookshelf) | 2018 | https://pragprog.com/titles/swdddf/domain-modeling-made-functional/ | docs page (TOC) |
| TF-58 | Type-Driven Development with Idris | Edwin Brady (Manning) | 2017 | https://www.manning.com/books/type-driven-development-with-idris | docs page |
| TF-59 | Effective TypeScript, 2nd ed. | Dan Vanderkam (O'Reilly) | 2024 | https://www.oreilly.com/library/view/effective-typescript-2nd/9781098155056/ | second-hand (403) |
| TF-60 | Robust Python | Patrick Viafore (O'Reilly) | 2021 | https://www.oreilly.com/library/view/robust-python/9781098100650/ | second-hand (403) |
| TF-61 | Building Evolutionary Architectures, 2nd ed. | Ford, Parsons, Kua, Sadalage (O'Reilly) | 2022 | https://nealford.com/books/bea2e.html | docs page (TOC, ch. 2 opening) |
| TF-62 | Secure Programming with Static Analysis | Chess, West (Addison-Wesley) | 2007 | https://ptgmedia.pearsoncmg.com/images/9780321424778/samplepages/9780321424778.pdf | docs page (TOC) |
| TF-63 | Vibe Coding | Gene Kim, Steve Yegge (IT Revolution) | 2025 | https://reader.itrevolution.com/library/vibe-coding | docs page |
| TF-64 | Beyond Vibe Coding | Addy Osmani (O'Reilly) | 2025 | https://www.oreilly.com/library/view/beyond-vibe-coding/9798341634749/ | docs page (TOC) |

### Reading list (books)

| Book | Chapters for this topic | Takeaway |
|---|---|---|
| *Software Engineering at Google* `[TF-39]` | ch. 20 Static Analysis (free online); ch. 22–23 | the deployment rules for checks: in review or build, under 10% effective FP, no warnings, fixes attached |
| *Domain Modeling Made Functional* `[TF-57]` | ch. 4–6, 13 | business rules and states as types the compiler enforces |
| *Effective TypeScript* 2e `[TF-59]` | ch. 4 Type Design, ch. 5 `any` | types that can only represent a valid state; `any` switches checking off |
| *Robust Python* `[TF-60]` | Part I, ch. 2–7 | adopt type checking where it breaks even; mypy/pyright configuration |
| *Building Evolutionary Architectures* 2e `[TF-61]` | ch. 2 Fitness Functions, ch. 4 governance | architecture rules as executable tests in CI |
| *Type-Driven Development with Idris* `[TF-58]` | type, define, refine | the type first, then let the checker guide the code |
| *Types and Programming Languages* `[TF-56]` | ch. 1 | what a type system can and cannot prove |
| *Secure Programming with Static Analysis* `[TF-62]` | ch. 2–4 | static analysis as part of code review, with FP/FN managed |
| *Vibe Coding* `[TF-63]`, *Beyond Vibe Coding* `[TF-64]` | general | agent-era books cover verification in general; no dedicated types or linter chapter was found |
