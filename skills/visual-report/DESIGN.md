---
# visual-report house design. The renderer reads this front matter; change a value, re-render, done.
# Subset of YAML: 2-space nested maps, one scalar per line, "quoted" or bare values, # comment lines.
theme:
  # scheme: a colour scheme from themes/<id>.md layered over the colours below (vr render --theme <id> overrides it;
  # none keeps these colours). mode: the palette a reader gets before touching the toggle: dark, light or auto (system)
  scheme: carbon-acid
  mode: dark
colors:
  # light theme; a key ending in -dark is the dark-theme value of the key without it (schemes set the -dark keys)
  canvas: "#ffffff"
  canvas-dark: "#0a0a0b"
  surface: "#f5f5f4"
  surface-dark: "#121214"
  raised: "#ebebe9"
  raised-dark: "#1a1a1d"
  ink-strong: "#09090b"
  ink-strong-dark: "#fafafa"
  ink: "#1f1f23"
  ink-dark: "#d9d9de"
  ink-muted: "#57575e"
  ink-muted-dark: "#8f8f99"
  hairline: "#dcdcdf"
  hairline-dark: "#27272b"
  accent: "#0a64d8"
  accent-dark: "#3b8cff"
  # status: solid fills with an -on text colour computed for contrast; always paired with a glyph and a word
  done: "#15a34a"
  partial: "#f59e0b"
  blocked: "#dc2626"
  check: "#db2777"
  optional: "#0891b2"
  none: "#71717a"
  running: "#7c3aed"
  # change marks in diagrams and the change map
  added: "#15a34a"
  modified: "#d97706"
  removed: "#dc2626"
  # chart series
  series-1: "#0a64d8"
  series-2: "#f59e0b"
  # code: syntax colours
  code-keyword: "#cf222e"
  code-function: "#8250df"
  code-string: "#0a3069"
  code-number: "#0550ae"
  code-comment: "#6e7781"
typography:
  # fonts by id (renderer/src/fonts.mjs: every @fontsource font it lists, or system); each is embedded in the page
  heading: instrument-serif
  body: newsreader
  mono: geist-mono
  body-size: 17px
  body-line: 1.6
  h1-size: 52px
  h2-size: 32px
  h3-size: 19px
  small-size: 14.5px
  mono-size: 13.5px
  stat-size: 40px
  eyebrow-size: 11.5px
  # weight ceiling: nothing on the page is heavier than weight-heading; serif headings stay at their one weight (400)
  weight-heading: 600
  weight-label: 600
spacing:
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 40px
radius:
  sm: 4px
  md: 8px
  lg: 12px
diagram:
  # engine: the layout engine (elk is the only one shipped)
  engine: elk
  # direction: right or down; a diagram's direction= is a preference: it loses when over 1000px wide and the other direction fits (vr check warns)
  direction: right
  font-size: 14
  node-padding: 12
  node-min-width: 96
  node-max-width: 220
  layer-gap: 64
  node-gap: 28
  edge-radius: 6
  stroke: 1.5
  group-padding: 16
  # aspect-max: a layout longer than this ratio on either axis loses to one inside it with as few crossings
  aspect-max: 2.5
budgets:
  # soft = warning, hard = error
  soft-nodes: 15
  soft-edges: 20
  hard-nodes: 30
  hard-edges: 40
  label-chars: 32
  seq-actors: 6
  # messages plus fragment rows (alt, opt, loop, else) in one @sequence
  seq-messages: 14
  # alt/opt/loop frames inside frames; a third level is unreadable on a phone
  seq-fragment-depth: 2
  table-cols: 5
  table-rows: 10
  needs-words: 8
  # a plan's decide rows are questions, which run longer
  plan-decide-words: 12
  # ASD-STE100 caps descriptive sentences at 25 words and procedural ones at 20 (writing.md 2)
  sentence-words: 25
  # a why cell (@needs, @questions) is one reason: one sentence of at most this many words
  why-words: 20
  # prose (conclusion, reasons, paragraphs) before @needs, so the first phone screen reaches it
  pre-needs-words: 80
  stats: 4
  # a status page is a dashboard: more tiles
  status-stats: 8
  log-rows: 100
  options: 4
  code-lines: 12
  changes-rows: 15
  # @json content, in bytes (hard)
  json-bytes: 16384
  # @image, in bytes, per image and per page (hard); images are inlined, so they set the page size
  image-bytes: 307200
  page-image-bytes: 1048576
