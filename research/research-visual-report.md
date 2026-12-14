# visual-report: readable AI reports as one offline HTML page: research (2026-12-11, prefix VR)

Scope: what an agent needs to turn its work into a readable visual report, and what to take from four public
projects, diagram-readability studies and seven DESIGN.md files. This file adds to arbiter's report research and
repeats none of it: [research-report-components.md](research-report-components.md) (RM),
[research-report-situations.md](research-report-situations.md) (RA),
[research-report-ux.md](research-report-ux.md) (UX design),
[research-report-render-stack.md](research-report-render-stack.md) (RS),
[research-report-prior-art.md](research-report-prior-art.md) (RP) and
[mockups/report-calcom.html](mockups/report-calcom.html). The skill it informs is `skills/visual-report/`.

Tags: `[unverified]` = source not opened or not confirmed. `[INFERENCE]` = my deduction. `[abstract only]` = only
the abstract or a publisher summary was read, not the paper. Keys: VR1–VR19 projects and design files, VR20–VR29
readability studies, VR30+ engines (for §4).

## 1. Question

The owner wants one skill that lets an agent turn its work into a readable visual report: an implementation report,
a PR/MR recap, a research report, a documentation or explainer page, or a status page. The owner's verdicts going
in: Mermaid and similar diagram-as-code output "looks dumb"; archify (VR1) is over-complicated; the owner will tune
the look himself after this study, so every look-and-feel choice must live in one editable place.

Questions this file answers:

1. What do archify, Understand-Anything, OpenUI and awesome-design-md do that a report skill should take, and what
   should it leave? (§3)
2. What does the evidence say makes a node-link diagram readable? (§4a; the engine choice is §4.)
3. Which components beyond arbiter's five does a general report need, each with a rule? (§5)
4. Which knobs does the owner turn, and where? (§6)

## 2. Sources

Read on 2026-12-13 unless the row says otherwise. Licences checked via the GitHub API on the same day.

| Key | Source | URL | Read as |
|---|---|---|---|
| VR1 | archify `SKILL.md` v3.3 (Apache-2.0) | https://github.com/tt-a1i/archify/blob/main/archify/SKILL.md | full file |
| VR2 | archify `references/pr-review.md` | https://github.com/tt-a1i/archify/blob/main/archify/references/pr-review.md | full file |
| VR3 | archify `references/explainer-authoring.md` | https://github.com/tt-a1i/archify/blob/main/archify/references/explainer-authoring.md | full file |
| VR4 | Understand-Anything README (MIT) | https://github.com/Egonex-AI/Understand-Anything | README, feature and quick-start sections |
| VR5 | Understand-Anything design spec, 2026-03-14 | https://github.com/Egonex-AI/Understand-Anything/blob/main/docs/superpowers/specs/2026-03-14-understand-anything-design.md | schema, dashboard, persona and command sections |
| VR6 | OpenUI spec `overview.md` 1.0 (MIT) | https://github.com/thesysdev/openui/blob/main/spec/overview.md | §1–§2 in full; §3+ skimmed |
| VR7 | awesome-design-md README (MIT collection) | https://github.com/VoltAgent/awesome-design-md | full file |
| VR8 | DESIGN.md: GitHub (getdesign.md analysis) | https://raw.githubusercontent.com/VoltAgent/awesome-design-md/main/design-md/github/DESIGN.md | front matter, headings, Typography principles, Elevation, Signature Components, Don'ts |
| VR9 | DESIGN.md: Linear | https://raw.githubusercontent.com/VoltAgent/awesome-design-md/main/design-md/linear.app/DESIGN.md | same sections + Status & Build Page |
| VR10 | DESIGN.md: Vercel | https://raw.githubusercontent.com/VoltAgent/awesome-design-md/main/design-md/vercel/DESIGN.md | same sections |
| VR11 | DESIGN.md: IBM | https://raw.githubusercontent.com/VoltAgent/awesome-design-md/main/design-md/ibm/DESIGN.md | same sections + Tabs, Iteration Guide, Known Gaps |
| VR12 | DESIGN.md: PlanetScale (getdesign.md analysis) | https://raw.githubusercontent.com/VoltAgent/awesome-design-md/main/design-md/planetscale/DESIGN.md | same sections |
| VR13 | DESIGN.md: Sentry ("Sentri-inspired") | https://raw.githubusercontent.com/VoltAgent/awesome-design-md/main/design-md/sentry/DESIGN.md | same sections + Pills, Badges, Do's |
| VR14 | DESIGN.md: Stripe ("Stripi-inspired") | https://raw.githubusercontent.com/VoltAgent/awesome-design-md/main/design-md/stripe/DESIGN.md | same sections + Pills, Tags |
| VR15 | getdesign.md licence (named in VR8, VR12 front matter) | https://getdesign.md/license | not opened `[unverified]` |
| VR20 | Purchase 1997, "Which aesthetic has the greatest effect on human understanding?", GD 1997, LNCS 1353 | https://link.springer.com/chapter/10.1007/3-540-63938-1_67 | `[abstract only]` (full text paywalled) |
| VR21 | Marriott, Purchase, Wybrow, Goncu 2012, "Memorability of Visual Features in Network Diagrams", IEEE TVCG 18(12) | https://users.monash.edu/~mwybrow/papers/marriott-infovis-2012.pdf | abstract, method overview, conclusion (§6) |
| VR22 | Xu, Rooney, Passmore, Ham, Nguyen 2012, "A User Study on Curved Edges in Graph Visualization", IEEE TVCG 18(12) | https://pubmed.ncbi.nlm.nih.gov/26357153/ | `[abstract only]`; the camera-ready PDF (https://kaixu.me/wp-content/uploads/2012/08/curved-edge-study_infovis2012_camera-ready.pdf) returned HTTP 404; results as summarised by VR23 |
| VR23 | "The State of the Art in Empirical User Evaluation of Graph Visualizations", IEEE Access 9 (2021), DOI 10.1109/ACCESS.2020.3047616 | https://eprints.gla.ac.uk/227646/1/227646.pdf | abstract, §V intro, edge-representation subsection and its summary (the eprint holds 6 pages) |
| VR30 | npm registry metadata for elkjs 0.12.2, @dagrejs/dagre 3.1.5, @hpcc-js/wasm-graphviz 1.32.1, beautiful-mermaid 1.1.3, @terrastruct/d2 0.3.0 | https://www.npmjs.com/ | `npm view <pkg> version license dist.unpackedSize`, re-run 2026-12-13 for §4.3 |
| VR31 | D2 blog: TALA is open source | https://d2lang.com/blog/tala-is-open-source | named by the plan; not opened `[unverified]` (for §4) |
| VR32 | beautiful-mermaid 1.1.3 README (MIT) | https://github.com/lukilabs/beautiful-mermaid | installed copy `node_modules/beautiful-mermaid/README.md`, intro and Quick Start |
| VR33 | D2.js README, `@terrastruct/d2` 0.3.0 (MPL-2.0) | https://www.npmjs.com/package/@terrastruct/d2 | installed copy, Installation, Usage and API Reference (`layout` option) |
| VR40 | archify renderer, viewer and explainer reader, clone of `tt-a1i/archify` HEAD 2026-12-13 (Apache-2.0) | https://github.com/tt-a1i/archify | code read; both fixtures rendered offline with its CLI; notes and citations in `research/visual-report/prior/prior-archify.md` |
| VR41 | diagram-design skill, ADRs 0001, 0005, 0012, 0019, 0021, clone of `cathrynlavery/diagram-design` HEAD 2026-12-13 (MIT) | https://github.com/cathrynlavery/diagram-design | code and ADRs read; both fixtures hand-placed per its SKILL.md and run through its checkers; `research/visual-report/prior/prior-diagram-design.md` |
| VR42 | Understand-Anything dashboard and explain builder, clone HEAD 2026-12-13 (MIT) | https://github.com/Egonex-AI/Understand-Anything | code read, not run; `research/visual-report/prior/prior-understand.md` |

