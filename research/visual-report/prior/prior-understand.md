# Prior art: Understand-Anything — selection and component Q&A

Clone: `/tmp/vr-prior/Understand-Anything` at `0d4ee57` (2026-12-12). Paths below are relative to
`understand-anything-plugin/` unless they start with `docs/` or `README.md`. `GV` = `packages/dashboard/src/components/GraphView.tsx`,
`NI` = `.../components/NodeInfo.tsx`, `CN` = `.../components/CustomNode.tsx`, `ST` = `packages/dashboard/src/store.ts`.
Scope: per the brief, the whole-repo graph is not re-argued (see `research/research-visual-report.md` §3.2).

## 1. Drawing pipeline and look

- **Who decides geometry: a layout engine, never the model.** The LLM pipeline writes `knowledge-graph.json`
  (nodes, edges, layers, tour; `packages/core/src/types.ts:54-103`); the dashboard lays it out at view time.
- **Engines.** Structural view: elkjs `layered`, `DOWN`, `LAYER_SWEEP` crossing minimisation, `ORTHOGONAL` routing,
  layer gap 80, node gap 60, group padding top 40 (`packages/dashboard/src/utils/layout.ts:75-84`; bundled ELK
  `utils/elk-layout.ts:1,231`). It runs in two stages: containers (folders) first, then children of an expanded
  container (`GV:387`, `GV:861`). Domain view: ELK with direction override (`DomainGraphView.tsx:196-200`). Knowledge
  view: d3-force in a web worker (`KnowledgeGraphView.tsx:114,177`). dagre remains as a fallback (`utils/layout.ts:27-51`).
- **ELK routes are thrown away.** Edges are React Flow edges without a `type` (`GV:1260-1267`, `GV:1278-1285`), so
  React Flow draws its default bezier from the bottom handle to the top handle (`CN:157-196`). `rg "sections|bendPoints"`
  over `elk-layout.ts` and `GV` finds nothing. [INFERENCE] ELK's orthogonal routing is computed but not shown.
- **Node style.** A card 280×120 for layout (`utils/layout.ts:5-6`), drawn 180–220 px wide (`CN:148`): a 4 px
  left colour bar by node type (`CN:8-36,152-155`), an uppercase type label, a mono complexity word (`CN:165-171`),
  the name cut at 24 characters (`CN:143-144`), a 2-line summary (`CN:187-189`), a drop shadow (`CN:148`).
- **Colour and theme.** Dark by default with a gold accent hard-coded as `rgba(212,165,116,…)` in edge styles
  (`GV:604-607`, `GV:1265`, `GV:1309`). Layers use a fixed palette indexed by layer order
  (`components/LayerLegend.tsx:5,15,42`). Dotted canvas, zoom controls and a minimap (`GV:1578-1584`).
- **Density control.** Edges between collapsed containers are aggregated: label = edge count, stroke width
  `min(1+log2(count+1), 5)` (`GV:602-615`). Edge labels are the raw edge type, e.g. `imports` (`GV:1264`).
- **Spec vs code drift.** The spec promises Monaco and a chat panel (`docs/superpowers/specs/2026-03-14-understand-anything-design.md:118-139`);
  the dashboard depends on `prism-react-renderer`, not Monaco (`packages/dashboard/package.json:25`), and
  `rg -i chat packages/dashboard/src` outside `locales/` finds no chat component.

## 2. Selection and links

- **What is static by default.** Nothing is dimmed until a node is selected; search hits get a ring scaled by score
  (`CN:115-124`). Click on the canvas background clears the selection (`GV:1531-1533`).
- **Select = click.** In the overview a click drills into a layer; in a layer a click calls `selectNode`
  (`GV:1517-1529`). Selection pushes the previous node to a history stack (`ST:397-408`).
