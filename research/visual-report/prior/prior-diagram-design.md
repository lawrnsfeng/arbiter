# Prior art: diagram-design (cathrynlavery/diagram-design)

Clone `/tmp/vr-prior/diagram-design`, HEAD `bf8074d` (2026-12-12). Paths below are relative to the clone unless they start with `skills/visual-report/` or `research/` (the arbiter repo). `S/` = `skills/diagram-design/`.

## 1. Drawing pipeline and look

**Who decides geometry: the model, by hand.** There is no layout engine and no grammar compiler.
- The deliverable is "a single self-contained `.html` file" with inline SVG (`S/SKILL.md:11`, `:370-378`). The agent copies a template, then "Replace the eyebrow, h1, and SVG body" (`S/SKILL.md:330-334`). Coordinates, elbows and label plates are written by the agent from formulas in the references, e.g. the two-bend elbow `M x1,y1 H mid-8 Q mid,y1 mid,y1+8 V y2-8 …` (`S/references/type-architecture.md:14-22`) and fan ports at `L * k / (N + 1)` (`S/references/primitives-core.md:66-69`).
- Imports from Mermaid, draw.io, Excalidraw or PlantUML are "Extract, don't render" then "Redraw — never convert": the source coordinates are thrown away (`S/SKILL.md:346-353`). The anti-pattern list names "Reproducing Mermaid's renderer layout: imports automatic spacing and routing instead of making an editorial layout" (`S/SKILL.md:176`).
- Architecture delta says outright: "Do not independently run a layout algorithm on each panel" (`S/references/type-architecture-delta.md:15`).

**Checkers, not a renderer.** Geometry is verified after the fact by stdlib Python scripts. They do not compute layout.
- `S/scripts/self_check.py` covers the accessible-SVG contract, single-file safety, at most one pinned controller, content inside the viewBox, and text fit inside a visible box (`S/scripts/self_check.py:1-17`). Text fit uses the style-guide budget: 0.60em sans, 0.62em mono, 1em for wide characters (`S/references/style-guide.md:135`).
- `S/scripts/verify_geometry.py` reports seven shapes: a label mask covered by a node painted after it, diagonal segments, segments lying on a node border, ports within 8px of a corner, fan ports closer than 12px, stacked strokes, node overlap, and a connector through a node that is not its endpoint (`S/scripts/verify_geometry.py:1-60`). Every finding names parts by label and says how far to move what. The agent loop is "Apply each fix as written … run both again until they report nothing" (`S/SKILL.md:336`).
- **ADR 0005, "label geometry is verified".** Paint order is bg → zones → arrows → labels → nodes. A label mask that overlaps a node *declared later* is covered by that node's fill, so the checker uses document order as the criterion. Masks over zones and badge chips fully inside a node are legal (`docs/adr/0005-label-geometry-is-verified.md:7-27`). The checks are heuristics on shape: node ≥ 60×40, mask 20–200 × 8–14. The 6–10px label-to-stroke gap is *not* checked and stays a checklist item (`docs/adr/0005-label-geometry-is-verified.md:35-44`). Nine shipped examples had this defect while every earlier gate passed (`:13-17`). The ADR's lesson: "A rule that only lives in prose is a rule that ships broken examples" (`:32-34`).
- Type-specific verifiers check semantics. `scripts/verify-architecture-delta.py` checks IDs, grids, statuses implied by signatures, coordinates and endpoints, path endpoints on the bounds perimeter, budgets and exact ledger coverage (`docs/adr/0012-architecture-delta.md:31`; `S/references/type-architecture-delta.md:118-124`).
- After the checks comes "Render and look": a PNG at scale 1 and a named defect list (`S/SKILL.md:337`). That step needs Playwright (`S/scripts/export_png.py:11`).
- **Blind spot (observed in §4).** `verify_geometry.py` only sees nodes whose `stroke` is an SVG attribute (`S/scripts/verify_geometry.py:475-485`). The CSS-class-styled exploration template is therefore invisible to it. My first exploration render had a 12px mono sublabel running out of its 144px box and labels over boxes, and `self_check.py` plus `verify_geometry.py` both returned OK on it.