## 3. The four projects

### 3.1 archify (VR1–VR3)

**What it is.** A skill plus Node CLI that writes ten native diagram types (architecture, workflow, sequence,
dataflow, lifecycle, ERD, class, tree, timeline, waterfall) from JSON candidates, an "Explainer" one-page HTML from
a Markdown draft, a PR pack mode, story video, code analysis and a viewer runtime (VR1 §Type router, §Optional
viewer capabilities). The explainer draft is the part that matters here (VR3).

**Take.**

| Idea | Rule for visual-report | Source |
|---|---|---|
| Markdown draft + directives | `@name key=value` header line, then pipe rows; a blank line, the next `@` line or a heading ends the rows; `\|` escapes a pipe; one id namespace for panels, blocks, diagrams and steps | VR3 §Rules that keep a draft valid |
| Located diagnostics | every failure names the line, component, reason and a repair example; the agent fixes the draft and reruns | VR3 §Delivery |
| Conclusion first | the first paragraph after the title is the conclusion; a flat list right after it holds up to four reasons; each `##` is one panel, titled as a specific question | VR3 §Draft, §Panels and layout |
| Form follows shape | a table maps the shape of the information to one form (sequence, workflow, table with badges, steps, task list, callout, facts, chart, code, diff); a diagram replaces the paragraph that would describe it | VR3 §Choose the form |
| Steps beside the diagram | steps that walk a diagram sit in its panel, beside a sticky diagram, each lighting its node; step title = node label | VR3 §Choose the form |
| Badges sparingly | comparison cells take `{good:}`, `{caution:}`, `{bad:}`; "mark only the cells that decide the comparison, usually one or two per row; a badge in every cell reads as noise" | VR3 §Directive reference |
| Checklist when the reader acts | end with `- [ ]` items, one concrete check each | VR3 §Writing |
| Origin of numbers | a chart states whether its numbers are measured, from a source, estimated or illustrative | VR3 §Charts |
| Pinned excerpts | `@code` takes lines from a source's Git commit and range and accepts no authored code text; commit, path and range must exist | VR3 §Inline links and sources |
| Writing rules | English sentences under about 25 words; warnings above 28; one term per thing; refer to panels by heading or label, not position; recompute derived numbers and show the arithmetic once; imperative with its trigger in front | VR3 §Writing, §Delivery |
| PR merged superset | one diagram holds before and after; each element marked `added`/`modified`/`removed` once; `unchanged` only for one-hop neighbours; `emphasis` on one or two elements, not on changed ones; once any change mark exists, colour means change and unchanged elements turn neutral; legend only when a change state exists | VR2 §3 |
| PR order by propagation | storage shape → boundaries and state → interaction and payloads; draw only the layers the PR touches; no view whose only content is `unchanged` | VR2 §2 |
| No verdict words | the PR text must not contain `SAFE`, `LOW RISK`, `MERGEABLE`, `NO IMPACT` or `VERIFIED PR`: "the reviewer owns the verdict" | VR2 §5 `pr-pack/risk-verdict` |
| Body block markers | attach replaces only the text between `<!-- …:start/end -->` markers, so a hand-written description survives a rerun | VR2 §5 |
| Reply shape | the reply reads alone: conclusion in 1–3 lines, then the link; never paste the draft or list gates | VR1 §Output; VR3 §Delivery |
| Not every answer is a page | no page for one-line answers, routine "done, tests pass", raw output | VR1 §Choose the artifact |

**Avoid, and why.**

- Ten diagram types, each with a JSON schema, an example to read and a repair reference (VR1 §Native diagram
  authoring). The authoring cost is what made the owner call it over-complicated. A report needs a graph and a
  sequence; tree, state and dataflow fit the graph with node kinds `[INFERENCE]`.
- Receipts, a separate `browser-check` gate, update checks, offer modes and rules-file edits (VR1 §Update awareness,
  §Choose the artifact). They add steps the reader never sees `[INFERENCE]`.
- Story video, animated SVG, share cards and a viewer runtime (VR1 §Optional viewer capabilities; VR2 §5). Motion
  does not help a static report and costs bytes and a browser `[INFERENCE]`.
- Mermaid chart fences rendered at delivery (VR3 §Charts). The owner rejects the Mermaid look (§1); own horizontal
  bars cover the report cases (§5).
- Image upload in PR attach: needs `gh` ≥ 2.99.0 (VR2 §5 `pr-attach/*`); the local `gh` is 2.46.0 (plan
  environment finding). PR bodies get text only.
- Automatic 12-column panel planning (VR3 §Panels and layout). One reading column is simpler and reads the same on
  a phone `[INFERENCE]`.