---

# visual-report design

## Overview

A report is read once, fast, by someone deciding what to do next. The page is a single reading column. The answer comes first, and anything the reader must act on sits right under it. Everything else is a panel the reader can skip or open. The default look is dark and high-contrast: a display serif for titles, a reading serif for prose, mono for the technical layer, solid vivid chips. Colour is reserved for status, change and the one accent. Every value above is a starting point for the owner to tune. Only the front matter, `renderer/assets/page.css` and the shape table in `renderer/src/paint-graph.mjs` carry the look.

## Colors

- `canvas`: page background. `surface`: panel tint, code background, diagram group tint.
- `ink`: body text. `ink-muted`: secondary text, captions, unchanged diagram elements once a change mark exists.
- `hairline`: every border and rule. Nothing else draws a line.
- `accent`: links, focus ring, emphasised diagram edges.
- `ink-strong`: titles, stat numerals, node names and table numbers, one step brighter than `ink`. `raised`: table header rows and diagram boxes, one step above `surface`.
- Status colours `done`, `partial`, `blocked`, `check`, `optional`, `none` and `running` are solid chip fills. Each fill gets an `-on` text colour (near-black or white, whichever reads better), computed by the renderer, so every chip reads at 4.5:1 or more in every scheme (test). `none` (not started) is an outline, never a fill. Colour is never the only signal: every status also carries a glyph and a word.
- Text in a status or change colour uses its `-ink` twin (the colour mixed halfway to `ink`, in `page.css` and `diagram.css`), which reads at 4.5:1 or more in both themes [RQ-11]. The bright colours stay on fills, edges and tints. A test fails when a `color` or `--tone` takes a raw status colour.
- `added`, `modified`, `removed`: change marks. Once any diagram element carries a change, colour in that diagram means change and nothing else.
- `series-1`, `series-2`: bar chart series.
- Schemes: `themes/<id>.md` holds a scheme's colours (usually the `-dark` keys) and its `mode`. `theme.scheme` picks the default; `vr render --theme <id>` picks one per report; `none` keeps the colours above. `theme.mode` says which palette a reader sees before touching the toggle: `dark`, `light` or `auto` (the system's).
- `code-*`: syntax colours for code blocks.

## Typography

Three roles, each a font id from the catalogue in `renderer/src/fonts.mjs` (SIL OFL fonts from @fontsource, or `system`). The page embeds the picked fonts as Latin woff2 `data:` URLs, so it stays offline, and diagrams measure their labels with the same files, so a label never outgrows its box. `heading` sets the page and panel titles; `body` the prose, node names and chips; `mono` paths, numbers in stat tiles and tables, code, eyebrows, kind tags and edge labels. `stat-size` sets stat tile numerals, `eyebrow-size` the mono caps labels.