- **What selection highlights.** One neighbour set, built from edges in both directions (`GV:1133-1140`):
  - selected node: `ring-2` accent plus glow (`CN:111-112`);
  - 1-hop neighbours: thin gold ring (`CN:138-139`, flag at `GV:1188`);
  - every other node: `opacity-20` (`CN:136-137`, flag at `GV:1189`);
  - incident edges: stroke 2.5, opacity .8, bold label, **animated** dashes (`GV:1304-1309`);
  - other edges: opacity .08, label faded (`GV:1312`).
  - Containers holding the selection or a neighbour light up too (`GV:1102-1122`).
- **Upstream vs downstream.** The graph does not distinguish them: one colour for in and out edges (`GV:1304-1309`).
  Only the side panel does: each connection row gets `→` when the node is the source and `←` when it is the target
  (`NI:537`), plus a directional verb from a per-edge-type table, e.g. `calls` / `called by`, `imports` / `imported by`
  (`packages/dashboard/src/locales/en.ts:239-251`; lookup `NI:43-53`).
- **Focus mode** ("Showing neighborhood"): a button in the panel (`NI:391`) filters the layer to the node and its
  1-hop neighbours and re-runs layout (`GV:482-496`, `ST:520-531`); a pill at the top clears it (`GV:1546-1556`).
- **Path between two nodes.** `PathFinderModal` runs BFS over edges taken in both directions and lists the shortest
  path; clicking a path node selects it (`components/PathFinderModal.tsx:51-106`). Shortcut `p` (`App.tsx:429-434`).
- **Camera.** On selection the view fits the selected node (`GV:209-232`); tour steps fit all highlighted nodes (`GV:113-204`).
- **Keyboard and a11y — weak.** React Flow selection and edge focus are turned off (`elementsSelectable={false}`,
  `edgesFocusable={false}`, `GV:1569-1571`); `CustomNode` is a plain `div` with `onClick` and no `tabIndex`, role or
  key handler (`CN:147-150`). Only container nodes are keyboard-operable (`role="button" tabIndex={0}`, Enter/Space,
  `ContainerNode.tsx:41-58`). Global keys: `Esc` clears selection, `/` search, `←/→` tour steps, `d f e p ?`
  (`App.tsx:327-439`). The hover tooltip with in/out counts (`NodeTooltip.tsx:48-95`) is never imported
  (`rg NodeTooltip packages/dashboard/src` finds only its own file) [INFERENCE: dead code].
- **Diff overlay.** Changed nodes get a ring, 1-hop "affected" nodes a thin ring, the rest fade (`CN:127-133`;
  flags `GV:589-591`); affected = 1-hop neighbours of changed nodes (`src/diff-analyzer.ts:53-72`).
- **Persona modes.** Three buttons: Overview / Learn / Deep dive (`PersonaSelector.tsx:10-26`). In code the effect
  is small: `non-technical` hides function and class nodes (`GV:455-462`); `junior` opens the Learn panel
  (`App.tsx:447-455`). The spec's larger panel changes (`spec:143-146`) are not visible in this code.

## 3. Questions and details on a component

**3.1 What a selected node shows (static, pre-generated).** The side panel `NodeInfo` (`App.tsx:450`) renders, in order:
- back button + last 3 visited nodes as a breadcrumb (`NI:341-375` region, starting `NI:341`);
- type badge, complexity badge, name, Focus button (`NI:378-399`);
- `summary` — 1–2 sentences of purpose and role (`NI:405`; authoring rule `agents/file-analyzer.md:186-187`);
- file path with `L<start>-<end>` and an "Open code" button (`NI:409-428`);
- `languageNotes` as a collapsible "Language concepts" box (`NI:433`);
- tags as pills (3–5 hyphenated tags per `agents/file-analyzer.md:205-206`);
- domain nodes: entities, business rules, cross-domain interactions (`NI:157-200`; fields `core/src/types.ts:32-38`);
  knowledge nodes: wikilinks and backlinks (`NI:65-110`);
- "Defined in this file (N)": child function/class nodes with their summaries, clickable (`NI:491`);
- "Connections (N)": one row per edge with arrow, verb and the other node; a click navigates there (`NI:529-544`).