**Editorial look: real constants.**
- **Philosophy.** "The highest-quality move is usually deletion". Target density is 4/10, and above 9 nodes it is "probably two diagrams" (`S/SKILL.md:39-48`). The accent (coral) is "editorial, not a flag", on 1–2 focal nodes (`S/SKILL.md:45`, `:202`).
- **Colours** (light / dark) (`S/references/style-guide.md:17-29`):
  - paper `#f5f5f5` / `#2d3142`
  - ink `#2d3142`
  - muted `#4f5d75` for default arrows
  - soft `#5a6580` for sublabels and boundary labels
  - rule `rgba(45,49,66,0.12)`
  - accent `#bf4520` / `#f08a59`
  - link `#2e5aa8` for HTTP and external calls

  A contrast contract is checked by `verify-contrast.py`: text ≥ 4.5:1 and essential marks ≥ 3:1. A token used in several roles must pass the strictest one, and translucent colours are composited before measuring (`:33-47`). Dark mode inverts `rgba(45,49,66,X)` → `rgba(245,245,245,X)` with the same opacities (`:49-51`). Paper is "warm-neutral, not pure white" (`:230`).
- **Type**, three families with fixed roles (`S/references/style-guide.md:89-96`):
  - title: Instrument Serif 1.75rem/400
  - node name: Geist 12px/600
  - sublabel: Geist Mono 9px
  - eyebrow and type tag: Mono 7–8px/500, tracked 0.18em, uppercase
  - arrow label: Mono 8px, tracked 0.06em
  - callout: Instrument Serif *italic* 14px

  Mono is for technical content only (`S/SKILL.md:210`). The ramp scales per size class, e.g. presentation uses 16/12/12 (`S/references/output-spec.md:114-122`). Fonts load from Google by default. `Font source: system` drops the link and keeps fallback stacks (`S/references/style-guide.md:104-123`).
- **Grid and stroke.**
  - All structural geometry is on a 4px grid (`S/SKILL.md:244`).
  - Allowed node sizes are 80…320, gaps 20/24/32/40/48, padding 8/12/16, radius 4/6/8 (`S/references/layout-budget.md:13-16`).
  - Strokes are 0.8 thin, 1 default, 1.2 strong. Radius is 4 for tags, 6 for nodes, 8 for containers (`S/references/style-guide.md:185-195`).
  - Arrows are 1.2, the accent path 1.4, dashed `4,3` paths 1 (`S/references/type-architecture.md:19,36`).
- **Node anatomy.** An opaque paper mask rect, then the styled box `rx=6`, then a *rectangular* type tag `rx=2` ("not a pill") with a 7px mono word (API, EXT, DIR), then the name, then a mono sublabel such as `tech:port` (`S/references/primitives-core.md:82-99`). Node kind is shown by fill and stroke treatment, not shape (`S/references/style-guide.md:199-211`):
  - focal: accent-tint fill, accent stroke
  - backend: white fill, ink stroke
  - store: ink@0.05 fill, muted stroke
  - external: ink@0.03 fill, ink@0.30 stroke
  - input: muted@0.10 fill
  - optional: dashed `4,3`
  - security: accent dashed `4,4`
- **Edges.**
  - Orthogonal only, with quarter-arc bends at r=8 (r=6 minimum). Diagonals are an automatic fail (`S/SKILL.md:233`).
  - At most one bridge/hop arc per crossing, drawn on the *less* important edge (`S/references/type-architecture.md:40-52`).
  - Parallel routes are offset ≥ 12px. No transit behind a non-endpoint box (`S/SKILL.md:235-237`).
  - Ports: enter top/bottom when the path is mainly vertical, never start a horizontal segment on a top edge (`S/references/type-architecture.md:24-34`).
  - Markers are 8×6 polygons in muted, accent or link (`S/references/primitives-core.md:31-50`).
  - Arrows are drawn before boxes (`:52`).
