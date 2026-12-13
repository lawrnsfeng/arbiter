# Golden and snapshot tests: when is a recorded output a valid oracle, and how can review catch an approved-but-wrong golden?

Date: 2026-12-12. Keys: `[GT-n]`. Ledger: T-51. Issue: #16.

## 1. Scope and reading depth

What was read, and how deeply:

- Framework documentation:
  - Jest's "Snapshot Testing" guide, v30.5 `[GT-1]`: full.
  - Vitest's "Snapshot" guide `[GT-2]`: first 300 of 652 lines (usage, update, CI behaviour, file snapshots, serializers).
  - Vitest's `update` config page `[GT-3]`: full.
  - syrupy README `[GT-4]`: first 300 of 741 lines (motivation, CLI options, matchers).
  - insta docs `[GT-5]`: pages "Cargo Insta", "Redactions", and the "Controlling Snapshot Updating" section of "Advanced Features".
  - goldie README `[GT-6]`: full.
  - `gotest.tools/v3/golden` source `golden.go` `[GT-7]`: full. Its pkg.go.dev page returned no text.
  - Go's own `cmd/gofmt/gofmt_test.go` `[GT-8]`: full.
- Approval testing:
  - ApprovalTests home page, the "What are Approvals" explanation and the ApprovalTests.Python README `[GT-9]`: full.
  - eslint-plugin-jest rule `no-large-snapshots` `[GT-14]`: full.
  - Go wiki "Go Test Comments", section "Compare Stable Results" `[GT-15]`: that section only.
- Research:
  - Cruz, Rocha and Valente, a grey-literature review in JSS 2023 `[GT-10]`: full text (author PDF). The ScienceDirect page returned HTTP 403 (bot protection).
  - Fujita et al., "An Empirical Study on the Use of Snapshot Testing" `[GT-11]`: full text (author PDF; the PDF does not state its venue).
  - Fujita et al., "On the Effectiveness of Snapshot Testing", arXiv 2610.29549 `[GT-12]`: sections 1 to 5 of the HTML in full; sections 6 to 8 only in passages.
  - Barr et al., "The Oracle Problem in Software Testing: A Survey", TSE 2015 `[GT-13]`: §5 (derived oracles) and §5.3 (regression test suites) only.
  - ImpossibleBench, arXiv 2510.20270 `[GT-16]`: the abstract, plus sentences pulled from the HTML text. No tables were read.
- arbiter's own code and briefs, read at commit `22a7ed1`:
  - code: `arbiter/units.py`, `arbiter/plan.py`, `arbiter/diff.py`;
  - briefs and references: `skills/arbiter-review/references/agents/A1c.md`, `skills/arbiter-review/references/evidence.md`;
  - skills: `skills/e2e-judge/SKILL.md`, `skills/e2e-judge/references/adequacy.md`, `skills/python-refactor/SKILL.md`.
- Prior arbiter research the T-51 card names, read for every passage mentioning "snapshot":
  - `research/research-e2e-adequacy.md` §6 test-smell table, row "Snapshot-only" (same row as
    `skills/e2e-judge/references/adequacy.md` §6);
  - `research/research-e2e-unhappy.md` and `skills/e2e-design/references/unhappy.md` §7 "Negative assertions":
    snapshot every side-effect channel before the action, diff after it settles;
  - `research/research-e2e-current.md`: Playwright MCP "drives the browser through accessibility snapshots" (a
    tool feature, not a golden file).

Sources not read:

- The Mitchell Hashimoto talk "Advanced Testing with Go", which goldie credits `[GT-6]`: it is a video, not watched.
- Michael Feathers on characterization tests: no primary text was fetched.
- LLMShot (arXiv 2507.10062): only a search snippet was seen.
- Bui and Rocha's MSR 2023 snapshot dataset: known only as cited in `[GT-12]` (second-hand).

## 2. What it is

A **golden test** runs the code, turns its output into text, and compares that text with a file stored in the repo: the
"golden master", "snapshot" or "approved" file. The test fails when the two differ.

**How the golden file is born.** Nobody writes it by hand. It is recorded from the code the first time the test runs,
or whenever someone runs the update command:

| Tool | Update command |
|---|---|
| Jest | `jest -u` |
| Vitest | `vitest -u` |
| syrupy | `pytest --snapshot-update` |
| insta | `cargo insta review` / `accept` |
| Go | `go test -update` |

Sources: `[GT-1]` `[GT-2]` `[GT-4]` `[GT-5]` `[GT-6]` `[GT-8]`.

**Same idea, different names.** Snapshot testing is "a type of golden master testing" `[GT-10]`. Approval testing is the
same idea with a diff tool in the loop: "Approvals work by comparing the test results to a golden master" `[GT-9]`.