- Hierarchy is a steep size scale across three faces: titles at `h1-size`/`h2-size` in the heading face at its one weight, sub-heads and strong text at `weight-heading`, eyebrows small in mono caps. Nothing is heavier than `weight-heading`.
- Eyebrows (the "Needs you" heading, the contents heading, figure captions, the kind of a needs row, a component's kind tag) are mono, uppercase and muted: the technical layer, set apart from the prose.
- `==fact==` puts a marker stroke under one fact per panel: the one the panel turns on.

## Layout

- One reading column, at most 1100px wide, with `lg` gaps between panels.
- At 1100px and wider, a panel that holds a diagram and a step list walking it becomes two columns: the diagram sticky on the left, the steps on the right. Below 1100px they stack.
- Tables and diagrams scroll inside their own box. The page itself never scrolls sideways, down to 320px wide [RQ-13].

## Elevation

Flat. Depth comes from `surface` tint and `hairline` borders. No shadows, no gradients (the marker stroke under `==fact==` is a hard-edged band, not a fade).

- Panels are split by a dotted rule. Every other panel sits on a `surface` band with `radius.lg` corners, so a long page has a rhythm the eye can count; code, JSON and table heads inside a band switch to `canvas` so they still stand off it.
- Selection is a 2px `accent` underline, never a fill: the step that lights its node, the linked question or example card, the linked source.

## Shapes

`radius.sm` for chips and code, `radius.md` for panels, callouts and diagram nodes, `radius.lg` for the header band.

## Components

### Header band
Purpose: answer "what is this and how did it end". Anatomy: title, status chip (not for PR recaps), meta line `repo · base..head · date · kind`. Sample banner when the data is made up.

### Conclusion and reasons
The first paragraph, set larger. At most 3 sentences. Then at most 4 reasons as a plain list.

### Needs-you callout
The single list of things the reader must do: fixes first, then checks (with checkboxes), then decisions; a plan puts its decisions before its checks. Every item carries one number from a single sequence, so "answer 3" is never ambiguous. Each instruction is at most `needs-words` words (`plan-decide-words` for a `decide` row in a plan), and its why is one sentence of at most `why-words`. A checkbox sits in a label that gives it a 24×24px hit area [RQ-14]. An item that starts with a question or example id (`Q4.`, `E3.`) links to that item on the page. When nothing is needed, a one-line "Nothing needs you." replaces it. At most `pre-needs-words` words of prose come before it, so a phone's first screen reaches it [RQ-8].

### Status chip
A small neutral pill (`surface` fill, `hairline` edge, ink word) with the glyph in the status tone: `✔ done`, `▲ partial`, `✖ blocked`, `– incomplete`, `◐ running`. Trace states: `✔ met`, `▲ at risk`, `✖ not met`, `○ check`, `– not measured`.

### Stat tiles
At most `stats` tiles. Mono numerals, then an optional sparkline (the `trend` cell), a label, an optional change against a named baseline (`↑ +6 vs main`), a note and a state chip. The change arrow shows direction only, in ink: up is good for tests and bad for memory, so good or bad comes from the state chip. A change cell without `vs …` is an error. In an implementation or status report, a tile with none of note, state or change warns.

### Sparkline
A 64×16 trend line with no axes and the last point dotted in `accent`, from `{spark:3,5,4,8}` in a table cell or the `trend` cell of a stat tile; 2 to 30 points. It shows a pattern, never a value to read, so the number it explains sits beside it (a cell with a sparkline and no number warns). Its label carries first, min, max and last for screen readers; the twin writes them as text.

### Sortable tables
A table with more than `table-rows` rows gets a button in each header: ascending, descending, then the draft's order. Sorting runs over the visible rows and the "N more rows" fold together, and the first table keeps its row count. Without JS the headers stay plain; the twin keeps the draft's order.

### Facts list
Label/value pairs in two columns; stacks on a phone.

### Callout
`note`, `warning`, `question`. A left rule and a glyph; never a filled block.

### Change map
Changed files grouped by directory. Kind glyph (`+ added`, `~ modified`, `− removed`, `→ renamed`), mono path, churn bar, note. Rows past `changes-rows` fold. Without a git range the list shows path and note only.

### Steps beside a diagram
Numbered steps. Hovering or focusing a step highlights its diagram node and dims the rest.

### Component panel
Purpose: answer "what is this box, what does it talk to, and what should I ask about it" without hiding the diagram. Sits beside the graph when the figure is at least 46rem wide, under it otherwise. Anatomy: a status line in words ("sends to 2 (…), solid; receives from 1 (…), dashed"), the numbered change list when the graph has change marks, then the selected component: kind tag, name, path, "Sends to" and "Receives from" lists with edge labels, `@about` notes, answered questions, open questions marked `?`, and an "Ask about this" button that copies the entry as a prompt. Without JS every entry shows in order, so print and search see everything. States: nothing selected (hint), selected. Do not float it over the diagram.

### Trace table
Requirement → status chip → code → test. Below 600px each row becomes a card: a label beside every cell, empty cells dropped.

### Tables
Hairlines only. A path or identifier in a cell never breaks mid-word; a table wider than its box scrolls inside it, with the diagram's "scroll →" hint and right-edge fade while more is off to the right. The header row is frozen: a table taller than 80% of the screen scrolls inside its box with the header pinned. Below 600px the first column (the row's name) is frozen too while the rest scrolls sideways; trace and log cards are exempt [RQ-18].

