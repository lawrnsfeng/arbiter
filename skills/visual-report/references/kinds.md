# Report kinds

Pick one kind per report with `@meta kind=…`. `vr check` enforces the required directives (error) and suggests the
recommended ones (warning). Each "Never" rule is tagged **(checked)** when `vr check` reports it as an error, or
**(not checked)** when only you can catch it. Panel orders follow arbiter's situation research (`research/research-report-situations.md`,
S1–S8); copy the matching `templates/<kind>.vr.md` and edit it.

In every kind, a conclusion that rests on work you did not run or sources you did not open says so in plain first
person ("I did not run the e2e suite, so…"), not as a tag at the end (writing rule 11, [RQ-22]) (not checked).

## implementation: what I built and how far it got (S1 final result + S7 change summary)

Panel order: header with `@status` → `@needs` → `@stats` (≤ 4) → "What changed?" (`@changes`, an optional `@diff`) →
"Which requirements are met?" (`@trace`) → "How was it checked?" (`{#verification}`: `@facts` with the commands and
their results, the command output as a fenced block, an optional `@code`) → "What is not done?" (fold).

- Required: `@status`, `@changes`.
- Recommended: `@trace`; a fenced block or `@facts` in the panel with id `verification`.
- `@changes` without git: leave `base=` and `head=` out of `@meta` and the rows become a plain list (path and note,
  no `--repo-root`). With `base=` and `head=`, every path must be in that diff and kind and churn come from git.
- Never:
  - claim a check you did not run (not checked); when the result rests on a check you skipped, the conclusion says
    "I did not run …" (not checked);
  - `@status state=done` while any `@trace` row is `not-met` (checked, in every kind);
  - a percent-complete number such as "90% complete" (checked).

## pr: a recap a reviewer reads before the diff (S7 change summary + S5 handoff)

Panel order: conclusion (what the PR does, 1–3 sentences) → reasons (what did not change: storage, API, behaviour) →
`@needs` (checks for the reviewer only) → "What moved?" (`@changes`) → one `@graph` with change marks beside
`@steps diagram=` → excerpts or `@diff` in folds. Order diagram views by propagation: storage first, then boundaries and
state, then interaction and payload.

- Required: `@changes`, `@steps`.
- Recommended: one `@graph` with a `change` mark. Mark only changed nodes; unchanged nodes appear only as one-hop
  neighbours of a change. `emph` at most 2 nodes. `@about` with a `note` per changed node: its first note is the line
  in the numbered change list; `open` rows name what the author could not settle.
- Never: verdict words (`safe to merge`, `safe`, `low risk`, `mergeable`, `no impact`, `verified pr`) (checked);
  `@status` (checked). The reviewer owns the verdict.

## research: an answer with its evidence (S6 research answer, S3 decision)

Panel order: conclusion with citations → reasons → "What does the evidence say?" (`@claims`) → comparison (`@compare`,
optional `@bars` with `origin=`) → "What should we do?" (`@options`) → sources (rendered automatically).

- Required: `@claims`, at least one `@source`.
- Recommended: `@options` when the reader has to choose.
- Never:
  - a `@claims` row without a source (checked); a prose claim without a source or an `[INFERENCE]` mark (not checked);
  - a `primary` claim or a `strength=primary` source resting on a `checked=unverified` source (checked); a `url=`
    source without `checked=` saying what you read (checked, as a warning) ([RQ-23]);
  - a `@bars` chart without `origin=` (checked); a number in prose without its origin (not checked);
  - more than 4 options (checked, as a warning);
  - options without the no-reply outcome (checked).

## explainer: how something works (documentation page)

Panel order: conclusion (what it is, in one breath) → "What are the parts?" (`@graph` with groups by layer, beside
`@steps diagram=` ordered by dependency: entry point first) → one `@sequence` for the one flow that matters → glossary
(`@facts`, fold) → sources.

- Required: a `@graph` or `@sequence`.
- Recommended: `@steps` with `diagram=`; `@about` for the components a newcomer asks about, with `ask` rows for the
  questions you can answer and `open` rows for the ones you cannot.
- Never: a whole-repository graph (checked only as the node budget); more than one diagram per question panel
  (checked); a diagram the steps do not walk (not checked).

## status: where a long run is (S2 progress, S4 blocked or partial)

Panel order: header with `@meta updated=` (when the data was read, with its zone; the page shows its age) and `@status` with
`next=` → `@needs` (only what the reader must do now) → `@stats` (up to 8 tiles, `status-stats`) → "Where is each
stage?" (`@stages` with elapsed times) → item tables with a chip per row (`{run:running}`, `{bad:failed}`) and a
phase indicator (`{phase:3/7 build}`) → what finished before this run, in a fold → resources (`@gauges`) → log
(`@log` in a fold) and raw readings (a fenced block in a `### … {fold}`).

- Required: `@status`, `@stages`, `@meta updated=` with time and zone.
- Recommended: `@needs`.
- Separate what finished before this run (a fold of its own) from what this run did, so an old item never reads
  as news (not checked).
- Never: a percent-complete bar or number, or a single ETA (a percent-complete number is checked; an ETA is not);
  "almost done" (checked); a `blocked` or `incomplete` stage inside a folded panel or fold (checked). Resource
  gauges (`@gauges`: memory, CPU, disk use against capacity) are allowed: they show load, not progress. A phase
  indicator counts named phases, not percent.

## plan: what a plan will do and what it needs from the owner (S3 decision + S5 handoff)

Panel order: header with `@status` (`state=running` while the planner is asking, `partial` while it waits on the
owner, `done` once the plan is filed) and `@needs` (open questions as `decide`, veto items not yet kept as `decide`,
unconfirmed examples as `check`; decisions are listed before checks) → "What do you need to answer?" (`@questions`:
each open Q and each V not yet kept, with its axis, why and options, the recommended or decided one marked) → "Which
examples pin the behaviour?" (`@examples`: every example with its given / when / then and `approved` or `unconfirmed`)
→ "How does it roll out?" (`@graph` with one `requirement` node per intention or
issue, plus `decision` and `module` nodes; edges are dependency and order) → "What does it touch?" (`@graph` of the
edited modules with a `change` mark and the affected modules, plus a table of the behaviours at risk, as test paths) →
"What was decided, and by whom?" (a Markdown table: decision, chosen option, decided by — owner, owner model
(axis: lean) or recommendation accepted — and the rejected options) → "Which test proves each AC?" (`@trace`: id = the
AC id, requirement = the AC's test path, status `check` with code and test left empty until the tests exist) → "What changed
since the last round?" (fold) → "What is still unknown?" (fold).

- Required: `@status`, `@needs`.
- Recommended: `@questions`; `@examples`; a `@graph`; `@trace`.
- Each `@needs` row starts with its item id (`Q4.`, `V2.`, `E3.`) and links to that item (`#q4`, `#v2`, `#e3`) or to
  the panel holding it; a row that starts with an id and links elsewhere, or nowhere, is an error (checked). A
  `decide` row may run to 12 words (`plan-decide-words`), because it is the question itself.
- Every question has exactly one option marked recommended (for a V item: the option the owner model decided)
  (checked).
- Never: a decision shown as made by the owner when the owner model made it (not checked).