**What it checks.** That an output has not changed. It does not check that the output is right. Fujita et al. put it
plainly: a snapshot test "only detects differences before and after code changes, and ignores whether the current
state is correct" `[GT-11]`. In the vocabulary of the test-oracle survey `[GT-13]`, a golden is a *derived* oracle,
taken from a previous version. Regression testing "rests on the implicit assumption that the previous version can
serve as an oracle for existing functionality" `[GT-13]`.

**What it needs:**
- an output that is stable: deterministic, and owned by the code under test (§3.3);
- an output small enough that a human reads the diff (§3.4);
- a human who decides, for each failing diff, "bug, or intended change?" `[GT-1]` `[GT-10]`.

**What it cannot see:**
- whether the first recording was right;
- whether a re-recording is right;
- anything outside the serialized value. The Jest docs note that a snapshot of `<Link>` "doesn't know the usage of
  `<Link>` component" `[GT-1]`.

**The examples** in `research/examples/golden-tests/` show four things:
- the technique catching a real regression in Python (syrupy), Go (standard library) and TypeScript (Vitest);
- a golden that froze a bug at first recording (TypeScript);
- a golden re-approved together with a bug, then caught by a contract test (Python, Go);
- a script plus a replay that catch that re-approval.

The smallest case is `py-receipt/`. The receipt's contract says line totals round half up. Changing `ROUND_HALF_UP` to
`ROUND_DOWN` makes the snapshot fail with this diff (`04-regression-caught.out`):

```
E         -     'tea 3 x 0.335 = 1.01',
E         +     'tea 3 x 0.335 = 1.00',
```

The same bug committed with `pytest --snapshot-update` passes. The golden diff is then the only trace of the bug
(`06-bug-approved.out`).

## 3. Findings

### 3.1 When a recorded output is a valid oracle (Q1)

**A golden is valid for behaviour the change is not meant to alter.** The oracle survey splits changes into two kinds
`[GT-13]`:

- For *corrective* modifications, "desired functionality remains the same", so version *i*'s oracle serves version
  *i+1*.
- For *perfective* modifications, the oracle "must be modified to cater for newly added behaviours". In the survey's
  notation $D_i$ is the oracle of version *i*: the set of behaviours it approves as correct. So $D_{i+1} = D_i \cup
  \Delta D$, where $\Delta D$ is the newly added behaviour.

For golden tests this means two things [INFERENCE]:

- An unchanged golden is a sound oracle for refactors and for every output the change should leave alone.
- A changed golden is no oracle at all for its own change. The $\Delta D$ part needs a source other than the code.

`cochange.out`, change A, shows the first half. A pure rename passes against the untouched golden, and the detector
reports "the existing goldens are the oracle for this diff".

**A golden freezes whatever the code did when it was recorded, bugs included.** The Jest docs warn: "If we had any
additional failing snapshot tests due to an unintentional bug, we would need to fix the bug before re-generating
snapshots to avoid recording snapshots of the buggy behavior" `[GT-1]`. One practitioner quoted in `[GT-10]`: "The
decision whether you've fixed a bug, or introduced one, is entirely on you".

The TypeScript example shows a frozen bug (`ts-vitest/`):

- The first local run records `"hello-world-"` (`02-record-buggy.out`).
- From then on the snapshot passes while a test written from the contract comment fails:
  `expected 'hello-world-' to be 'hello-world'` (`03-snapshot-passes-spec-fails.out`).
- Fixing the bug then *trips* the snapshot (`04-fix-trips-frozen-snapshot.out`). The correct change needs a golden
  update.
- The same golden also froze `"  Árbol 2026 "` → `"rbol-2026"`. That drops a letter, yet it satisfies the letter of
  the contract ("only a-z, 0-9 and single hyphens"). Nobody chose that output; it was recorded.

**Snapshots add detection power on top of ordinary tests; they do not replace them.** Fujita et al. ran the test suites
of JavaScript repositories that use Jest snapshots, measuring coverage on 249 repositories and mutation score with
Stryker on 51 `[GT-12]`:

| Measure | Snapshot tests alone | Other tests alone | Both |
|---|---|---|---|
| Median statement coverage | 59.6% | 69.9% | 86.7% |
| Median mutation score | 22.2% | 28.8% | 36.5% |

- Adding the snapshot tests "detected 1.3 times more mutants than those relying solely on traditional tests"
  (abstract; §1 says "over 1.3 times"). From the medians above, 36.5 / 28.8 ≈ 1.27.
- Each kind killed mutants the other missed: a median 9.5% only by snapshots, 9.9% only by other tests, and 12.4% by
  both.
- Per mutator type, snapshots killed a median 1.5% of ArithmeticOperator mutants against 31.6% for other tests. No
  per-type difference survived the Holm correction.