### Questions and examples (plan)
Each question is a card: its id in mono, the full question, the axis and why, then its options with the recommended one first and outlined (for a veto item, "Decided"). Each example is a card: id, an `approved`/`unconfirmed` chip, then Given / When / Then (or Input / Outcome). Both are linkable as `#q4` / `#e3`; the linked card is outlined.

### JSON tree
A value as nested folds in mono on `surface`: the top level open, each object or array summarised (`{ 3 keys }`, `[ 2 items ]`) and opened by click or Tab then Enter. At most `json-bytes` bytes. The twin shows it as a `json` code block.

### Image
Inlined as a data URI (png, jpg, webp, svg), so the page stays one offline file. Full column width at most, hairline border, optional caption under it. At most `image-bytes` per image and `page-image-bytes` per page; `alt` is required.

### Claims with sources
Each claim, its numbered source chips and a strength chip (`primary`, `secondary`, `vendor`, `inference`). The sources list shows what was checked in each source (`checked=`), or "not opened" [RQ-23].

### Options
Recommended first, with a "Recommended" chip. At most `options` options. The no-reply outcome closes the list.

### Comparison table
Criteria as rows, options as columns. Badges `good`, `caution`, `bad` only on the cells that decide.

### Stage list
Each stage with a status chip, a detail and the elapsed time. No percent bar and no single ETA.

### Table chips and phase indicator
In a table cell, `{kind:text}` is a pill with a glyph and the text: `good` ✔, `caution` ▲, `bad` ✖, `run` ◐, `wait` ○
(at most 5 states; any other kind stays literal text). One per row for a row's state (an item's status, a finding's
severity). `{phase:n/N name}` draws N small squares, the done ones filled and the current one ringed, then
"n of N: name" as text.

### Gauges
Bullet graphs (Stephen Few), never dials: per row the label, a horizontal bar in `ink` inside an `ink-muted` outline,
and the number with a state chip (`✔ ok`, `▲ high`, `✖ critical`) when thresholds are given. Behind the bar, up to
three bands of one grey split at warn and crit, each darker than the last, so the ranges never rest on hue; the
thresholds are also written out under the bar ("high from …", "critical from …"). Segment rows turn the bar into one
stacked bar with a text legend (swatch, name, amount). Higher is worse. Below 600px the bar takes its own row under
the label and number.

### Event log
A table of time, level chip (`ℹ info`, `✔ done`, `▲ warn`, `✖ fail`), subject and text, newest first, every row
shown (at most `log-rows`). Below 600px each event becomes a card. Belongs in a fold.

### Updated time
`@meta updated=` (time and zone; required on a status page) puts "Updated <time>" under the title in bold with its
age ("· 3 h ago"), which turns `blocked-ink` once the data is an hour old. The age is text, so the warning never rests
on colour.

### Bars
Horizontal bars with the value in mono at the bar's end, at most 2 series. The caption states where the numbers came from. A `note` cell prints beside its row's last bar as text (never a tooltip) and sets the row label in `weight-label`; at most 2 notes per chart.

### Line chart
A time series on one y-axis that includes zero: a hairline grid with mono ticks, at most 6 x labels (first and last always), points evenly spaced in row order. Series 1 is solid, series 2 dashed, so series never rest on colour; each series ends in a dot. A `note` cell draws a numbered `accent` marker over its point and is listed under the chart; at most 2 notes. The text version gives first, min, max and last per series; the twin adds the readings in a fold.

### Code excerpt and diff
Line-numbered, pinned to a commit, at most `code-lines` lines, one marked line. At 600px and below, every code block wraps instead of scrolling, with narrow tabs so indentation still reads.

### Folds
`<details>` panels for depth; inside a panel, `### … {fold}` adds a fold of its own (a per-review findings table,
an "older" list, raw readings). A table inside any fold shows every row, since the reader opened it. "Open all" opens every fold, for search. A link to a folded panel or to anything inside it (a contents entry, a needs link, a `#hash` in the URL) opens it and every fold around it. Print and PDF show every fold's content.

