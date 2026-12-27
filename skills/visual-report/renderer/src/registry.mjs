// The one source of truth for the draft language: parser, validator, `vr spec` and
// references/draft-language.md all read this table.
import { UML_DIRECTIVES } from './uml/plugins.mjs';

export const KINDS = ['implementation', 'pr', 'research', 'explainer', 'status', 'plan'];
export const STATUS = ['done', 'partial', 'blocked', 'incomplete', 'running'];
export const TRACE = ['met', 'at-risk', 'not-met', 'check', 'not-measured'];
export const STAGE = ['done', 'running', 'pending', 'partial', 'blocked', 'incomplete', 'skipped'];
export const NODE_KINDS = ['service', 'module', 'file', 'store', 'queue', 'ui', 'external', 'actor', 'decision', 'state', 'requirement', 'test'];
export const CHANGE = ['added', 'modified', 'removed'];
export const STRENGTH = ['primary', 'secondary', 'vendor', 'inference'];
// @source checked=unverified: a source not opened; it cannot back a primary claim
export const UNVERIFIED = 'unverified';
export const YES = ['yes', 'recommended', 'true', 'emph'];
export const AXES = ['depth', 'breadth', 'cost', 'reversibility', 'none'];
export const EXAMPLE_STATE = ['approved', 'unconfirmed'];
export const LOG_LEVEL = ['info', 'done', 'warn', 'fail'];
// table-cell chips: {kind:text}; a glyph and a word, colour only repeats them; at most 5 states (Few, GOV.UK Tag)
export const BADGES = { good: '✔', caution: '▲', bad: '✖', run: '◐', wait: '○' };
// {phase:3/7 build}: a phase indicator in a table cell, at most this many phases
export const PHASE_MAX = 12;
// {spark:3,5,4,8}: a word-sized trend line in a table cell or a @stats trend cell; 2 to this many points
export const SPARK_MAX = 30;
// a @stats change cell names its baseline: "+6 vs main"
export const BASELINE = /\bvs\.?\s+\S/;
// ==fact==: a marker-pen highlight on the one fact a panel turns on
export const HIGHLIGHT = /(?<![=\\])==(?=\S)([^=\n]+?)(?<=\S)==(?!=)/g;
// a chart's numbers come from somewhere: measured, estimated, illustrative or a @source
const ORIGIN = { required: true, pattern: /^(measured|estimated|illustrative|source:[a-z][a-z0-9-]*)$/, hint: 'measured, estimated, illustrative or source:<id>' };
export const IMAGE_TYPES = { png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp', svg: 'image/svg+xml' };
// Q4, V2, E3: the item ids of @questions and @examples; @needs rows that start with one must link to it
export const ITEM = /^([QVE]\d+)\b/;

export const ID = { pattern: /^[a-z][a-z0-9-]*$/, hint: 'lowercase letters, digits and -, starting with a letter' };
const LINES = { pattern: /^\d+:\d+$/, hint: 'a:b, 1-based and inclusive' };

/**
 * args: { key: { required?, values?, pattern?, hint? } }
 * rows: null (no rows) | [{ shape, match?, cells: [{ name, optional?, values?, number? }] , rest? }]
 * notKinds: kinds where the directive is an error.
 */
export const DIRECTIVES = [
  {
    name: 'meta',
    describe: 'Report kind and provenance. Must be the first block of the draft. updated= is when the data was read, with its zone: the header shows it with its age, so a stale page reads as stale. A status page requires it.',
    args: {
      kind: { required: true, values: KINDS },
      repo: {},
      base: { hint: 'a git revision; resolved once' },
      head: { hint: 'a git revision; resolved once' },
      date: { pattern: /^\d{4}-\d{2}-\d{2}$/, hint: 'YYYY-MM-DD' },
      updated: { pattern: /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})$/, hint: 'an ISO time with its zone, YYYY-MM-DDTHH:MM[:SS]Z or ±HH:MM' },
      sample: { values: ['true', 'false'] },
    },
    rows: null,
    example: '@meta kind=implementation repo=acme/shop base=main head=feat/cart date=2026-12-11',
  },
  {
    name: 'status',
    describe: 'How the work ended: one status chip in the header. Not allowed in a PR recap.',
    notKinds: ['pr'],
    args: { state: { required: true, values: STATUS }, label: {}, next: {} },
    rows: null,
    example: '@status state=partial label="Cart works, checkout pending" next="Wire the payment form"',
  },
  {
    name: 'needs',
    describe: 'The single list of what the reader must do: fixes, then checks, then decisions (in a plan: fixes, then decisions, then checks), numbered as one list. The anchor is `#<id>` of a panel, diagram, step list or source on the page (a panel without `{#id}` gets its slugged heading), or `#q4` / `#e3` of one @questions or @examples item. A decide or check instruction that starts with an item id (`Q4.`, `V2.`, `E3.`) must link to a block holding that item.',
    args: {},
    rows: [{ shape: 'item', cells: [{ name: 'type', values: ['fix', 'check', 'decide'] }, { name: 'instruction' }, { name: 'why' }, { name: 'anchor', optional: true }] }],
    example: '@needs\n| check | Try checkout on a phone | Layout changed below 400px | #ui |\n| decide | Keep the old cart API? | Two callers still use it |',
  },
  {
    name: 'stats',
    describe:
      'Headline numbers as tiles: up to `stats` (a status page: `status-stats`). change is the difference from a named baseline (`+6 vs main`): an arrow shows its direction only, so good or bad comes from state, never from the arrow. trend is 2 to 30 comma-separated numbers drawn as a sparkline under the value. In an implementation or status report, a tile with no note, state or change warns: a number needs context.',
    args: {},
    rows: [
      {
        shape: 'stat',
        cells: [{ name: 'label' }, { name: 'value' }, { name: 'note', optional: true }, { name: 'state', optional: true, values: STATUS }, { name: 'change', optional: true }, { name: 'trend', optional: true }],
      },
    ],
    example: '@stats\n| Tests | 212 passed | 0 failed | done | +6 vs main | 190,198,204,206,212 |\n| Files changed | 14 | from git |',
  },
  {
    name: 'facts',
    describe: 'Label and value pairs: environment, glossary, verification commands.',
    args: {},
    rows: [{ shape: 'fact', cells: [{ name: 'label' }, { name: 'value' }] }],
    example: '@facts\n| Node | 24.19.0 |\n| Command | `npm test` |',
  },
  {
    name: 'callout',
    describe: 'A note, warning or open question set apart from the prose. One paragraph per row.',
    args: { level: { required: true, values: ['note', 'warning', 'question'] }, title: {} },
    rows: [{ shape: 'para', cells: [{ name: 'text' }] }],
    example: '@callout level=warning title="Not measured"\n| Load was not tested; the numbers below come from one local run. |',
  },
  {
    name: 'steps',
    describe: 'Numbered steps. With diagram=, it sits beside that diagram and each step highlights its node.',
    args: { id: ID, diagram: {} },
    rows: [{ shape: 'step', cells: [{ name: 'title' }, { name: 'detail' }, { name: 'node', optional: true }] }],
    example: '@steps id=tour diagram=flow\n| Request arrives | The API validates the cart id. | api |\n| Stock is reserved | One row per item, in one transaction. | db |',
  },
  {
    name: 'changes',
    describe: 'Changed files with a note each. When @meta names base= and head=, every path must be in that git diff and kind and churn come from git (needs --repo-root). When @meta names neither, the rows are a plain list: no git, no kind or churn.',
    args: {},
    rows: [{ shape: 'change', cells: [{ name: 'path' }, { name: 'note' }] }],
    example: '@changes\n| src/cart.ts | Totals now round per line. |\n| src/old-cart.ts | Removed; no callers left. |',
  },
  {
    name: 'trace',
    describe: 'Requirement trace: each requirement, its status, the code and the test that show it. Code and test may stay empty only while the status is check.',
    args: {},
    rows: [{ shape: 'req', cells: [{ name: 'id' }, { name: 'requirement' }, { name: 'status', values: TRACE }, { name: 'code', optional: true }, { name: 'test', optional: true }] }],
    example: '@trace\n| R1 | Totals round per line | met | `cart.ts:40` | `cart.test.ts` |',
  },
  {
    name: 'source',
    describe: 'A source to cite as [text](source:id). Either url= or path= (+ lines=a:b, checked against head). checked= says what you read in it (a quote, table or section; shown in the sources list); a url= source without it warns. checked=unverified marks a source you did not open: it cannot be strength=primary or back a primary claim (error).',
    args: {
      id: { required: true, ...ID },
      title: { required: true },
      url: { pattern: /^https?:\/\/[^\s<>"`]+$/, hint: 'http(s) URL without spaces, < > " or backticks' },
      path: {},
      lines: LINES,
      strength: { values: STRENGTH },
      checked: {},
    },
    rows: null,
    example: '@source id=vr1 title="Purchase 1997" url=https://link.springer.com/chapter/10.1007/3-540-63938-1_67 strength=primary checked="abstract only"',
  },
  {
    name: 'claims',
    describe: 'Claims, each with the sources that back it and an optional strength.',
    args: {},
    rows: [{ shape: 'claim', cells: [{ name: 'claim' }, { name: 'sources' }, { name: 'strength', optional: true, values: STRENGTH }] }],
    example: '@claims\n| Edge crossings hurt reading most. | vr1 | primary |',
  },
  {
    name: 'options',
    describe: 'Options for a decision: recommended first, at most four, and what happens with no reply.',
    args: { noreply: { required: true } },
    rows: [{ shape: 'option', cells: [{ name: 'option' }, { name: 'consequence' }, { name: 'recommended', optional: true, values: YES }] }],
    example: '@options noreply="I keep ELK and ship on Friday."\n| Keep ELK | No new dependency | yes |\n| Switch to dagre | Smaller, more crossings |',
  },
  {
    name: 'compare',
    describe: 'A comparison table: criteria as rows, options as columns. Badge deciding cells with {good:…} {caution:…} {bad:…}.',
    args: { columns: { required: true, hint: 'comma list of column names' } },
    rows: [{ shape: 'criterion', cells: [{ name: 'criterion' }], rest: 'one cell per column' }],
    example: '@compare columns="ELK,dagre"\n| Crossings | {good:0} | {caution:3} |\n| Size | 8.2 MB | 1.4 MB |',
  },
  {
    name: 'code',
    describe: 'A code excerpt read from git at head, via a @source with path= and lines=.',
    args: { source: { required: true }, language: {}, mark: { pattern: /^\d+$/, hint: 'one line number inside the range' } },
    rows: null,
    example: '@code source=cart language=ts mark=42',
  },
  {
    name: 'diff',
    describe: 'The diff hunks of one file between base and head that overlap lines=a:b (head numbering).',
    args: { path: { required: true }, lines: { required: true, ...LINES } },
    rows: null,
    example: '@diff path=src/cart.ts lines=30:60',
  },
  {
    name: 'questions',
    describe: 'Questions for the owner, each followed by its option rows; one option per question is marked recommended (for a V item, the option the owner model decided). Each item is linkable as `#<id lowercased>` (`#q4`).',
    args: {},
    rows: [
      { shape: 'question', match: 'first cell is an id Q<n> or V<n>', cells: [{ name: 'id' }, { name: 'question' }, { name: 'axis', values: AXES }, { name: 'why' }] },
      { shape: 'option', match: 'first cell is "option"', cells: [{ name: 'option', values: ['option'] }, { name: 'label' }, { name: 'consequence' }, { name: 'recommended', optional: true, values: YES }] },
    ],
    example: '@questions\n| Q4 | Keep 1 backup per user, or 7? | cost | Seven backups cost about 7x the storage |\n| option | Keep 1 | Smallest storage; no weekly history | recommended |\n| option | Keep 7 | Weekly history; 7x storage |',
  },
  {
    name: 'examples',
    describe: 'Worked examples, each given / when / then (leave when empty for input → outcome) with its state. Each item is linkable as `#<id lowercased>` (`#e3`).',
    args: {},
    rows: [{ shape: 'example', cells: [{ name: 'id' }, { name: 'given' }, { name: 'when', optional: true }, { name: 'then' }, { name: 'state', values: EXAMPLE_STATE }] }],
    example: '@examples\n| E3 | a user with no backups | the nightly sweep runs | nothing is deleted | unconfirmed |\n| E4 | `retention=0` | | the setting is refused | approved |',
  },
  {
    name: 'json',
    describe: 'A JSON value shown as a collapsible tree. Either path= (a file under --repo-root) or a fenced ```json block on the lines right after the directive. At most `json-bytes` bytes.',
    args: { title: { required: true }, path: {} },
    rows: null,
    body: 'json',
    example: '@json title="Saved settings"\n```json\n{"retention": 7, "users": ["ana", "bo"]}\n```',
  },
  {
    name: 'image',
    describe: 'An image inlined into the page (png, jpg, webp, svg). path= is a file under --repo-root or an absolute path; alt= is required. At most `image-bytes` bytes per image and `page-image-bytes` per page.',
    args: { path: { required: true }, alt: { required: true }, caption: {} },
    rows: null,
    example: '@image path=docs/restore-screen.png alt="Restore screen listing two backups, newest first" caption="Restore screen after the sweep"',
  },
  {
    name: 'stages',
    describe: 'Stages of a long run, each with its state, a detail and the time spent. No percent bar.',
    args: {},
    rows: [{ shape: 'stage', cells: [{ name: 'stage' }, { name: 'state', values: STAGE }, { name: 'detail', optional: true }, { name: 'elapsed', optional: true }] }],
    example: '@stages\n| Fetch | done | 3 repos | 40 s |\n| Review | running | 12 of 20 PRs | 2 h 10 min |',
  },
  {
    name: 'gauges',
    describe: 'Resource use against capacity as bullet graphs (never dials): one horizontal bar per gauge on up to three grey bands split at warn and crit (same unit as the value, higher is worse), the number and a state chip (ok, high, critical) beside it. Segment rows under a gauge split its bar into a stacked bar with a text legend; the segments must not add up past max. Load, not progress: never a percent-complete bar.',
    args: { title: {} },
    rows: [
      { shape: 'segment', match: 'first cell is "segment"', cells: [{ name: 'segment', values: ['segment'] }, { name: 'name' }, { name: 'value', number: true }] },
      {
        shape: 'gauge',
        match: 'any other row',
        cells: [{ name: 'label' }, { name: 'value', number: true }, { name: 'max', number: true }, { name: 'unit', optional: true }, { name: 'warn', optional: true, number: true }, { name: 'crit', optional: true, number: true }, { name: 'note', optional: true }],
      },
    ],
    example: '@gauges title="Machine"\n| Memory committed | 22.1 | 31.2 | GB | | | 9.1 GB free |\n| segment | in use | 12.1 |\n| segment | promised | 6 |\n| segment | reserve | 4 |\n| CPU pressure | 3.2 | 100 | % | 25 | 50 | avg10 |\n| Load | 5.1 | 32 | | 16 | 24 | 16 cores |',
  },
  {
    name: 'log',
    describe: 'An event log: time, level, an optional subject and what happened. Write the newest events first, at most `log-rows`; the page lists fail rows first, then warn rows, then the rest. Put it in a folded panel.',
    args: {},
    rows: [{ shape: 'event', cells: [{ name: 'time' }, { name: 'level', values: LOG_LEVEL }, { name: 'subject', optional: true }, { name: 'text' }] }],
    example: '@log\n| 12-20 10:38 | warn | #40 | Disk below 10 GB; cache cleared |\n| 12-20 10:12 | done | #38 | Merged |',
  },
  {
    name: 'graph',
    describe: 'A box-and-arrow diagram laid out by the renderer. Rows are groups, nodes or edges.',
    args: { id: { required: true, ...ID }, title: { required: true }, direction: { values: ['right', 'down'] } },
    rows: [
      { shape: 'group', match: 'first cell starts with "group "', cells: [{ name: 'group <id>' }, { name: 'label' }] },
      { shape: 'edge', match: 'first cell contains " > "', cells: [{ name: 'a > b' }, { name: 'label', optional: true }, { name: 'style', optional: true, values: ['solid', 'dashed', 'emphasis'] }] },
      {
        shape: 'node',
        match: 'any other row',
        cells: [
          { name: 'id' },
          { name: 'label' },
          { name: 'kind', optional: true, values: NODE_KINDS },
          { name: 'group', optional: true },
          { name: 'change', optional: true, values: CHANGE },
          { name: 'source', optional: true },
          { name: 'emph', optional: true, values: YES },
        ],
      },
    ],
    example: '@graph id=flow title="How an order is placed" direction=right\n| group web | Browser |\n| ui | Cart page | ui | web |\n| api | Orders API | service | | modified |\n| db | Orders table | store |\n| ui > api | POST /orders |\n| api > db | insert | emphasis |',
  },
  {
    name: 'about',
    describe: 'Notes and questions on the components of a @graph. Selecting a node shows them in the panel beside the diagram, where "Ask about this" copies them as a prompt.',
    args: { diagram: { required: true } },
    rows: [
      { shape: 'note', match: 'second cell is "note"', cells: [{ name: 'node' }, { name: 'note', values: ['note'] }, { name: 'text' }] },
      { shape: 'ask', match: 'second cell is "ask"', cells: [{ name: 'node' }, { name: 'ask', values: ['ask'] }, { name: 'question' }, { name: 'answer' }] },
      { shape: 'open', match: 'second cell is "open"', cells: [{ name: 'node' }, { name: 'open', values: ['open'] }, { name: 'question' }] },
    ],
    example: '@about diagram=flow\n| api | note | Validates the cart, then reserves stock. |\n| api | ask | Why not reserve stock in the browser? | Stock must be checked in one transaction. |\n| db | open | Should old orders move to cold storage? |',
  },
  {
    name: 'bars',
    describe: 'Horizontal bars, one or two series. origin= says where the numbers came from.',
    args: {
      id: { required: true, ...ID },
      title: { required: true },
      unit: {},
      series: { hint: 'comma list, at most 2 names' },
      origin: ORIGIN,
    },
    rows: [{ shape: 'bar', cells: [{ name: 'label' }, { name: 'value', number: true }, { name: 'value2', optional: true, number: true }, { name: 'note', optional: true }] }],
    example: '@bars id=wall title="Review wall time" unit=s series="Before,After" origin=measured\n| PR 831 | 412 | 337 |\n| PR 698 | 302 | 416 | regressed after #812 |',
  },
  {
    name: 'line',
    describe:
      'A time series: one line per series (at most 2; the second is dashed) over points in row order, on one y-axis from zero. x is the point\'s label (a time or a version), written as it should read. A note marks its point with a number and is listed under the chart; at most 2 notes, like emphasis. The text version gives first, min, max and last per series. origin= says where the numbers came from.',
    args: { id: { required: true, ...ID }, title: { required: true }, unit: {}, series: { hint: 'comma list, at most 2 names' }, origin: ORIGIN },
    rows: [{ shape: 'point', cells: [{ name: 'x' }, { name: 'value', number: true }, { name: 'value2', optional: true, number: true }, { name: 'note', optional: true }] }],
    example: '@line id=mem title="Memory over the run" unit=GB series="Used,Committed" origin=measured\n| 09:00 | 12.1 | 18 |\n| 09:20 | 14.0 | 22 | review arm B starts |\n| 09:40 | 13.2 | 22 |',
  },
];

// UML diagram plugins (src/uml/plugins.mjs) register their own directives
DIRECTIVES.push(...UML_DIRECTIVES);
/** Every directive that draws a diagram: one per panel, a target for @steps, enough for an explainer. */
export const DIAGRAMS = new Set(['graph', ...UML_DIRECTIVES.map((d) => d.name)]);

export const BY_NAME = Object.fromEntries(DIRECTIVES.map((d) => [d.name, d]));

/** Required / recommended content per kind. `has(doc)` returns true when present. */
export const KIND_RULES = {
  implementation: {
    required: [['@status', (d) => d.uses.status], ['@changes', (d) => d.uses.changes]],
    recommended: [
      ['@trace', (d) => d.uses.trace],
      ['a fenced code block or @facts in a panel with id "verification"', (d) => d.panels.some((p) => p.id === 'verification' && p.blocks.some((b) => b.name === 'facts' || b.tokens?.some((t) => t.type === 'code')))],
    ],
  },
  pr: {
    required: [['@changes', (d) => d.uses.changes], ['@steps', (d) => d.uses.steps]],
    recommended: [['a @graph with a change mark', (d) => d.directives.some((x) => x.name === 'graph' && x.graph?.nodes.some((n) => n.change))]],
  },
  research: {
    required: [['@claims', (d) => d.uses.claims], ['at least one @source', (d) => d.uses.source]],
    recommended: [['@options', (d) => d.uses.options]],
  },
  explainer: {
    required: [['a diagram (@graph, @sequence or a UML directive)', (d) => [...DIAGRAMS].some((n) => d.uses[n])]],
    recommended: [['@steps with diagram=', (d) => d.directives.some((x) => x.name === 'steps' && x.args.diagram)]],
  },
  status: {
    required: [['@status', (d) => d.uses.status], ['@stages', (d) => d.uses.stages], ['@meta updated= (time and zone)', (d) => !!d.meta?.args.updated]],
    recommended: [['@needs', (d) => d.uses.needs]],
  },
  plan: {
    required: [['@status', (d) => d.uses.status], ['@needs', (d) => d.uses.needs]],
    recommended: [['@questions', (d) => d.uses.questions], ['@examples', (d) => d.uses.examples], ['a @graph', (d) => d.uses.graph], ['@trace', (d) => d.uses.trace]],
  },
};

/** Order of @needs rows: what blocks the work first; a plan asks its questions before its checks. */
export const needsOrder = (kind) => (kind === 'plan' ? { fix: 0, decide: 1, check: 2 } : { fix: 0, check: 1, decide: 2 });

const cellSig = (c) => (c.optional ? `${c.name}?` : c.values ? c.values.join('\\|') : c.name);

export function argSig(d) {
  return Object.entries(d.args)
    .map(([k, a]) => `\`${k}\`${a.required ? '' : '?'}${a.values ? ` (${a.values.join('\\|')})` : ''}`)
    .join(', ') || '—';
}

export function rowSig(d) {
  if (!d.rows) return 'none';
  return d.rows.map((r) => `${d.rows.length > 1 ? `${r.shape}: ` : ''}\`| ${r.cells.map(cellSig).join(' | ')}${r.rest ? ` | ${r.rest}` : ''} |\``).join('<br>');
}

/** The draft-language reference, generated so the docs never drift from the parser. */
export function spec() {
  const out = [
    '# visual-report draft language',
    '',
    '<!-- generated by `vr spec` from renderer/src/registry.mjs; do not edit by hand -->',
    '',
    'A draft is a Markdown file named `<slug>.vr.md`.',
    '',
    '- `@meta` comes first. Then `# Title`, then the conclusion paragraph (at most 3 sentences), then optionally a flat list of at most 4 reasons.',
    '- `## Heading {#id}` starts a panel; `{#id fold}` renders it closed. Title panels as the question they answer. `###` is allowed inside panels.',
    '- Inside a panel, `### Heading {fold}` (or `{#id fold}`) starts a fold within it, up to the next `###` or `##`. Tables in a folded panel or fold show every row; elsewhere rows past `table-rows` fold under "N more".',
    '- A directive is one line `@name key=value key="quoted value"` followed by pipe rows `| a | b |` up to a blank line, the next `@` line or a heading. Write `\\|` for a literal pipe. Optional cells may be left empty or dropped from the end.',
    '- Prose between directives is Markdown: paragraphs, flat lists, task lists, tables, fenced code, inline code, bold, italic, links. Raw HTML is an error.',
    '- Cite with `[text](source:id)` or `[](source:id)`. Links other than `http(s):`, `#anchor`, `source:` and relative `.html` paths (no `..`) render as plain text.',
    `- In table cells (Markdown tables and \`@compare\`), \`{kind:text}\` renders as a chip with a glyph and the text; kinds: ${Object.entries(BADGES).map(([k, g]) => `\`${k}\` ${g}`).join(', ')}. Chip text is plain (no Markdown inside), a short adjective. Use them only on the cells that decide, or for a per-row state.`,
    `- In table cells, \`{phase:n/N name}\` renders a phase indicator: "n of N: name" in counted phases (N at most ${PHASE_MAX}), never a percent.`,
    `- In table cells, \`{spark:3,5,4,8}\` renders a word-sized trend line of 2 to ${SPARK_MAX} numbers, last point dotted, no axes. Write the number it explains in the same cell: a sparkline shows a pattern, never a value to read.`,
    '- In prose and cells, `==fact==` is a marker-pen highlight. Mark the one fact a panel turns on; a second highlight in a panel warns.',
    '- A table with more than `table-rows` rows gets sortable headers in the page (click to sort, again to reverse, a third time for the draft\'s order). The GitHub twin keeps the draft\'s order.',
    '- Ids are lowercase letters, digits and `-`, and share one namespace (panels, diagrams, steps, sources, and the lowercased ids of @questions and @examples items).',
    '- `@json` may be followed directly by a fenced ```json block, which is its content.',
    '',
    '## Directives',
    '',
    '| Directive | Args (`?` = optional) | Rows |',
    '|---|---|---|',
    ...DIRECTIVES.map((d) => `| \`@${d.name}\` | ${argSig(d)} | ${rowSig(d)} |`),
    '',
    '## Per kind',
    '',
    '| Kind | Required | Recommended |',
    '|---|---|---|',
    ...Object.entries(KIND_RULES).map(([k, r]) => `| ${k} | ${r.required.map((x) => x[0]).join(', ')} | ${r.recommended.map((x) => x[0]).join(', ')} |`),
    '',
    'A PR recap must not contain verdict words (`safe to merge`, `safe`, `low risk`, `mergeable`, `no impact`, `verified pr`): the reviewer owns the verdict.',
    '',
    'Warnings in every kind: promotional words (`seamless`, `robust`, `powerful`, `cutting-edge`, `blazing`, `world-class`, `best-in-class`, `effortless`, `revolutionary`, `game-changing`, `successfully`; @log rows, @source titles and code are exempt); copy tells, with the same exemptions (buzzwords `supercharged`, `unlock your potential`, `game-changer`, `all in one place`, `delve`; copy narrating the page, `click the button below`, `this table shows`; `oops`, `something went wrong`; an em dash joining phrases; an exclamation mark); a heading, `@needs` instruction or `@stages` name opening with filler (`There is`, `This is`, `It is`, `Note that`, `In order to`, `Please`); a sentence over `sentence-words` words, or a `why` cell sentence over `why-words`; more than `pre-needs-words` words of prose before `@needs`.',
    '',
    'Also errors: `@status state=done` while a `@trace` row is `not-met`; a primary `@claims` row citing a `checked=unverified` source; a percent-complete number ("90% complete") in an implementation or status report (`@log` rows are a record and exempt); "almost done" or a blocked/incomplete stage inside a folded panel in a status report; two diagrams in one explainer panel. In a plan, a `decide` instruction may run to `plan-decide-words` words instead of `needs-words`.',
    '',
  ];
  for (const d of DIRECTIVES) {
    out.push(`### @${d.name}`, '', d.describe, '');
    if (d.rows?.length > 1) for (const r of d.rows) out.push(`- ${r.shape}: ${r.match}`);
    if (d.rows?.length > 1) out.push('');
    const fence = d.example.includes('```') ? '````' : '```';
    out.push(fence, d.example, fence, '');
  }
  return out.join('\n');
}