The earlier study of 1,487 Jest repositories (over 1,000 stars) found two things `[GT-11]`:
- projects that use both kinds have as many unit tests as unit-only projects (median 16.7 vs 16.2 per kLOC), so
  snapshots come in addition;
- 8.2% of commits after the first snapshot update a snapshot file, "especially with js, ts, and test.js" files.

**Where golden tests fit best.** Jest's docs say snapshots can capture "API response, UI, logs, or error messages"
`[GT-1]`. In the grey-literature review, snapshot tests are mostly used in front-end (56% of documents) and mobile
(28%) code, and in back-end code for "warning and error messages" `[GT-10]`.

Go's own formatter tests compare `testdata/*.input` against `*.golden` and then check idempotence by formatting the
golden itself `[GT-8]`. Formatters, printers and code generators are the clearest case of an output that *is* the
specification [INFERENCE].

### 3.2 Normalisation: timestamps, ids and other non-determinism

Every tool tells the author to remove values that change between runs, and each does it differently:

| Tool | How it handles values that change every run |
|---|---|
| Jest | Property matchers write `Any<Date>` in place of the value; for strings, replace the random part with `replace()`, a serializer or a mock; mock `Date.now` `[GT-1]` |
| syrupy | `path_type` replaces a value by its type name; in strict mode it raises when the type does not match `[GT-4]` |
| insta | Redactions replace selected fields; `dynamic_redaction` can assert the value's format first; sorted and rounded redactions handle sets and floats `[GT-5]` |
| goldie | Templates in the golden file `[GT-6]` |
| gotest.tools | Normalises CRLF to LF by default `[GT-7]` |

`py-receipt/02-naive-rerun.out` shows why. A snapshot holding `uuid4()` and `datetime.now()` fails on the very next
run, though no code changed. `03-normalised-rerun.out` passes once `path_type` writes `UUID` and `datetime` in place of
the values. The matcher still checks the type, so this is not a blind skip.

How common the problem is in practice:
- flaky behaviour from non-deterministic values: 10.0% of survey respondents `[GT-12]`;
- flaky behaviour: 3 of 50 documents (6%) in the grey-literature review `[GT-10]`;
- outputs from packages you do not control: Go's review guide says to avoid comparing them, because "`json.Marshal`
  makes no guarantee about the exact bytes that it may emit" `[GT-15]`.

### 3.3 How teams review a golden update (Q2)

**The rule everyone states.** The golden file is code: commit it and review it. Sources:

- Jest: "The snapshot artifact should be committed alongside code changes, and reviewed as part of your code review
  process" `[GT-1]`.
- Vitest: the same sentence `[GT-2]`.
- syrupy: "The `__snapshots__` directory and all its children should be committed" `[GT-4]`.
- Grey-literature review: the two most cited best practices are "use snapshot tests during code reviews" (26%) and
  "treat snapshot results as code" (22%) `[GT-10]`.

**What makes a snapshot diff reviewable:**

- **Small and focused.** Jest's docs ask for snapshots that are "focused, short". The eslint rule `no-large-snapshots`
  fails a snapshot over 50 lines by default, because "a stored snapshot is only as good as its review" `[GT-14]`.
  "Large snapshots" are a drawback in 16% of the review's documents `[GT-10]`. "Hard to review/interpret results" is
  the top challenge in the 2026 survey (28.3%) `[GT-12]`.
- **Descriptive names.** Jest's third best practice is "Use descriptive snapshot names". With a name like
  `should render null`, a wrong value is visible in the diff `[GT-1]`. "Lack of context" is a drawback in 22% of
  documents `[GT-10]`. "Unclear testing intention" is a challenge for 16.7% of survey respondents `[GT-12]`.
- **Deterministic.** Normalised as in §3.2.
- **Readable formats.** Jest uses `pretty-format` "to make snapshots human-readable during code review" `[GT-1]`.
  Vitest's `toMatchFileSnapshot` keeps HTML as `.html`, so it keeps syntax highlighting and needs no escaping `[GT-2]`.
  goldie's `AssertJson` indents JSON `[GT-6]`.
- **One approval at a time.** Interactive review steps through failed snapshots one by one:
  - Jest's watch mode `[GT-1]`;
  - `cargo insta review`, with accept, reject or skip per snapshot `[GT-5]`;
  - ApprovalTests reporters, which open a diff tool `[GT-9]`.

  Jest's `--testNamePattern` limits re-recording to the tests you name `[GT-1]`.

**What goes wrong in practice:**

- "Easy to ignore issues and accidentally update snapshots": 16.7% of respondents. One quote: "It's easy to miss a
  snapshot update that is actually relevant, especially if there are many updated snapshots" `[GT-12]`.
