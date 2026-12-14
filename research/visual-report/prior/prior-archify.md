# Prior art: archify — drawing, selection, per-component detail

Clone: `/tmp/vr-prior/archify`, HEAD `e49d268` (2026-12-12). Paths below are relative to the clone root unless they start with `research/` or `skills/` (arbiter repo). Viewer sources under `viewer/` are assembled into the shipped `archify/assets/template.html` (`viewer/README.md:3-17`), so the viewer citations describe the shipped HTML.

## 1. Drawing pipeline and look

**What the model writes.** One JSON candidate per diagram, validated against a JSON Schema (`archify/schemas/architecture.schema.json`): `components[] {id, type, label, sublabel?, tag?, change?, emphasis?, explanation?, sources?, href?|drilldowns?, pos?, size?}`, `boundaries[] {kind: region|security-group, label, wraps[]}`, `connections[] {from, to, label?, variant?, fromSide?, toSide?, route?, via?, labelAt?, change?, emphasis?}` (schema lines 95-185). Node type is one of 7 fixed tones: frontend, backend, database, cloud, security, messagebus, external (`archify/schemas/common.schema.json` `$defs.componentType`). Edge `variant` is default | emphasis | security | dashed (`$defs.variant`). The explainer page uses a Markdown draft with compact rows instead (`archify/references/explainer-authoring.md:145`, table at :229-245).

**Who decides geometry.** Archify's own code, no layout engine. There are no runtime npm dependencies, only `devDependencies` ajv and simple-icons (`archify/package.json`). Every import in `renderers/architecture` and `renderers/shared` is `node:*` or relative (grep run 2026-12-13). Two modes:
- The model places nodes itself (`pos`, `size`, or `row`/`col` in grid mode), and the renderer keeps those positions (`archify/references/authoring-defaults.md:15`). The skill gives the model placement rules: main path in reading order, a branch or store "directly above or below the node that owns" it so the edge is one straight segment, returns through an empty corridor (`authoring-defaults.md:19-21`). It also sets a fan-out spacing formula `32 + 14 × (k − 1)` px (:23) and a label-gap budget `6.5px × ASCII units + 21px` (:27).
- `"layout": {"mode": "auto"}` (the default for a fresh diagram, `archify/SKILL.md:42`). Hand-written placement in `renderers/architecture/automatic-placement.mjs` (~40 KB) and `automatic-placement-candidates.mjs` (~69 KB). Its constants are `canvasMargin = 48`, `horizontalGap = 92`, `verticalGap = 96`, `maximumRowWidth = 1000` (:8-13). Routing is also hand-written: `routing.mjs` (70 KB), `routing-readability.mjs` (61 KB) and `architecture-route-refinement.mjs`.
- The pipeline is compile → validate with automatic repairs → paint SVG → inject it into the fixed template (`renderers/architecture/render-architecture.mjs:20-50`). `finalize` then adds the `deliver`, `check` and real-browser `browser-check` gates (`archify/SKILL.md:47-52`; `archify/bin/cli/finalize-command.mjs:172`).