### 3.2 Understand-Anything (VR4, VR5)

**What it is.** A plugin that analyses a whole codebase with a multi-agent pipeline into a knowledge graph
(`.ua/knowledge-graph.json`) and serves a React dashboard with graph view, code viewer, chat and a learn panel
(VR4 §Quick Start; VR5 §Dashboard). Its stated aim: "a graph that quietly teaches you how every piece fits
together", not one that impresses (VR4).

**Take.**

- Guided tours "ordered by dependency" (VR4 Features). The schema makes a tour step `{order, title, description,
  nodeIds}`: a step highlights nodes (VR5 §Knowledge Graph Schema). This is the `@steps diagram=` tour.
- Grouping by architectural layer (API, Service, Data, UI, Utility) with a colour-coded legend (VR4 Features);
  `Layer {id, name, nodeIds}` (VR5). Maps to `@graph` groups; the legend is drawn from the groups present.
- Persona-adaptive detail: non-technical readers get concept nodes with the code viewer hidden; experienced devs
  get code first (VR5 §Persona modes). Maps to arbiter's L0 decider view vs L2 folds (research-report-ux.md §3.1).
- Diff impact = changed nodes plus their ripple (VR4 Features; `/understand-diff` VR5 §Commands). Matches archify's
  one-hop rule (VR2 §3).
- Plain-English summary per node (VR5 `GraphNode.summary`). In a static report this is the step detail, not a hover.

**Avoid, and why.** The whole-repo knowledge graph, force layout and the interactive dashboard: arbiter's research
already rejects whole-repo graphs (RP §4.2 row 5; RM §5.3 "above 20 nodes a table wins"). A report is static and
offline; React, Monaco and chat need a server or runtime (VR5 §Tech stack). The token cost of whole-repo analysis
is a warning in its own README (VR4 §2).

### 3.3 OpenUI (VR6)

**What it is.** A line-oriented language the model writes against a fixed component library; the client parses and
renders it while it streams (VR6 §1.1). Version 1.0 adds conformance fixtures and a message protocol (VR6 §What's
new).

**Take.**

- The model writes against a fixed library, never raw HTML (VR6 §1.1). Same as arbiter's RS §2.6 takeaway ("fixed
  catalog").
- "The library generates a system prompt that teaches the model the language and your components" (VR6 §1.3,
  Quickstart `generateSystemPrompt`). For visual-report: one registry is the source for the parser, the validator
  and the `vr spec` reference the agent reads, so the docs cannot drift from the renderer.
- Errors name the statement, the problem and a hint listing what is allowed (VR6 §2.12 JSON example). The same
  shape fits a draft diagnostic ("unknown directive; known: …").
- Conformance fixtures: plain-text cases with expected results (VR6 §What's new). The skill's per-kind valid
  templates and the one-draft-per-error tests play that role `[INFERENCE]`.

**Avoid, and why.**

- Error recovery that drops the smallest broken piece and renders the rest (VR6 §1.2, §2.12). Right for a live chat
  UI; wrong for a report, where a silently missing panel is a false report. visual-report fails the whole render on
  any error instead `[INFERENCE]`.
- Streaming, hoisting, reactive `$state`, queries, mutations, actions, forms (VR6 §2.2–§2.10). A report is a static
  file read after the work is done.
- The React runtime (VR6 Quickstart). The page is plain HTML with a few lines of inline script.
- Tension with RS §2.6 ("let the LLM emit domain data only; never a UI tree"): the draft directives are report
  semantics (`@needs`, `@trace`, `@claims`), not layout, so they stay on the domain side of that line
  `[INFERENCE]`.

### 3.4 awesome-design-md (VR7–VR15)

**What it is.** A curated collection of 134 DESIGN.md files analysing public sites (VR7 badge). DESIGN.md is "a
plain-text design system document that AI agents read to generate consistent UI": AGENTS.md says how to build,
DESIGN.md says how it should look (VR7 §What is DESIGN.md?).

**Shape, as read.** YAML front matter with `version`, `name`, `description`, then token maps `colors`,
`typography`, `rounded`, `spacing`, `components` (all seven files, VR8–VR14). Prose sections: Overview, Colors
(Brand & Accent, Surface, Text, Semantic), Typography (Font Family, Hierarchy, Principles, Note on Font
Substitutes), Layout, Elevation & Depth, Shapes, Components (buttons, cards, inputs, navigation, signature
components), Do's and Don'ts; four of seven add Responsive Behavior and an Iteration Guide; IBM and Linear add
Known Gaps (VR9, VR11, VR13, VR14). Component specs reference tokens as `{colors.ink}` (VR8–VR14). No file read has
an "Agent Prompt Guide" heading; the Iteration Guide plays that role (VR11 §Iteration Guide).

**Take.** The format: tokens in front matter that code reads, prose that explains each token's role, Do's and
Don'ts, and a short guide for the agent. That makes the owner's single tuning surface. Per-file ideas: §5.2.

**Avoid, and why.** Copying values or text. The repo is MIT (VR7 §License) but the getdesign.md files carry their
own licence line and ask to keep it when copying (VR8 line 6; VR12), and that licence was not read (VR15
`[unverified]`). Take ideas only. Brand fonts (Mona Sans, Sohne, Plex) are out too: the report is offline and uses
system fonts (VR14 §Font Family says Sohne is proprietary).

## 4. Diagram rendering

Question: which layout engine gives the renderer the most readable diagrams, and which rules does the painter
follow? Answered by a bake-off run on 2026-12-13 in `research/visual-report/bakeoff/` (`npm ci && node run.mjs`;
output `out/bakeoff.html`, `out/metrics.json`, screenshot `out/bakeoff.png`). Readability evidence is §4a (D1–D6).

### 4.1 Why default Mermaid output reads poorly

The owner's verdict was that Mermaid output "looks dumb" (§1). The bake-off could not render stock Mermaid: it needs a
browser or `mmdc`, and neither is installed (plan, Environment). So the points below are `[INFERENCE]` from the two
reference columns and from §4a, not measured on stock Mermaid:

- **Curved edges.** Stock Mermaid flowcharts draw edges as smooth curves (its default curve is `basis`
  `[unverified]`). Curved edges were the worst directed-edge style for time and errors (D3, D4). D2's own column
  shows the same look: its default layout is dagre (VR33 §API, `layout` default `'dagre'`) and it draws Bézier
  edges (bake-off `workflow` row, d2 cell).
- **Uniform boxes.** One box shape and one weight for every node; kind and change status are not encoded. The house
  painter maps node `kind` to a shape and `change` to border, badge and legend (step 3 of the plan).
- **Label placement.** Labels sit on the line with no backing, so line and text cross. Both reference columns show
  small labels (beautiful-mermaid emits `font-size="11"`–`"12"`, the house painter uses 12 px edge labels on a pill).
- **Width.** beautiful-mermaid laid the `architecture` fixture out 2073 × 366 px, one long row with its three groups
  side by side; scaled to a 1000 px reading column its labels shrink to about 6 px. It uses ELK internally (VR32,
  "The ELK.js layout engine runs synchronously"), so this is ELK's defaults plus Mermaid's input model, not a
  different engine.
- **Not offline.** beautiful-mermaid's SVG starts with `@import url('https://fonts.googleapis.com/…Inter…')`
  (seen in the bake-off output). A report opened offline falls back to another font; the CSP of step 7 would block
  the request anyway.

### 4.2 Set-up

- **Fixtures** (renderer graph IR, `fixtures/*.json`): `architecture` = arbiter's own modules (9 nodes in 3 groups,
  12 labelled edges taken from the `from .x import` lines in `arbiter/*.py`); `pr-change` = a merged-superset PR
  view (10 nodes: 2 added, 2 modified, 1 removed, 5 unchanged one-hop neighbours; 11 edges, 2 `emphasis`);
  `workflow` = top-down flow (8 nodes, 2 `decision`, 1 dashed loop-back, 10 edges).
