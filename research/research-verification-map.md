# Verification map: what does a per-repo feature map give an agent that proves app behaviour, and how should e2e-design build and keep one?

Date: 2026-12-28. Keys: `[VM-n]`. Ledger: T-78. Issue: none.

## 1. Scope and reading depth

- poteto's example repository `[VM-1]`-`[VM-4]`:
  - its `README.md` `[VM-1]`: full;
  - `.cursor/skills/verify-atlas/SKILL.md` `[VM-2]`: full;
  - `references/features/README.md` `[VM-3]`: full;
  - feature files `[VM-4]`: `sign-in.md` and `toasts.md` read in full; all 34 downloaded and counted for tokens
    (`token-cost.out`), the other 32 not read.
- Cursor's pstack plugin (a set of agent skills in `cursor/plugins`) `[VM-5]`-`[VM-7]`:
  - `pstack/skills/create-verification-skill/SKILL.md` `[VM-5]`: full;
  - `pstack/skills/maintain-verification-skill/SKILL.md` `[VM-6]`: full;
  - `create-verification-skill/references/feature-map-example/README.md` `[VM-7]`: full. Its `create-note.md` and
    `search.md` were not read.
  - Neither index carries source paths: entries are a link and a one-line description `[VM-3]` `[VM-7]`. The
    `source paths` column in this research's map is arbiter's addition, for drift checks.