**SVG anatomy** (from our rendered `research/visual-report/prior/archify-architecture.html`):
- Node: `<g id="node-<id>" data-node-id data-node-label tabindex="0" role="button" aria-label="Focus <label>, <group>" aria-pressed="false" data-node-kind data-node-context>`. Inside it: `<title>label · group</title>`, an opaque `c-mask` rect, the tone rect `rx="8"` 128×60, an 11 px type sigil top-left and the label at 14 px weight 600 centred (`renderers/architecture/architecture-output.mjs:194-197`; `renderers/shared/utils.mjs:95-96`). Labels never wrap; they shrink toward a minimum size, and validation rejects a label that still does not fit (`renderers/shared/text-fit.mjs:1-17`). In our pr-change render the 17-char label drops to 12 px.
- Node stroke is `1.25px`. In dark mode the fill is `color-mix(tone 13%, mask)` and the stroke is `color-mix(tone 72%, mask)` (`renderers/shared/node-card-style.mjs:17-19`). Light fills are the tone at 15-20 % alpha (`viewer/css/01-theme.css:73-89`).
- Edges are orthogonal polylines with quadratic-arc corners (`Q`, `renderers/shared/geometry.mjs:1866`), stroke 1.5. Each edge carries `data-edge-from/to/label/key/id` and its route points in `data-composition-points`. Under each edge runs a "crossover halo": a copy of the path stroked in the mask colour at width + 4, which opens a gap where lines cross (`renderers/architecture/architecture-output.mjs:139-142`).
- Arrowhead is a filled triangle `0 0, 10 3.5, 0 7`, `refX 9`, one marker per variant (`renderers/shared/arrowhead.mjs:4`). Variant strokes: default `--arrow`; emphasis green; security dashed `5,5`; dashed `4,4` violet (`viewer/css/14-canvas.css:199-208`).
- Edge labels are a separate `<g data-detail="context" data-edge-*>` (same identity attributes as the path). The label sits on a mask rect, pill `rx 7px`, stroke `.75px` (`node-card-style.mjs:28`). Text is 10 px weight 500 with `textLength` + `lengthAdjust="spacingAndGlyphs"`, so long labels are squeezed (`architecture-output.mjs:154-158`). Labels sit beside the segment, not centred on it (screenshot `archify-architecture.png`).
- Groups (boundaries) are rects `rx 12` with a 3 % cloud tint and a cloud/lane stroke. The label is a 9 px chip at the top-left (`node-card-style.mjs:20-27`). Background is a 40 px grid pattern (`renderers/shared/utils.mjs:29`), drawn as a dot canvas.
- The legend sits inside the SVG under the diagram and lists only the kinds present, each with its count (`<g data-legend>`, `renderers/shared/legend.mjs:44`). With change marks, the legend lists `+ Added`, `~ Modified`, `− Removed`, `Unchanged` instead of the kinds (rendered pr-change SVG).
- Change marks set the stroke to 1.75 for added/modified and a round dot dash `0.1,3.4` for removed (`14-canvas.css:231-245`). Removed elements get opacity .62 and a struck-through label (:265-272). A corner badge shows `+ ~ −` in an 18×13 box (rendered SVG, `data-change-badge`). Once any change exists, colour means change: unchanged node fills turn neutral (`!important`, :279-301). One-hop neighbours stay full, and everything else becomes `data-change-context="subdued"` at opacity .48 (`renderers/shared/change-marks.mjs:12-38`, `14-canvas.css:277`). A changed edge's label stays in ink; only its `+/~/−` prefix takes the colour (:261-264).
- `emphasis` gives stroke 2.4 and label weight 800 (`14-canvas.css:273-276`).

**Type and palette.** The SVG font is `'JetBrains Mono', ui-monospace, …` (`viewer/css/03-diagram.css:161-162`). The font is embedded as WOFF2 subsets (latin 31 340 B + 5 other subsets ≈ 66 KB, OFL; `viewer/fonts.css` header). `local()` is deliberately skipped so installed copies cannot change metrics (same header). Page chrome is a system sans (`viewer/css/02-shell.css:5`). `DESIGN.md:131-148` rules "one mono voice" for the whole artifact. The palette is a dark-first "midnight console" with 7 semantic tones (`DESIGN.md:4-17, 100-127`). Theme starts from `prefers-color-scheme` unless a choice is saved in `localStorage` (`viewer/template.source.html:27-32`). There are 4 presets: classic, signal-flow, blueprint, editorial (`common.schema.json` `$defs.visualPreset`; `viewer/css/03-diagram.css:13-75`). Elevation is "flat at rest" and the diagram panel has `1rem` radius and a soft shadow (`DESIGN.md:150-162`; `03-diagram.css:1-11`).

**Delivered size.** Every diagram ships the full viewer: our two renders are 946 KB and 948 KB (`ls -la research/visual-report/prior/`), and the template alone is 867 KB (`archify/assets/template.html`).

## 2. Selection and links

Archify has three layers, from cheapest to deepest. All of them key on `data-node-id` and `data-edge-from/to`.