**3.2 Code lessons — the "explain this code" feature that ships as data.** An agent (`agents/code-lesson-writer.md:1-57`)
writes `code-lessons.json`: per file an `overview` (2–5 sentences) and 2–10 `sections`, each `{title, lineRange,
explanation (2–6 sentences, markdown), tourOrder?}` read from the real source (`code-lesson-writer.md:40-53`; types
`core/src/types.ts:105-126`). The code viewer shows them beside the source; a section click highlights its lines and
scrolls there, and a section linked to a tour step shows "Tour step N" (`components/CodeViewer.tsx:286-298,335-345`,
render around `CodeViewer.tsx:518-561`). Agent output is normalised defensively: bad sections dropped, max 10 per file
(`utils/codeLessons.ts:3,39-97`).

**3.3 Tours.** A tour is 5–15 steps `{order, title, description (markdown), nodeIds[], languageLesson?}`
(`core/src/types.ts:97-103`; `agents/tour-builder.md:4-5,213`). Order comes from a script's BFS from entry points and
fan-in/fan-out ranks (`tour-builder.md:61,79-84,217`); a step must introduce concepts before later steps use them
(`tour-builder.md:216`). A step highlights **several** nodes (`ST:625,647`) and lists them as clickable "Referenced
Components" pills (`components/LearnPanel.tsx:170-190`); step dots and prev/next, with `←/→` keys (`LearnPanel.tsx:194-226`).

**3.4 Asking free questions — needs a live model, never in the dashboard.**
- `/understand-chat "<q>"` is a terminal skill: the agent greps the graph for name/summary/tags hits, adds 1-hop
  edges (upstream and downstream named separately) and the layer, then answers "link concepts to actual code
  locations" (`skills/understand-chat/SKILL.md:53-70`).
- The library form builds the same context: search top 15 nodes, expand 1 hop, keep edges inside that set, add
  layers (`src/context-builder.ts:25-80`), format as Markdown (node name, type, file, complexity, summary, tags,
  language notes; edges as `A --[type]--> B: description`, `context-builder.ts:85-147`), and wrap it in a fixed
  system instruction (`src/understand-chat.ts:8-28`).
- "Explain this component": `buildExplainContext` takes `path` or `path:function`, collects `contains` children,
  1-hop neighbours, edges and the layer (`src/explain-builder.ts:22-103`); `formatExplainPrompt` emits a Markdown
  brief ending in 5 fixed questions: what and why, data flow, interactions, patterns, gotchas
  (`explain-builder.ts:108-196`). The `/understand-explain` skill also reads the real source file (`skills/understand-explain/SKILL.md:65-73`).
- The MCP server exposes the same as `understand_explain` and returns the prompt text, not an answer
  (`packages/mcp/bin/understand-anything-mcp.mjs:339-368`); the agent's own model answers.
- **Citing code.** Answers cite by file path and `lineRange` from the graph, by instruction only
  (`understand-chat.ts:18-20`; `SKILL.md:67-69`); nothing checks the citation. Before answering, both skills diff
  the graph's `gitCommitHash` against HEAD and warn when the graph is stale (`skills/understand-chat/SKILL.md:36-49`).
- **No per-node FAQ.** `rg -i "faq|questions?"` over `core/src/types.ts` and `agents/*.md` finds no question field.

**3.5 Offline/static status.**
- The spec says browsing, search and learn mode work offline from pre-generated data; chat needs the session or an
  API key (`spec:165-168`).
- The "standalone viewer" is still a server: Node HTTP on 127.0.0.1 with a one-time `?token=`
  (`packages/viewer/README.md:3,13-17`; `packages/viewer/bin/viewer.mjs:320-334`). Every data file is fetched at runtime
  (`App.tsx:57-74`; lessons `CodeViewer.tsx:37-58`; source `CodeViewer.tsx:63,267`).
