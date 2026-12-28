# UI property fuzzing (Bombadil): what does random UI exploration against properties find that a scripted e2e suite misses, and where does arbiter carry it?

Date: 2026-12-28. Keys: `[UF-n]`. Ledger: T-77. Issue: none.

## 1. Scope and reading depth

- Bombadil, read at the primary source:
  - the Bombadil manual, browser edition, v0.9.0 `[UF-1]`: docs page (plain-text build). Read in full from the
    introduction through "Workflows" (specification language, examples, reproducing, shrinking, inspecting), the
    chrome-headless-shell note, the CLI exit-code table, and the TypeScript reference for browser actions and defaults.
    The per-option CLI reference was read through `cli-help.out` `[UF-10]` instead.
  - the three agent guides, printed by `bombadil skill show`, `skill show writing-specifications` and
    `skill show investigating-failures` from the 0.9.0 binary `[UF-3]` `[UF-4]` `[UF-5]`: full. The repository holds
    them as `.agents/skills/{fuzzing-with-bombadil,writing-bombadil-specifications,investigating-bombadil-failures}`
    (directory listing checked with `gh api` `[UF-9]`); the repository files themselves were not diffed against the
    printed guides.
  - the default spec source at tag v0.9.0 `[UF-6]`: `browser/defaults/actions.ts` lines 385-430 (the `inputs`
    generator), `terminal/defaults.ts`, `terminal/defaults/actions.ts`, `terminal/defaults/properties.ts`: full.
  - `bombadil-action` README `[UF-7]`: README, first 80 lines (quick start, drivers, inputs).
  - CLI help of the 0.9.0 binary `[UF-10]`: full, saved in `research/examples/ui-fuzzing/cli-help.out`.
- The interview "Software factories ... with Lauren Tan" `[UF-8]`: the chapter from 32:24 to about 39:25, from
  YouTube's auto-generated captions (no timestamps in the caption text; the chapter was located by keyword).
- Repository and release metadata `[UF-9]`: GitHub API on 2026-12-28.
- Not read: the terminal edition of the manual (fetched, 1,425 lines, not read; terminal facts here come from `[UF-6]`,
  `[UF-3]` and the runs); the `bombadil-action` README after line 80; Antithesis' own docs on running Bombadil inside
  Antithesis.
- Inside arbiter: `research/research-fuzzing.md` (T-53), `research/research-property-tests.md` (T-52),
  `skills/e2e-design/references/techniques.md` §2.10 and §4, `arbiter/sandbox.py` (`bwrap_argv`).

## 2. What it is

Bombadil is "property-based testing for user interfaces" `[UF-1]`. You do not script steps. You export **properties**
(conditions over time, written with `always`, `eventually`, `next` and `now` over values the spec **extracts** from each
captured state) and **action generators** (weighted trees of clicks, typing, key presses, back, forward, reload,
scroll). Bombadil then loops: extract the state, check every property, pick a random action, perform it, wait for the
next event `[UF-1]`. A violation names the exported property that failed and the state where it failed.

It has two stable drivers: `browser` (Chrome or Chromium over the DevTools protocol) and `terminal` (a program in a
pseudo-terminal) `[UF-10]`. A WebDriver BiDi driver and an "external" driver are marked experimental `[UF-10]`.

What it needs: a running app it can reach, a spec module (or none: the defaults run), a time limit `[UF-1]` `[UF-10]`.
Setup used here: the release binary `bombadil-x86_64-linux` v0.9.0 `[UF-1]` and a Chromium; Bombadil does not download
one, and the `CHROME` environment variable points at it `[UF-1]` (without it: `Error: failed to locate chromium/chrome
executable`, exit 1, `chrome-missing.out`). What it cannot see: anything no property checks. The browser defaults catch uncaught exceptions, unhandled rejections, console errors and
HTTP 4xx/5xx `[UF-1]`; a wrong number on screen is invisible until a spec property pins it `[UF-4]`.

Example, `research/examples/ui-fuzzing/`: a static page with two planted bugs (README there). The scripted Playwright
happy path passes (`playwright.out`); the default spec finds the crash (Bug A) and the custom one-property spec
`spec.ts` also finds the count mismatch (Bug B).

## 3. Findings

**Q1. What each approach finds.**

