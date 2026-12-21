# Dashboard design patterns mapped onto visual-report

Date: 2026-12-21. Keys: `[DP-n]` for sources new to this file. Sources already held elsewhere are cited by their own
keys: `RCn` (`research-report-cognition.md`), `RMn` (`research-report-components.md`), `[RQ-n]`
(`research-report-comprehension.md`), `RPn` / `Pn` (`research-report-prior-art.md`), `Sn`
(`research-report-situations.md`). Skill: `skills/visual-report/`.

## 1. Scope and reading depth

The question: which of the dashboard design patterns catalogued by Bach et al. [DP-1] apply to visual-report's
pages, which vr directive implements each, and which missing widgets are worth adding? A second question: where do
Sarikaya et al.'s dashboard clusters [DP-5] place each vr kind, and what follows from that?

The target medium is fixed. A vr page is one static HTML file, opened offline, read once and fast, mostly on a
phone, in a single scrolling column. It has light interaction only: folds, "N more" rows, a contents list, graph
and sequence selection, and copy buttons. This file does not repeat the perception, colour, table and sparkline
evidence already in RC, RM and RQ; it cites those keys.

| Depth | Sources |
|---|---|
| read in full (arXiv v2 text, §1–§8) | [DP-1] |
| read in full (pattern, genre and tradeoff pages) | [DP-2], [DP-3], [DP-4] |
| read in full (author preprint, §1–§8, Table 1) | [DP-5] |
| abstract only (publisher page behind Cloudflare; abstract via RePEc) | [DP-6] |
| abstract only (arXiv abstract page) | [DP-7] |
| read in the session, for the mapping | `references/draft-language.md`, `references/kinds.md`, `DESIGN.md`, `renderer/assets/page.js`, `renderer/src/page.mjs` |
| not read | see §7 |

Nature of the evidence. [DP-1] and [DP-5] are descriptive corpus studies: they count what dashboards in the wild
do, not what works. [DP-1] says so: "the scope of this paper is not to suggest 'good designs'" (§7.5). Pattern
frequencies below are prevalence, not effect. The only controlled results here are [DP-6] and [DP-7], read as
abstracts, plus the studies already held under RM and RQ.

## 2. Findings

1. **The catalogue has 8 groups in 2 families.** [DP-1] coded 144 dashboards (83 from [DP-5], minus 3, plus 64
   new, 36 of them Covid-19) and reports "42 design patterns". *Content* = data information, meta information,
   visual representation. *Composition* = page layout, screenspace, structure, interaction, colour. My count of the
   patterns named in the paper's §3 text is 41; the website adds *Distinct* colour and *Semantic* structure
   [DP-2]. The difference does not change any mapping below.
2. **Dashboards trade four parameters: screenspace, pages, abstraction, interaction.** "Minimizing one parameter
   requires increasing one or more of the other parameters" [DP-4]; the gold standard is all information on one
   page with no interaction ([DP-1] §5.1). A phone is minimum screenspace. vr pays with abstraction (conclusion,
   stat tiles, chips) and a little interaction (folds), and adds no pages. That matches the paper's advice that
   scrolling and links are the cheapest interactions: they "do not interfere with the individual visual encodings"
   and stay responsive across screen sizes ([DP-1] §5.1).
3. **Interaction is a cost, not a feature, for casual readers.** In [DP-5]'s domain review, "even seemingly 'simple'
   interactive features such as filters were often considered too complex for casual users", and authors
   "reduced interactive functionality … to reduce complexity" (§5.2.2). [DP-1]'s workshop concluded that novice or
   casual users need "clear layout (e.g., stratified) and titles, little to no interaction, and generally less
   information" (§6.2.1). The phone-reading owner is an expert, but reads like a casual user: once, fast.
4. **A bare number lacks context.** The most frequent workshop complaint was "lack of context": "individual values
   and numbers require more data to be compared to", given by a temporal context or by "miniature charts, detailed
   data, trend arrows, indicators" ([DP-1] §6.2.1). Participants were also "not sure how the linechart relates to
   the number" when the two sat apart.
5. **One series has an abstraction ladder: number → trend arrow → miniature chart → detailed chart.** [DP-1] Fig. 4
   shows all four for one Covid time series. Each loses information in a different way. Showing all four costs
   space and "increased cognitive cost of interpreting different levels of abstraction over the same data"
   (§5.1). The repeated unit of number, trend arrow and signature chart, one per row, "guides a viewers' eye and
   helps interpretation and retrieval" (§5.1).