- **Deep links:** none per node. The only URL parameters are `?token=` and `?onboard=force` (`App.tsx:49-54,80-94`).
- **Export:** a hand-built SVG of plain rectangles and straight lines on `#0a0a0a` (`components/ExportMenu.tsx:72-96`).
  It keeps no selection and no detail text.

## 4. Side-by-side render

No render, per the brief. Instead: which per-node content an agent can write at report time and ship inside one
offline HTML file. "Derive" means the renderer computes it from the graph rows; "Author" means the agent writes it.

| UA field / feature | Source | In a static report | How |
|---|---|---|---|
| `summary` (1–2 sentences) | `types.ts:60`; `file-analyzer.md:186-187` | Yes | Author, one cell per node |
| file path + `lineRange` | `types.ts:58-59`; `NI:409-428` | Yes, checked | Author `source=` id; our `@source path= lines=` is git-checked (plan step 6) |
| Connections with verb + direction | `NI:529-544`; `en.ts:239-251` | Yes | Derive from edges: `→ <label> X` (out), `← X <label>` (in) |
| Children ("defined in this file") | `NI:491` | Rarely | Derive from group membership when the node is a group |
| Layer / group name + description | `types.ts:88-94` | Yes | Derive from `group`; group description = author |
| `tags`, `complexity` | `types.ts:61-62` | Low value | Skip: no reader question needs them [INFERENCE] |
| `languageNotes` | `types.ts:63`; `NI:433` | Optional | Author only for explainer kind |
| Domain `businessRules`, `entities` | `types.ts:32-38` | Yes | Author as a short list under the node |
| Tour step with several `nodeIds` | `types.ts:97-103`; `ST:625` | Yes | Author; extend `@steps` node cell to a comma list |
| Code lesson sections (line-ranged notes) | `types.ts:105-126` | Yes, ≤12 lines | Author via `@code source= mark=`; one note per excerpt |
| Path finder (BFS) | `PathFinderModal.tsx:51-101` | Yes | Derive in page JS over ≤30 nodes; low value at our budgets [INFERENCE] |
| Explain prompt (5 fixed questions) | `explain-builder.ts:186-192` | As a copyable prompt | Derive prompt text; the answer needs a model |
| Free chat answer | `understand-chat.ts:8-28` | No | Needs a live model; out of scope for a static file |

## 5. Take / avoid for visual-report

Ranked by value to a report reader.

1. **Click / Enter selects a node; its edges and neighbours light up, split into upstream and downstream.**
   - `renderer/src/paint-graph.mjs:170`: change node `<g … tabindex="-1">` to `tabindex="0" role="button"`, with
     `aria-label="<label>, <n> in, <m> out"` and `aria-pressed`.
   - `renderer/assets/page.js`: add a handler per `svg.vr-graph`. On click, Enter or Space on `[data-node]`:
     add `.sel` to the node; add `.in` / `.out` to edges via the existing `data-from` / `data-to`
     (`paint-graph.mjs:150`); add `.nb` to neighbour nodes; set `hl-on` on the svg.
     Esc or a background click clears it. Reuse the `hl-on` dimming from `diagram.css:38`.
   - `renderer/assets/diagram.css`: style `.in` and `.out` with different dash patterns or arrows, not hue alone.
     Unrelated edges go to ~.25 opacity, not .08. Do not animate.
   - Evidence: UA neighbour set `GV:1133-1140`, edge restyle `GV:1304-1312`, node fade `CN:136-140`. UA shows
     direction only in the panel (`NI:537`). Its nodes are not keyboard-reachable (`GV:1569-1571`, `CN:147-150`),
     so do better than UA here. Animated dashes (`GV:1309`) and .08 edges (`GV:1312`) hurt legibility [INFERENCE].
