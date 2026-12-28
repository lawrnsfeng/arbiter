# Feature map: `e2e/features/`

A per-repo map of the user-facing behaviour, kept next to the e2e suite. An agent reads the index, opens the area files
whose source paths match the change, and drives what they list. Shape from poteto's verification-skill example and
pstack's create- and maintain-verification skills (`research/research-verification-map.md`, keys `[VM-n]`).

## Rules
- **Behaviour-level, runnable without reading source.** Each entry names user paths, stable handles (roles, labels,
  test ids, commands, routes), required state and observable proof; no implementation details [VM-1] [VM-3].
- **Split a file when a section needs its own preconditions** [VM-1].
- **A map entry never supplies an expected value.** The map is written from the running app and can describe a bug as
  a feature. Expected values come from the requirements only (e2e-design ground rule). The map supplies entry points,
  drivers and traps.
- Every entry point an area lists is driven, or named as unreachable with its blocker; a skipped entry point is never
  reported as verified through another path [VM-3] [VM-7].

## `e2e/features/README.md`
```markdown
# <app> feature map

<one paragraph: what the app is, how to start it for verification, how to tell it is ready>

## Areas

| area | file | source paths |
|---|---|---|
| <area-id> | [<area-id>.md](<area-id>.md) | `<glob>`, `<glob>` |

## Sweep order

1. <area-id>: <what a broad regression walk drives here>
```
- `area` is a kebab-case id. `file` links the area file in this directory.
- `source paths` are globs relative to the repo root, each in backticks: the files whose change can change the area's
  behaviour. The judge's map-drift check reads them; a glob that matches nothing is itself drift.
- `## Sweep order` is the top-to-bottom order for a whole-app regression walk [VM-3].

## Area file: `e2e/features/<area-id>.md`
An H1 title and one paragraph of user-visible behaviour, then exactly these H2s, in this order:

1. `## What exists`: the sub-features, one bullet each, as `<id>: <one line>`.
2. `## How a user reaches it`: every entry point (route, link, menu, key, command, history move, deep link).
3. `## How to drive it`: starts with `Preconditions:`, then bullets pairing each user action with the exact harness
   command or locator the e2e tests use and the observable result to read.
4. `## What usually lies`: traps that waste or fake a run (two paths that look the same, state set by code rather
   than computed, async end states).
5. `## Evidence`: what a proof captures per action: the action and the resulting state, side effects, and a
   reload or history round trip where the area needs one [VM-2] [VM-5].

Example: `research/examples/verification-map/features/`.