- **Labels.** At most 14 characters, ALL CAPS, on an opaque paper mask `rx=2`. The mask sits 6–10px *off* the stroke: above a horizontal segment, beside a vertical one, never on the line, never with vertical `writing-mode` (`S/SKILL.md:234`; `S/references/primitives-core.md:101-117`).
- **Zones.** Fill ink@0.02, stroke ink@0.10 at 0.8, `rx=8`. The label is a 7px `soft` eyebrow on a mask, 16px above the first node. At most 3 flat zones (`S/references/type-architecture.md:54-71`).
- **Legend.** A horizontal strip *below* the diagram, after a hairline, with about 60px extra viewBox. A legend inside the drawing area is an anti-pattern (`S/references/primitives-core.md:121-133`; `S/SKILL.md:168`). It covers "every type used — and nothing extra" (`S/SKILL.md:292`).
- **Never.** No shadows ("Borders are in"), no `rounded-2xl`, no identical boxes for every node, no dark mode with cyan glow (`S/SKILL.md:163-174`). The default background is plain paper and the 22px dot pattern is opt-in (`S/references/style-guide.md:231`). The shipped `example-architecture.html` nevertheless uses the dots (`S/assets/example-architecture.html:65-74`). It also colours a zone label `rgba(45,49,66,0.40)` (`:80`), which `type-architecture.md:69` forbids ("`soft`, never ink at an opacity").
- **Budget.** 9 nodes, 12 arrows, 2 accent elements, 2 callouts. Over budget, the instruction is to split into overview + detail (`S/SKILL.md:246-258`). Architecture delta allows 8 components, 10 relationships and 8 ledger entries (`S/references/layout-budget.md:24`).
- **Accessible SVG.** `role="img"`, `aria-labelledby` naming a `<title>` that is the first child, slug-prefixed IDs, and a one-sentence content `<desc>` "not the geometry" (`S/references/primitives-core.md:135-146`).

## 2. Selection and links

**Static by default, one pinned controller.** ADR 0001: output is script-free (`data-motion-mode="none"`). Motion may carry exactly one `<script data-diagram-controls>` whose body byte-matches `assets/template-motion.html`, checked by SHA-256 in `lint-skin.py` and by string equality in `self_check.py`/`verify-motion.py`. "A diagram needing bespoke interaction is out of scope" (`docs/adr/0001-static-by-default-single-pinned-controller.md:11-16`; `scripts/lint-skin.py:101`). ADR 0003: `reveal` may autoplay once. Under reduced motion or without JS, every mode shows the complete static frame (`docs/adr/0003-reveal-is-the-only-sanctioned-autoplay.md:11`).

**ADR 0021: optional connection exploration controller.**
- The question it answers is "which services talk to this one, and over what?" (`docs/adr/0021-optional-connection-exploration-controller.md:10`).
- A second pinned script `<script data-diagram-explore>` is allowed only for an Architecture or Data-flow document the reader *asked* to be interactive (`:14-20`).
- The document carries data, not code: `data-node`, edge groups with `data-from`/`data-to`/`data-kind`, one labelled filter per kind, and a visible `data-detail` per node (`:17`).
- Never both controllers in one file (`:18`).
- "Exploration emphasizes; it never conceals" (`:19`).
- `self_check.py` checks one root, one SVG, the canonical controller, a filter per kind, one readable description per node, and one `data-status` (`S/scripts/self_check.py:1163-1196`).