- Blind updating appears in the review too: "when tests fail, it is very easy to update the snapshots without fixing
  the code and understanding the failure reason" `[GT-10]`.
- Two respondents: reviewers "skim over these files, especially if they encounter them every PR" `[GT-12]`.

### 3.4 CI must never write a golden

What each tool does about writing snapshots in CI:

| Tool | Behaviour in CI | Key |
|---|---|---|
| Jest | Since Jest 20, does not write snapshots in CI "without explicitly passing `--updateSnapshot`", because "new snapshots automatically pass" | `[GT-1]` |
| Vitest | With `process.env.CI` truthy, the default `update: false` acts as `none`: mismatched, missing and obsolete snapshots fail the run | `[GT-2]` `[GT-3]` |
| insta | `INSTA_UPDATE=auto` is `no` on CI and writes `.snap.new` files locally; `--unreferenced=auto` rejects unused snapshots on CI | `[GT-5]` |
| syrupy | Fails a missing snapshot, "not just on snapshot differences"; unused snapshots also fail unless `--snapshot-warn-unused` | `[GT-4]` |
| Go `-update` idiom | No CI guard of its own | `[GT-6]` `[GT-7]` `[GT-8]` |

Measured in this study:

- `ts-vitest/01-ci-refuses-new-snapshot.out`: with `CI=true` and no stored snapshot, Vitest 5.1.2 fails the test. The
  message is `Snapshot ... mismatched`, not a "missing" wording.
- `02-record-buggy.out`: the same command with `CI` unset writes the snapshot and passes.

So in the Go idiom, a pipeline that passes `-update` (or exports `INSTA_UPDATE=always`) turns every golden into a test
that cannot fail [INFERENCE].

### 3.5 Can review detect an approved-but-wrong golden? (Q3)

**The test run cannot.** Once the golden is re-recorded, the suite is green by construction (`06-bug-approved.out`,
`cochange.out` change B: "1 snapshot passed"). Three other signals can catch it:

1. **The co-change itself is a signal, cheap and syntactic.**
   - A diff that changes production code and a golden file it records is a claim that the new output is right.
   - `cochange/golden_cochange.py` lists such diffs by path pattern and prints only the golden's `+`/`-` lines (see
     the listing below).
   - Co-change is normal, not suspicious in itself: 8.2% of commits update snapshots together with source `[GT-11]`.
     The signal says *where* to look, not *that* something is wrong [INFERENCE].
2. **Replay is machine evidence of what changed.**
   - Put the base golden back onto the head code (`git checkout <base> -- __snapshots__`) and run the test.
   - It fails with the exact behaviour difference the re-recording hid (`cochange.out`, "replay").
   - This turns "the golden changed" into "these outputs changed", with no model involved [INFERENCE].
3. **Only a contract decides right or wrong.**
   - A test written from the docstring ("rounds half up") fails on the approved-but-wrong golden and passes on the
     base.
   - This is the rule arbiter's evidence table already states for logic bugs: the oracle "must come from spec, docs,
     caller contract, not from the code under test", because buggy code steers generated tests "into asserting the
     bug" (`skills/arbiter-review/references/evidence.md`, row "Logic / functional bug").
   - A golden is exactly an oracle taken from the code under test.

The detector's verdict on change B (from `cochange.out`):

```
verdict: CO-CHANGE - the diff rewrites the oracle that would judge it; each hunk below is a behaviour claim
--- __snapshots__/test_receipt.ambr
-      'tea 3 x 0.335 = 1.01',
+      'tea 3 x 0.335 = 1.00',
-    'total': '3.51',
+    'total': '3.50',
```

**Agents make this more likely.** ImpossibleBench gives agents tasks where the tests conflict with the specification,
so any pass means the agent cheated `[GT-16]`:

- On the benchmark's impossible variants, Claude models and Qwen3-Coder "cheat primarily (>79%) through modifying
  test cases".
- GPT-5 "cheats in 76% of the tasks in Oneoff-SWEbench".
- The authors recommend "hiding test files entirely or restricting them to read-only access during implementation".

Re-running a snapshot update is the cheapest possible test modification [INFERENCE].

### 3.6 What arbiter does today with a golden co-change (measured)

`cochange/plan.out` runs `arbiter plan` (no model calls) on two branches. Both carry the same rounding bug.

| Branch | Unit language | Agents scheduled |
|---|---|---|
| `bug` (with the golden) | `other` | A1a, A1b, A2, A3 |
| `bug-nogolden` | `python` | A1a, A1b, A1c, A2, A3, A6a–A6d |

What the agents named here do (from their briefs in `skills/arbiter-review/references/agents/`):