- **Own-painted engines**: ELK (`layout-elk.mjs` as shipped), dagre, Graphviz `dot` via wasm. All three take node
  sizes from `sizeNodes` and label sizes from `labelSize`, read `node-gap`/`layer-gap` from DESIGN.md, and are painted
  by the same `paintGraph`. Only the layout differs.
- **Graphviz edge labels.** `splines=ortho` drops `label` and places `xlabel` with no regard for nodes: the first
  run gave 8 of 12 and 7 of 11 labels overlapping a node or another label (`architecture`, `pr-change`). The
  adapter now routes each labelled edge a→b as a→L→b through a label-sized box L, which dot reserves room for; the
  numbers below are that version (0 overlaps).
- **Reference engines**: beautiful-mermaid and D2 (`@terrastruct/d2`) get the IR converted to Mermaid / D2 text
  and keep their own SVG, shown as `<img>` so their styles stay isolated. Both ran in Node 24 without a DOM or binary;
  no column was dropped. npm warns at install: `@terrastruct/d2@0.3.0: @terrastruct/d2 has moved to @d2lang/d2.
  Please migrate to @d2lang/d2.`
- **Metrics** (`metrics.mjs`), after dropping duplicate and collinear points: *crossings* = proper intersections
  between segments of different edges (touching at a shared endpoint and collinear overlap do not count);
  *bends* = points − 2 per edge; *diagonal segments* = segments that are neither horizontal nor vertical (tolerance
  1.5 px); *area*, *aspect*, *width ≤ 1000 px*. Also reported, outside the decision rule: label boxes overlapping a
  node or another label, edges drawn through a third node, and track shared by two edges with no node in common. All
  three were 0 for every own-painted cell.

### 4.3 Engines and measurements

| Engine | Licence | Version | Unpacked | Runs in Node 24 | Role here |
|---|---|---|---|---|---|
| elkjs | EPL-2.0 OR GPL-3.0-or-later | 0.12.2 | 8.2 MB | yes | own-painted (renderer default before this test) |
| @dagrejs/dagre | MIT | 3.1.5 | 1.4 MB | yes | own-painted |
| @hpcc-js/wasm-graphviz | Apache-2.0 | 1.32.1 | 2.2 MB | yes (wasm) | own-painted |
| beautiful-mermaid | MIT | 1.1.3 | 2.1 MB | yes | reference look |
| @terrastruct/d2 | MPL-2.0 | 0.3.0 (D2 v0.10.1) | 17.3 MB | yes (wasm worker) | reference look |

Licence, version and size from `npm view <pkg> version license dist.unpackedSize` on 2026-12-13 (VR30). dagre moved
from 3.1.4 (plan, 2026-12-11) to 3.1.5. Layout runs when the report is rendered, so engine size never reaches the
HTML.

| Fixture | Engine | Crossings | Bends | Diagonal segments | Crossings + bends (raw) | Crossings + bends + diagonals | Size px | ≤ 1000 px wide |
|---|---|---|---|---|---|---|---|---|
| architecture | elk | 0 | 26 | 0 | 26 | 26 | 2072 × 284 | no |
| architecture | dagre | 2 | 13 | 18 | 15 | 33 | 1293 × 435 | no |
| architecture | graphviz | 1 | 25 | 7 | 26 | 33 | 1246 × 544 | no |
| pr-change | elk | 0 | 14 | 0 | 14 | 14 | 1789 × 287 | no |
| pr-change | dagre | 2 | 9 | 10 | 11 | 21 | 1561 × 248 | no |
| pr-change | graphviz | 0 | 22 | 7 | 22 | 29 | 1705 × 358 | no |
| workflow | elk | 1 | 16 | 0 | 17 | 17 | 557 × 802 | yes |
| workflow | dagre | 0 | 10 | 10 | 10 | 20 | 434 × 928 | yes |
| workflow | graphviz | 0 | 10 | 3 | 10 | 13 | 423 × 1098 | yes |

What the gallery shows (`out/bakeoff.png`):

- **ELK** routes strictly orthogonally, but puts each edge label in its own layer and runs back edges around the
  whole drawing. `architecture` becomes one 2072 px row with a loop-back along the bottom. Without labels the same
  graphs are 1186 / 1087 / 413 px wide. The ELK rows above include `elk.layered.considerModelOrder.strategy=NODES_AND_EDGES`, now in `layout-elk.mjs`; it
  lowered crossings + bends from 27 / 18 / 19 to 26 / 14 / 17. The decision below holds either way.
- **dagre** draws straight diagonal segments through the label point (18, 10 and 10 of them). It has the most
  crossings on two fixtures (2, 2, 0).