1. **Intent Trace (hover / keyboard-focus preview, one hop).**
   - Trigger: `pointerover` on a node with a fine pointer, after 90 ms, or 0 ms with reduced motion. `focusin` (Tab) shows the trace immediately (`viewer/intent-trace.js:163-197`). Touch skips the preview (:181).
   - What it marks: the node, every incident edge, and both endpoints of each such edge. Each edge is tagged `out`, `in` or `loop` relative to the hovered node (:115-141).
   - Dimming: other nodes drop to `fill/stroke-opacity .2` (the mask stays opaque so arrows underneath do not show through) and other edges to `opacity .2`. The hovered node gets a 10 px drop-shadow glow (`viewer/css/14-canvas.css:633-643`).
   - Direction: a cloned overlay stroke 3.1 per edge, coloured by direction (out = frontend cyan, in = database violet, loop = security rose) and animated as a moving dash (:645-670).
   - Still mode drops the animation and keeps the overlay at .72 (`viewer/css/03-diagram.css:143-147`).
   - Non-colour cue: on keyboard focus, a polite live region announces "{label}. {out} outgoing, {in} incoming. {total} connections. Press Enter for details." (`intent-trace.js:151-159`; `archify/locales/en.json:471`). The pointer preview carries direction by colour alone.
2. **Focus (click / Enter / Space, committed).**
   - Trigger: `set(id)` runs in "neighbourhood" mode (`viewer/focus.js:1787-1791, 1812-1855`).
   - What it marks: every edge with `from` or `to` equal to the node gets `data-focus-match`, and so do both endpoints. The node itself gets `data-focus-selected` and `aria-pressed="true"` (:1751-1768).
   - Multi-select (`setMany` with >1 id) marks only edges between selected nodes (:1749-1754).
   - Dimming: everything else drops to opacity .13. The selected node gets a 10 px glow (`14-canvas.css:445-453`). Edge labels and fine detail hidden by zoom reappear for matched elements (:168-196).
   - Deep link: the URL hash becomes `#focus=<id>`, and `hashchange` restores it (`focus.js:1779-1783, 2010`).
   - Clearing: clicking the same node again, clicking empty canvas, the × button or Escape clears it (:1736-1738, 1834, 1867).
   - Upstream vs downstream are told apart in the side panel's text, not on the canvas: grouped lists "Outgoing · n" and "Incoming · n", rows prefixed `OUT →`, `← IN` or `LOOP` (`focus.js:1333-1400`; `archify/locales/en.json:312-318`). Hovering or focusing a row previews that single relationship and dims the rest to .16 (`14-canvas.css:515-520`).
3. **Authored Reachability (upstream / downstream closure).**
   - Trigger: two buttons in the focus panel, "Upstream n" and "Downstream n". Each count is the number of nodes reachable by BFS over incoming or outgoing authored edges (`focus.js:88-140, 172-188`).
   - Effect: the button's `aria-pressed` flips, the canvas keeps the closure and dims the rest to .09, and each node gets `data-reach-depth`. The origin glows violet for upstream or green for downstream (`14-canvas.css:455-475`).
   - A status line states "{direction} · {nodes} nodes · {links} links · max {hops} hops" (`en.json:330`).
   - Hash: `#focus=<id>&reach=upstream|downstream` (`focus.js:242-246`).
   - The design rule bans calling this "impact" or "blast radius" (`DESIGN.md:216-218, 244`).

Measured in our pr-change render: clicking `delivery worker` set `data-focus-active="worker"`, marked 6 nodes (itself plus queue, limiter, store, retry, http), set hash `#focus=worker`, and opened the panel with "4 outgoing · 1 incoming", Upstream 2 / Downstream 6 (`research/visual-report/prior/archify-pr-change-focus.png`, eval run 2026-12-13).