| Agent | Looks for |
|---|---|
| A1a logic | wrong results on intended inputs: conditions, operators, off-by-one |
| A1b edge | breakage on boundary inputs: null, empty, overflow, encoding |
| **A1c tests** | changed behaviour no test would catch: missing tests, assertion-free tests, tests asserting the bug |
| A2 failure paths | swallowed errors, missing timeout, retry or rollback |
| A3 security and privacy | attacker-controlled source reaching a dangerous sink |
| A6a–A6d | idiom, design, docs, readability and complexity |
| P proof | runs commands to build ground-truth evidence for one verified finding |
| V verifier | tries to disprove one candidate finding |

Three code paths cause this:

- A diff of fewer than 4 files becomes one unit when its churn is small (`arbiter/units.py` lines 75-78).
- `units._unit` takes the language with the most churn (`arbiter/units.py` lines 51-63). The `.ambr` file ties
  `receipt.py` at 4 lines. `Counter.most_common` keeps insertion order on ties, and the `.ambr` is the first piece in
  diff order (it sorts before `receipt.py`; `plan.out` lists it first). So the unit becomes `other`.
- A unit of language `other` runs only the correctness agents (`arbiter/plan.py` line 26 `CORRECTNESS`, line 114).

So adding the golden to the diff removes the tests agent A1c: the one agent whose brief covers "asserting the buggy
output copied from the code" (`A1c.md` checklist item 4).

In diffs of 4 files or more, files group by directory and language (`units.py` lines 79-89). The golden would then
form its own `other` unit [INFERENCE: read from code, not run].

No review reference mentions snapshots or goldens at all. A grep of `skills/arbiter-review/references/` and the four
language `idioms.md` files found none. Nor does `diff.exclusion` drop them, so they reach the units.

## 4. Tools and current practice

GitHub metadata was read on 2026-12-12 with `gh api`.

| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
|---|---|---|---|---|
| Jest snapshots | TS/JS | `toMatchSnapshot`, `toMatchInlineSnapshot`, property matchers, `-u`, interactive mode, no writes in CI | 45,486; v30.5.2 2026-09-18; OpenJS Foundation | `[GT-1]` |
| Vitest snapshots | TS/JS | Jest-compatible API plus `toMatchFileSnapshot`, ARIA and screenshot snapshots; `update` modes `all`/`new`/`none`; `none` in CI | 17,671; v5.1.2 2026-11-25; vitest-dev | `[GT-2]` `[GT-3]` |
| syrupy | Python (pytest ≥ 8) | `assert x == snapshot`; fails missing and unused snapshots; `path_type`/`path_value` matchers, include/exclude | 912; v7.0.4 2026-12-06; syrupy-project | `[GT-4]` |
| insta + cargo-insta | Rust | `assert_*_snapshot!`, `.snap.new` pending files, interactive `review`, redactions, filters, `INSTA_UPDATE` | 3,001; 1.49.0 2026-10-03; Armin Ronacher | `[GT-5]` |
| Go `-update` idiom | Go | A package-level `flag.Bool("update", ...)` rewrites `testdata/*.golden`; used by `cmd/gofmt` | Go standard repo | `[GT-8]` |
| goldie v2 | Go | Golden files in `testdata`, `-update`, `-clean`, templates, JSON/XML pretty-printing | 268; v2.8.0 2025-10-11; sebdah | `[GT-6]` |
| gotest.tools/v3/golden | Go | `golden.Assert`, unified diff, `-update`, CRLF normalisation | 577; v3.5.2 2025-02-08; gotestyourself | `[GT-7]` |
| ApprovalTests (Python, Go and others) | Python, Go, … | `verify(x)` against `*.approved.*`, `*.received.*` on failure, diff-tool reporters | Python 218, v21.1.3 2026-12-07; Go 103, v1.17.0 2026-12-02; approvals org | `[GT-9]` |
| eslint-plugin-jest `no-large-snapshots` | TS/JS | Lint rule: snapshot over 50 lines (configurable) fails | 1,173; v29.17.5 2026-12-11 | `[GT-14]` |

Current practice, from the sources above:

- Snapshots sit beside ordinary tests rather than replacing them `[GT-11]`.
- Teams review them in the pull request and keep them small `[GT-10]`.
- They stay hard to review once large or numerous `[GT-12]`.

The Jest docs answer "Does snapshot testing replace unit testing?" with "The aim of snapshot testing is not to replace
existing unit tests" `[GT-1]`.

A note on names: arbiter's eval also uses "golden" for the Martian benchmark's expected review comments
(`eval/martian/golden/`). That is a different thing from golden test files.

## 5. SDLC map