6. **Static curated dashboards use numbers, trend arrows and miniature charts.** The *static dashboard* genre (21%
   of [DP-1]'s corpus) is no-interaction, single page, screenfit, and features "single-values and derived values,
   miniature charts, arrows, and numbers" ([DP-1] §4, [DP-3]). Prevalence across the corpus: numbers 62%,
   miniature charts 21%, gauges and progress bars 17%, trend arrows 13%, tables 42%, detailed charts 88%.
7. **Thresholds and benchmarks mark decision dashboards.** Over 3/4 of the decision-making clusters in [DP-5]
   carry benchmarks: gauges with goal or warning thresholds, "green up arrows and red down arrows", status lights,
   goals marked met / not met / exceeded (§3.5, §4). Thresholds appear in 21% of [DP-1]'s corpus.
8. **Communication dashboards present data plainly and leave the conclusion to the reader.** [DP-5] cluster 6
   (public communication) "tended not to have alerting or benchmarks, opting instead to present the data plainly
   to allow the viewer to come to an independent conclusion" (§4).
9. **Order panels by criticality for operations, by logic for communication.** "A designer of such a communication
   dashboard may wish to preserve the temporal or logical ordering of views … whereas a designer of an operational
   dashboard may wish to order views such that the most critical information is the most prominent, no matter the
   temporal or semantic relationship between views" ([DP-5] §6.1). Stratified layout (49% of [DP-1]'s corpus) puts
   the high-level information on top.
10. **Traffic-light scorecards over-simplify.** The California School Dashboard's traffic-light colouring "caused
    concern among educators and parents around over-simplification" ([DP-5] §5.3.1). "Constrained 'scorecard'
    views … can impose mechanistic, unsophisticated decision-making regimes".
11. **Provenance and uncertainty are trust requirements.** "Explicitly referencing where the data come from, and the
    degree of certainty in that data, are seen as important to enhancing public trust"; explanation matters more
    when "data are derived from automated algorithms and the reasoning is 'invisible'" ([DP-5] §5.3.1). Meta
    information prevalence in [DP-1]: update information 64% explicit / 73% with implicit, data source 41% / 69%,
    disclaimers 38%, data description 44% / 57%, annotations 10%; 9% showed none.
12. **Readers annotate dashboards elsewhere because the dashboard cannot.** In business intelligence, "people often
    take screenshots of dashboards and put them into slide presentations in order to annotate them with contextual
    information" ([DP-5] §5.2.1).
13. **Analytic (comparison) dashboards avoid overflow.** "These dashboards generally do not use overflow pagination,
    since scrolling complicates comparing visualizations" ([DP-1] §4). Repository dashboards with overflow
    "impede proper analytics, i.e., comparing views". On a scrolling page, things to compare must share one widget.
14. **Narrative (magazine) dashboards interleave text and charts on one scrolling page.** They use overflow, a linear
    layout, and "visualizations positioned at appropriate points in the text to tell a story" ([DP-1] §4, [DP-3]).
    Their cost is editorial: "the story [must remain] consistent with the changing data".
15. **Data stories improve speed, and accuracy on single-insight tasks.** In a study with 103 participants, data
    stories "improve the efficiency of comprehension tasks, as well as the effectiveness of comprehension tasks
    that involve a single insight compared with conventional visualisations"; the benefit was not tied to
    visualisation literacy [DP-7] (abstract only).
16. **Embedded miniature graphs win on patterns and lose on exact values.** 129 accounting students read income
    statements with 1,100–2,000 data points. One page with embedded graphs beat six pages of tables at identifying
    and comparing patterns, but "had less success looking up precise data values" [DP-6] (abstract only). This
    extends RM57 and RM58, which found sparklines do not distract but did not show they add comprehension.
17. **Required literacy should stay low.** [DP-5] codes bar and line charts as *low* literacy; dual axes,
    scatterplots and heatmaps as *medium*; radar, treemap, network, error bars and custom views as *high* (§3.3).
    Its static operational cluster pairs low literacy with high domain expertise. vr's `@graph` is a network:
    high literacy by this coding, which the cognition and components files already bound by budgets.

## 3. Which pattern groups apply to a static, offline, phone-read page

| Group | Applies? | Why |
|---|---|---|
| Data information | yes, all 6 | Abstraction level is the main lever a phone page has (finding 2). |
| Meta information | yes, all 5 | Trust and staleness (finding 11); vr already requires update information on status pages. |
| Visual representation | 7 of 8 | Pictogram-as-data (filled icons for quantity) is out: area and count icons are weaker than position or length (RC10, RC11). Pictogram-as-index survives as chip glyphs. |
| Page layout | stratified, grouped, schematic, table | *Open* layout needs a 2-D grid of equal-weight widgets; a single reading column has no such grid. *Table* layout survives as repeated rows. |
| Screenspace | overflow, detail-on-demand | *Screenfit* is impossible for a whole report on 390 px; it survives as "first phone screen self-sufficient" (RQ finding 8). *Parameterized* needs controls that change one view's state: out (finding 3). *Multiple pages*: out; one file per report. |
| Structure | single page; open via links | *Hierarchical* and *parallel* need several pages with navigation. Relative `.html` links allow an *open* structure between reports, nothing more. |
| Interaction | navigation, light exploration | *Exploration* survives as details-on-demand on diagrams. *Drilldown / filter and focus* and *personalization* are out for a read-once page (finding 3). |
| Colour | semantic, shared, data encoding | *Emotive* colour is decoration (RC15 pitfall #11). *Semantic* colour always carries a glyph and a word (RC30). |

## 4. Mapping: each applicable pattern → vr directive

| Group | Pattern | vr directive | Status |
|---|---|---|---|
| Data | Single value | `@stats` tile | have |
| Data | Derived value (trend, KPI) | `@stats` value; trend not expressible | **missing**: delta |
| Data | Filtered | writer selects; `table-rows` "N more"; `@log` row cap, fail rows first | have |
| Data | Thresholds | `@gauges` warn/crit; `@stats` state; `{good:}`/`{bad:}` chips; `@trace` states | have |
| Data | Aggregated | `@stats`; `@stages` detail "12 of 20"; `{phase:n/N}` | have |
| Data | Detailed dataset | Markdown tables, `@json`, `@log`, `@bars` | have |
| Meta | Data source | `@source` (+ `checked=`), `@claims`, `@bars origin=` | have |
| Meta | Disclaimer | `@callout level=warning`; first-person uncertainty (writing rule 11) | have |
| Meta | Data description | conclusion paragraph; panel titles as questions; `@facts` | have |
| Meta | Update information | `@meta updated=` with live age | have |
| Meta | Annotation | `@about` on `@graph`; `emph` on graph nodes | partial: **missing** on `@bars` |
| Visual | Numbers | `@stats` | have |
| Visual | Trend arrow | none | **missing** |
| Visual | Pictogram (as index) | chip glyphs ✔ ▲ ✖ ◐ ○; graph node kinds | have |
| Visual | Gauge / progress bar | `@gauges` (bullet graphs, no dials); `@stages`, `{phase:}` (counted, no percent) | have |
| Visual | Miniature (signature) chart | none | **missing**: sparkline |
| Visual | Detailed chart | `@bars` (categorical), `@graph`, `@sequence` | partial: **missing** time series |
| Visual | Table | Markdown table, `@compare`, `@trace`, `@changes` | have; no arrow or mini chart in cells |
| Visual | Text list | Markdown lists, `@log`, `@needs` | have |
| Layout | Stratified | fixed panel order per kind: header → `@needs` → `@stats` → panels (`kinds.md`) | have |
| Layout | Grouped | panels (`##`), folds (`###`), `@graph` groups | have |
| Layout | Table (repeated widgets) | `@gauges` rows; `@stats` grid | partial: no small multiples |
| Layout | Schematic | `@graph`, `@sequence`, `@steps diagram=` | have |
| Screenspace | Overflow | the page model | have |
| Screenspace | Detail on demand | `{fold}` panels and folds; "N more"; `@about` panel on selection | have |
| Screenspace | Screenfit (first screen only) | `pre-needs-words` budget; conclusion ≤ 3 sentences | have |
| Structure | Single page | one file | have |
| Structure | Open | relative `.html` links | have |
| Interaction | Navigation | contents list (≥ 4 panels); `@needs` anchors; "Open all" | have |
| Interaction | Exploration (details, linking) | `@graph` / `@sequence` selection; `@steps` ↔ node highlight | have |
| Interaction | Drilldown / filter and focus | none | **missing**, low value (§5 item 5) |
| Colour | Semantic | status tokens, always glyph + word | have |
| Colour | Shared | one token set across panels and diagrams | have |
| Colour | Data encoding | `@bars series=` (2 series) | have |

## 5. Missing widgets worth adding, ranked

Ranking weighs evidence strength, fit to the four kinds that carry numbers (status, implementation, research,
plan), and cost. Cost: S ≈ one parser cell plus CSS; M ≈ a new SVG renderer and validation; L ≈ new interaction or
data model.

| # | Widget | Evidence | Job per kind | Cost | Syntax sketch |
|---|---|---|---|---|---|
| 1 | **Delta / trend arrow beside a number** | findings 4, 5, 6, 7; P19 (Codecov `absolute <relative> (change)`, CTRF `58 ↑2`; RP09, RP26) | status: queue depth, failures vs the last reading; implementation: tests or bundle size before → after; research: measured change; plan: none | S | new optional 5th `@stats` cell `change`: `\| Tests \| 214 \| 0 failed \| done \| +6 vs main \|`. Renders `↑ +6 vs main` (`↓` for minus, `→` for 0). The arrow shows direction only; good or bad comes from the `state` cell, never from arrow colour, because "up" is good for tests and bad for memory. Validate: a `change` cell must name its baseline (`vs …`), echoing RQ finding 6 (unit and origin). |
| 2 | **Annotation on a chart** | findings 12, 14, 15 (strongest controlled result here, abstract only); Bach annotation pattern 10% | research: mark the bar that carries the claim; implementation: mark the regressed PR; status: mark the stalled run | S | optional last `@bars` cell `note`, plus `emph`: `\| PR 698 \| 302 \| 416 \| regressed after #812 \|`. The note prints beside the bar as text (not a tooltip, finding 3). Budget: at most 2 notes per chart, like `emph` (RQ finding 17). |
| 3 | **Sparkline (miniature chart) with its number** | findings 5, 6, 16; RM57, RM58 (no distraction, no proven gain); RC17 | status: memory or queue over the last N readings; implementation: benchmark across the last commits; research: a trend across versions | M | table-cell inline `{spark:3,5,4,8,12}`, and the same as an optional 6th `@stats` cell. Renders a word-sized SVG line with the last point dotted, plus text "min 3, last 12" for screen readers. Rules: never without the number beside it (finding 16: patterns yes, lookup no); at most 30 points; no axes. |
| 4 | **Time-series detailed chart** | findings 5, 17 (line chart = low literacy); detailed charts 88% of the corpus; RC10 (position on a common scale) | status: resource use over the run; research: measurements over versions or dates | M | `@line id=mem title="Memory over the run" unit=GB origin=measured series="Used,Committed"` with rows `\| 10:00 \| 12.1 \| 18 \| note? \|`. One y-axis only (dual axes are medium literacy). Text fallback: first, min, max, last per series. |
| 5 | **Sort for long tables** | drilldown 55% of [DP-1]'s corpus; flexibility demand in [DP-5] §5.2.1; against: finding 3 | status: item tables of 20+ rows; implementation: a long `@trace` | S | no draft syntax: `page.js` makes headers of tables over `table-rows` rows sortable by click. Default order stays the author's; print and the GitHub twin keep it. A filter box: **do not add** (finding 3; parameterization is out, §3). |
| 6 | Small multiples (one repeated row of number + arrow + sparkline per item) | finding 5 (repetition guides the eye); [DP-6] (one page of graphs beats six of tables for patterns) | status: one row per lane or machine | 0 once 1 and 3 ship | a Markdown table with a `{spark:…}` cell and a change cell per row. No new directive. |

Not worth adding: filters, parameter controls, tabs, multi-page drill-down (findings 2, 3; §3); pictogram-as-data
and emotive colour (§3); dials (RQ finding 16).

### Patterns vr has that the evidence argues against

| vr pattern | Evidence against | Proposed change |
|---|---|---|
| A stat tile with only a value | finding 4: numbers need comparison context; finding 11 | In status and implementation, warn on a tile with no `note`, `state` or (new) `change` cell. |
| `@status` with a bare state word | finding 10: traffic-light scorecards over-simplify | Already mitigated by glyph + word; warn when `@status` has no `label=`, so the state carries its reason. |
| The same metric as a tile and as a gauge | finding 5: redundant encodings cost space and add interpretation cost | Writing rule (not checked): one encoding per metric per page, unless the second adds the trend. |
| Information reachable only by selecting a node (`@about`, sequence selection) | finding 3: interaction hides information from casual readers | Keep, but `@about` notes for a node the conclusion relies on must also appear as text in the panel (not checked today). |
| Values to compare placed in separate panels | finding 13: scrolling breaks comparison | Writing rule: put compared values in one `@compare`, one table or one two-series `@bars`. |
| `@graph` as a default visual | finding 17: networks need high literacy | No change: already bound by node budgets and explainer-only requirement. |

## 6. Sarikaya's clusters and Bach's genres per vr kind

[DP-5] found 7 clusters in 83 dashboards. [DP-1] adds 6 genres and splits them into *curated* (author-driven) and
*data collection* (reader-driven). Every vr kind is curated: the author selects the data and the story. None is an
analytic or repository dashboard, which removes the case for filters, tabs and parameters.

| vr kind | [DP-5] cluster | [DP-1] genre | Implication |
|---|---|---|---|
| status | 3 static operational awareness (low literacy, high domain expertise, updatable); 5 operational decision-making for the `@needs` part | static dashboard | Benchmarks and thresholds belong here (finding 7): `@gauges`, chips. Order by criticality, not time (finding 9): `@needs` first and fail rows first already do this; `@stages` stays in run order, but a blocked stage must never fold (already checked). The genre's common widgets are numbers, trend arrows and miniature charts (finding 6), so items 1, 3 and 6 of §5 target this kind first. `updated=` is required (have). |
| implementation | 4 static organizational (sent to someone, read at a glance, not updatable) with a decision (merge or not) | static dashboard | Benchmarks as `@trace` states. A delta (before → after) is the natural number here. A snapshot: no live age needed. |
| pr | 6 communication | magazine | "Present the data plainly to allow the viewer to come to an independent conclusion" (finding 8) is the evidence behind the existing ban on verdict words: the reviewer owns the verdict. No benchmarks or alerts. |
| research | 6 communication and learning, with 1 strategic decision-making when `@options` is present | magazine | Provenance and certainty carry trust (finding 11): `@source checked=`, strength. Data stories help single-insight tasks (finding 15), so annotate the chart that carries each claim (item 2). Logical order, not criticality (finding 9). |
| explainer | 6 communication and learning | magazine / infographic without embellishment | Logical or temporal order (finding 9): `@steps` order. No benchmarks. The `@graph` literacy cost (finding 17) is paid on purpose here. |
| plan | 1 strategic decision-making; the "modify data or the world" feature through `@needs` and copy-prompt write-back | static dashboard (header) + magazine (body) | Strategic dashboards "mimic an overview+detail design" ([DP-5] §3.2): rollout `@graph` for overview, `@questions` and `@trace` for detail. A static page cannot write back; the copy-prompt button is the write-back path. Few numbers, so deltas and sparklines do not apply. |

The kinds split into two groups with opposite rules (finding 9). Status and implementation are operational: order by
criticality, show thresholds, add trend context to numbers. PR, research and explainer are communication: keep
logical order, state no verdict in the data widgets, annotate the evidence. Plan sits between the two: a
decision header over a communication body.

## 7. Not read

- The IEEE published version of [DP-1] and [DP-5]: the arXiv v2 and author preprint were read instead.
- [DP-1]'s online corpus and coding sheet, and its process and guideline pages (`processguidelines.html`); only the
  pattern, genre and tradeoff pages were read.
- The full text of [DP-6] and [DP-7]: ScienceDirect and ACM returned bot walls; only abstracts were read, so no
  effect sizes are given.
- [DP-5]'s supplemental corpus and interactive cluster figure.
- No follow-up study isolating trend arrows or KPI cards was found in one search; item 1's evidence is prevalence
  ([DP-1], [DP-5]) plus prior art (P19), not a controlled result.

## 8. Sources

| Key | Source | Author / owner | URL |
|---|---|---|---|
| DP-1 | Dashboard Design Patterns, IEEE TVCG 29(1), 2023 (arXiv v2, 24 Aug 2022) | Bach, Freeman, Abdul-Rahman, Turkay, Khan, Fan, Chen | https://arxiv.org/abs/2205.00757 |
| DP-2 | Dashboard Design Patterns: pattern catalogue | same team | https://dashboarddesignpatterns.github.io/patterns.html |
| DP-3 | Dashboard Design Patterns: dashboard genres | same team | https://dashboarddesignpatterns.github.io/types.html |
| DP-4 | Dashboard Design Patterns: design tradeoffs | same team | https://dashboarddesignpatterns.github.io/tradeoffs.html |
| DP-5 | What Do We Talk About When We Talk About Dashboards? IEEE TVCG 25(1), 2019 (author preprint) | Sarikaya, Correll, Bartram, Tory, Fisher | https://alper.datav.is/assets/publications/dashboards/dashboards-preprint.pdf (DOI 10.1109/TVCG.2018.2864903) |
| DP-6 | Testing the feasibility of small multiples of sparklines to display semimonthly income statement data, IJAIS 14(1), 2013 (abstract) | Parsons, Tinkelman | https://econpapers.repec.org/RePEc:eee:ijoais:v:14:y:2013:i:1:p:58-76 |
| DP-7 | Data Storytelling in Data Visualisation: Does it Enhance the Efficiency and Effectiveness of Information Retrieval and Insights Comprehension? CHI 2024 (abstract) | Shao, Martinez-Maldonado, Echeverria, Yan, Gašević | https://arxiv.org/abs/2402.12634 |