**Explainer page (static report, closest to ours).**
- The rendered diagram preview is a static SVG (`archify/explainer/render.mjs:89`). Clicking a node in it opens the full viewer in a dialog, focused on that node (`archify/explainer/reader.js:815-819`).
- A step, a linked term or a citation "spotlights" a set of nodes and edges: matched elements get class `reader-highlight` (accent stroke 2), and the rest dim to .22 (`reader.js:820-840`; `archify/explainer/reader.css:214-217`). A step hovers from anywhere in its `<li>`, description included (`reader.js:837-839`).
- A step row can name a node or a route (`from~to`) plus `edge-ids`, so a step can light a path, not only one node (`archify/references/explainer-authoring.md:233`; `reader.js:828-831`).
- A "▶ Walk" button steps through the list: arrow keys move, Escape ends. The current step is `walk-current` (numbered disc filled), and earlier steps fade to .55 (`reader.js:897-943`; `reader.css:186-188`).
- Workflows without a step list get "walk the flow" node by node, each lit with its incoming edges. Sequences get "walk the messages" (`reader.js:945-978`).

**Static by default.** Nothing is selected on load. Motion starts in Still when there is no saved preference (`archify/references/viewer-runtime.md:42`). On the canvas, selection state is shown by glow and opacity (colour and brightness). The non-colour cues are `aria-pressed`, the live-region text and the OUT/IN words in the panel.

## 3. Questions and details on a component

Content a reader can open about one node:
- **Native `<title>` tooltip**: `label · group` on every node (rendered SVG).
- **Semantic Passport** (floating panel on focus). It shows the sublabel, kind chip, group (context), tag, brand, stable id in `<code>`, drill-downs, and the repository sources (`viewer/focus.js:614-627`). It also holds the relationship lists, the reach buttons and "Copy link" (`focus.js:1793-1810`). An "Explain" button flips the panel to the node's authored `explanation`: plain text of 1–1200 chars, split into paragraphs on blank lines (`focus.js:587-612`; `archify/SKILL.md:119`). The explanation "stays outside canonical SVG and visual exports" (same line). DESIGN.md makes the Passport "the single destination for details; new capabilities should route here before proposing another panel" (`DESIGN.md:199-201`). In our 1365 px screenshot it covers the left half of the diagram (`archify-pr-change-focus.png`).
- **Source evidence**: up to 3 `sources {path, line?, end_line?, label?}` per node (`common.schema.json` `$defs.sourceReferences`). The Passport lists them as `label  L10–30 ↗  path`, linking to the repository at the pinned short revision (`focus.js:351-392`). A node with sources gets a viewer-only `SRC n` beacon in its corner (`DESIGN.md:203-205`).
- **Edge payloads**: a selected relationship can show a payload document flattened to leaf paths, with a before/after diff for PRs (`focus.js:396-445`).
- **Drill-downs**: `href` or `drilldowns[]` point to sibling `.html` diagrams (overview → module → detail). The rule is same-directory filenames only, with a Back link via `meta.parentHref` or `?from=` (`archify/SKILL.md:123-130`; `focus.js:632-637`).
- **Guided views**: `meta.views[] {id, label ≤48, focus[ids], note ≤140}`, at most 5. Each is a named chapter that focuses a set of nodes and shows its note (`common.schema.json` `$defs.guidedViews`; `viewer/guided-views.js:314, 555`).
- **Cards**: `cards[] {dot, title, items[]}` hold side facts next to the diagram (`$defs.cards`).
- **Node index**: a list of all nodes under the diagram, grouped by boundary. Hover previews through Intent Trace; click focuses (`viewer/node-outline.js:1-25`; screenshots).

