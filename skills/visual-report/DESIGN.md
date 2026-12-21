---
# visual-report house design. The renderer reads this front matter; change a value, re-render, done.
# Subset of YAML: 2-space nested maps, one scalar per line, "quoted" or bare values, # comment lines.
colors:
  # light theme; a key ending in -dark is the dark-theme value of the key without it
  canvas: "#ffffff"
  canvas-dark: "#0f1115"
  surface: "#f6f7f9"
  surface-dark: "#171a21"
  ink: "#1b1b1f"
  ink-dark: "#e8eaee"
  ink-muted: "#555b66"
  ink-muted-dark: "#a3a9b5"
  hairline: "#d6d9e0"
  hairline-dark: "#2c313b"
  accent: "#0072b2"
  accent-dark: "#56b4e9"
  # status (Okabe-Ito); always paired with a glyph and a word
  done: "#0072b2"
  partial: "#e69f00"
  blocked: "#d55e00"
  check: "#cc79a7"
  optional: "#56b4e9"
  none: "#8a8f99"
  running: "#009e73"
  # change marks in diagrams and the change map
  added: "#009e73"
  modified: "#e69f00"
  removed: "#d55e00"
  # chart series
  series-1: "#0072b2"
  series-2: "#e69f00"
typography:
  sans: '"Segoe UI Variable Text", "Segoe UI", system-ui, -apple-system, Arial, sans-serif'
  mono: '"Cascadia Mono", Consolas, ui-monospace, Menlo, "DejaVu Sans Mono", monospace'
  body-size: 16px
  body-line: 1.55
  h1-size: 28px
  h2-size: 21px
  h3-size: 17px
  small-size: 13.5px
  mono-size: 14px
  stat-size: 28px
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
  font-size: 13
  node-padding: 12
  node-min-width: 96
  node-max-width: 200
  layer-gap: 64
  node-gap: 28
  edge-radius: 6
  stroke: 1.25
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

A report is read once, fast, by someone deciding what to do next. The page is a single reading column. The answer comes first, and anything the reader must act on sits right under it. Everything else is a panel the reader can skip or open. The look is quiet: system fonts, hairlines, flat surfaces. Colour is reserved for status and change. Every value above is a starting point for the owner to tune. Only the front matter, `renderer/assets/page.css` and the shape table in `renderer/src/paint-graph.mjs` carry the look.

## Colors

- `canvas`: page background. `surface`: panel tint, code background, diagram group tint.
- `ink`: body text. `ink-muted`: secondary text, captions, unchanged diagram elements once a change mark exists.
- `hairline`: every border and rule. Nothing else draws a line.
- `accent`: links, focus ring, emphasised diagram edges.
- Status colours `done`, `partial`, `blocked`, `check`, `optional`, `none` and `running` come from the Okabe-Ito palette, which stays readable for colour-blind readers. Colour is never the only signal: every status also carries a glyph and a word.
- Text in a status or change colour uses its `-ink` twin (the colour mixed halfway to `ink`, in `page.css` and `diagram.css`), which reads at 4.5:1 or more in both themes [RQ-11]. The bright colours stay on fills, edges and tints. A test fails when a `color` or `--tone` takes a raw status colour.
- `added`, `modified`, `removed`: change marks. Once any diagram element carries a change, colour in that diagram means change and nothing else.
- `series-1`, `series-2`: bar chart series.
- Dark theme: every key with a `-dark` twin swaps in when the reader's system is dark or the toggle says so. Status colours keep one value in both themes.

## Typography

System fonts only, because the HTML is opened offline and must not fetch anything. `sans` is for prose, `mono` for paths, numbers in stat tiles, code and churn counts. `stat-size` sets stat tile numerals. Headings use weight, not size jumps, past `h3-size`.

## Layout

- One reading column, at most 1100px wide, with `lg` gaps between panels.
- At 1100px and wider, a panel that holds a diagram and a step list walking it becomes two columns: the diagram sticky on the left, the steps on the right. Below 1100px they stack.
- Tables and diagrams scroll inside their own box. The page itself never scrolls sideways, down to 320px wide [RQ-13].

## Elevation

Flat. Depth comes from `surface` tint and `hairline` borders. No shadows, no gradients.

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
Glyph + word on a tinted left edge: `✔ done`, `▲ partial`, `✖ blocked`, `– incomplete`, `◐ running`. Trace states: `✔ met`, `▲ at risk`, `✖ not met`, `○ check`, `– not measured`.

### Stat tiles
At most `stats` tiles. Mono numerals, a label under, an optional note and status edge.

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
Horizontal bars with the value in mono at the bar's end, at most 2 series. The caption states where the numbers came from.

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
- Sequence diagrams follow UML 2.5.1. Messages: call solid with a filled head, async solid with an open head, return dashed with an open head. Activation bars (10px, execution specifications) come from the messages: a call starts one on the receiver, the return to the caller ends it, and a call into an already active lifeline, a self-call too, nests 5px right. A call with no return ends when the caller sends again or the diagram ends, at the last message the receiver sent or received meanwhile, else at the next message after the call; a self-call with no return is a short bar on its own row. Async starts no bar. Messages start and end at the bar edge. Fragment bodies may not run, so bars follow them: each `alt` operand starts from the bars open when the `alt` began, and after an `opt` or `loop` those bars are open again; a call left unanswered inside an operand ends at its last touch, else at the separator or bottom edge.
- Combined fragments `alt`, `opt`, `loop` are frames around the lifelines their messages touch, with the operator in a top-left pentagon and the guard as `[guard]` under it; `alt` operands are split by dashed lines, each with its own guard. A guard is required on all three (the reader needs the condition; write `[each candidate]` or `[until done]` for a loop); `else` without one reads `[else]`; a guard over `label-chars` warns, and each sits on a canvas plate so lifelines and bars never show through it. Every operand holds a message, nesting stops at `seq-fragment-depth`, and a phase never sits inside a fragment (its band spans the whole diagram). Fragment operand rows count toward `seq-messages`. Frames take no clicks; selecting a message inside one names the fragments in the status line, and selecting an actor highlights its bars. The text version indents fragment bodies (`loop [each candidate]:` … `end loop`).
- Every diagram has a title, a text version in a fold, and stays inside the budgets.

## Do's and Don'ts

- Do put the answer in the first sentence.
- Do pair every status colour with a glyph and a word.
- Do state where every number came from.
- Do lead each heading, needs-you row and stage name with its subject, and keep promotional words out (`vr check` warns).
- Don't add shadows, gradients or web fonts.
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