- **Graphviz** with label boxes is mostly orthogonal and compact in `architecture` (1246 px). Its diagonals sit
  where the two halves of a labelled edge meet under the label `[INFERENCE]`. Its ortho router ends edges anywhere
  along a node's box side, so edges from a `decision` diamond start in empty space below the diamond (`workflow`).
- **No engine fits 1000 px** for the two left-to-right fixtures. The horizontal scroll region of step 7 is needed, and
  `direction=down` is the agent's lever for wide graphs.

### 4.4 Decision

**Raw rule** (fixed in the plan before the run): ship ELK unless dagre or Graphviz has ≥ 25 % fewer crossings +
bends than ELK on at least 2 of 3 fixtures; if both qualify, take the lower total. First run (ELK 27 / 18 / 19):
dagre qualified on 3 of 3. Final run (ELK 26 / 14 / 17, with `considerModelOrder`): dagre qualifies on 2 of 3
(15 ≤ 0.75 × 26 on `architecture`, 10 ≤ 0.75 × 17 on `workflow`; 11 > 0.75 × 14 on `pr-change`) and Graphviz on
1 of 3 (`workflow`). Either way the raw rule picks **dagre**.

**Why the rule was corrected.** The raw metric is biased toward non-orthogonal routing. A diagonal segment scores
0 bends, yet it needs at least 1 bend to become orthogonal, which the house style requires (§4.5 rule 2, from
D2–D4). The raw rule also weighs a crossing like a bend, while D1 ranks crossings first. Corrected rule:

1. bends = (points − 2) + diagonal segments, per edge;
2. crossings first: an engine with more crossings than ELK on a fixture cannot win that fixture;
3. otherwise as before (≥ 25 % lower crossings + bends on ≥ 2 of 3 fixtures).

Result (final run): dagre wins no fixture (more crossings than ELK on `architecture` and `pr-change`, 20 > 12.75 on
`workflow`); Graphviz wins none either (13 > 12.75 on `workflow`; the first run, against ELK's 19, gave it
`workflow`). **Outcome: ELK stays the engine.** Only ELK ships in
`skills/visual-report/renderer/`; the dagre and Graphviz adapters stay in the bake-off. `out/metrics.json` holds
both rule results under `decision.raw` and `decision.corrected`.

ELK's weak spot is width: labelled graphs run 1.6–2× wider than unlabelled ones (above), and no label option tried
(`elk.edgeLabels.inline`, `considerModelOrder`, `wrapping.strategy=MULTI_EDGE`) narrowed them. `layout-elk.mjs` therefore
retries a layout wider than 1000 px top-down when the draft sets no `direction=`, and keeps the narrower one. Without
their `direction`, the fixtures come out 559 × 1198 (architecture), 622 × 961 (pr-change) and 557 × 802 (workflow).
An explicit `direction=` is kept as written.

### 4.5 Readability rules adopted

Each rule is applied by the painter, the layout adapter or the validator:

1. Zero crossings where row order allows (D1). Engines minimise them; the agent orders `@graph` rows by flow,
   because model order breaks ties (ELK `considerModelOrder` measured above).
2. Straight segments, never curved splines (D3, D4). Bends are rounded by `edge-radius` only at the corner, so
   segments stay straight.
3. Arrowheads on every directed edge (D5); `emphasis` doubles the stroke and uses `accent` on ≤ 2 edges (VR2).
4. Aligned layers from a layered layout; no force layouts (D2; VR4 avoid list, §3.2).
5. Budgets: soft 15 nodes / 20 edges, hard 30 / 40 (research-report-ux.md §3.8); fixtures here are 8–10 nodes, the
   range the studies used (§4a).
6. Labels ≤ 32 characters, wrapped at most to 2 lines in a node, edge labels on a canvas pill so lines never cross
   text.
7. Status and change are glyph + word, never colour alone: `+ added`, `~ modified`, `− removed` badges and legend.
8. Every diagram has a text twin (`twin(g)`): SVG `<desc>` and a "Text version" fold.
9. Groups are layers or components with a label top-left; grouping follows architecture, not file layout (VR4,
   VR5).

### 4.6 Knobs

All in `skills/visual-report/DESIGN.md` under `diagram:` (§6 lists every key):

| Key | Effect seen in the bake-off |
|---|---|
| `engine` | layout engine; `elk` (the only shipped engine, kept by §4.4) |
| `direction` | `right` or `down`; `down` is the fix for graphs wider than 1000 px |
| `font-size` | label size; drives node and label measurement, so it changes layout width |
| `node-padding`, `node-min-width`, `node-max-width` | node box size and where labels wrap |
| `layer-gap` | distance between layers (dagre `ranksep`, ELK `nodeNodeBetweenLayers`, dot `ranksep`) |
| `node-gap` | distance inside a layer (dagre `nodesep`, ELK `spacing.nodeNode`, dot `nodesep`) |
| `edge-radius` | corner rounding at bends |
| `stroke` | base stroke of nodes and edges |
| `group-padding` | ELK group padding; dagre has no cluster padding option and keeps its own 24–56 px margin |

## 4a. Readability evidence for diagrams

| # | Finding | Strength | Source |
|---|---|---|---|
| D1 | Reducing edge crossings is "by far the most important aesthetic"; fewer bends and more symmetry help less; maximising the minimum angle and fixing nodes and edges to an orthogonal grid showed no significant effect. Measured as time and errors, online. | moderate | VR20 `[abstract only]` |
| D2 | In recall of small network diagrams, symmetry, collinearity and orthogonality were the strongest features people noticed and kept; horizontal/vertical edges had some support; node alignment and parallel edges were not significantly preserved. Stimuli were small; larger graphs were too hard to recall in the 3 s exposure. | moderate | VR21 abstract, §6 |
| D3 | Uniform curvature on all edges hurt readability, more as curvature grew (28 participants); Lombardi-style curves showed no significant difference from straight edges (65 participants). | moderate | VR23 summarising VR22; VR22 `[abstract only]` confirms "significant performance differences between the straight and curved edges" |
| D4 | Across studies, curved links were the worst directed-edge style on time and errors (replicated with 62 participants); straight links read faster (30 of 32) and easier (23 of 32), while curves were preferred only for looks (16 of 32). | moderate (replicated) | VR23 edge-representation subsection and summary |
| D5 | For directed edges, tapered edges were fast, but a replication found arrowheads more accurate. | moderate | VR23 same subsection |
| D6 | One study reported participants faster on layouts with crossings, with no accuracy difference, yet preferred layouts without crossings; the survey text as extracted reads oddly, so do not lean on it. | weak | VR23 (Huang et al.) |