**What the controller does** (`S/assets/template-explore.html:200-297`, observed in §4):
- **Active node.** `pinned || hovered || focused` (`:216`). For every edge, `connected = from === active || to === active`. Both endpoints of every connected, unfiltered edge join `neighbors` (`:218-229`). The result is one hop in **both directions, with no upstream/downstream distinction**. Direction is visible only through the arrowheads. Everything else gets `.is-dimmed` at opacity .3 (`:84`, `:224`, `:231`).
- **Filters.** Checkbox per edge kind toggles `.is-filtered` (`display:none`, `:85`, `:223`). Kinds are encoded by colour *and* dash (`:53-58`, `:72-74`).
- **Pin.** Click, Enter or Space sets `aria-pressed="true"`. The pinned node gets a 3px stroke in its role colour. The matching directory row gets `.is-selected` with an inset bar (`:85`, `:89`, `:232-234`, `:274-284`).
- **Status line.** A `role="status"` live region announces the name, the directory description and the active filters (`:189`, `:235-242`).
- **Reset.** Escape, the Reset button, or a click on empty canvas (`:286-292`).
- **Keyboard and a11y.**
  - JS turns the SVG into `role="group"` and each node into `role="button"` with `tabindex=0` (`:251-255`).
  - Focus alone traces links, so Tab walks the graph (`:265-269`).
  - Focus ring: dashed 3px ink stroke on the node box (`:87`).
  - Hover is ignored for touch (`:256-257`).
  - The instructions and controls are `hidden` until JS runs (`:121`, `:294`).
- **No JS or print.** The full graph and the directory remain. `@media print` restores the light palette and hides the explore UI (`:96-103`). The dim rules sit under `@media screen` (`:81-90`). `?motion=static` turns the controller off (`:202`).
- **Why optional.** Per-diagram scripts would bring back the security and review burden (`docs/adr/0021-…:10`). The pin compares against the template in the same commit, so "reviewer attention on `template-explore.html` diffs is the real gate" (`:27`). Block-registry diagrams stay static (`:29`). README: "Focus or hover over a service to trace its incoming and outgoing links … Select a neighbor to continue tracing" (`README.md:471-473`).

**Compared with ours.** Our only interaction is a hover or focus on a `@steps` item. It adds `.hl` to one node and dims every other node, edges included (`skills/visual-report/renderer/assets/page.js:30-56`; `renderer/assets/diagram.css:36-39`). Nodes are not focusable, and links and neighbours are never shown. Our edges already carry `data-from`/`data-to` (`skills/visual-report/renderer/src/paint-graph.mjs:150`), so their model needs no new markup on edges.

## 3. Questions and details on a component

**ADR 0019: no hidden disclosure.**
- Forbids `:hover` or `:target` panels that conceal diagram content until interaction (`docs/adr/0019-no-hidden-disclosure.md:12`).
- The rule is static-frame completeness: "the default, no-interaction frame must carry every fact, because PNG export, print, and embeds capture only that frame" (`:14`).
- "Strictly redundant" hidden panels are rejected too, because rules here are machine-verified and "no verifier can check semantic redundancy". Over budget, split into overview and detail diagrams (`:14`).
- **One carve-out:** a nested `<title>` inside a node group (the native tooltip) may hold "a short elaboration of something the diagram already labels", because it "degrades to nothing rather than to missing meaning" (`:16`; repeated in `S/references/animation.md:144-146` and `S/SKILL.md:175`).