- The scripted happy-path Playwright test passed over both bugs: `1 passed` (`playwright.out`). It follows the in-app
  Back link and never presses Escape after three increments, which is what a requirement-driven script does
  `[INFERENCE]`.
- The default spec found Bug A (an uncaught `TypeError`) in 3 of 3 two-minute runs, first at 1.98 s, 41.3 s and
  12.4 s (`summary.out`). It never found Bug B: no default property reads the badge. Defaults catch
  crash-class bugs only `[UF-1]` `[UF-4]`.
- Adding one property, "the badge equals the number of rows" (`spec.ts`: one `extract`, one `always`), found Bug B in
  3 of 3 runs, first at 7.62 s, 1.30 s and 0.21 s (`summary.out`). In `excerpts.out` (custom-3.out) the first 8 actions contain
  the planted path: open the Apple detail, "Going back", then (after a `-`, a `+` and some typing) Delete, then
  `badge: 1, rows: 2`; `excerpts.out` (custom-1.out) reached it by "Going back" then "Going forward". The browser `back`
  and `forward` actions are default generators `[UF-1]`, so the fuzzer used the browser's history buttons, which the
  script never did.
- The terminal driver found the planted astral-plane crash in `cli.py` in 3 of 3 runs at 1.15-1.19 s, through the
  default `exitSuccess` property and the default typing generator, whose charset includes the astral blocks
  U+1F300-U+1F43F and U+1F600-U+1F64F `[UF-6]` (`summary.out`; `excerpts.out` (term-1.out) typed "🌊", U+1F30A).
- Agent fuzzing (an agent clicking through the app with computer use) was not measured here. The interview describes
  it as the "minimalist" form and calls Bombadil "way more effective than you or even your agent ... fuzzing the app"
  because its runner clicks and types "really, really fast" `[UF-8]`. That is a practitioner claim, not a measurement.
  The throughput seen here was 4,372-5,252 logged actions per two-minute browser run (`summary.out`; the count is
  timestamped lines in the output).
- The writing guide's rule matters for arbiter: "Pin values in both directions". A property that checks only that no
  error appears "fails only when the UI breaks visibly" `[UF-4]`. That is the difference between the default and custom
  rows above.

**Q2. Reproducibility.**

- There is no seed flag in 0.9.0. `cli-help.out` lists none for `browser test`, `terminal test`, `fuzz` or `shrink`
  `[UF-10]`. Reproduction is by trace: `--reproduce <TRACE_FILE>` replays the recorded actions in order; it is
  "best-effort", "fails on divergence", and needs the same options as the original run `[UF-1]` `[UF-5]` `[UF-10]`.
- Measured: a run with `--exit-on-violation` stopped after 341 actions at 7.97 s (`summary.out`). Replaying its trace hit
  the same violation 3 of 3 times at 7.69-8.45 s (`summary.out`).
- Shrinking exists as an experimental command, `bombadil browser shrink` (and `terminal shrink`) `[UF-1]` `[UF-5]`.
  Measured: 341 → 5 actions in 60 runs and 94 s, "Reproduced: 2/2" (`shrink.out`). The 5 actions are exactly the planted
  Bug A path: `+` three times, click the Label field, Escape (`shrunk-trace.out`).
- The shrunk trace replays cleanly against the fixed page with exit 0 and no divergence (`replay-fixed.out`). Rewritten
  as a 10-line Playwright test, it fails on the bug and passes on the fix (`replay-pw-buggy.out`, `replay-pw-fixed.out`).
  The investigating guide forbids the opposite direction: do not write a Bombadil spec that scripts the failing steps,
  because "it tests your reading of the trace, not the failure" `[UF-5]`. A scripted regression test after a confirmed
  replay is a different artefact `[INFERENCE]`.
- Reporting: exit 0 means completed (including the time limit), 1 another error, 2 property violations `[UF-1]`. The
  fuzzing guide says terminal `test` "exits with 1 for both violations and errors" `[UF-3]`; the 0.9.0 terminal runs
  here exited 2 on a violation (`summary.out`). Read the output, not only the code. Each violation prints the property,
  the formula, the extracted values and the action log; the run ends with the `inspect` and `--reproduce` commands
  (`excerpts.out` (eov.out)). `bombadil trace` lists states with their actions and violations; `--json` gives one object per
  state `[UF-1]` `[UF-10]`.