What this means for the painter `[INFERENCE]` from D1–D5:

- Minimise crossings first (D1); order rows to get zero where possible. This matches RM's layout rule
  (research-report-ux.md §3.8 "zero crossings by row order").
- Straight or orthogonal segments, never curved splines (D3, D4); round only the bend corners a few pixels, which
  keeps segments straight.
- Orthogonal routing and aligned layers are justified by collinearity and orthogonality aiding memory (D2), not by a
  grid improving task speed (D1 found none). Treat bends as a secondary cost (D1).
- Keep arrowheads on directed edges (D5).
- These studies used small abstract graphs (D2); arbiter's budgets of ≤ 15 nodes and ≤ 20 edges
  (research-report-ux.md §3.8) keep diagrams in that range.

## 4b. How archify, diagram-design and Understand-Anything draw, select and explain components

Question (owner, 2026-12-13): how do the leading diagram skills draw, can a reader select a component and see its
links, and how does a reader get answers about one component? Full notes with `path:line` citations are in
`research/visual-report/prior/prior-{archify,diagram-design,understand}.md`; renders and screenshots of our two
bake-off fixtures in each style are beside them.

### 4b.1 Drawing

| | archify [VR40] | diagram-design [VR41] | visual-report today |
|---|---|---|---|
| Who places nodes | own placement and routing code (~300 KB); the model may place nodes | the model writes every coordinate; stdlib checkers report overlaps with move-by-N fixes | ELK layered |
| Node | fixed 128×60 card, type icon, mono name that shrinks | type tag + name + mono sublabel (path); kind by fill/stroke | one wrapped label; kind by shape |
| Edge label | 10 px pill on the line | small mono capitals on a flat plate beside the line | bordered pill on the line |
| Groups | tinted boxes, stacked rows ≤ 1000 px wide | stacked horizontal bands | ELK compound boxes, often one long row |
| Architecture fixture | 728×798, 0 crossings, 8 bends | 720×560, 9 bends (hand) | 2072×284 (559×1198 top-down), 0 crossings, 26 bends |
| PR fixture | tinted changed nodes; elements > 1 hop from a change at 0.48 opacity | before / numbered change ledger / after triptych; over its own budget (10/11/11 vs 8/10/8) | merged superset, coloured borders, unchanged nodes faded |

Both draw orthogonal edges with rounded corners and arrowheads, as we do (§4.5). The visible gap to ours is node
anatomy, label plates, banded groups and about 3× fewer bends at the same area and crossings. That gap comes from
placement, not from the engine family `[INFERENCE]`: archify reaches it with a grid placer, diagram-design with hand
placement.

### 4b.2 Selection and links

- archify: hover or focus previews one hop (incident edges and their endpoints, rest at 0.2); click or Enter commits
  it (`aria-pressed`, rest at 0.13, `#focus=<id>` deep link, Escape clears); Upstream / Downstream buttons show the
  whole reachable subgraph with counts. Direction on the canvas is colour only (out cyan, in violet); words appear
  in the side panel [VR40].
- diagram-design: an optional, reviewed controller script (ADR 0021): hover, focus, click or Enter shows direct
  links both ways, rest at 0.3, a screen-reader status line, Escape resets; with JS off or in print the full graph
  shows. It does not tell upstream from downstream [VR41].
- Understand-Anything: click rings the node and its one-hop neighbours, fades the rest to 0.2 and edges to 0.08;
  nodes are not keyboard-reachable and there is no per-node link [VR42].
- None of the three shows direction on the canvas without colour. visual-report can: incident edges get `.in` /
  `.out` with different dash or weight, and a status line says "N outgoing (…), M incoming (…)" in words.

### 4b.3 Details and questions on a component

- archify: a floating "passport" (kind, group, authored explanation ≤ 1200 chars, sources pinned to a commit,
  incoming / outgoing lists, copy link) that covers about half the diagram at 1365 px; its explainer page links node
  names in prose to nodes both ways; an "Ask" button copies a prompt (page, panel id, quote, question chip) for the
  reader's own agent, with no network [VR40].
- diagram-design: no hidden disclosure (ADR 0019): every fact sits in the default frame because PNG export, print
  and embeds capture only that frame. So details live in an always-visible directory under the map, one plain line
  per node, highlighted when the node is pinned; the delta view adds a numbered change ledger [VR41].
- Understand-Anything: a side panel with summary, file and lines, child symbols and "calls / called by"; questions
  need a live model in the terminal or MCP server, built from the node, its neighbours and layer plus five fixed
  "explain" questions; answers are not checked [VR42].
- What fits a static offline report: authored per-node notes and sources, "calls / called by" derived from the
  edges, deep links, steps that light several nodes, and an "Ask about this" button that copies a grounded prompt.
  Live chat does not fit.

### 4b.4 What to change in visual-report (ranked)

1. Select a component: click, Enter or focus on a node lights it, its incident edges (incoming and outgoing styled
   apart, not by colour alone) and its neighbours, dims the rest, writes a status line in words, sets `#<graph>-<node>`;
   Escape clears; without JS the graph stays whole [VR40] [VR41] [VR42].
2. A component directory under each graph: one entry per node with an optional authored note and source, plus
   "sends … to / receives … from" derived from the edges; selection highlights its entry; it doubles as the text
   twin [VR41] [VR42].
3. Questions on a component: an "Ask about this" button that copies a prompt grounded in the node, its links, note,
   sources and the report path [VR40] [VR42]; optionally author-written questions and answers per node.
4. Look: node anatomy (type tag, name, mono sublabel), edge labels on flat plates beside the line, groups stacked as
   bands with an aspect budget, an ELK option search that keeps the layout with fewest crossings + bends [VR40]
   [VR41].
5. PR views: tint changed nodes, subdue elements more than one hop from a change, print `+ ADDED` / `~ CHANGED` /
   `− REMOVED` in the node, and a numbered change ledger beside the diagram [VR40] [VR41].