**What a reader can learn about one component, and how it is authored.** Everything is hand-written into the HTML by the agent. There is no data file, no Q&A, no "ask about this" prompt and no deep link per node. The selection state is not reflected in the URL (`S/assets/template-explore.html:200-297`).
- **On the node itself:** type tag, name and mono sublabel (`S/references/primitives-core.md:82-99`). Architecture delta adds a stable ID printed in the node and a `data-signature` holding the semantic attributes that are compared (`S/references/type-architecture-delta.md:20`, `:79`).
- **Service directory** (exploration document): a visible `<dl>` with one `<div data-detail="id"><dt>Name</dt><dd>description</dd></div>` per node below the map (`S/assets/template-explore.html:191-198`). Pinning a node highlights its row and reads the `<dd>` into the status line (`:234-240`). It is the nearest thing to a per-component detail panel, and it is always visible.
- **Change ledger** (architecture delta): one visible `<text data-change data-target>` entry per `(object, change)`. Each starts with the uppercase change word and states the actual difference. Coverage is exact and machine-checked (`S/references/type-architecture-delta.md:21`, `:85-89`).
- **Annotation callout:** italic serif marginalia with a dashed Bézier leader and a landing dot, at most 2, placed in margins. "Using a callout to label something the diagram should label directly" is an anti-pattern (`S/references/primitive-annotation.md:1-36`).
- **Summary cards** in the full-editorial variant, with varied widths and no shadow (`S/SKILL.md:262-264`). Every fact must also sit in `<desc>` or visible text: "The SVG's `<title>` and `<desc>` describe the complete meaning … Interaction instructions remain visible HTML text" (`S/references/animation.md:98`).

## 4. Side-by-side render

**Done offline.** All checkers are stdlib Python 3 (ran on 3.14.4). Our fixtures were hand-placed by me playing the agent, following `S/SKILL.md` and the type references. `/tmp/vr-prior/dd-gen/gen.py` only stamps their markup around coordinates I chose. Font source was `system`, so the Google Fonts link was removed and screenshots show fallback faces, not Geist. PNGs come from omp's headless Chromium, `fullPage`. Files in `research/visual-report/prior/`:
- `diagram-design-architecture.html` / `.png`: Architecture type, three zones as horizontal bands, pipeline focal, headline path in accent.
- `diagram-design-pr-change.html` / `.png`: Architecture delta, Before · Changes · After.
- `diagram-design-architecture-explore.html` / `.png`, `-pinned.png`: the same architecture dropped into `template-explore.html` with the controller copied verbatim. Pipeline is pinned in the second PNG.
- Ours for comparison: `ours-architecture-elk.png`, `ours-pr-change-elk.png` (same folder, made by another agent), metrics in `research/visual-report/bakeoff/out/metrics.json`.

**Validator results (every run):**

| File | self_check | verify_geometry | lint-skin | type verifier |
|---|---|---|---|---|
| architecture | `OK` (also `--offline`) | 0 findings | 0 findings | n/a |
| pr-change, run 1 | **FAIL**: "text 'subscriptions table' … about 137px wide and overflows its 144px box by 5px on the right; widen the box to 160px … or cut the label to 17 characters" (both snapshots) | 0 | 0 | **FAIL** `verify-architecture-delta.py`: `component budget exceeded: maximum 8`, `relationship budget exceeded: maximum 10`, `ledger budget requires 1-8 entries` |
| pr-change, run 2 (store box widened to 160 as told) | `OK` (`--offline`) | 0 | 0 | same 3 budget findings. The fixture has 10 components, 11 relationships and 11 ledger entries. Their rule is to split, "never drop edges to fit" (`S/references/type-architecture-delta.md:18`); not done. |
| explore, run 1 | `OK` despite visible text overflow (see §1 blind spot) | 0 | **1**: "accessible-name IDs must match file slug" | `verify-motion.py` → `OK` (delegates to self_check for exploration) |
| explore, run 2 (IDs renamed, labels shortened, font link removed) | `OK --offline` | 0 | 0 | `OK` |

`verify-motion.py` on the two static files reports `expected exactly one data-motion-root; found 0`. It only applies to motion files, so I ignore it. Not run: `scripts/lint-render.py` and `S/scripts/export_png.py`, because both need Playwright (`S/scripts/export_png.py:11`) and `python3 -c 'import playwright'` → `ModuleNotFoundError`.

**Measured on the same fixture** (from the path data. ELK figures from `bakeoff/out/metrics.json`):