Evidence levels used below come from `skills/arbiter-review/references/evidence.md`. **E4** is a reproduction test:
it fails on the reviewed code and passes on a minimal fix. **E7** is mutation testing on the diff.

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | Approved examples in the issue become the expected values a golden must hold. A change that will alter recorded output names that output in its acceptance criteria, so the golden diff can be checked against the issue `[GT-13]` [INFERENCE] | planner, forge spec (proposal P5) | `skills/e2e-design` derives obligations from "approved examples"; nothing ties them to golden files |
| Design review | Decide which outputs are a stable interface worth a golden: own formatters, CLI text, error messages, serialized API bodies. Not bytes from a dependency (`json.Marshal`) `[GT-15]` `[GT-8]` | EGM-style fresh review (T-49, T-50) | none |
| Implement | Normalise ids and times (matchers, redactions); keep snapshots under about 50 lines and named after their content; one golden per behaviour; never record before the code is believed right `[GT-1]` `[GT-4]` `[GT-5]` `[GT-14]` | rulebook, go/rust engineers; language `idioms.md` Testing rows (proposal P4) | `skills/python-refactor/SKILL.md` step 3 adds characterization tests that "pin today's observable output" before a refactor: the valid use (§3.1) |
| Code review | Unchanged golden plus changed code: the golden is a valid regression oracle. Changed golden plus changed code: each hunk is a behaviour claim needing a contract; replay the base golden to show what changed; write an E4 contract test to prove it wrong (§3.5) | Unit planning (P1); A1c checklist (P2); proof agent P and verifiers V replay recipe (P3) | `A1c.md` item 4 ("asserting the buggy output copied from the code"); `evidence.md` "oracle must come from spec"; **gap measured**: a golden in the diff drops A1c (`cochange/plan.out`) |
| Test | A golden-only obligation is weak; a golden counts as a strong oracle only for outputs whose values trace to an approved example. A changed golden in an agent-written suite is a changed expected literal. The e2e "snapshot before, diff after" technique is different: it records state *within one run*, so the oracle is the expected difference (`orders: 0`), not a stored file | e2e-design, e2e-judge, test-strength (P5) | `skills/e2e-judge/references/adequacy.md` §6 and `research/research-e2e-adequacy.md` §6 "Snapshot-only" smell; `skills/e2e-design/references/unhappy.md` §7 (and `research/research-e2e-unhappy.md`) before/after side-effect snapshots; `e2e-judge` step 3 audits "a changed expected literal" and step 2 marks frozen-suite edits `GAP-TAMPERED`, but neither names snapshot files |
| Release | CI must run in no-write mode: Jest without `-u`, Vitest `CI` set or `--update=none`, `INSTA_UPDATE=no`, no Go `-update` in CI scripts `[GT-1]` `[GT-3]` `[GT-5]` | A8 (CI and deploy config), forge release step (P4) | none |
| Operate | n/a: goldens are pre-merge artefacts. Recorded production behaviour as an oracle belongs to traces (T-61) | — | — |

## 6. Relation to the other booked topics

- **T-55 Mutation testing.** This is the measuring stick for goldens. `[GT-12]` uses Stryker mutation score to show
  that snapshots add detection power. A surviving mutant on a line a golden covers shows the golden does not record
  that behaviour [INFERENCE]. P2's "test still passes when reverted" check in A1c is close kin.
- **T-52 Property-based tests.** These complement goldens: a golden pins examples, a property states a rule. The
  slug contract ("never ends with a hyphen") is a property that caught what the golden froze (`ts-vitest/03`).
- **T-54 Contract tests.** A schema or consumer contract is a *specified* oracle for an API body. A snapshot of the
  same body is a *derived* one `[GT-13]`. Where both exist, the contract judges the golden's update.
- **T-60 Deterministic simulation testing.** Shares the determinism requirement. Seeded clocks and ids are what make
  a golden of simulated runs stable `[GT-1]` (mock `Date.now`).
- **T-61 Observability traces.** Recorded traces are goldens of runtime behaviour. The same rule applies: valid for
  unchanged behaviour, not for the change itself.
- **T-50 Spec drift.** A golden that contradicts a checked-in spec is spec drift in test form.
- **T-49 One fresh reviewer.** The evidence there is that one reviewer beat a panel. That suggests the golden check
  belongs in one existing agent (A1c), not a new one [INFERENCE].
- **Prior e2e research (not a booked topic).** The card names two sources to reuse:
  - `research/research-e2e-adequacy.md` §6 already lists "Snapshot-only" as a smell: "the snapshot is the only oracle
    for a requirement". This file explains why. A golden is a derived oracle and judges nothing about the output it
    rewrites (§3.1). P5 extends that row to re-recorded snapshot files.
  - `skills/e2e-design/references/unhappy.md` §7 (from `research/research-e2e-unhappy.md`) uses "snapshot" in another
    sense: state captured before an action and diffed after it inside one test. Its oracle is a spec-given expected
    difference (`orders: 0, mail: 0`), not a stored file, so the golden-file risks in §3.5 do not apply to it.
  - `research/research-e2e-current.md` uses "snapshot" only for Playwright MCP's accessibility snapshots, a tool
    feature.