Explainer page (static report):
- **Node → source card**: a node row may end with `source:<id>`. Hovering or focusing the node opens a card with the title, `path:lines`, the pinned excerpt (≤14 numbered lines), "Pinned at <sha7>" and "Open source ↗" (`archify/references/explainer-authoring.md:112`; `archify/explainer/reader.js:1078-1164`).
- **Node → paragraph**: a node row may end with `block:<id>`. The node then shows that paragraph's current text and becomes a button with `aria-describedby` pointing at the paragraph (`explainer-authoring.md:114`; `reader.js:1114-1162`). Prose stays the single source, so editing the paragraph updates the node.
- **Terms linked both ways**: a node label of ≥3 chars that also appears in panel prose becomes a `.term` span, once per panel. Hovering the word lights the node, and hovering the node lights the word (`reader.js:841-879`).
- **"Ask" about a panel or a quote**: each panel head has an Ask button. Selecting ≥2 chars of text inside a panel shows a floating "Ask about this" button (`reader.js:1057-1076`).
  - The dialog offers chips "I do not follow this part", "Go deeper", "Give an example", "What is this based on?" and a free textarea (`archify/explainer/page-bundle.mjs:93-96`; `reader.js:990-1036`).
  - Submit copies to the clipboard a message naming the page title, the file path, "Panel n 'title' (ID: …)", the quote and the question. It ends with "Revise only this panel with Archify panel replacement (patch explainer), keeping its ID." (`reader.js:1038-1056`).
  - This round-trips through the user's agent. No model is called from the page, so it stays offline. The agent then runs `patch explainer` to replace one `##` panel by its stable id (`explainer-authoring.md:291-294`).
- **Checklist state** is kept per page and block in `localStorage` (`reader.js:1178-1183`).

Authoring cost: the model writes these fields in the JSON or row cells. Explanations, sources and views are optional (`archify/SKILL.md:119`; `$defs.guidedViews`). Source pins are verified against a 40-char commit with `--repo-root` (`archify/references/authoring-defaults.md`, "Evidence and schema").

## 4. Side-by-side render

**It ran offline.** `node archify/bin/archify.mjs render architecture <in.json> <out.html> --quality showcase` took 0.28 s with no network, browser or install (`render` usage in `archify/bin/archify.mjs`; exit 0). I did not run `finalize`, because its browser-check gate needs Chrome (`archify/SKILL.md:52`). The only external URLs in the output are GitHub `href`s in the footer (grep of the output).

**Conversion** (`research/visual-report/prior/ir-to-archify.mjs`):
- Our kinds map to archify types: actor/external → external, store → database, queue → messagebus, ui → frontend, service/module/file → backend.
- Groups map to `region` boundaries, edge `style: emphasis|dashed` maps to `variant`, and `layout: auto` is set.
- Our kind shapes (cylinder, queue rules, actor head, diamond) do not survive. Archify draws one rect per node plus a type sigil.

Artefacts in `research/visual-report/prior/`:
- inputs: `archify-architecture.architecture.json`, `archify-pr-change.architecture.json`;
- outputs: `archify-architecture.html` / `.png`, `archify-pr-change.html` / `.png`;
- `archify-pr-change-focus.png`: focus on "delivery worker";
- `ours-architecture-elk.png`, `ours-pr-change-elk.png`: our ELK column from `bakeoff/out/bakeoff.html`;
- `archify-metrics.mjs`: scores archify's SVG with `research/visual-report/bakeoff/metrics.mjs`, the same code that scores the engine columns.

| Fixture | Layout | Crossings | Bends | Label overlaps | Edge through node | W × H | Fits 1000 |
|---|---|---|---|---|---|---|---|
| architecture | archify auto | 0 | **8** | 0 | 0 | 728 × 798 | yes |
| architecture | ours ELK, `direction: right` (bake-off) | 0 | 26 | 0 | 0 | 2072 × 284 | no |
| architecture | ours ELK, no direction (auto top-down retry) | 0 | 26 | 0 | 0 | 559 × 1198 | yes |
| pr-change | archify auto | 0 | **5** | 0 | 0 | 717 × 816 | yes |
| pr-change | ours ELK, `direction: right` | 0 | 14 | 0 | 0 | 1789 × 287 | no |
| pr-change | ours ELK, no direction | 0 | 14 | 0 | 0 | 622 × 961 | yes |

Archify rows come from `node archify-metrics.mjs`. Our rows come from `bakeoff/out/metrics.json` and from a run of `layout-elk.mjs` with `direction` removed (2026-12-13). Archify's size includes its in-SVG legend.

