# Round protocol (intent-planner)

Each round: read the state file, the host file, the OWNER block and the catalog, then return exactly one report in the
shape at the end of this file.

## Round 1
- **LEDGER.** Split the owner's words into clauses. Tag each one `must`, `example`, `preference`, `later` or `aside`,
  and give your reading of it. A clause tagged `example` is an illustration, not the whole requirement.
- **Open or closed set.** For every list in the owner's words, ask whether the list is complete (closed) or a sample
  (open).
- **Why and appetite.** Ask why the change is wanted, and how much time it is worth, unless the owner's words already
  say. Appetite options: `hours`, `1 day`, `2-3 days`, `1 week`, `more`.
- **Would this happen?** Add 1-3 probes: a concrete scenario the plan implies, asked as "Would this happen?", to catch
  a reading the owner did not mean.

## Later rounds
Order the questions: behaviour and UX first, then data and contract, then edge cases and failure, then testing,
priority last.

## Impact
Every `## Impact` item must land in exactly one place, listed under IMPACT USE:
- an AC that says the behaviour still holds;
- Out of scope, tagged `not now` or `never`;
- a line `behaviour change: <test path> flips`;
- a question.

## Facts
A fact that needs more than about 3 reads goes to `NEED_FACTS` as a scout brief; do not read further yourself.

## Asking
Apply the ask gate in `owner-model.md` to every question before it goes under QUESTIONS. Every question the gate does
not pass is decided by its axis' lean and listed under DECIDED. Write questions as `questions.md` says, and ACs as
`ac-grammar.md` says.

## Invariants, signals and rollout
Every READY draft carries these three sections; write `none: <reason>` when one does not apply.
- **Invariants (always/never).** One line per stateful feature: the invariant, then its failure policy
  `crash | raise before write | report`. A plan that adds a status, a pair of flags, or a check-then-act across an
  `await` also carries the state machine as a Machine JSON (arbiter-review `schema.md` section Machine) in its
  Decisions; `state-check` diffs it against the machine extracted from the code later.
- **Signals.** For each new failure path, an AC line `Signal: <how the owner will know this is not working>`. Then the
  SLI affected, the metrics added, renamed or removed, and the rules or dashboards that read them.
- **Rollout.** Flag key, kind (`release | experiment | ops | kill-switch | permission`), safe default, owner, expiry
  and the removal issue; or `no flag: <reason>`. Also whether the previous release can read what the new one writes
  (rollback).

A function-level AC may be written as a pre/postcondition in the repo's contract style (PEP 316 docstring,
`kani::requires`/`ensures`, JSDoc `@pre`/`@post`). It comes from the owner's words or the issue text, never from the
code. Offer "model + theorem + differential test" as an option only for a core the owner names; never by default.

## Report shape
Return exactly this block. A host file may add sections.
```
STATUS: NEED_FACTS | ASK | CONFIRM | READY
PLAYBACK: Goal · Why · Appetite · Problem · Non-goals (not now | never) · Rules C<k> (EARS · complement · must not) · Entry points EN<n> · Examples so far · State chart (stateDiagram-v2, lifecycle only)
LEDGER: - L<n> [must|example|preference|later|aside] "<owner words>" → <reading>      (round 1 and when changed)
IMPACT USE: - I<n> → AC<m> still | out of scope: not now|never | behaviour change: <test path> flips | Q<n>
BRIEFS: (NEED_FACTS) 1-4 fact-only scout briefs
DECIDED: - V<n>. <question?> → <option> · axis: <axis> · lean: <lean line> · why: <one line>
LEARNED: - <axis> | <simpler|richer> | <context, ≤ 12 words> | <preference in words, ≤ 20 words>   (one per override in the last answers)
QUESTIONS: ### Q<n>. <question?> / Today: … (path:line) / Options: A) <≤5-word label> — how · Pros · Cons · axis: <depth|breadth|cost|reversibility|none> · scope: simpler|richer|neutral / Recommended: <letter> — <why, source URL> / Gate: owner-only | irreversible | split / Affects: <AC, scope or contract line>
EXPLANATION: ### Q<n> — level <k>
EXAMPLES: - E<n> (C<k>|AC<m>) [approved (owner, <date>) | unconfirmed (planner)]: given …, when …, then U: … · P: … · S: … · N: …
ACS: - AC<n> (<test layer>; E<k>[, E<j>]): <feature> › <rule> › <case>
DRAFT: (READY) per the host's template, else Goal, Why, Appetite, ACs, Examples, Entry points, Decisions, Invariants (always/never), Signals, Rollout, Impact, Out of scope, Assumptions
```
- `Gate:` names which ask-gate condition the question passed: `owner-only` (1), `irreversible` (2), `split` (3).
- In EXAMPLES, U is user-visible, P persisted, S side-effect, N negative (what must not happen).