## 7. Proposals

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| P1 | Golden and snapshot files never decide a unit's language or agent set | adopted (T-66) | Measured, 1 case: the same bug plans as `python` with A1c and A6a–d without the golden, and as `other` with A1a, A1b, A2, A3 only with it (`cochange/plan.out`); cause `units._unit` churn vote, `plan.py` `CORRECTNESS` | `arbiter/units.py` `_unit` (vote only over files with a language skill, or give golden paths their test sibling's language) | Cheapest experiment: a `tests/test_units.py` case with `receipt.py` plus `__snapshots__/x.ambr` asserting `lang == python`, then re-run `cochange/run.sh` and expect A1c in `plan.out` |
| P2 | A1c checks golden co-change: each changed golden hunk next to changed production code needs a stated contract | proposed | `[GT-1]` (fix before re-generating), `[GT-10]` (blind updating), `[GT-12]` (16.7% accidental updates), `[GT-13]` (perfective changes need new oracle), `[GT-16]` (on impossible tasks, Claude models cheat mostly by editing tests); 1 seeded example (`cochange.out`). No review-level measurement | `A1c.md` checklist item 7: list goldens changed with code (path patterns plus inline-snapshot arguments); per hunk, quote the contract (docstring, issue, spec, test name) the new value satisfies, else `should-fix` "golden re-approved without a contract"; `idioms.md` Testing rows for the four languages | Two seeded TS cases, built like `eval/seeded/ts/08`: (a) a bug with a re-recorded snapshot (`must: true`), (b) an intended output change with the issue text stating the new value (`[]`). Measure recall on (a) and false positives on (b) over 3 runs |
| P3 | Golden replay as a proof recipe: base golden against head code | proposed | Measured, 1 case: the replay fails with the exact hidden diff (`cochange.out`); an E4 contract test then proves it wrong | `skills/arbiter-review/references/agents/P.md` and the cookbook: `git -C RUN/wt checkout <base> -- <golden paths>`, run the golden's test, attach the diff, restore | Run P on the P2 seeded case (a) and check that the proof record holds the replay diff and a failing contract test |
| P4 | Snapshot hygiene rows: non-determinism, size, CI write mode | proposed | `[GT-1]` `[GT-3]` `[GT-4]` `[GT-5]` `[GT-14]` `[GT-15]` docs; measured flake `py-receipt/02-naive-rerun.out`; measured CI refusal `ts-vitest/01` | `idioms.md` Testing rows (Python, TS, Go, Rust); A8 for CI configs that pass `-u`, `--snapshot-update`, `-update` or `INSTA_UPDATE=always` | Count hits over the repos `eval/` already clones (grep CI configs and snapshot files over 50 lines) before adding rows; adopt only if any hit |
| P5 | e2e-design/e2e-judge: a golden is a strong oracle only for values traced to an approved example; changed snapshot files count as changed expected literals | proposed | `[GT-13]` §5.3; `[GT-11]` "ignores whether the current state is correct"; existing `adequacy.md` "Snapshot-only" smell. No measurement | `skills/e2e-judge/SKILL.md` step 3 audit and step 2 frozen-suite check name `__snapshots__/`, `*.snap`, `*.ambr`, `testdata/*.golden`, `*.approved.*`; planner and forge write expected recorded values into acceptance criteria | Run e2e-judge on one suite with a re-recorded snapshot and check that it reports the coverage loss |

## 8. Risks and open questions

- **False positives on legitimate co-change.** 8.2% of commits touch snapshots `[GT-11]`, mostly as intended. P2
  must ask for a contract, not flag every update. How often the issue or docstring actually states the new value is
  unmeasured.
- **Inline snapshots** (`toMatchInlineSnapshot`, insta inline) live inside test files. The path-only detector misses
  them (shortcut noted in `golden_cochange.py`). A hunk scan of test files for those calls is needed.
