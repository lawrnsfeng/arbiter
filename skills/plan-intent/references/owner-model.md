# Owner model

The owner model records how the owner leans, so a planner asks only what the leans cannot answer. It is one file shared
by every plan; `arbiter owner path` prints where.

## Axes and tags
- **Axes:** `depth` (how much each part does), `breadth` (how many parts or cases), `cost` (money, storage, time,
  dependencies), `reversibility` (how hard the choice is to undo).
- **Seed values:** `simpler`, `richer`, `ask`.
- **Option tags (`scope:`):** `simpler`, `richer`, `neutral`.
- **Picked values:** a tag, or `free` for a free-text answer.

## Commands
- `arbiter owner show [--context TEXT] [--k 5] [--json]`: the seed, each axis' lean with its override counts, and the
  preferences nearest the context.
- `arbiter owner lean AXIS`: `<value> (learned k/n)`, `<value> (seed)` or `unknown`. A learned lean needs at least 5 of
  the last 50 overrides on that axis, with one value at a share of 0.75 or more.
- `arbiter owner seed [--depth V] [--breadth V] [--cost V] [--reversibility V]`: set the seed; `none` removes an axis.
- `arbiter owner record --plan SLUG --question TEXT --axis A --recommended TAG --picked TAG`: record one answer.
- `arbiter owner prefer --axis A --lean simpler|richer --context TEXT --text TEXT`: record one learned preference.
- `arbiter owner path`: the file.

## Ask gate
Ask a question only when one of these holds:
1. The answer needs knowledge only the owner has: a domain fact, or taste on an axis whose lean is `unknown`.
2. An option changes a route or payload, migrates or deletes data, or adds a secret or dependency. These questions sit
   on axis `cost` or `reversibility`, and are always asked, whatever those axes' seed or learned lean says.
3. Two options pull on two axes in opposite lean directions.

Decide every other question by the lean of its axis, and list it under DECIDED. The recommendation always follows the
lean, never "the simplest". Never decide an option on axis `cost` or `reversibility`, unless the owner has delegated
the remaining questions: then take the recommendation and list it under Assumptions.

## Veto deck
Put the DECIDED items to the owner after the round's questions:
- **Under omp:** one `ask` form with a single checkbox group, "Overturn any of these?", one unchecked checkbox per V
  item (label: the question and the option decided). Unchecked means kept. Never a `<booldeck>`: its card UI lags
  badly over a remote session (owner, 2026-12-22).
- **Under Claude Code:** AskUserQuestion with multiSelect, "Overturn any of these?", 3 items per question, repeated
  until every item is shown.
- **Overturned:** the item becomes a question in the next round.
- **Kept:** its D-entry reads `Decided by: owner model (<axis>: <lean>), not vetoed (owner, <date>)`.

## Recording answers
- For every answered question with a tagged option, run `arbiter owner record` with the recommended option's tag and
  the picked option's tag.
- A free-text answer records `--picked free`.
- An override (picked differs from recommended) yields a LEARNED line in the next round; run `arbiter owner prefer`
  with it.