- Repository metadata `[VM-8]`: GitHub API on 2026-12-28.
- devrem (the owner's agent toolkit for remedy and remembrance, `~/relic/devrem`): only the frontmatter description of
  `agents/ui-tester.md`; `skills/planner/SKILL.md`, `agents/rust-engineer.md` and `agents/go-engineer.md` were not read.
- Not read: any other pstack skill for this topic; the driver script `control-atlas.mjs`, which the example omits on
  purpose `[VM-1]`.
- Inside arbiter: `skills/e2e-design/SKILL.md` (inputs, harness choice, procedure, outputs),
  `skills/e2e-design/references/obligations.md`, `skills/e2e-judge/SKILL.md`, and the T-77 fixture
  (`research/examples/ui-fuzzing/app/`): one static page with a counter and a two-view list, and two planted bugs.
  Bug A: three `+` presses then Escape throws an uncaught `TypeError`. Bug B: after the browser's Back to the list, one
  Delete removes one row but lowers the item badge by two.

## 2. What it is

A verification map is a small set of Markdown files kept in the repo, which an agent reads before it drives the
running app to prove a change. It has an index and one file per user-facing area `[VM-1]` `[VM-3]`. The example's
README says each file "answers the same four questions: what exists, how a user reaches it, how to drive it with the
harness, what usually lies" `[VM-1]`; its four H2s are `Sub-features`, `How to get to it (user POV)`,
`Driving it with <harness>` and `Gotchas` `[VM-3]` `[VM-5]`. The index also gives a sweep order: "Walk this map top to
bottom for a broad regression" `[VM-3]`.

The map sits inside a project-local verification skill with five parts: launch, doctor (a read-only "is this instance
worth driving?" check), drive, evidence, cleanup `[VM-5]`. The example's SKILL.md lists the same parts as "launch,
doctor, drive, prove, clean up" `[VM-1]`.

What it cannot do: tell right from wrong. The map is written from the app's observed behaviour `[VM-5]` (§1 "Interview
the repo"), so a map can describe a bug as a feature `[INFERENCE]`.

Example, `research/examples/verification-map/`: a map of the T-77 fixture page in `features/` (an index with an
`## Areas` table and a `## Sweep order`, plus `counter.md` and `list-detail.md` with five sections: the four questions
plus `## Evidence`), a regressed copy of the page (`app-regressed/`), a two-arm agent run (`arms.out`), a drift check
(`drift.out`) and a token count (`token-cost.out`).

## 3. Findings

**Q1. Structure.**

- Launch must reach "a usable state from an empty data dir"; "Ready means usable, not just that a process answers"
  `[VM-5]`.
- Doctor is "one read-only check"; agents run it first "whenever anything looks off" `[VM-5]`. The example: "A video
  against a stale bundle is not evidence" `[VM-2]`.
- Drive uses "real selectors/commands from this repo", preferring "stable handles (ARIA labels, data attributes,
  prompt strings, route paths) over coordinates" `[VM-5]`.
- Evidence: "capture the action and the resulting state, not just the final screen; verify side effects ... alongside
  what's visible; mocks only where a production boundary already isolates the external system" `[VM-5]`. The example
  adds "a reload / switch-away round trip" `[VM-2]`.
- Cleanup: "kill what you started"; cleanup "removes instances and scratch state, never the evidence" `[VM-5]`.
- Feature files stay "behavior-level, grounded in selectors or visible state, and short enough to run without reading
  source"; split a file "when a section starts needing its own preconditions" `[VM-1]` `[VM-3]`.
- Coverage is per entry point: "Exercise every reachable entry point, mode, enabled gated variant, and the success,
  cancel, error, empty, and persistence paths the change can affect" `[VM-3]`; "a proof that drives one convenient
  entry point is incomplete when the map lists others" `[VM-5]`.
- An unreachable path is named with its blocker (account, OS, entitlement, native driver), and the closest real path
  is covered instead `[VM-3]`.
- The pstack sample map adds: "Do not report a skipped entry point as verified through a different path", and a
  `Driving it with <harness>` section that "starts with `Preconditions:`" `[VM-7]`.

**Q2. What carries over into e2e-design.**

| Map part | e2e-design today | Carry-over |
|---|---|---|
| "How a user reaches it": every entry point `[VM-3]` | `## Entry points` (`EN<n>`, e2e-design's id for one way a user reaches a behaviour) come from the requirements only (SKILL.md Inputs step 1) | entry points the requirement does not list become extra `EN<n>`, marked as coming from the map `[INFERENCE]` |
| "Driving it with ...": exact commands and locators `[VM-5]` | the harness is chosen per run (Harness choice) and locators are role/label/test-id (Procedure step 8) | the map records the commands and locators the tests use, so the next run and the next agent reuse them `[INFERENCE]` |
| Evidence: action + resulting state + side effects + round trip `[VM-2]` `[VM-5]` | the four-part oracle U/P/S/N (user-visible, persisted, side-effect, negative) and the channel inventory (Procedure steps 3 and 6) | already stronger in e2e-design: the oracle names every channel; nothing to import `[INFERENCE]` |
| "Gotchas" / "what usually lies" `[VM-3]` | the determinism and reachability rules (Procedure steps 8-9) | a per-area list of traps; input to unhappy-path walking `[INFERENCE]` |
| Sweep order `[VM-3]` | none: e2e-design works per requirement | a whole-app regression order, used by a judge or a UI tester `[INFERENCE]` |

The one thing that must not carry over: expected values. e2e-design's ground rule is "Expected outcomes come from the
requirements only, never from the code or the running app" (`skills/e2e-design/SKILL.md`). A map is written from the
running app `[VM-5]`, so it can supply entry points and drivers but never an expected value `[INFERENCE]`.

**Q3. How a stale map is detected.**

- pstack's answer is a periodic pass: one read-only source reader per feature file flags "likely doc drift with
  citations", then one live session drives every feature; drift in the map is fixed, a broken app is reported, never
  papered over `[VM-6]`. The example puts it in one line: "Drift gets fixed in the same PR as the UI change, or by a
  maintain-verification pass" `[VM-1]`.
- A cheap, model-free check works when each area lists its source paths: an area whose source files changed since a
  base while its own file did not is a drift candidate. `drift.out` shows it on the fixture: no change → `none`; the
  Back link edited in `app/index.html` → both areas listed (both cover that file); both area files touched → `none`.
  This is a necessary signal, not a proof: touching an area file silences it whether or not the text was fixed
  `[INFERENCE]`.

**Q4. Token cost.**

- The example's rationale: "Agents pay for every token they reread"; a map is "Scoped. Open one feature file for the
  change under test, not the whole corpus" `[VM-1]`.
- Measured read cost of the map files only, not of an agent run (`token-cost.out`, tiktoken `cl100k_base` as a proxy
  for the model's tokenizer): the Atlas map (the example's fictional desktop app) has 34 area
  files of 156-1,208 tokens; README plus one mean area is 1,713 tokens against 11,623 for the whole map (6.8x). The
  two-area fixture map: 736 against 1,145 (1.6x). With two data points, the saving looks larger for more areas `[INFERENCE]`.
- The two-arm run (`arms.out`, n=1 each, an anecdote): both arms found all three defects in the regressed page (the
  planted Back-link regression and T-77's Bugs A and B). In this one run each, the arm with the map used more tokens: 220,586
  total (6 requests, $0.38) against 140,148 (4 requests, $0.31), and 42.6 s against 31.4 s. Most of each total is cache reads
  (183,887 and 107,982), the context re-read on every request (`arms.out`). The arm without the map
  read the page's inline script in the browser, which an 89-line page makes cheap `[INFERENCE]`. The map arm ran "every recipe in the
  feature map", including passing ones (`arms.out`).
- Bias in that run: the map was written by the same agent that planted Bugs A and B (stated in the examples README), so
  its "What usually lies" bullets point near them (`features/counter.md` on Escape after three increments,
  `features/list-detail.md` on the two Back paths and the badge). The planted regression itself (the Back link) is covered only by a "How to drive it" step.

## 4. Tools and current practice

| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
|---|---|---|---|---|
| verification-skill-example | any (Markdown) | sample project-local verification skill and a 34-file feature map of a fictional desktop app | 366 stars, last push 2026-07-30, poteto | `[VM-1]` `[VM-8]` |
| pstack `create-verification-skill` | any | generates a verification skill (launch, doctor, drive, evidence, cleanup) and seeds a 3-5 area map, then proves it once end to end | in cursor/plugins: 28,119 stars, last commit to the skill 2026-10-12, Cursor | `[VM-5]` `[VM-8]` |
| pstack `maintain-verification-skill` | any | periodic pass: per-feature source readers, one live pass over every feature, at most one PR of proven map fixes | same repository | `[VM-6]` `[VM-8]` |
| `drift.py` (this research) | any repo with git | lists areas whose source globs changed while their area file did not | example only | `drift.out` |

## 5. SDLC map

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | The map's entry points show the planner every way a user reaches the area a change touches | devrem planner (`~/relic/devrem/skills/planner/SKILL.md`); no proposal yet | none `[INFERENCE]`: the planner was not read |
| Design review | n/a: the map describes the running app, not a design | n/a | n/a |
| Implement | The implementer drives the area file's recipes before handing back `[VM-2]` | devrem `agents/rust-engineer.md`, `agents/go-engineer.md` (proposed P4) | none `[INFERENCE]`: the agents were not read |
| Code review | Map drift: a change to an area's sources without a change to its area file is listed | e2e-judge (`skills/e2e-judge/SKILL.md`, P3) | none |
| Test | e2e-design reads the map for extra entry points (P1) and, with `--map`, writes and updates it (P2); the map never supplies expected values | `skills/e2e-design/SKILL.md`, `skills/e2e-design/references/feature-map.md` (new) | `skills/e2e-design/SKILL.md` Inputs step 1 (`EN<n>` from requirements only) |
| Release | The sweep order is the regression walk before a release `[VM-3]` | devrem `agents/ui-tester.md` (proposed P4) | `ui-tester.md` checks "the routes the spec touches" (its description) |
| Operate | n/a: the map is for driving a build, not for watching production | n/a | n/a |
| Maintain | A periodic pass re-drives every area and fixes drift `[VM-6]` | proposed P5: a `--maintain` mode of `skills/e2e-design/SKILL.md` | none |

## 6. Relation to the other booked topics

- T-77 UI fuzzing: a Bombadil run needs to know how to start the app and which entry points matter; the map's
  launch and "How a user reaches it" give both. The map's recipes are scripted; Bombadil explores between them
  `[INFERENCE]`.
- T-79 findings to rules: a recurring "what usually lies" bullet is a candidate for a deterministic check, the same
  promotion T-79 studies for review findings `[INFERENCE]`.
- T-54 contract tests and the e2e-design layers: unchanged; the map adds entry points, not layers.

## 7. Proposals

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| P1 | e2e-design reads `e2e/features/` when it exists: area files whose source paths match the surface add their "How a user reaches it" items as extra `EN<n>` (text prefixed `map: `); expected values never come from the map | proposed | `[VM-3]` `[VM-5]` (every entry point; "incomplete when the map lists others"); arbiter's ground rule. Size: no data | `skills/e2e-design/SKILL.md` Inputs step 3 | dry use on a repo with a map: the obligations gain `map:` entry points and no expected value cites the map |
| P2 | `e2e-design --map`: create `e2e/features/README.md` if absent and create or update the area file of every area the obligations touch, with the harness commands and locators the tests use | proposed | `[VM-1]` `[VM-5]`; `features/` here written by hand in that shape. Size: one map | new `skills/e2e-design/references/feature-map.md`; SKILL.md procedure step 12 | run on the next remedy UI issue; count how often the next run reuses the map |
| P3 | e2e-judge "Map drift": list areas whose source globs match the diff while their area file is unchanged; reported, not graded | proposed | `drift.out` (3 states, expected lines). `[VM-6]` maintain loop as the heavy alternative. Size: one scripted demo | `skills/e2e-judge/SKILL.md` new step and `### Map drift` output | dry run in a scratch repo, as `drift-demo.sh` |
| P4 | devrem implementers and ui-tester drive the area file's recipes for the areas a change touches, and ui-tester uses the sweep order before a release | proposed | `[VM-2]` proof bar; `[VM-3]` sweep. Size: no data, a source claim only | devrem `agents/{rust-engineer,go-engineer,ui-tester}.md` | owner decision; measure on one remedy UI issue |
| P5 | A maintain pass for `e2e/features/`, run on demand, shaped like pstack's: source readers per area, one live pass, one PR of proven fixes | proposed | `[VM-6]`. Size: no data | a `--maintain` mode of `skills/e2e-design/SKILL.md` | owner decision; cost one run on remedy |

## 8. Risks and open questions

- **The map can encode a bug.** It is written from the running app `[VM-5]`; using it as an oracle would break
  e2e-design's ground rule. The rule "a map entry never supplies an expected value" has to be explicit.
- **Cost on small apps.** In one run each on the fixture, the map arm spent more tokens than the arm without it (§3 Q4).
  The map may pay when the app is large (its read cost is 6.8x lower than the whole map on Atlas; no agent run measured
  that) or when the source is not readable from the UI `[INFERENCE]`.
- **Drift signal is shallow.** Touching an area file silences the check whether or not it was fixed (§3 Q3).
- **Glob rot.** Source paths in the `## Areas` table go stale on renames; a glob that matches no file is itself drift
  `[INFERENCE]`. `drift.py` does not check it.
- **Open:** does the map help when the agent cannot read the source through the UI (a compiled WASM bundle such as
  remedy's Dioxus web build)? Not measured.
- **Open:** n=1 per arm. A real measurement needs several apps and several regressions per app.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| VM-1 | verification-skill-example README | poteto (Lauren Tan) | last push 2026-07-30 | https://github.com/poteto/verification-skill-example | full |
| VM-2 | verify-atlas SKILL.md | poteto | last push 2026-07-30 | https://github.com/poteto/verification-skill-example/blob/main/.cursor/skills/verify-atlas/SKILL.md | full |
| VM-3 | Atlas feature map index (features/README.md) | poteto | last push 2026-07-30 | https://github.com/poteto/verification-skill-example/blob/main/.cursor/skills/verify-atlas/references/features/README.md | full |
| VM-4 | Atlas feature files | poteto | last push 2026-07-30 | https://github.com/poteto/verification-skill-example/tree/main/.cursor/skills/verify-atlas/references/features | `sign-in.md`, `toasts.md` full; 32 others counted only |
| VM-5 | pstack create-verification-skill | Cursor | last commit 2026-10-12 | https://github.com/cursor/plugins/tree/main/pstack/skills/create-verification-skill | SKILL.md full |
| VM-6 | pstack maintain-verification-skill | Cursor | fetched 2026-12-28 | https://github.com/cursor/plugins/tree/main/pstack/skills/maintain-verification-skill | SKILL.md full |
| VM-7 | pstack feature-map-example README | Cursor | fetched 2026-12-28 | https://github.com/cursor/plugins/tree/main/pstack/skills/create-verification-skill/references/feature-map-example | README full; `create-note.md`, `search.md` not read |
| VM-8 | Repository metadata (GitHub API) | — | 2026-12-28 | api.github.com/repos/{poteto/verification-skill-example,cursor/plugins} | metadata |