| architecture.json | bends | crossings | drawing size | aspect |
|---|---|---|---|---|
| diagram-design (hand) | 9 | 0 (by construction; no checker counts crossings) | 720×560 + 80 legend | 1.29 |
| ours, ELK | 26 | 0 | 2072×284 | 7.3 |

On pr-change, the delta uses 12 bends across *two* panels (16 drawn paths). Ours has 14 bends in one 1789×287 drawing.

**What the side-by-side shows** (`diagram-design-*.png` vs `ours-*-elk.png`):
1. Hand-placed bands give a compact, near-square figure that reads top-down by zone. ELK with `direction: right` lays all 9 nodes in one very long row (aspect 7.3).
2. Their labels sit beside the stroke on flat paper plates in small tracked mono caps. Ours are bordered pills centred *on* the edge (`renderer/src/paint-graph.mjs:155`, `renderer/assets/diagram.css:18`, `renderer/src/layout-elk.mjs:72` `CENTER`).
3. Their node is a two-line card with a type tag; ours is a one-line label.
4. The delta ledger turns "what changed" into numbered sentences. Our merged view shows it with coloured borders plus a badge.

The cost of their approach was visible: placing 9 nodes and 12 edges by hand took several geometry decisions per edge. Three labels had to be cut to the 14-character cap ("findings to prove" → "TO PROVE"). The delta fixture also revealed that our merged-superset `pr-change.json` gives the *Before* worker no inbound edge, because no old api→worker edge exists in the fixture.

## 5. Take / avoid for visual-report

Ranked by value to a report reader.

1. **Node selection that shows links (their ADR 0021 model, our code).**
   - `renderer/assets/page.js`: on `pointerenter`/`focus`/`click` of `g[data-node]`, compute one hop from `path[data-from|data-to]`. Add `.hl` to the node, its neighbours and its incident edges, and `.dim` to the rest.
   - Add the attributes `role=button`, `tabindex=0` and `aria-pressed` from JS only, so the no-JS page stays a static `role=img`. Escape, a background click and a Reset clear it. A `role=status` line names the node and its links.
   - Go one step past theirs: mark incident edges `.in`/`.out` and style them differently in `renderer/assets/diagram.css` (accent for out, ink for in). Theirs is direction-blind.
   - Put the dim rules under `@media screen`.
   - Evidence: `S/assets/template-explore.html:215-297`, `:81-90`. Hooks already exist at `renderer/src/paint-graph.mjs:150`.
2. **A visible per-component directory under each `@graph`, generated, never hidden.**
   - `renderer/src/paint-graph.mjs` (or `components.mjs`) emits a `<dl>`: name; "sends X to B; receives Y from A" (built from edges); plus an optional authored note.
   - Add an optional `note` cell to the `@graph` node row in `renderer/src/registry.mjs`. Selecting a node highlights its row (item 1).
   - Keep it open, unlike today's closed "Text version" `<details>`. Per ADR 0019, every fact must be in the default frame.
   - Evidence: `S/assets/template-explore.html:191-198`, `:234`; `docs/adr/0019-no-hidden-disclosure.md:14`.
3. **Labels off the line, on flat plates.** In `renderer/src/paint-graph.mjs:155` and `renderer/assets/diagram.css:18`:
   - drop the pill border and `rx=h/2`; use a canvas-fill plate with `rx=2`
   - set the label 6–10px beside the segment, not centred on it
   - smaller muted mono text
   - in `renderer/src/layout-elk.mjs:72`, check in Context7 whether ELK can place edge labels beside the edge instead of `CENTER` [INFERENCE: not verified].

   Evidence: `S/references/primitives-core.md:101-117`; ADR 0005's lesson that labels collide unless checked.