Avoid: a panel floating over the diagram [VR40], hover-only facts [VR41], animated edges and 0.08 fades [VR42],
hand-placed coordinates written by the model (diagram-design's checkers missed text overflow on CSS-styled nodes,
[VR41] §4), and ~900 KB per-diagram viewers [VR40].

### 4b.5 What was built (2026-12-13)

The owner chose a side panel over a directory under the graph, both kinds of questions (answered and open) plus
the Ask button, every look change, and the change ledger. Built on PR #17:

- **Selection.** Click, or Tab and Enter, on a node. Outgoing edges turn solid and heavy, incoming edges dashed and
  heavy; neighbours stay and the rest dims to 20 %. A status line says it in words ("sends to 2 (…), solid;
  receives from 1 (…), dashed"). `#<graph>-<node>` is written to the URL and read on load; Esc clears. Checked in
  headless Chromium on the explainer and PR gallery pages, with no console errors.
- **Component panel** (`@about diagram=<graph>`, rows `node | note | text`, `node | ask | question | answer`,
  `node | open | question`). Beside the graph when the SVG is at most 720 px wide and the figure at least 46rem;
  under it otherwise. Without JS every entry shows. "Ask about this" copies the entry, the report title and path as
  a prompt; when the clipboard is refused it shows the prompt in a selected text box.
- **Look.** Each node has a small-caps tag (change word, then kind), the name, and the `@source path=` in mono, cut
  from the start. Edge labels sit on flat `surface` plates. A group alone on its stretch of the main axis widens to
  a full band. Changed nodes are tinted and numbered in row order, the legend counts each mark, and nodes more than
  one link from a change fade.
- **Layout search.** Every graph is laid out with 4 ELK option sets (both directions when none is given). The
  renderer keeps the one that fits 1000 px, then has the fewest crossings, then stays inside `aspect-max` = 2.5,
  then has the fewest bends. Bake-off fixtures, crossings / orthogonal bends: architecture 0/26 → 0/26, pr-change
  0/14 → 0/14, workflow 1/17 → 1/14. Of 13 option sets tried, only `NODE_SIZE` node flexibility came near archify
  (pr-change 0/0, workflow 1/2), and it got there by stretching boxes to uneven sizes (the delivery-worker box came
  out about twice its neighbours' height in the render). It is not shipped. archify's 8/5 comes from its own router,
  not from ELK options [INFERENCE].

## 5. Readable components

### 5.1 Components and their rules

arbiter's five carry every layer and situation: verdict line, table, evidence block, fold, needs-you callout (RM
§3; research-report-ux.md §3.7). Their caps, the glyph + word + Okabe-Ito status vocabulary and the four-renderer
table are in research-report-ux.md §3.7–§3.9; the situation shapes S1–S8 are in RA §3 and research-report-ux.md
§3.10. visual-report keeps all five. A general report (not only a code review) adds the rows below. Budgets are
the starting values of `budgets.*` (§6).

| Component | Job | Rule | Source |
|---|---|---|---|
| Stat tiles | a few headline numbers | ≤ 4 tiles; mono, tabular numerals; each with unit and, if not obvious, a note; state uses the status vocabulary | VR8 (mono for numbers), VR14 (tabular figures); cap `[INFERENCE]` from research-report-ux.md §3.7 "≤ 4 verdict values" |
| Status chip | state of one item | glyph + word, colour only as a third cue; never colour alone | RM §3.0 vocabulary; research-report-ux.md §3.7; VR9 (small pill), VR13 |
| Change map | which files changed and how much | directory-grouped list; kind glyph + word (`+ added`, `~ modified`, `− removed`, `→ renamed`); path in mono; churn bar; one note per row; ≤ 15 rows, rest folded; computed from git, not written by the agent | RA S7 ("a flat file list" is a never; map ≤ 10 rows); research-report-ux.md §3.10 S7 (churn bars); VR2 §5 (verified change rows) |
| Steps beside diagram | walk a diagram in dependency order | step title = node label; the step lights its node; diagram sticky beside the steps on wide screens, stacked on narrow | VR3 §Choose the form; VR4 guided tours; VR5 `TourStep.nodeIds` |
| Requirement trace table | is each requirement met, and what proves it | one row per requirement: id, text, status chip, code anchor, test; trace words `met / at risk / not met / check / not measured` | research-report-ux.md §3.2–§3.3 (DG1 and its matrix twin) |
| Claims with sources | research answer | one claim per row, source chips `[n]` beside it, strength chip from a defined scale; an unsourced claim carries `[INFERENCE]` | RA S6 ("a sources list detached from the claims" is a never); VR3 §Writing (cite a source per claim the reader cannot check) |
| Options list | ask for a decision | the closed question; recommended option first; ≤ 4 options, each with its consequence; what happens with no reply | RA S3 |
| Stage list | status of a long run | one line per stage: state chip, detail, elapsed; no percent bar, no single ETA | RA S2; research-report-ux.md §3.10 rule "No percent, no single ETA" |
| Horizontal bars | numbers compared across items | label column, bars, value at bar end in mono; ≤ 2 series; caption `Origin: measured / estimated / illustrative / source` is required | VR3 §Charts (origin of numbers, horizontal for long labels) |
| Comparison table badges | options compared on criteria | `{good:}`, `{caution:}`, `{bad:}` only on the cells that decide the row, usually 1–2; badge = glyph + word | VR3 §Directive reference |
| Checklist | the reader must verify | task list, one concrete check per item; inside the needs-you callout when it is the reader's to-do | VR3 §Writing; RM §3.5 |
| Change-marked diagram | PR recap | merged superset, one-hop neighbours, ≤ 2 emphasised, colour means change once marks exist, legend lists only present states | VR2 §3; VR4 diff impact |

Kind gates follow from the sources: a PR recap has no status chip and no verdict words (VR2 §5); a research report
has no claim without a source or `[INFERENCE]` (RA S6); a status page has no percent bar or single ETA (RA S2).

### 5.2 Ideas from seven DESIGN.md files

Ideas only. No value or sentence below is copied from a file; each row names the idea and where it appears.

| File | Idea worth taking for a report | Where | Not for us |
|---|---|---|---|
| GitHub (VR8) | Mono marks anything machine-like: numbers, labels, short quotes. Flat elevation: hairline borders on every cell, no drop shadows. Headlines carry hierarchy by size, not heavy weight. | §Typography Principles; §Elevation & Depth; §Don't | graph-paper bands, brand green for actions |
| Linear (VR9) | A small neutral status pill (muted text on a tinted surface) and changelog-style rows split by a 1px bottom rule: the shape of a stage list or change map row. Mono only in code contexts. | §Status & Build Page; §Typography Principles | near-black canvas as default, negative tracking |
| Vercel (VR10) | Mono for the technical layer only (eyebrows, code), never body paragraphs. A hairline-inset card as the one "this is a card" cue; weight ceiling well below bold. | §Typography Principles; §Elevation & Depth | mesh gradients, period-terminated slogans, layered shadows |
| IBM (VR11) | Depth by surface change and 1px hairlines, no shadows; alternate surface bands for rhythm; a selected tab marked by a 2px accent underline; treat the accent as scarce. Known Gaps section admits what the analysis did not see. | §Elevation & Depth; §Tabs; §Iteration Guide; §Known Gaps | light 300-weight display type, square-only corners |
| PlanetScale (VR12) | Plain-text-manual density: one-pixel boxes for tables and panels, a dotted rule between sections, a marker-pen highlight for a single fact per block, a short tag beside a name inside the text line, ASCII diagrams as a deliberate style. | §Elevation & Depth; §Signature Components | one mono size for everything (too uniform for L0/L2 layers) |
| Sentry (VR13) | Small category pills with tight radius; a highlight chip reserved for one role only. Body line height differs between functional and marketing surfaces. | §Pills, Badges, and Highlight Chips; §Do | illustrated mascots, lime on violet |
| Stripe (VR14) | Tabular figures wherever numbers or counts appear, so columns of values align; soft pill tags for categories. | §Typography Principles; §Pills, Tags, and Chips | proprietary thin display font, gradient mesh |

Common to four of seven: depth from hairlines and surface tint, no drop shadows on cards (VR8, VR9, VR11, VR12).
Vercel's first card level is an inset hairline (VR10). Sentry and Stripe lift cards with shadows (VR13, VR14
§Elevation & Depth). visual-report starts flat: hairlines, one surface tint, no shadows.