**Q3. Cost and flake sources.**

- Time to first violation, two-minute runs: Bug A 1.98-41.3 s with the defaults, 3.86-14.2 s with the custom spec;
  Bug B 0.21-7.62 s with its property; the CLI crash about 1.2 s (`summary.out`). Each browser run is bounded by its
  `--time-limit 2m`, so the six browser runs cost 12 minutes of wall time on one WSL2 machine.
- A two-minute browser trace with screenshots took 17-19 MB on disk; the 341-action `eov` trace 1.3 MB; a terminal
  trace 4-8 KB (`sizes.out`). `--no-screenshots` exists to make "the test faster" `[UF-10]`.
- An `always` property that stays false is reported in every later state until the app recovers: 2,508-3,152
  `badgeEqualsRows` reports per run (`summary.out`). Count distinct properties, not reports.
- Flake sources named by the tool: replay divergence `[UF-1]`; shrink starts with "a calibration phase that tries to
  assess the flakiness of reproducing the violation" `[UF-1]`; sampling a terminal mid-render (`--quiescence-timeout-ms`)
  `[UF-10]`; a stalled browser `test` exits 1 `[UF-3]`. Seen here: 3 of 3 replays matched; the shrink logged 4 `WARN`
  lines "quiescence timer (action applied) failed ... sending Quiesced anyway to avoid stall" (`shrink.out`) and still
  reproduced 2/2. Quiescence is Bombadil's wait for the page or terminal to stop changing before it reads the next
  state `[UF-10]`.
- A clean bounded run "does not prove correctness" `[UF-3]` `[UF-5]`.

**Q4. Where it fits arbiter.**

- e2e-design: as a technique beside §4.1-4.4 for UIs. Must-not clauses and invariants that hold in every reachable
  UI state are exactly the `always` properties Bombadil checks `[UF-1]` `[INFERENCE]`. Expected values still come from
  the requirement: the property states the invariant; Bombadil only drives `[UF-4]` (ground every property in
  evidence).
- e2e-judge: a property maps to an obligation like any other assertion. Because a bounded run is not proof `[UF-3]`, a
  property alone is weaker evidence than a scripted test that pins a value; a violation turned into a replay test is a
  normal test `[INFERENCE]`.
- A review gate: the sandbox does not rule it out. Bombadil, Chromium and the fixture server ran inside
  `arbiter.sandbox.bwrap_argv(net=False)` and found Bug A, with and without `--no-sandbox` (`sandbox-probe.out`).
  `bwrap_argv` unshares the network and mounts a tmpfs over `$HOME` (`arbiter/sandbox.py`). Two costs remain: Chromium
  has to live under a path the sandbox binds (`sandbox-probe.py` adds a read-only bind for
  `~/.cache/ms-playwright/chromium-1248`), and the gate must know how to start the app, which arbiter's review does not
  know today `[INFERENCE]`.

## 4. Tools and current practice

| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
|---|---|---|---|---|
| Bombadil | any web UI (DOM), any terminal program; specs in TypeScript or JavaScript | random exploration against properties in a flavour of linear temporal logic (LTL: conditions over a sequence of states) `[UF-1]`, trace replay, experimental shrink, `fuzz` campaigns | 4,417 stars, v0.9.0 2026-12-17, MIT, Antithesis | `[UF-1]` `[UF-9]` |
| bombadil-action | GitHub Actions | installs Chrome for Testing, runs `bombadil browser test` or `terminal test`, fails the job on a violation; `v3` defaults to Bombadil 0.7.x | 4 stars, last push 2026-09-10, Antithesis | `[UF-7]` `[UF-9]` |
| Playwright Test | TypeScript, Python | scripted e2e; here the comparison column | already used by e2e-design | `playwright.out` |
| fast-check + Playwright | TypeScript | model-based UI tests with commands (techniques §4.2) | prior work, T-52 | `skills/e2e-design/references/techniques.md` §4.2 |

