# Report kinds

Pick one kind per report with `@meta kind=…`. `vr check` enforces the required directives (error) and suggests the
recommended ones (warning). Panel orders follow arbiter's situation research (`research/research-report-situations.md`,
S1–S8); copy the matching `templates/<kind>.vr.md` and edit it.

## implementation: what I built and how far it got (S1 final result + S7 change summary)

Panel order: header with `@status` → `@needs` → `@stats` (≤ 4) → "What changed?" (`@changes`, an optional `@diff`) →
"Which requirements are met?" (`@trace`) → "How was it checked?" (`{#verification}`: `@facts` with the commands and
their results, the command output as a fenced block, an optional `@code`) → "What is not done?" (fold).

- Required: `@status`, `@changes`.
- Recommended: `@trace`; a fenced block or `@facts` in the panel with id `verification`.
- Never: claim a check you did not run; a status of `done` while any requirement is `not-met`; a percent-complete
  number.

## pr: a recap a reviewer reads before the diff (S7 change summary + S5 handoff)

Panel order: conclusion (what the PR does, 1–3 sentences) → reasons (what did not change: storage, API, behaviour) →
`@needs` (checks for the reviewer only) → "What moved?" (`@changes`) → one `@graph` with change marks beside
`@steps diagram=` → excerpts or `@diff` in folds. Order diagram views by propagation: storage first, then boundaries and
state, then interaction and payload.

- Required: `@changes`, `@steps`.
- Recommended: one `@graph` with a `change` mark. Mark only changed nodes; unchanged nodes appear only as one-hop
  neighbours of a change. `emph` at most 2 nodes. `@about` with a `note` per changed node: its first note is the line
  in the numbered change list; `open` rows name what the author could not settle.
- Never: verdict words (`safe to merge`, `safe`, `low risk`, `mergeable`, `no impact`, `verified pr`); `@status`.
  The reviewer owns the verdict.

## research: an answer with its evidence (S6 research answer, S3 decision)

Panel order: conclusion with citations → reasons → "What does the evidence say?" (`@claims`) → comparison (`@compare`,
optional `@bars` with `origin=`) → "What should we do?" (`@options`) → sources (rendered automatically).

- Required: `@claims`, at least one `@source`.
- Recommended: `@options` when the reader has to choose.
- Never: a claim without a source or an `[INFERENCE]` mark; a number without its origin; more than 4 options; options
  without the no-reply outcome.

## explainer: how something works (documentation page)

Panel order: conclusion (what it is, in one breath) → "What are the parts?" (`@graph` with groups by layer, beside
`@steps diagram=` ordered by dependency: entry point first) → one `@sequence` for the one flow that matters → glossary
(`@facts`, fold) → sources.

- Required: a `@graph` or `@sequence`.
- Recommended: `@steps` with `diagram=`; `@about` for the components a newcomer asks about, with `ask` rows for the
  questions you can answer and `open` rows for the ones you cannot.
- Never: a whole-repository graph; more than one diagram per question; a diagram the steps do not walk.

## status: where a long run is (S2 progress, S4 blocked or partial)

Panel order: header with `@status` and `next=` → `@needs` (only what the reader must do now) → "Where is each stage?"
(`@stages` with elapsed times) → log or incidents in a fold.

- Required: `@status`, `@stages`.
- Recommended: `@needs`.
- Never: a percent bar or a single ETA; "almost done"; hiding a failed stage in a fold.

## plan: what a plan will do and what it needs from the owner (S3 decision + S5 handoff)

Panel order: header with `@status` (`state=running` while the planner is asking, `partial` while it waits on the
owner, `done` once the plan is filed) and `@needs` (open questions as `decide`, veto items not yet kept as `decide`,
unconfirmed examples as `check`) → "How does it roll out?" (`@graph` with one `requirement` node per intention or
issue, plus `decision` and `module` nodes; edges are dependency and order) → "What does it touch?" (`@graph` of the
edited modules with a `change` mark and the affected modules, plus a table of the behaviours at risk, as test paths) →
"What was decided, and by whom?" (a Markdown table: decision, chosen option, decided by — owner, owner model
(axis: lean) or recommendation accepted — and the rejected options) → "Which test proves each AC?" (`@trace`: id = the
AC id, requirement = the AC's test path, status `check` until the tests exist, test = the test path) → "What changed
since the last round?" (fold) → "What is still unknown?" (fold).

- Required: `@status`, `@needs`.
- Recommended: a `@graph`; `@trace`.
- Never: a decision shown as made by the owner when the owner model made it.
