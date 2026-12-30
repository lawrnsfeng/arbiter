# Changelog

All notable changes to arbiter are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

Every entry carries an **Approach** line: the approach that was tried and the evidence or result that led to it.
Scores and their caveats are in [docs/benchmarks.md](docs/benchmarks.md); decisions and deviations in
[docs/methodology.md](docs/methodology.md) §4–§5.

## [Unreleased]

Hierarchical, syntax-aware review units, from `research/research-decompose-hierarchical.md` (`[DH-]` keys).

**Hypothesis.** On large Python PRs, OCR-style units cannot split a single-hunk file: 11 Martian sentry units
exceed the 150-churn budget, up to 421, while no seeded or SWR-sample unit does. Splitting along syntax, with
signatures of the surrounding code as shared context, should raise recall on large PRs without losing defects
that span units.

**Status.** Behind a switch, A/B pending. `--decompose ocr` stays the default; `hier` becomes the default only if
the §5 A/B passes its acceptance rule ([roadmap](docs/roadmap.md) P4).

### Added

- `arbiter feedback accept|dismiss|list|rates` (roadmap I5): your verdicts on a run's findings, stored per repo with
  the flagged code. A later finding that repeats a dismissal (same file, same rule or axis, a similar claim, and a
  nearby line, or for a blocking finding the same flagged line) moves to the report's `Suppressed by your past
  dismissals` section and never counts toward
  the verdict; a confirmed proof is never suppressed. **Approach:** the store and the match are built now so field
  data can accrue (ledger E-36); the claim-similarity threshold (0.5) is reasoned, not measured.
- `arbiter rules mine|list|show` and the report's `Rule candidates` section (ledger T-79 P1-P3): recurring accepted
  findings, counted once per location across agents and axes with tool findings dropped, become candidate ast-grep
  rules written by the finder model and kept only if ast-grep matches at least two accepted locations and none of
  the good snippet or dismissed code. Each review lists the stored rules' matches on changed lines only; a human
  applies a rule. ast-grep 0.51.4 is pinned. **Approach:** one hand-written rule over cal.com PR 8087 hit 11 places
  at base and 14 at head, so a rule must gate on changed lines, never on the repo's count (research T-79 §3 Q3).
- `--uipbt` (`ARBITER_UIPBT`, default 0; ledger T-77 P3): for a UI change in a repo with `e2e/bombadil/*.spec.ts`
  and `[uipbt] serve`/`origin` in `.arbiter.toml`, each spec runs once (2 minutes) in the sandbox; a violation
  counts only when its trace replays on HEAD and not on base, then it blocks at E4. bombadil 0.9.0 and Chrome for
  Testing are pinned. Three seeded UI cases (`ts-29..31`). **Approach:** on those cases, n=1 per arm, recall was
  1.0 with the option off and on; it turned 2 passing verdicts into blocks; precision fell 0.5 → 0.444 because an
  invariant violation has no stack frame to place it (`research/examples/ui-fuzzing/uipbt-eval.out`).
- The `ci-eval` skill with the `ci-eval-designer` and `ci-eval-auditor` agents: a guideline for CI evals in
  any repository, each rule tagged Observed, Guidance or Design choice; `templates/gate.py` reports only unless
  `--block` with a measured noise file; GitHub Actions and GitLab CI templates (`--forge`); record/replay for
  T0; a worked example in `skills/ci-eval/examples/tiny-llm-app/` (ledger E-27, #33).
  **Approach:** five projects read at pinned commits (Inspect Evals, goose, OpenHands, Aider, promptfoo-action);
  none gates PRs on an eval score, so the gate's blocking mode is guidance-backed and off by default.
- `arbiter evolve mine`: recurring shell failures of coding agents, mined from a project's omp session
  transcripts. Failed bash calls are clustered by class, program and error line behind a recurrence gate; the
  finder model reads redacted examples, one capped decide call picks each cluster's fix type, and recipe cards
  are checked by running them through a read-only allowlist. Writes `findings.json` and `report.md` under
  `~/.cache/arbiter/evolve/mine/`; `--compare` shows rates per 1k calls against an earlier run, `--publish`
  opens deduplicated GitHub issues.
  **Approach:** 91,119 bash calls from 75 days of one project's sessions; the top clusters (a missing `jq` behind `rtk`,
  false blocks by a read-only guard and a deny rule, retired gh Projects queries) matched a manual mining pass.
- `arbiter evolve tick` (#55, ledger E-35): mines, then turns each decided policy, visibility or brief finding into
  one reviewed, signed PR on `mine/<fingerprint>` in the GitHub `origin` of the root that holds its target; other
  findings and every failed step file a deduplicated `mine:<fingerprint>` issue. Targets are located without
  editing every match (decide's target, the one file emitting the blocking message, the agent definition holding
  at least half of the failing agents' role lines); a tools-less Opus `mine-fix` call writes guarded edits, the
  root's check and one `mine-review` call gate them. Fix and review are reserved together against `--max-usd`
  (default 10) after the decide cap; `ARBITER_MINE_FIX_MAX_USD` caps each call. Roots and checks come from
  `<project>/.arbiter/tick.toml` or `--root`/`--check`; `tick.json` lets a rerun resume. `mine` now records each
  cluster's printed error line, agent types and role lines (optional fields; `--compare` reads older files).
  **Approach:** every fix the mined findings led to so far was made by hand; the tick closes the loop with the gates
  a human would apply (scoped check, review, signed commit) and a reservation budget, since omp reports no spend.
- `arbiter evolve aa|cycle|null|guard|status` (#31, ledger E-25, E-30): a self-improvement loop for agent briefs
  that proposes one-brief edits from anonymised seeded feedback, screens and gates them on the 10 most complex
  AACR PRs with an exact paired sign-flip test, confirms once on a held-out set, and opens one PR per accepted
  edit; nothing auto-merges, and CI's `evolve-guard` job fails a loop PR that touches anything but briefs.
  Prerequisites: `eval/splits.json`, provenance and N-X eval versions in every score file, call and token
  counts, record/replay harness, per-agent precision (E-29, E-31). **Approach:** the loop never sees dev or
  held-out gold or the scorer; its null control (permuted A/A runs) must accept at the rate α.
- Verification research T-51..T-64 built into review (#16): golden-file contracts and replay, property and
  stateful tests rendered from the state machine (Hypothesis and fast-check), guard mutants (E7 through a
  `survived:` wrapper), action properties in the TLA+ model, TypeScript traces and conformance, untested-guard
  findings, CrossHair behaviour diffs on "no behaviour change" claims, schema-diff analyzers (oasdiff, buf),
  promtool rule checks, a flag-registry gate, a Lean/Rocq proof-integrity gate, and brief rules for weakened
  asserts, metrics, flags and rollout; plan-intent drafts gain Invariants, Signals and Rollout sections.
  **Approach:** each §7 proposal of the twelve research files was specified against the code, then built or
  marked done earlier or out of scope (devrem) in its ledger row; 11 seeded cases prove the new brief rules.
- `vr render --copy-to DIR` now writes the HTML to `DIR/<kind>/<slug>.html`, and the new `--keep-days N` deletes
  `.html` reports older than N days from those kind folders. The skills copy reports to `Downloads\agent-reports\`
  instead of loose into Downloads. **Approach:** reports piled up loose in Downloads with nothing removing them;
  one dedicated folder per kind keeps pruning away from the reader's own files.
- visual-report dashboard widgets the research ranked but never built (`research/research-dashboard-patterns.md`
  §5) and the DESIGN.md ideas of `research/research-visual-report.md` §5.2:
  - `@stats` gains a `change` cell against a named baseline (`+6 vs main`, an error without `vs …`; the arrow is
    direction only) and a `trend` sparkline cell; `{spark:…}` table cells; a `note` cell on `@bars`; `@line` time
    series (one zero-based axis, series 2 dashed, numbered notes, first/min/max/last as text); tables over
    `table-rows` sort by header across the "N more" fold; `==fact==` highlights; warnings for a context-free tile,
    a `@status` without `label=`, a lone sparkline, more than 2 chart notes or 2 highlights in a panel;
  - look: weight ceiling (`weight-heading`, `weight-label` tokens, `h1-size` 32px), mono uppercase eyebrows,
    neutral status pills, dotted panel rules with every other panel on a `surface` band, selection as a 2px accent
    underline.
  **Approach:** the research had left the look as placeholders for the owner and had ranked the missing widgets
  by evidence; each widget keeps the existing rules (glyph + word, text twin, origin, emphasis budget of 2).
- visual-report themes and fonts: 12 colour schemes in `themes/<id>.md` beside the house palette (default Carbon & acid, dark first;
  Badwolf, Gruvbox, Tokyo night and others), chosen by `theme.scheme` in DESIGN.md or `vr render --theme <id>`;
  17 embedded woff2 fonts, any of which can take the heading, body or mono role (default Instrument Serif,
  Newsreader, Geist Mono); diagram text is measured with the real font metrics, so labels fit their boxes; the
  text colour on solid chips is computed from contrast, and a test holds every scheme's chips to WCAG AA.
  **Approach:** the owner picked from rendered side-by-side proposals; the other proposals stay selectable.
- visual-report UML 2.5.1: 11 diagram directives (`@classes`, `@packages`, `@components`, `@deployment`,
  `@usecases`, `@activity`, `@states`, `@sequence`, `@communication`, `@timing`, `@overview`)
  built as plugins on one shared layout core, with 77 corpus cases from *UML Distilled* figures. Every case is
  rendered in the tests and checked for clipped text, lines crossing elements they do not connect, lines ending
  inside their own element, and slanted segments in rectilinear diagrams. `references/uml.md` and
  `references/uml/<directive>.md` (generated by `vr uml --write`, held equal to the renderer by a test) tell
  any agent which diagram answers which question, with each directive's notation coverage and examples.
  **Approach:** UML 2.5.1 has no standard text notation (XMI and Diagram Interchange are exchange formats), so
  the draft language is the diagram-as-code; the line checks were added after owner screenshots showed flows
  running through expansion nodes, which the text-only check had missed.
- visual-report is a render-only library: `renderer/src/index.mjs` exports `render(text)` and `check(text)`,
  which write no files; `vr` is the delivery layer (output folders, `--copy-to`, pruning, `pr-attach`). A UML
  plugin that fails to load is left out with a warning instead of breaking every report. `design-system.mjs`
  renders every directive, token, scheme, font and corpus case into one page, with `--watch` for live reload.
- visual-report comprehension pass, from a three-way audit (rendered pages at 390/1440, 39 archived `vr` calls,
  a newcomer draft) and `research/research-report-comprehension.md` (`[RQ-]` keys):
  - diagrams stay readable on phones (top-down phone copy of wide graphs, scroll hint and fade otherwise), and
    `direction=` no longer bypasses the 1000 px cap (layout warning from `check` and `render`);
  - plans are answerable from the page: `@questions` (options, recommended, axis) and `@examples`, with `@needs`
    rows required to link to the block holding their id;
  - `@json` (collapsible tree), `@image` (inlined, size-capped), and dashboard widgets for status pages: `@gauges`
    as bullet graphs, `@log`, nested `{fold}`s, five-state table chips with glyph and word, `{phase:n/N name}`,
    required `updated=` time, up to 8 stat tiles;
  - phones: code wraps, tables scroll in their box with sticky headers and first column, trace rows stack,
    links and print open folds, 24 px tap targets, 320 px checked;
  - text: every status colour on text reaches 4.5:1 and data fills 3:1 (tested); warnings for filler openers,
    promotional words, sentences over 25 words (20 in `why` cells) and more than 80 words before `@needs`;
    `@source checked=` and no unverified source behind a primary claim;
  - validation: all git prerequisites of `@changes` in one pass and plain `@changes` without git, checkable
    "Never" rules enforced, clearer duplicate-id message.
  **Approach:** the audit found `vr` had never produced a real report and that wide diagrams, unanswerable plan
  questions and low-contrast labels were what a phone reader hit first; each rule cites the study behind it
  (BLUF and scanning `[RQ-]`, WCAG 2.2 contrast and reflow, Few's bullet graphs over dials, Cleveland & McGill).
- visual-report `@sequence` in UML 2.5.1 notation: a reader selects an actor to see its messages and activation
  bars, or a message to see its ends, its kind (call, async, reply) and the fragments around it. New rows
  `| alt | guard |` … `| else | guard |` … `| end |`, `| opt | guard |` and `| loop | guard |` draw combined
  fragments (pentagon operator, `[guard]`, dashed alt operands), nested up to `seq-fragment-depth` (2), checked at
  their row (stray `else`/`end`, unclosed, empty operand, missing or long guard, phase inside). Activation bars come
  from calls and returns with no new syntax, nested calls and self-calls offset right. The text version indents
  fragment bodies. **Approach:** a flat list of messages could not show which ones are conditional or repeated, or
  how long each participant stays busy; the notation follows UML 2.5.1 messages (§17.4),
  execution specifications (§17.2) and combined fragments (§17.6), the notation readers already know, and bars are
  derived so a draft cannot contradict its own calls and returns.
- Planning toolkit: plan-intent skill with intent-planner, impact-scout and plan-judge (PL-02..PL-05, PL-09, PL-11,
  PL-13, PL-16..PL-19; issue #26). A planning round asks only what the owner model cannot answer, puts the model's
  decisions to the owner as a veto deck, maps the blast radius before the first question, writes acceptance criteria
  as test paths, and has a blind judge check the plan before approval. Plans stay in a state directory, never in the
  repository. **Approach:** value-of-information ask gate `[PI-6]`, impact map before the change `[PI-8]` `[PI-18]`,
  Spec Kit and Kiro clarification rules `[PI-1]` `[PI-3]`, Shape Up why and appetite `[PI-13]`, Example Mapping
  `[PI-12]` (research/research-planning-intent.md §3, §7).
- `arbiter behaviours list|lint` (PL-06..PL-08): a catalog of every Rust, Go, TypeScript and Python test as
  feature › rule › case, read with tree-sitter in a cache venv, and a lint of the tests a diff adds or changes (ids in
  names, no rule level, "should"). **Approach:** test names as sentences `[PI-14]`, when/with/without contexts
  `[PI-15]`, named Go subtests `[PI-16]`, living documentation generated, never stored `[PI-17]`; the field log's
  383 `ac1` prefixes `[PI-22]` (research/research-planning-intent.md §3.7).
- `arbiter owner` (PL-01): an owner model per axis (depth, breadth, cost, reversibility) with a seed, recorded
  answers, a lean learned only from overrides, and word-overlap-ranked preferences. **Approach:** CIPHER's preferences
  learned from user edits `[PI-7]`; a pick-counting tendency never settled in the field log `[PI-22]`
  (research/research-planning-intent.md §3.3).
- visual-report `plan` kind (PL-10): needs-you, rollout and impact graphs, a decisions table, an AC trace, the round
  diff and the unknowns. **Approach:** structured plans with addressable decisions `[PI-5]` on the report rules
  `[PI-21]` (research/research-planning-intent.md §3.6).
- Decisions-aware review and design drift (ledger T-49, T-50; issue #15). `## Decisions` items in linked issues
  (commit refs, the open PR's body, and the new repeatable `--issue N` / `ARBITER_ISSUES`) and in binding specs or
  accepted ADRs become requirements `D1…Dn`; a referenced issue counts only when a repo member wrote it. SPEC checks
  the diff against each decision (a violation blocks only with an E4/E9 proof) and against design documents that name
  a changed file; drift is capped at should-fix. **Approach:** Google's Elephant-Goldfish Model study (arXiv
  2611.32668): a fresh reviewer given the drafting conversation found 94.8% of omitted decisions vs 62.4% without; six
  new seeded cases (Python + TS) all hit their expected lines, with no finding on the two clean ones.
- visual-report skill (ledger A-22..A-25, E-22, X-24..X-28). An agent writes a `*.vr.md` draft (Markdown plus 19
  directives: needs-you list, stat tiles, change map, requirement trace, claims with sources, options, stages, graphs,
  sequences, bars, code and diff excerpts). `vr render` validates it and writes one offline HTML report with its own
  ELK-laid SVG diagrams, light and dark themes and a hash-pinned CSP, plus a GitHub-markdown twin that `vr pr-attach`
  puts into a PR body between markers. The gate reports each problem at its line with a fix: unknown ids and
  references, raw HTML, budget overruns, missing content per kind (implementation, pr, research, explainer, status),
  verdict words in PR recaps, and git evidence that does not hold (`@changes` checked against `git diff`, `@code` and
  `@diff` read at head). Every look-and-feel value is in `skills/visual-report/DESIGN.md`. `make check` runs the
  renderer's tests; `make install` installs its two npm dependencies.
  **Approach:** archify's draft format and OpenUI's registry-generated reference, on arbiter's own report research
  (RM, RA); a five-engine bake-off chose ELK under a crossings-first rule (research/research-visual-report.md §4).

- State gate at scale (ledger T-42..T-46, E-19). Each changed class's state machine is split into independent
  components, and each is enumerated and cross-checked with `everystate` (now built with its SQLite store). A component
  over 200,000 states goes to everystate plus a z3 bounded check to its depth, else z3 k-induction, else one model
  repair, else a depth-limited search that never completes the step. Liveness properties from stated contracts are
  checked by arbiter and everystate. Collaborating changed classes share one model, concurrent targets must split
  actions at every `await` and lock, and variables carry `observe` maps that the test tracer records and
  `everystate conform` checks against the model. `state.json` rows and the report's State machines table show each
  component's method and the conformance result; eval summaries add `state_totals`. z3 5.3.3 is installed from its
  release zip, pinned by SHA-256, and the sandbox now mounts the host-run tool directories read-only.
  **Approach:** splitting by shared variables is exact (the reachable set is the product), so the cap applies per
  component. The first 5 martian sentry PRs had no component above 80 states.
- RefactorBench adoption into the refactorer (R40 C6, R36 C3/C4, R77 C7, new R90 import-from-defining-module, a
  progress ledger, target check, leftover sweep and retry cap in `python-refactor`, a `--request` mode, and
  multi-module `bad/` / `good/` examples in `replay.py`). **Approach:** RefactorBench's tasks say what to change, so
  its expected answers cannot grade the rulebook (about 24 of 100 would break a rule); only its process lessons and
  the refactoring kinds that extend existing rules were taken. A 10-task Sonnet trial solved 5 of 10 (53 of 62 grading
  tests); both real misses were a leftover call site or caller-side workaround, which the leftover sweep now targets
  ([benchmarks §3.12](docs/benchmarks.md)).
- The owner's Python rulebook in `rulebook/python/` (R1–R90): every clause of the owner's rules kept, examples
  rewritten in neutral domains, one stdlib-`ast` detector per rule where syntax decides it (10 `ast`, 76
  `ast+semantic`, 3 `semantic`), and `## LLM scan` instructions for what only a model can judge. `rulebook/rulekit.py`
  is the detector contract, `replay.py` checks every rule on its own examples and validates folder layout, and
  `scan.py` traverses a codebase reporting every rule exactly once (`--diff REF` keeps only hits in changed code).
  **Approach:** the feasibility run showed regexes miss or over-match, so detectors walk `ast` and receive every
  module at once for cross-file rules; two independent reviewers compared each rule with the transcript, checked
  privacy against a denylist, and ran every detector on every other rule's correct example until zero defects.
  The owner's rulings after the first pass are clauses marked "owner ruling": R1 covers every magic literal
  (thresholds and business keywords detected), a self-only derived member is a property even when named `*_path`
  (R6, R29), the model class is chosen by need (pydantic dataclass for data-only records, `BaseModel` when dumped or
  validated model-wide, `dataclasses.dataclass` when the repo does not depend on pydantic; R26, R81, R89), and
  review markers exist only during a live review (R75).
- `python-refactor` skill and `refactorer` agent: apply the rulebook and perform the refactors without changing
  behaviour (green tests before and after each fix, snapshots, never commits), ledgering every rule as fixed,
  model-found, reverted, needs-owner, clean or n/a. `report.json` gains `refactor` (needed, finding ids, base) and
  `report.md` a "Refactor needed" section when clean-code findings hit Python files; the review skills hand off to
  the refactorer. **Approach:** the owner wants review to own behaviour and a separate refactorer to own clean
  code; a trial run on a scratch repo (6 fixed, 2 needs-owner, outputs equal before/after) drove 15 skill fixes.
- Two finder passes per unit by default (`--finder-passes 1|2`, `ARBITER_FINDER_PASSES`, default 2): each per-unit
  finder runs twice with its own file order and the candidates merge by location; over the agent budget the second
  pass is dropped last. **Approach:** three consistent results for merged passes (2026-11-25 re-judge, wave 2a union,
  wave 2b); wave 2b on 10 AACR Python PRs gave F2 0.281 against 0.221 for one pass, +4 references, precision −0.022,
  +68% model calls ([benchmarks §3.11](docs/benchmarks.md)).
- `--decide` may not dismiss a maintainability, idiom, design or docs finding with a `measure` or `precedent`; such a
  dismissal is ignored and counted as `refused`. **Approach:** wave 2a's decide dismissed ComfyUI 7952's only
  maintainability reference; backed findings are evidence, not noise (MA-01).
- README "Review techniques" table rendered from the ledger by `arbiter ledger render`; `arbiter ledger check` fails
  when it is stale. **Approach:** the user asked that the README always list every applied technique.
- Decision ledger as `docs/decisions.jsonl` with `arbiter ledger list|show|render|check`; `docs/decisions.md` is
  generated. **Approach:** the user asked for a structured, queryable ledger; the markdown tables could only be
  grepped and drifted in column layout between sections.
- Requirement-first report: `RUN/report.md` leads with the verdict, tier counts and next action, then a table of
  requirements (A0 claims `R1…`, `[block]` repo rules `B1…`) with the findings that put each at risk, then findings
  by action tier (must fix, should fix, verify, optional, pre-existing) with folded evidence, the sandbox fix diff of
  a confirmed proof and up to two suggestion patches, and a table of all 21 axes. Finders get the requirements and may
  set `addresses` and `patches`; `report.json` gains `tier`, `sarif_level`, `requirements` and `decision`.
  **Approach:** the user asked for a condensed report that starts from the requirements, shows every axis and tells
  the author what to act on.
- `--decide`: one end-of-run Opus call per review (claim file, no retry, no tools, omp `--max-cost`, default $1.00)
  that links findings to requirements, dismisses non-blocking noise, challenges must-fix findings and adds at most
  three unverified concerns; it cannot add or remove a block. Every omp call loads `arbiter/omp-overlay.yml` to keep
  omp's advisor off. **Approach:** omp's advisor runtime retries and falls back across models, so it cannot keep the
  user's one-Opus-call budget; arbiter makes the call itself. Measured in [benchmarks §3.9](docs/benchmarks.md).
- Recall techniques T-27 (trigger and evidence before claim, on), and behind switches T-19 (`ARBITER_BASE_READS=1`,
  base checkout path for old-code reads), T-04 (`ARBITER_COCHANGE=1`, co-change neighbours from the last 500
  commits) and T-01 (`ARBITER_SAST_CANDIDATES=1`, uncovered analyzer hits on added lines become verifier
  candidates). **Approach:** the next-ranked items of the accuracy research. Together they scored F2 0.196 vs 0.198
  for master on 5 AACR PRs, and none showed a visible effect (benchmarks §3.9), so the three code paths are off.
- Clef (Cloudflare's decision model) as the first pass of the `aacr` and `martian` matching judge, only inside the
  free daily Workers AI allowance and only at confidence 0.8 or more; otherwise the Sonnet judge decides.
  **Approach:** the user asked for a fast decision model that costs nothing; matching is a reading judgment, where
  decision models stay close to LLMs. On 166 wave-2a pairs it agreed with Sonnet on every pair it answered and left
  73% of findings without a Sonnet call (benchmarks §3.10).
- `arbiter eval aacr rescore`: judge several finished runs in one pass with one judge, plus their union.
  **Approach:** separate runs were judged on different days, so judge drift hid small differences.
- Leader study `research/research-leader-approaches.md` (Augment, Qodo 2.0 and PR-Agent, cubic, alibaba
  OpenCodeReview and AACR-Bench), ledger §4b and §4c, and ledger §8 "Rejected approaches": every dropped idea with
  its source tool, what it is, why that tool uses it and why arbiter dropped it. **Approach:** the user asked for the
  leaders to be mined and every rejection to be traceable; the leaders score F2 0.58–0.65 on arbiter's 20 Martian PRs
  against 0.40.
- Verified-but-unproven findings whose proof could not run here (sandbox unavailable, dependency fetch failed for
  their project root) go to the main section as should-fix, in a "Should-fix (verified; no proof possible here)"
  section, instead of Suspected (ledger T-12). **Approach:** the Martian loss trace found 2 such findings, both High
  golden bugs the top tools report; blocking still needs a proof.
- Evidence repair and quote relocation (T-13, T-18): an empty or malformed `evidence_lines` is set from the
  finding's `file:line`, and a finding outside the hunks moves to the added line its new `quote` field names before
  the hunk rule rejects it. **Approach:** 3 golden bugs were lost to these validation slips; OCR anchors comments by
  quoted snippet. Only the hunk stage is built.
- Maintainability as a first-class axis (MA-03, MA-04, MA-05): `arbiter/maintain.py` measures complexity, nesting,
  length, parameters and file size, base vs head, on Python functions the change touched (zero model calls); a new
  A6d readability agent gets those facts; a maintainability finding blocks only with a block-eligible measured fact
  or a repo rule heading marked `[block]`, otherwise it is capped at should-fix. The report section is now
  "Maintainability (readability · idiom · design · docs)". **Approach:** user decision; evolvability is about 75% of
  human review fixes and arbiter found 1 of 13 SWR-Bench evolvability changes.
- Maintainability recall scored separately in every eval summary (MA-02): SWR `E.*`, Martian `style`, AACR
  "Maintainability and Readability", seeded evolvability axes, plus evolvability finding counts. **Approach:**
  folding it into one recall number hid the 1-of-13 result.
- `--review-from DIR` on every `arbiter eval … run` (review with another checkout's `.venv`) and `--pr TEXT` on
  `martian` and `aacr` runs (E-13). **Approach:** items picked as best or worst regress to the mean on a rerun, so an
  old-vs-new comparison needs both arms on the same day.
- `arbiter eval aacr fetch|run`: AACR-Bench v2 (151 PRs, 10 languages) pinned by commit, repositories from AACR's
  pinned Hugging Face snapshots, scored with its file-level semantic coverage and recall per category (E-12).
  **Approach:** a larger, multi-language benchmark with a maintainability category; the PR target commits are not on
  GitHub, so the adapter follows AACR's own snapshot-first repository setup.
- Wave 1 spot check (`docs/benchmarks.md` §3.8, 11 score files in `eval/scores/`): old (master) vs new on 6 AACR
  Python samples (ComfyUI 9560, 7952 and 8446, ragflow 7151, langflow 6044 and 6652; 8446, 6044 and 6652 are the
  largest Python PRs in the set) and the last run's best and worst Martian PRs, plus new with `hier` on ComfyUI 9560.
  **Approach:** same-day arms through `--review-from`, one run each. **Result:** no recall lost on any item. AACR
  over 6 samples: recall 9/52 → 13/52, precision 0.26 → 0.29, F2 0.19 → 0.26, maintainability recall 2/9 → 2/9,
  model calls +26%. None of the 4 extra references came through a wave-1 mechanism: they are finder run-to-run
  variance. The new blocking policy blocked ragflow 7151 on a measured complexity rise (11 → 22). Sentry false
  positives 6 → 4. T-12 and T-18 did not fire.
- Review fixes before merge: failed dependency fetches count only for the finding's own ecosystem and never for a
  policy limit; moved and unparseable-base code no longer produces false block-eligible facts; quote relocation
  stays inside the unit; AACR snapshots lose their hooks and config, and commit values must be full SHAs; `--pr`
  matches the URL suffix. **Approach:** independent review of PR #5 (REQUEST_CHANGES, 10 findings, then APPROVE).
- Model matrix results for Python and TypeScript (`docs/benchmarks.md` §3.7, score files in `eval/scores/`). Haiku
  finders with a Sonnet verifier against Sonnet in every role, on seeded, Martian sentry and cal.com, and the 40-PR
  SWR-Bench sample. **Approach:** the same datasets and r2 briefs per setup, one run each, Go and Rust postponed.
  **Result:** Sonnet finders lose precision everywhere and lose on every metric on SWR-Bench, so Haiku finders stay
  the default (ledger M-11).
- `docs/decisions.md`: a ledger of every idea and concern raised, adopted, behind a switch, proposed, deferred or
  dropped, with its evidence. **Approach:** the user asked that technical decisions stay traceable, including the
  rejected ones; methodology's decision log only listed adopted design.
- Research reports `research/research-accuracy-techniques.md`, `research/research-learned-rules.md` and
  `research/research-code-quality-platforms.md`. **Approach:** surveys requested before building; their proposals are
  tracked in the ledger as `proposed`, none built yet.
- `--decompose ocr|hier|hier-split` on `arbiter run` and `arbiter plan` (default `ocr`, or `ARBITER_DECOMPOSE`), and
  a `--decompose` passthrough on `arbiter eval seeded|martian|swr run` that exports `ARBITER_DECOMPOSE` to each child
  run and records it in the eval summary. The mode goes into `plan.json` and the report's Coverage section.
  - **Approach:** a switch instead of a cutover, because no source measures "split one PR by syntax vs by hunk" for
    review `[DH-§6]`; the research makes adoption conditional on the A/B.
- `arbiter/decompose.py`, the hierarchical splitter (`hier`, `hier-split`): import package, then module, then
  top-level definition (module-level statements between definitions form one node), then method with the class
  header as context, then statement. Budget 150 churn (`ARBITER_UNIT_BUDGET` for the B=75 arm), a 40-churn floor,
  and a 1.33·B affinity ceiling that keeps a definition with its in-diff call sites. Unparseable and non-Python
  files keep the hunk chunking.
  - **Approach:** cAST-style recursive split-then-merge with stdlib `ast` `[DH-D17]`; budget in changed lines
    because every review-size number in the evidence is in lines `[DH-D1, D2, D32]`, and 150 rather than 50
    because function-sized units lose `[DH-D5, D18]`. Measured with `arbiter plan` on sentry PR 95633: `ocr` 7
    units (318, 345 and 421 churn among them) → `hier` 10 units, all but one within 150. Unit sets differ on 7 of the
    9 Martian sentry and sentry-greptile PRs tried; affinity, package and floor merges lower the count on some
    (sentry-greptile 5: 30 → 29; sentry 80528: 4 → 2, its pure moves leaving the finder units).
- A piece can cover part of one hunk (`Piece.lines`); unit ranges, triggers and the unit diff use the sub-range,
  and the diff marks clipped lines with `⋯`.
  - **Approach:** required by the split itself: a single-hunk new file was the case OCR units could not divide.
- `hier` shared context, zero model calls: a PR change manifest from base vs head `ast` (added, removed, modified,
  signature-changed, renamed; old → new signature; unit id), a per-unit context map (docstring and imports, class
  header, callee signatures, callers of changed interfaces via `codegraph` or `git grep`, capped at 10), the other
  changed files with unit ids, and the A0 intent claims and commit messages. Finder briefs say the map lists where
  to look and bodies are fetched with tools. The map is cut to keep diff plus map within 24k characters.
  - **Approach:** signatures, never bodies: pasted bodies are noise and on-demand fetching works
    `[DH-D10, D5, D14]`; textual intent beats surrounding code `[DH-D4]`, and A0 already produced it but finders
    only saw `unit_notes`.
- `hier` merge: a candidate is accepted on any changed hunk of the PR ±3, and findings citing the same
  signature-changed or renamed symbol from outside it cluster into one finding with `locations`.
  - **Approach:** finer units make the own-unit acceptance rule discard true cross-unit findings `[DH-§4.0]`;
    root-cause buckets follow Bugbot and Anthropic's dedup stage, made deterministic `[DH-D28, D34]`. The `ocr`
    merge is unchanged.
- `hier` contract pass: one run-level A5 call per PR when the manifest shows a signature change, removal or rename,
  with repo-wide callers. A file whose only change is a pure rename gets no finder unit.
  - **Approach:** callers outside the diff are a main miss `[DH-D1]`; one call per PR, not per unit, keeps the cost
    at +1 call `[DH-§4.4]`.
- `CHANGELOG.md`.
- `e2e-design` and `e2e-judge` skills, with `e2e-designer` and `e2e-judge` agents that `make install` /
  `make install-claude` link into `~/.omp/agent/agents` and `~/.claude/agents`.
  - **Approach:** the 2025-26 practice in `research/research-e2e-*.md` (EARS clauses, blind re-derivation,
    stripped-assertion grading, targeted mutants); on a 5-clause fixture the judge rated a 3-test suite WEAK with
    every planted gap named, and rated the designer's suite GAPS with only open requirement questions left.
- Claude Code plugin manifest (`.claude-plugin/plugin.json`, `marketplace.json`): `claude plugin install
  arbiter@arbiter` installs every skill and agent.
  - **Approach:** symlinks need a checkout; a plugin installs from GitHub. `claude plugin validate` passes.
- `e2e-judge --stage design|evidence`: the design stage judges a suite before the change exists (new-behaviour
  tests must fail by assertion on their channel, unchanged ones pass) and freezes it (`freeze.json`); the evidence
  stage completes fail-to-pass from the freeze, flags any frozen test that changed (R12) and writes one
  `evidence.json` record per obligation on the E0–E5 ladder (R13), with an example → observed → level → proof
  table. `e2e-design` reads approved examples and entry points, can split obligations across the repo's own test
  layers (`--layers`), and runs new tests fail-first.
  - **Approach:** a green run alone does not show a test can fail; the freeze records that it did, before the
    change. On a 5-clause fixture with the feature stubbed out, the design stage found 6 gaps, the designer closed
    them in one round, and every design row went STRONG; after implementation all 13 rows were STRONG with 29/29
    open obligations at E4. Weakening one shared assertion after the freeze turned the verdict WEAK (R12), with
    each affected obligation named.

### Changed

- e2e-design test titles carry no obligation ids (PL-07): tests are named feature › rule › case and their obligations
  live only in the `tests` array of `<slug>.obligations.json`; e2e-judge finds the suite there. **Approach:** ids in
  names duplicate the map and rot `[PI-22]` (research/research-planning-intent.md §3.7).
- Every Python file is fully typed under the strictness of `../mint`: mypy with `disallow_untyped_defs`,
  `disallow_untyped_calls`, `disallow_any_generics` and `no_implicit_reexport` over `arbiter`, `tests` and
  `rulebook` (each rule detector checked on its own), `ty check`, and ruff's `ANN` rules. `make typecheck` runs all
  three and `make check` includes it. Validators of agent output take `object` and narrow it instead of `Any`.
- The test tracer runs on Python 3.9 and later (the reviewed project's interpreter), and finds a method's qualified
  name from its `self` before Python 3.11.
- A changed Python file the state gate cannot parse (Python 2 sources in old SWR-Bench repos) is listed in
  `state.json` `unparsed` and makes the step incomplete, instead of being skipped silently.
- everystate 0.4.6 (same output, less memory per state); `arbiter eval swr` records `state` per row and
  `state_totals`.
- Agent preamble rule 12: the author's intent is not the spec. Finders use requirements both ways and report a
  requirement the code meets that is itself the defect (a changed default, a removed check, a silent fallback) on
  its functional axis, not as a docs note.
  - **Approach:** since #7 put the PR's own claims in every finder prompt, finders took them as the spec: on
    SWR requests-5779 the new `timeout=1000` default was reported only as a docs nit. Withholding the claims from
    unit finders recovered it but lost requests-2976 and matplotlib-4824, where a claim had pointed at the bug
    (TP 8). The rule alone, with the claims kept: TP 10 on the 20-PR sample (23 Nov 10; runs before it 9, 9),
    FP 13 (11, 12), Haiku finders and Sonnet verify.

### Fixed

- A review without `--out` writes its run directory under `$XDG_STATE_HOME/arbiter/runs/` (default
  `~/.local/state/arbiter/runs/`) instead of `/tmp`. **Approach:** the run directory holds the review's worktrees,
  so their builds landed in `/tmp`, which is RAM (tmpfs) on WSL; one bnsf review held a 6.5 GB Rust target there,
  starved a shared 18 GB VM and blocked other builds. The worktrees are still removed when the review ends.
- The state step's target cap no longer decides the verdict on large diffs: stateless modules are classified for
  every target before the cap and take no slot, the remaining targets are modelled likeliest-stateful first (static
  signs of state, then churn), and the cap is an option (`--state-max-targets`, `ARBITER_STATE_MAX_TARGETS`,
  default 20; ledger A-30). A target past the cap still withholds a pass (A-20). **Approach:** on a 56-target bnsf
  run the first 20 targets in path order were stateless modules that used every slot, and 36 targets past the cap
  withheld the verdict; 55 of the 56 are stateless modules, so the static pass leaves 1 target to model.
- When the sandbox is unavailable, the state step's `tests not run` note and the gates' `no result` status name the
  recorded cause, e.g. `sandbox unavailable (dependency fetch failed on HEAD: .: cargo fetch --locked -> exit 101)`,
  so the withheld-verdict message on stderr says why; before, the cause was only in `RUN/sandbox.json`.
- The sandbox installs a Python project's optional extras (`uv sync [--frozen] --all-extras`), falling back to the
  default install when the extras conflict, so the reviewed repo's type checker no longer reports imports of an
  optional dependency as missing. **Approach:** 69 of the eval corpus' tool findings were pyright
  `reportMissingImports` on temporalio sdk-python's `opentelemetry` extra; on that PR's head, pyright reports 6 on
  `temporalio/contrib/opentelemetry/workflow.py` after `uv sync --frozen` and 0 after `uv sync --frozen --all-extras`.
- `arbiter evolve tick`: the `mine-locate` call that finds a brief finding's spawner is capped at
  `ARBITER_MINE_FIX_MAX_USD` and reserved against `--max-usd` with the fix and review pair, before it is made; a
  brief finding with no agent definition located files `issue: no target located` instead of a PR that edits only
  the spawner. **Approach:** the review of the night decisions V14-V17 found the locate call outside the budget the
  plan defines as the sum of per-call caps, and a spawner-only PR contradicting example E8.
- Wrong verdicts found by the 2026-12-12 research program (ledger A-18, T-65..T-69). A build, type or test gate whose
  tool never started is `no result`, not `ran`, a failed HEAD dependency fetch makes the sandbox unavailable, and such
  gates withhold a pass (`--gates enforce|report`, `ARBITER_GATES`). E5 and E6 proofs need the checker's own report or
  counterexample line in the run's output. Golden and snapshot files no longer set a unit's language. A traced test
  run that breaks an invariant (`everystate conform` exit 12) marks its candidate instead of reading as an error. A8
  fires on feature-flag reads, and the state gate requires the flag-off side of a changed flag branch. Bandit B101 is
  no longer E2 support.
  - **Approach:** each fix replays a measured case from `research/examples/` as a test that failed before the fix:
    a build failure accepted as an E6 counterexample, a golden file planning a Python bug as `other`, everystate's
    exit 12 read as `error: exit 12`, and the flag-off line 14 of `pricing.py` left unrequired.

## [0.2.0] - 2026-11-23

Cheap-model defaults, SWR-Bench, and a modern Python structure (PR #2, squash commit `8f04917`).

### Added
- `arbiter eval swr fetch|sample|run`: SWR-Bench pinned at upstream `67ae1d4` (MIT), with a stratified 40-PR Python
  sample (28 with a functional issue, 12 clean, diff ≤ 300 lines, seed 20261122). Scoring loads the official judge
  prompts and parsers from the pinned checkout.
  - **Approach:** reuse the benchmark's own scorer instead of re-implementing it, so numbers stay comparable. Result:
    12 of 40 PRs scored before the rate limit, precision 0.58, recall 0.37, F1 0.45.
- `arbiter eval martian --offset N` to continue a sample.
  - **Approach:** the sentry run lost PRs 80528, 95633 and 80168 to the rate limit; resuming beats rerunning.
- Models resolved from omp roles (`arbiter-finder`, else `smol`, else Haiku; `arbiter-verify`, else Sonnet), with
  `--model @role`, and a preflight per model (read a file with the tool, answer in JSON) before any review work.
  - **Approach:** arbiter must run on any cheap model omp can reach (Haiku, DeepSeek, GPT-mini); an unconfigured
    model had made every agent call crash, so a bad model now exits 2 up front.
- `make install` (arbiter on PATH via `uv tool install --editable`, skills linked into `~/.omp/agent/skills`),
  `make install-claude`, `make check`.
  - **Approach:** the skills had found arbiter through a `~/.claude/skills` symlink, and the proof brief hard-coded
    this machine's checkout path; the proof agent now gets its sandbox command from its inputs.
- ruff and mypy configuration for Python 3.13.

### Changed
- Default models: Haiku for finders, A0 and SPEC; Sonnet for the verifier, proof agent and eval judge. A model is
  always passed explicitly, and the cost ceiling blocks `opus,fable` by default (`ARBITER_BLOCKED_MODELS`).
  - **Approach:** first tried the omp default model (Opus) for every role in 0.1.0. The Martian and SWR runs on Opus
    drained the account's token budget, so the user set Sonnet as the ceiling. Haiku on the seeded corpus scored
    precision 0.69, recall 0.62.
- Restructured for modern Python: `model.py` StrEnums and TypedDicts for every `RUN/*.json` record; `pipeline.py`
  split into `plan.py`, `gates.py` and the agent stages on a `RunDir` store; `tomllib` instead of regexes;
  `match` dispatch; keyword-only arguments for long signatures; shared eval helpers in `eval/common.py`.
  - **Approach:** behaviour-preserving refactor, checked by 125 passing tests, the round-2 seeded reports
    re-scoring identically, and a fake-harness run of python-03 completing end to end.

### Fixed
- Findings from arbiter's review of its own branch: eslint no longer runs on the host when the sandbox is down; a
  missing gate binary is a failed gate with its cause, not a timeout; ruff is detected from `[tool.uv]`
  dev-dependencies and `uv.lock` by exact name; invalid pyproject TOML is reported; the semgrep rules download has a
  timeout; a failing `codegraph affected` falls back to all tests and says so; a bad `--jobs` is exit 2; the first
  harness error is printed before the retry; a Martian judge failure is "unjudged", not a false positive; SWR blank
  patch lines are not changed lines, and a failed worktree or fetch marks the PR unavailable.
  - **Approach:** dogfooding: arbiter reviewed its own PR, and each finding was checked against the code before
    being fixed.

## [0.1.0] - 2026-11-22

Autonomous, evidence-gated multi-language code review (PR #1, squash commit `65f4c0f`).

### Added
- Deterministic pipeline: plan → sandbox → gates → intent (A0) → finders → merge → verify → proofs → gate →
  report, every stage reading and writing JSON in the RUN directory; stdlib-only Python.
  - **Approach:** orchestration in code, not an LLM coordinator, because cheap models cannot be trusted to plan and
    vote arithmetic and gating must be exact.
- OCR-style units: a file over 200 changed lines split into chunks of at most 150, grouped by project marker and
  directory, adjacent groups merged up to 150 lines and 10 files.
  - **Approach:** alibaba OCR's defaults `[DV-S6..S8]`; caps of 500 files / 8000 lines exit 4 per the size evidence
    `[DV-S4]`.
- 18 one-job agent briefs (A0–A9, SPEC, V, P), a 3-lens disprove panel, the E0–E9 evidence ladder, and a bubblewrap
  sandbox in which functional findings must be proven before they can block.
  - **Approach:** split agents by how each axis is verified `[AX-§3]`; finders and the verifier get read, grep and
    glob but no shell, because a prompt-injected agent with bash outside the sandbox could run anything; the gate
    trusts only arbiter's own exec records, because cheap models fabricate output.
- Language skills for Python, Go, Rust and TypeScript; the seeded corpus (28 cases) and the Martian harness.

### Changed
- Merge by location under the highest-priority axis.
  - **Approach:** a smoke run turned one f-string SQL query into three findings (logic, tests, security), so
    overlapping findings merge into one, described by the most consequential axis. Known cost: in round 2 it hid
    go-02's proven shadowed-`err` bug behind a weaker security claim (roadmap P1.1).
- Seeded brief revision r0 → r1: A1c stops "no test covers X" on new code, A6a stops copying functional bugs as
  idiom, A6b drops small duplication and bug-shaped design points, A6c stops turning a doc that states the contract
  into a docs finding.
  - **Approach:** round 0 (as built, omp default model) scored precision 0.40, recall 0.83; 33 of 55 main findings
    were false positives, clustered in A1c, A6a, A6b and A6c. Round 1: precision 0.585, recall 0.83, no clean-case
    findings.
- Seeded brief revision r1 → r2: A1c treats a test missing a boundary as a missing case, A6a needs a repo
  precedent for "use the stdlib", A6c skips failure modes of code that should not fail; rustfmt gate findings carry
  a message.
  - **Approach:** round 1 still had 17 of 41 main findings false. Round 2: precision 0.606, recall 0.76, no
    clean-case findings; precision missed the 0.80 target after the 2 allowed revisions, and both revisions were
    tuned on the scoring set (roadmap P0.3).

### Fixed
- Fail closed: more than 25% failed agent calls withholds a passing verdict (exit 5, INCOMPLETE report); a harness
  failure other than a timeout is retried once after 30 s; evals no longer score runs that exit 2–5.
  - **Approach:** a rate-limited run had reported PASS with zero working agents; a gate must not pass on silence.
- Formatter diffs that carry no message are described.
  - **Approach:** rustfmt reports a diff with no message, so its gate findings had no text to show.

[Unreleased]: https://github.com/lawrnsfeng/arbiter/compare/8f04917...HEAD
[0.2.0]: https://github.com/lawrnsfeng/arbiter/compare/65f4c0f...8f04917
[0.1.0]: https://github.com/lawrnsfeng/arbiter/commit/65f4c0f