## Diagrams

- Node anatomy, top to bottom: a small-caps tag (change word, then kind: `~ CHANGED · MODULE`), the name (at most two lines), and the path in mono when the node cites a `@source path=` (cut from the start so the file name stays).
- Node kinds and shapes: `service`, `module`, `file` rounded rectangle; `store` cylinder; `queue` rectangle with inner rules; `ui` rectangle with a top bar; `external` dashed border; `actor` rectangle with a head glyph; `decision` diamond; `state` pill; `requirement` rectangle with a left accent bar; `test` rectangle with a check glyph. Decision and state shapes carry no kind tag.
- Edges are orthogonal with rounded corners (`edge-radius`), arrowheads always. `dashed` for optional or async, `emphasis` for the path the text talks about. Edge labels sit on flat `surface` plates beside the line.
- Layout: the renderer tries several ELK option sets, in both directions when the diagram gives none (a given direction= is a preference that loses when over 1000px wide and the other direction fits; `vr check` warns), and keeps the one that fits 1000px, then has the fewest crossings, then stays inside `aspect-max`, then has the fewest bends.
- Groups are tinted `surface` boxes with a small muted label. A group that is alone on its stretch of the main axis widens to a full band.
- Change marks: `added`, `modified`, `removed` boxes are tinted, tagged in words and numbered in row order; the numbers match the change list in the component panel. The legend counts each mark. Nodes more than one link from a change fade.
- Selection: click a box, or Tab to it and press Enter. Its outgoing links turn solid and heavy, its incoming links dashed and heavy, its neighbours stay and the rest dims, so direction never rests on colour. Esc clears. The URL gets `#<graph>-<node>`, and opening that link selects the node again.
- UML: thirteen diagram directives (`@sequence`, `@classes`, `@packages`, `@states`, `@activity`, `@overview`, `@components`, `@deployment`, `@usecases`, `@communication`, `@timing`), one plugin each in `renderer/src/uml/`, drawn in UML 2.5.1 notation. Names are set in the body face at 600 (abstract names italic), members and guards at 400, types, multiplicities, keywords and frame tabs in mono. Shapes take `raised` fills and a `--d-stroke` edge, arrowheads follow UML 2.5.1 Annex B, labels sit on canvas plates beside lines, and frames (`sd`, `alt`, `ref`, packages, partitions) never cut through a lifeline or a label. Every element measures its text with the embedded fonts, so text stays inside its box.
- The conformance bar is `renderer/uml-corpus/<directive>/`: cases modelled on each chapter of Fowler's *UML Distilled*, and a `FEATURES.md` per directive listing every UML 2.5.1 notation element as covered (with its case) or out of scope (with the reason). A test renders every case and fails on text outside its box, any overlap, off-canvas content, or a width over 1000px; the design system page shows every case.
- Every diagram has a title, a text version in a fold, and stays inside the budgets.

## Do's and Don'ts

- Do put the answer in the first sentence.
- Do pair every status colour with a glyph and a word.
- Do state where every number came from.
- Do lead each heading, needs-you row and stage name with its subject, and keep promotional words out (`vr check` warns).
- Don't add shadows or gradients. Don't load a font from a URL: only the embedded catalogue.
- Don't let a diagram cross its edges when reordering rows can avoid it.
- Don't write verdict words in a PR recap; the reviewer owns the verdict.

## Responsive

- 320px (small phone, WCAG reflow): as 390px; nothing scrolls the page sideways, only a table or diagram inside its box [RQ-13].
- 390px (phone): one column, tables and diagrams scroll inside their box with the header and first column frozen, trace rows stack into cards, code wraps, stat tiles wrap two per row.
- 834px (tablet): one column, stat tiles in one row.
- 1440px (desktop): diagram and steps side by side, column centred at 1100px.

## Agent Prompt Guide

1. Write the conclusion first, then at most four reasons.
2. Put every action for the reader in one `@needs` block.
3. Title each panel as the question it answers.
4. Use a diagram only when the text would need more than three sentences to say the same.
5. Run `vr check` and fix every diagnostic at its line.