What the images show (`archify-*.png` vs `ours-*-elk.png`):
- **Shape of the layout.** At the same area (≈0.58 Mpx), archify uses ~3× fewer bends. It puts single relationships on straight runs between stacked rows: pipeline → agents → findings sits on one line, and stores sit directly under or over their owner. ELK routes most labelled edges through a dogleg. [INFERENCE] The doglegs come from ELK treating edge labels as dummy nodes; research doc §4.4 notes labels widen ELK layouts 1.6–2×.
- **Long returns.** Archify runs them around the outside in an empty corridor (`exec records` gates → rundir loops left of everything). This follows `authoring-defaults.md:21`.
- **Node size and type.** Archify uses one uniform card size (128 × 60) with 14 px mono semibold labels. Our nodes are content-sized at 13 px sans. Archify cards read larger and calmer, but long labels shrink (12 px for "subscriptions table").
- **Groups.** Archify shows them as a warm tint with a small chip label. Ours are a grey surface with a plain label.
- **PR view.** Archify's added, modified and removed nodes carry both a tint and a border colour, and the two-hop-away `partner endpoint` is subdued. Ours tints only the border and fades nothing by distance. Both show `+ ~ −` badges and a legend of the present states only.

## 5. Take / avoid for visual-report

Ranked by value to a report reader. "Ours" = `skills/visual-report/…`.

1. **Click/keyboard focus with incident edges and neighbours** in `renderer/assets/page.js`, `renderer/src/paint-graph.mjs` and `renderer/assets/diagram.css`.
   - Painter: nodes get `tabindex="0" role="button" aria-pressed="false" aria-label="<label>, <group>"`; today they have `tabindex="-1"` (paint-graph.mjs:170). Edge-label `<g>` elements get the edge's `data-from/data-to`.
   - Script: click, Enter or Space sets `data-focus` on the `<svg>`. It marks the node, its incident edges and their endpoints (`.fm`) and the node itself (`.fsel`, `aria-pressed=true`). Clicking it again, clicking empty canvas or pressing Escape clears it. Hash `#focus=<graph>-<node>` restores it on load.
   - CSS: unmatched elements go to opacity ≈ .15. The selected node gets a thicker stroke plus outline, not glow alone.
   - Evidence: `viewer/focus.js:1714-1855`; `viewer/css/14-canvas.css:445-453`.
2. **Show direction in words, not only colour.** On focus, fill a static `<p role="status">` under the figure, e.g. "delivery worker: 4 outgoing (rate limiter: acquire token; …), 1 incoming (delivery queue: dequeue)."
   - Generate it from the graph IR in `components.mjs` (one hidden list per node). `page.js` then only toggles which list is visible.
   - Optional: mark incoming vs outgoing edges with dash vs solid, not colour.
   - Evidence: `focus.js:1333-1400`, `intent-trace.js:151-159`, `en.json:312-318,471`.
3. **Steps light routes as well as nodes; add a Walk control.**
   - Registry: `@steps` rows take an optional `from~to` or edge reference after `node?`.
   - `page.js`: spotlight edges too. Dim to .22 instead of today's .3 (diagram.css "step hover" block).
   - Add "▶ Walk" with ←/→ and Escape. The current step gets a filled number disc, earlier steps fade.
   - Evidence: `explainer-authoring.md:233`; `reader.js:820-840, 897-943`; `reader.css:186-188, 214-217`.
4. **Node → source / paragraph on hover or focus.**
   - Plan already allows a `source?` cell on `@graph` node rows. Render a `has-source` node that opens the same source card as citations: title, `path:lines`, ≤12 pinned lines from `git.mjs`, sha7.
   - Add `block:<id>` so a node can point at a prose paragraph (`aria-describedby`).
   - Evidence: `explainer-authoring.md:112-114`; `reader.js:1078-1164`.
5. **Fewer bends.** Archify gets 8/5 bends against our 26/14 at the same crossings and area (§4 table).
   - In `renderer/src/layout-elk.mjs`, try candidate option sets: node placement `NETWORK_SIMPLEX` vs `BRANDES_KOEPF` with balanced alignment, and edge-label placement as tail labels. Keep the layout with fewest crossings + bends, like the existing top-down retry (research doc §4.4).
   - Option names must be confirmed in Context7 first. Gains are [INFERENCE] until `bakeoff/metrics.mjs` measures them.