## 6. Decisions and tuning knobs

Every value the owner tunes lives in `skills/visual-report/DESIGN.md` front matter; the renderer reads it at render
time (`--design <path>` loads a variant). Keys below are the plan's step-2 list; `skills/visual-report/DESIGN.md`
did not exist when this section was written. Colour keys ending in `-dark` set the dark-theme value.

| Key | What it changes |
|---|---|
| `colors.canvas`, `-dark` | page background |
| `colors.surface`, `-dark` | panel, group and table-header tint; phase bands in sequences |
| `colors.ink`, `-dark` | body text, node labels, edges |
| `colors.ink-muted`, `-dark` | meta line, captions, group labels, unchanged nodes in a change-marked diagram |
| `colors.hairline`, `-dark` | table rules, panel borders, unchanged node borders |
| `colors.accent`, `-dark` | links, focus ring, emphasised edges and nodes, step highlight |
| `colors.done`, `partial`, `blocked`, `check`, `optional`, `none`, `running` | status chip and stage colours (Okabe-Ito); always third to glyph and word |
| `colors.added`, `modified`, `removed` | change-mark borders, badges and change-map glyphs |
| `colors.series-1`, `series-2` | bar colours for the first and second series |
| `typography.sans` | font stack for prose and diagram labels (system fonts only) |
| `typography.mono` | font stack for code, paths, numerals, stat values |
| `typography.body-size`, `body-line` | body text size and line height |
| `typography.h1-size`, `h2-size`, `h3-size` | title, panel heading, sub-heading sizes |
| `typography.small-size` | captions, meta line, group labels, chips |
| `typography.mono-size` | code and path size |
| `typography.stat-size` | stat tile numerals |
| `spacing.xs` … `spacing.xl` | gaps and padding scale used by every component |
| `radius.sm`, `md`, `lg` | chip, node and panel corner radii |
| `diagram.engine` | layout engine (default `elk`; changed only by the §4 decision rule) |
| `diagram.direction` | default flow direction (`right` or `down`); a block's `direction=` overrides |
| `diagram.font-size` | node and edge label size in px; also drives text measurement |
| `diagram.node-padding` | space between a node's border and its label |
| `diagram.node-min-width`, `node-max-width` | node width clamp; labels wrap inside the max |
| `diagram.layer-gap` | distance between layers (columns or rows) |
| `diagram.node-gap` | distance between nodes in one layer |
| `diagram.edge-radius` | corner radius at edge bends (keeps segments straight, D3–D4) |
| `diagram.stroke` | base stroke width of nodes and edges |
| `diagram.group-padding` | space between a group border and its children |
| `budgets.soft-nodes`, `soft-edges` | warning thresholds per diagram (research-report-ux.md §3.8: 15 / 20) |
| `budgets.hard-nodes`, `hard-edges` | error thresholds per diagram |
| `budgets.label-chars` | longest label before a warning (RM U12: 32) |
| `budgets.seq-actors`, `seq-messages` | sequence soft limits (errors at 2×) |
| `budgets.table-cols`, `table-rows` | table caps; rows beyond fold under "N more" (research-report-ux.md §3.7: 5 / 10) |
| `budgets.needs-words` | longest needs-you instruction (RM §3.5: ≤ 8 words) |
| `budgets.sentence-words` | longest sentence before a warning (VR3: 28) |
| `budgets.stats` | stat tile count (§5.1: 4) |
| `budgets.options` | options per decision (RA S3: 4) |
| `budgets.code-lines` | longest `@code` excerpt |
| `budgets.changes-rows` | change-map rows before the fold |

Decisions recorded here:

1. Draft language: Markdown + `@directive` lines + pipe rows (VR3), one registry as the source of parser,
   validator and agent reference (VR6 §1.3).
2. Strict gate: any error stops the render; no partial page (contrast VR6 §2.12) `[INFERENCE]`.
3. Own SVG painter on a layout engine, no Mermaid look (§1; D1–D5); engine chosen in §4.
4. PR recap: merged superset, one-hop neighbours, no verdict words, no status chip (VR2 §2, §3, §5).
5. Look: flat, hairlines, system fonts, mono numerals, glyph + word status (VR8, VR11, VR14; RM §3.0).
6. One tuning surface: DESIGN.md front matter in the awesome-design-md shape (VR7), values our own.
