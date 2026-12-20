# Plan report

After every round, write the state file as a visual-report draft of kind `plan` (visual-report
`references/kinds.md`, template `templates/plan.vr.md`) at `<state-dir>/plan-<slug>.vr.md`, and render it, passing
`--copy-to` (with `--keep-days 30`) through.

| Report part | From the state file |
|---|---|
| `@status` | `running` while the planner is asking, `partial` while it waits on the owner, `done` once filed |
| `@needs` | each open Q as `decide`; each V not yet kept as `decide`; each unconfirmed example as `check`. Each row starts with its id (`Q4.`, `V2.`, `E3.`) and links to it (`#q4`, `#v2`, `#e3`) |
| "What do you need to answer?" `@questions` | each open Q from the last QUESTIONS block: id, question, axis, why (the recommendation's why), then one `option` row per option with the recommended one marked; each V not yet kept from DECIDED, its decided option marked |
| "Which examples pin the behaviour?" `@examples` | `## Examples`: id, given, when, then (input → outcome: leave when empty), `approved` or `unconfirmed` |
| "How does it roll out?" `@graph` | one `requirement` node per intention; edges from the host's dependency lines |
| "What does it touch?" `@graph` | the edited modules with a `change` mark, and the affected modules from `## Impact` |
| behaviours at risk table | the test paths in `## Impact` and the behaviour-change lines |
| "What was decided, and by whom?" table | `## Decisions` and `## Veto`: decided by owner, owner model (axis: lean) or recommendation accepted |
| `@trace` | `## Acceptance criteria`: id = AC id, requirement = test path, status `check` until the test exists |
| "What changed since the last round?" (fold) | the last `## Round log` entries |
| "What is still unknown?" (fold) | `## Unknowns` and `## Assumptions` |

If the render fails a budget (words or panels), move the round diff and the unknowns into folds (`{#id fold}`) before
cutting content. Never show a decision as the owner's when the owner model made it.