6. **"Ask about this" prompt copy** in `renderer/src/page.mjs` and `renderer/assets/page.js`.
   - Each panel head, and the focus status line for a node, gets an "Ask" button. The page builds a clipboard text: report title, file path, panel id or `<graph>-<node>`, the quoted selection, a chosen chip ("I do not follow", "Go deeper", "Example", "What is this based on?"), and the line "revise only this panel".
   - The CSP already allows inline script by hash; the clipboard needs no network.
   - Evidence: `reader.js:986-1077`; `page-bundle.mjs:93-96`.
7. **Crossover halo** in `paint-graph.mjs`: draw each edge first as a `canvas`-coloured underlay at stroke + 4, then the edge itself, so crossings and near-misses read as gaps. Evidence: `architecture-output.mjs:139`.
8. **PR view: tint changed nodes and subdue elements two or more hops away.**
   - In `paint-graph.mjs` and `diagram.css`: added/modified/removed nodes get a 7–12 % change-colour fill as well as the border.
   - Elements neither changed nor one hop from a change get class `.subdued` at opacity ≈ .5.
   - A changed edge's label stays ink with a coloured `+ ~ −` prefix.
   - Evidence: `change-marks.mjs:12-38`; `14-canvas.css:261-301`.
9. **Per-node `<title>`** (`label · group`) in `paint-graph.mjs`: a free native tooltip. Evidence: rendered SVG.
10. **Legend counts** in `paint-graph.mjs`: append each state's count ("+ added 2"). Evidence: rendered legend (`Backend 7`).

Avoid:
- A floating Passport over the canvas. It hides half the diagram at 1365 px (screenshot). Put details beside or below the figure.
- Motion: Live comets, animated dash trace, presets, Share Cards, Radar, Lens, Route Probe, story video (`viewer-runtime.md:5-56`).
- A ~900 KB viewer per diagram (§1). An embedded mono font is ~66 KB, and the whole-artifact mono rule (`DESIGN.md:146`) costs characters per pixel. Keep our system sans.
- `textLength` squeezing of labels (`architecture-output.mjs:158`). It distorts glyphs; wrap instead.
- Zoom-dependent hiding of edge labels (`data-detail`, `14-canvas.css:158-196`). A static report shows every label.
- The model hand-placing coordinates and the repair-loop references (`authoring-defaults.md:19-27`). That cost is the owner's "over-complicated" (research doc §3.1).
- Selection shown only by glow or colour (`14-canvas.css:451-475`). Pair it with stroke weight, outline and text.

## 6. Licence and limits

- **Licence.** Archify is Apache-2.0, with historical MIT grants kept in `LICENSE-MIT` (`NOTICE:5-14`). It originates from Cocoon-AI/architecture-diagram-generator (`NOTICE:16-17`). JetBrains Mono is SIL OFL 1.1 (`viewer/fonts.css` header). Copying code (e.g. the BFS in `focus.js:88-137` or the ask dialog) would need the Apache NOTICE and attribution. The take list above is ideas only: rewrite in our own code. Copy no CSS values or text.
- **Scope of what I checked.**
  - The clone is shallow, at HEAD `e49d268`.
  - I ran only `render`, not `finalize`, so the browser gate and receipts were not exercised.
  - Live checks: one click focus on pr-change in headless Chromium at 1365 px width, with the `data-focus-active`, match set and hash read back. Hover trace, keyboard paths, reach buttons and the explainer Ask dialog were read from code, not run.
  - Our metrics script parses archify's SVG by regex for node boxes (`c-mask` rect), route points (`data-composition-points`) and label rects. Archify's width includes the legend; ours does not.
- **Conversion loss.** Our kind shapes, edge `dashed` vs archify's violet `dashed` colour, and our labels' 2-line wrap have no archify equivalent. Archify's auto layout decided every position; no `pos` was supplied.