## 5. SDLC map

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | Invariants and must-not clauses written for a UI become candidate properties ("the badge equals the rows") | devrem planner (`~/relic/devrem/skills/planner/SKILL.md`) and `skills/plan-intent/SKILL.md`: name UI invariants as acceptance criteria (proposed P4) | none: both ask for acceptance criteria, not UI invariants |
| Design review | n/a: Bombadil needs a running UI | n/a | n/a |
| Implement | A developer runs a short `bombadil browser test` while building a UI feature `[UF-1]` | devrem `agents/test-engineer.md` writes the spec with the tests; `agents/rust-engineer.md` runs it (remedy is a Dioxus web UI); follows from P1 | none |
| Code review | A UI change gets a bounded run in the sandbox; a violation is evidence only after replay (P3) | arbiter proof agent P (`skills/arbiter-review/references/agents/P.md`), sandbox (`arbiter/sandbox.py`) | `research/research-fuzzing.md` proposal TBD-1 (fuzz find → replay test) is the same shape for functions |
| Test | `UIPBT` obligations: properties in `e2e/bombadil/<slug>.spec.ts`, one exploration run before and three after the change, violations shrunk and replayed into scripted tests (P1, P2) | e2e-design, e2e-judge (`skills/e2e-design/SKILL.md`, `skills/e2e-judge/SKILL.md`; `UIPBT` is the proposed technique code for UI property-based testing) | `skills/e2e-design/references/techniques.md` §2.10 (exploratory charters, not reproducible), §4.2 |
| Release | A longer campaign on main or staging, `bombadil-action` with its `exit-on-violation` input `[UF-7]` | devrem release-engineer (`~/relic/devrem/agents/release-engineer.md`, forge's last phase; it owns CI), proposed P5 | none today |
| Operate | n/a: properties are not checked against production traffic in this tool | n/a | n/a |

## 6. Relation to the other booked topics

- T-53 fuzzing: the same find → replay discipline (its proposal TBD-1: a fuzz find counts once the saved input replays as a test), applied to UIs instead of functions.
- T-52 property tests: Bombadil is PBT over UI states; fast-check with Playwright (techniques §4.2) needs a model,
  Bombadil needs only properties and generators `[UF-1]`.
- T-56 TLA+ and the state gate: an `always`/`next` property is a temporal invariant over the UI's state machine; the
  manual's counter example is a state-machine property `[UF-1]`.
- T-78 verification map: the map's "How to drive it" names how to start the app, which a Bombadil run needs.

## 7. Proposals

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| P1 | e2e-design technique `UIPBT`: for a browser or terminal UI, each must-not clause and each all-states invariant becomes a property in `e2e/bombadil/<slug>.spec.ts`; one exploration run before the change, three after; e2e-judge reruns it for stability and caps a property at O2 (e2e-judge's oracle grades run O0-O3; O2 is "right channel, coarse check") | proposed | `playwright.out` vs `summary.out`: 2 bugs the happy path misses, each found 3/3 runs within 41 s; `[UF-1]` `[UF-4]`. Size: one fixture, 9 runs | `skills/e2e-design/SKILL.md`, `references/{obligations,techniques}.md`, `skills/e2e-judge/SKILL.md` | dry use on a 3-line requirement: at least 2 `UIPBT` obligations and an `Exploration:` line |
| P2 | A violation becomes a scripted replay test: shrink the trace, replay it, rewrite the shrunk actions as a Playwright or CLI test that fails before the fix; that test joins the frozen suite | proposed | `[UF-1]` (reproduce, shrink) `[UF-5]` (replay from the trace, never a hand-scripted spec); `shrink.out` 341 → 5 actions; `summary.out` 3/3; `replay-pw-buggy.out` / `replay-pw-fixed.out` fail then pass. Size: one bug | e2e-design procedure step 11 | repeat on Bug B and on the CLI crash; count shrink time |
| P3 | Review evidence from a sandboxed run: for a UI change with an `e2e/bombadil` spec, the proof agent runs it ≤2 min in the sandbox; a violation counts only as a replayed trace, like an E4 reproduction test (fails on HEAD, passes on a fix: `skills/arbiter-review/references/evidence.md`), never a clean run | proposed | `sandbox-probe.out`: runs with the network unshared; `[UF-3]` a clean run proves nothing. Size: one probe, no review data | `skills/arbiter-review/references/agents/P.md`, `arbiter/tools.py` prefetch of Chromium into `~/.cache/arbiter` | measure on 3 seeded UI bugs in `eval/seeded/` with and without the run |
| P4 | Planner asks for UI invariants: a UI feature's acceptance criteria name at least one "always" invariant the UI must keep | proposed | `[UF-4]` "pin values in both directions". Size: no data, a source claim only | devrem planner, `skills/plan-intent` | owner taste; cheapest test is the next remedy UI issue |
| P5 | Release campaign: forge's release step runs a bounded `bombadil-action` campaign against staging for repos with `e2e/bombadil/` specs | proposed | `[UF-7]` (inputs `time-limit`, `exit-on-violation`, `output-path`). Size: no data, a source claim only | forge release step, CI | needs a staging URL per repo; owner decision |

## 8. Risks and open questions

- **Weak properties look like coverage.** The defaults found only the crash (§3 Q1). A suite of default-only specs
  would claim UI coverage it does not have; the writing guide's checklist names this as a "validity-only oracle"
  `[UF-4]`.
- **No seed.** A run cannot be re-randomised identically; only a recorded trace replays, best-effort `[UF-1]`. A
  violation without a kept trace is not reproducible.
- **Shrink is experimental** `[UF-1]`; its options and output may change between releases.
- **Version drift.** The fuzzing guide and the 0.9.0 binary disagree on the terminal exit code (§3 Q2). `bombadil-action`
  v3 defaults to 0.7.x `[UF-7]`, two minor versions behind the binary used here.
- **Side effects.** Random actions "can submit forms, delete records, and make network requests"; run against a
  disposable environment only `[UF-3]`.
- **Trace size and secrets.** About 20 MB per two-minute trace; traces and screenshots "can contain secrets" `[UF-3]`.
- **Open:** how much faster is `--chrome-variant headless-shell` (claimed "up to 4x" `[UF-1]`) on this machine? Not
  measured.
- **Open:** do the findings carry to a real app (remedy's Dioxus web build)? One fixture is an anecdote.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| UF-1 | The Bombadil Manual (browser), v0.9.0 | Antithesis | fetched 2026-12-28 | https://antithesishq.github.io/bombadil/browser/bombadil-manual.txt | docs page: introduction to Workflows, chrome-headless-shell, exit codes, TS reference (browser actions, defaults) |
| UF-2 | The Bombadil Manual (terminal), v0.9.0 | Antithesis | fetched 2026-12-28 | https://antithesishq.github.io/bombadil/terminal/bombadil-manual.txt | not read: fetched only; nothing above cites it |
| UF-3 | Fuzzing with Bombadil (agent guide) | Antithesis | 0.9.0 binary, 2026-12-28 | `bombadil skill show`; repo `.agents/skills/fuzzing-with-bombadil` | full |
| UF-4 | Writing Bombadil specifications (agent guide) | Antithesis | 0.9.0 binary, 2026-12-28 | `bombadil skill show writing-specifications`; repo `.agents/skills/writing-bombadil-specifications` | full |
| UF-5 | Investigating Bombadil failures (agent guide) | Antithesis | 0.9.0 binary, 2026-12-28 | `bombadil skill show investigating-failures`; repo `.agents/skills/investigating-bombadil-failures` | full |
| UF-6 | Bombadil default specs, tag v0.9.0 | Antithesis | 2026-12-17 | https://github.com/antithesishq/bombadil/tree/v0.9.0/lib/bombadil/src/specification | source: browser `inputs` generator; terminal defaults, actions, properties |
| UF-7 | bombadil-action README | Antithesis | fetched 2026-12-28 | https://github.com/antithesishq/bombadil-action | README, first 80 lines |
| UF-8 | Software factories, the future of engineering, and mindset with Lauren Tan | M. Palmer, L. Tan | 2026-12-10 | https://www.youtube.com/watch?v=7_kbBlaCQ9k | chapter 32:24-39:25, auto-generated captions |
| UF-9 | Repository and release metadata (GitHub API) | — | 2026-12-28 | api.github.com/repos/antithesishq/{bombadil,bombadil-action} | metadata |
| UF-10 | `bombadil` 0.9.0 CLI help | Antithesis | 2026-12-28 | `research/examples/ui-fuzzing/cli-help.out` | full |