4. **Fix the long-row aspect.** For grouped graphs, try `direction: down` across groups, or ELK aspect/partition options, so that groups stack as bands. Add an aspect budget (e.g. ≤ 3) to `budgets:` in `skills/visual-report/DESIGN.md`, with a validator warning. Evidence: hand bands 1.29 vs ELK 7.3 on the same fixture (§4 table).
5. **Richer node anatomy.** Add a rectangular type tag plus name plus mono sublabel, with kind shown by fill/stroke treatment rather than only by shape:
   - `renderer/src/paint-graph.mjs` `shape()`/`nodeText()`
   - new tokens in `DESIGN.md` `diagram:`: `tag-size`, `sub-size`, `name-weight`
   - render the existing `source?` cell as the sublabel

   Evidence: `S/references/primitives-core.md:82-99`; `S/references/style-guide.md:199-211`.
6. **Change marks: words and shapes first, colour second.**
   - Print `+ ADDED`/`~ CHANGED`/`− REMOVED` as a small mono eyebrow inside changed nodes (`paint-graph.mjs`).
   - Keep unchanged neighbours at normal stroke instead of fading them to hairline (`diagram.css:23-25`).
   - For kind `pr`, add a numbered change ledger, one sentence per changed object, next to the diagram. `@steps` can carry it.

   Evidence: `S/references/type-architecture-delta.md:24-37`, `:85-89`; `docs/adr/0012-architecture-delta.md:29`.
7. **Geometry checks in our tests, with fix-it messages.**
   - Add to `renderer/test/layout.test.mjs`: label plate never overlaps a node; node text fits its box using `measure.mjs`; no edge passes through a non-endpoint node.
   - In `src/validate.mjs`, word diagnostics as "move/shorten X by N px/chars".
   - Evidence: `S/scripts/verify_geometry.py:1-60`; `S/SKILL.md:336`; `docs/adr/0005-…:32-34`.
   - Also check what *they* miss: CSS-styled nodes (§1 blind spot).
8. **Small rules for `DESIGN.md`.**
   - `emph` and `emphasis` on ≤ 2 elements: their accent budget is 2 (`S/SKILL.md:252`).
   - Legend only for types used (`S/SKILL.md:292`).
   - No shadows (`S/SKILL.md:172`).
   - A print palette in `page.css` (`S/assets/template-explore.html:96-103`).

**Avoid:**
- Model hand-placing coordinates. It is their core cost and failure source (ADR 0005 history). Keep ELK.
- 54 visual types and 40+ verifiers.
- Google Fonts by default (our HTML must be offline).
- The 14-character ALL-CAPS label cap: it cut real meaning in §4. Our `label-chars: 32` plus wrap is kinder.
- Per-document SHA pinning of a controller. We already inline one reviewed `page.js` and CSP-hash it.
- Hover-only disclosure of any fact.

## 6. Licence and limits

- **Licence.** Licence MIT, © 2025 Cathryn Lavery (`LICENSE:1-3`; `S/SKILL.md:4`). The bundled icons are MIT, CC0 or similar (`THIRD_PARTY_LICENSES.md:1-25`). Default fonts are SIL OFL (`S/references/style-guide.md:123`). Ideas and small patterns can be reused with attribution. I copied no code into arbiter except the verbatim `template-explore.html` controller inside the research artefact `diagram-design-architecture-explore.html`, which is MIT and needs the notice kept if we ship it.
- **Not checked.**
  - Shallow clone only, so no issue or PR history.
  - Did not read the 50 other type references, `lint-render.py` (needs Playwright), `export*.py`, or the motion template.
  - Screenshots use system fallback fonts, not Geist or Instrument Serif, so their look is understated.
  - The delta artefact fails its own budget verifier: I did not split it.
  - Some ledger texts and signatures in `diagram-design-pr-change.html` are my wording, derived from fixture edge labels. The fixture has no attribute detail.
  - The "verify_geometry ignores CSS-styled nodes" claim rests on `verify_geometry.py:475-485` and one observed run, not on a minimal repro.