2. **Static detail panel per node, opened by selection; a text list when no JS runs.**
   - `renderer/src/registry.mjs`: add one directive, `@notes diagram=<id>`. Rows: `node | summary | source?`.
     Errors: unknown node, duplicate node.
   - `renderer/src/components.mjs` or `page.mjs`: after the figure, render a `<dl class="node-notes">` with one
     entry per node, `id="<graph>-<node>-note"`. Each entry holds: summary; source chip linking `#src-n`;
     **derived** "Calls / Called by" lists from edges with their labels; group name.
   - `page.js`: on select, show the matching entry and scroll it into view. Point the node's `aria-describedby`
     at it.
   - Without JS, the `<dl>` reads as a glossary. `renderer/src/twin.mjs`: emit it as a table.
   - Evidence: UA panel order and contents, `NI:378-544`; summary authoring rule, `file-analyzer.md:186-187`.
3. **Deep link to a node:** `#<graph>-<node>` in the URL selects that node on load.
   - `page.js`: read `location.hash` on load and on `hashchange`.
   - Panel source chips and step items become `<a href="#g-n">`.
   - Evidence: UA has no per-node link (`App.tsx:49-54,80-94`), so a reader cannot point a colleague at one
     component. Our node ids already exist (`paint-graph.mjs:170`).
4. **A tour step may highlight several nodes.**
   - `registry.mjs` `@steps` node cell: accept a comma list.
   - `page.js:36-55`: loop `set()` over the list.
   - Validator: every id must exist.
   - Evidence: `TourStep.nodeIds[]` (`types.ts:101`) highlighted together (`ST:625,647`); the tour-order rule
     "concepts before use" (`tour-builder.md:216`) belongs in `references/writing.md`.
5. **"Ask about this" = a copyable prompt, no model in the page.**
   - On the note entry, a `data-copy` button (existing handler, `page.js:58`) copies a ~10-line Markdown brief:
     node label, summary, `file:lines`, in/out edges as `A --label--> B`, and the 5 explain questions.
   - The reader pastes it into their own agent. Works offline.
   - Evidence: `explain-builder.ts:108-196`; the MCP returns the same text for the agent to answer
     (`understand-anything-mcp.mjs:355-363`).
   - Lower rank: it adds UI and the answer is not in the report.
6. **Directional edge verbs in the text twin.** `twin()` in `paint-graph.mjs`: write `B ← A: label` lines under each
   node's "Called by" as well as `A → B`. Evidence: `en.ts:239-251` pairs every edge type with a reverse verb.

**Avoid.**
- Free chat inside the report: it needs a session or API key (`spec:166-167`).
- Free chat answers that cite code "by instruction" with no check (`understand-chat.ts:18-20`). Our git check on
  `@source` is stronger.
- Hover-only information (UA's tooltip is dead code, `NodeTooltip.tsx`). Keyboard and touch users never see it.
- Truncating names at 24 characters (`CN:143-144`). We wrap to 2 lines.
- Hard-coded rgba colours in TSX (`GV:1265,1309`). Keep colour in `DESIGN.md` tokens.
- Bezier edges over an orthogonal layout (`GV:1260-1267` vs `utils/layout.ts:81`).
- Focus mode with relayout (`GV:482-496`): it moves nodes under the reader. Dimming keeps the reader's place [INFERENCE].
- Persona switches: three modes that change little in code (`GV:461`, `App.tsx:447`). Our L0/L2 folds already cover this.
- `tags` and `complexity` badges: they cost space and answer no reader question [INFERENCE].

## 6. Licence and limits

- **Licence.** MIT, "Copyright (c) 2026 Yuxiang Lin" (`LICENSE:1-3`). We may copy ideas and small code with
  attribution. We copied nothing; section 5 describes behaviour only.
- **Limits.**
  - Shallow clone at one commit.
  - The dashboard was not built or run; every behaviour above is read from source.
  - Dead-code and "routes discarded" claims rest on `rg` results; they are marked [INFERENCE] where it matters.
  - React Flow's default edge type (bezier) is from memory of `@xyflow/react` v12 and was not checked in Context7.
  - `NI:341-375` and `NI:378-399` ranges are approximate block spans around the cited anchor lines.
  - Section 4 is a table, not a render, by the brief's instruction.