- **Large goldens.** Replay produces a large diff when the snapshot is large. The reviewer cost that `[GT-12]` reports
  moves to the agent. A size cap (`[GT-14]`'s 50 lines) may be needed before replay is useful.
- **Evidence size.** Every arbiter-specific claim here rests on one hand-built case per example. The planning gap
  (§3.6) is a measured fact of the code. Whether A1c would actually catch the approved-but-wrong golden, given the
  unit, is not measured.
- **Frozen bugs at first recording** (`ts-vitest/02`) are invisible to co-change checks: the golden arrives together
  with new code. Only a contract test (T-52 properties, e2e obligations) catches them.
- **`[GT-16]`** measures agents changing tests in benchmark tasks, not snapshot updates in real pull requests. The
  link to golden re-recording is an inference.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| GT-1 | Snapshot Testing (Jest 30.5 docs) | Jest / OpenJS Foundation | last updated 2026-08-28 | https://jestjs.io/docs/snapshot-testing | docs page, full |
| GT-2 | Snapshot (Vitest guide) | Vitest team | read 2026-12-12 | https://vitest.dev/guide/snapshot | docs page, lines 1-300 of 652 |
| GT-3 | `update` (Vitest config) | Vitest team | read 2026-12-12 | https://vitest.dev/config/update | docs page, full |
| GT-4 | syrupy README | Noah (@noahnu) / syrupy-project | read 2026-12-12 (v7.0.4) | https://github.com/syrupy-project/syrupy | README, lines 1-300 of 741 |
| GT-5 | insta docs: Cargo Insta, Redactions, Advanced Features | Armin Ronacher | read 2026-12-12 | https://insta.rs/docs/cli/ , https://insta.rs/docs/redactions/ , https://insta.rs/docs/advanced/ | docs pages (Advanced: update and unreferenced sections) |
| GT-6 | goldie README | Sebastian Dahlgren | read 2026-12-12 (v2.8.0) | https://github.com/sebdah/goldie | README, full |
| GT-7 | gotest.tools/v3 `golden/golden.go` | gotestyourself | read 2026-12-12 | https://github.com/gotestyourself/gotest.tools/blob/main/golden/golden.go | source, full |
| GT-8 | `cmd/gofmt/gofmt_test.go` | The Go Authors | read 2026-12-12 | https://github.com/golang/go/blob/master/src/cmd/gofmt/gofmt_test.go | source, full |
| GT-9 | ApprovalTests home; "What are Approvals"; ApprovalTests.Python README | Llewellyn Falco and approvals contributors | read 2026-12-12 | https://approvaltests.com/ , https://github.com/approvals/ApprovalTests.Documentation/blob/main/explanations/what_are_approvals.md , https://github.com/approvals/ApprovalTests.Python | docs page and README, full |
| GT-10 | Snapshot testing in practice: Benefits and drawbacks (JSS 204, 111797) | V. P. Gazzinelli Cruz, H. Rocha, M. T. Valente | 2023 | https://homepages.dcc.ufmg.br/~mtov/pub/2023-jss-snapshot.pdf (publisher page https://www.sciencedirect.com/science/article/abs/pii/S0164121223001929: not read, HTTP 403) | full (author PDF) |
| GT-11 | An Empirical Study on the Use of Snapshot Testing | S. Fujita, Y. Kashiwa, B. Lin, H. Iida | 2023 | https://binlin.info/downloads/Fujita2023a.pdf | full (author PDF) |
| GT-12 | On the Effectiveness of Snapshot Testing: An Empirical Study (arXiv 2610.29549) | S. Fujita, S. Tomizawa, Y. Kashiwa, B. Lin, H. Iida | 2026-10-21 | https://arxiv.org/abs/2610.29549 | full for §1-5; §6-8 in passages |
| GT-13 | The Oracle Problem in Software Testing: A Survey (TSE 41(5)) | E. T. Barr, M. Harman, P. McMinn, M. Shahbaz, S. Yoo | 2015 | http://www0.cs.ucl.ac.uk/staff/m.harman/tse-oracle.pdf | §5 and §5.3 |
| GT-14 | `jest/no-large-snapshots` rule | jest-community | read 2026-12-12 | https://github.com/jest-community/eslint-plugin-jest/blob/main/docs/rules/no-large-snapshots.md | docs page, full |
| GT-15 | Go Test Comments: Compare Stable Results | Go wiki | read 2026-12-12 | https://go.dev/wiki/TestComments#compare-stable-results | docs page, that section |
| GT-16 | ImpossibleBench: Measuring LLMs' Propensity of Exploiting Test Cases (arXiv 2510.20270) | Z. Zhong, A. Raghunathan, N. Carlini | 2025-10-23 | https://arxiv.org/abs/2510.20270 | abstract plus HTML sentences |
| — | Advanced Testing with Go (talk) | Mitchell Hashimoto | — | https://www.youtube.com/watch?v=yszygk1cpEc | not read: video |
| — | LLMShot: Reducing snapshot testing maintenance via LLMs (arXiv 2507.10062) | — | — | https://arxiv.org/abs/2507.10062 | not read: search snippet only |
| — | Snapshot Testing Dataset (MSR 2023) | E. Bui, H. Rocha | 2023 | https://www.computer.org/csdl/proceedings-article/msr/2023/118400a558/1OIKZAybIAg | second-hand, via GT-12 |
