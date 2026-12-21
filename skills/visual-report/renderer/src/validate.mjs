// The validate gate: located diagnostics, each with a fix. Errors block rendering; warnings do not.
import { readFileSync, existsSync, realpathSync, statSync } from 'node:fs';
import { resolve, sep, isAbsolute, extname } from 'node:path';
import { Lexer } from 'marked';
import { BY_NAME, KIND_RULES, ID, ITEM, IMAGE_TYPES, PHASE_MAX, UNVERIFIED } from './registry.mjs';
import { slug } from './page.mjs';
import { flat } from './parse.mjs';
import * as G from './git.mjs';

export const format = (d) => `${d.file}:${d.line}: ${d.severity}: ${d.component}: ${d.message}. Fix: ${d.fix}`;

const VERDICT = /(?<![\w-])(safe to merge|safe|low risk|mergeable|no impact|verified pr)(?![\w-])/i;
const PERCENT = /\b\d{1,3}(?:\.\d+)?\s?%\s+(?:complete|completed|done|finished)\b/i;
const ALMOST = /\balmost (?:done|there|finished|complete)\b/i;
// openers that push a line's subject past its first two words, where scanners decide (writing.md 3)
const FILLER = /^(?:there (?:is|are|was|were)|this is|these are|it is|note that|in order to|please)\b/i;
// promotional words: objective text read 27% better (writing.md 4)
const PROMO = /\b(seamless(?:ly)?|robust(?:ly)?|powerful|cutting[- ]edge|blazing(?:ly)?|world[- ]class|best[- ]in[- ]class|effortless(?:ly)?|revolutionary|game[- ]changing|successfully)\b/i;
// copy tells ported from unslop-anything reference/tells.md §7 (MIT), ledger A-28; PROMO above owns the
// promotional words both lists share (seamless, effortless, cutting-edge, world-class, best-in-class, game-changing)
const COPY_TELLS = [
  ['buzzword', /(?<![\w-])(supercharge[sd]?|unlock (?:your|the) (?:full )?potential|game[- ]changer|all in one place|delve)(?![\w-])/i, 'name the concrete effect'],
  ['narrated', /\b((?:click|tap|use) the (?:button|form|link) (?:below|above)|this (?:chart|table|diagram|section|report) (?:shows|describes))\b/i, 'state the fact itself'],
  ['oops', /\b(oops|something went wrong)\b/i, 'name what failed and what to do next'],
  ['em-dash', /\S ?(\u2014) ?\S/, 'join the phrases with a period, comma, colon or parentheses'],
  ['exclamation', /\w(!)(?=\s|$)/, 'state it plainly'],
];
const ANCHOR = /^#([a-z][a-z0-9-]*)$/;
// diagram rows are plain text (escaped when painted), not Markdown
// arguments rendered as Markdown; every other argument is plain text and escaped where it is printed
const MARKDOWN_ARGS = { status: ['label', 'next'], options: ['noreply'], image: ['caption'] };
const PLAIN = new Set(['graph', 'sequence', 'bars']);
const CITE = /\]\(source:([^)\s]*)\)/g;
const PHASE = /(?<!\\)\{phase:([^}]*)\}/g;

const words = (s) => s.split(/\s+/).filter(Boolean).length;
const plain = (s) => String(s).replace(/`[^`]*`/g, 'code').replace(/\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/[*_~]/g, '');
export const sentences = (s) => plain(s).replace(/\s+/g, ' ').trim().split(/(?<=[.!?])\s+(?=[A-Z0-9"'(\[])/).filter(Boolean);

/** Walk marked tokens depth-first. */
function walk(tokens, fn) {
  for (const t of tokens || []) {
    fn(t);
    walk(t.tokens, fn);
    if (t.items) walk(t.items, fn);
    if (t.header) for (const c of t.header) walk(c.tokens, fn);
    if (t.rows) for (const r of t.rows) for (const c of r) walk(c.tokens, fn);
  }
}

const hasHtml = (text) => {
  let found = false;
  walk(Lexer.lexInline(String(text), { gfm: true }), (t) => (found ||= t.type === 'html'));
  return found;
};

/** Every piece of reader-visible text with its line: [text, line, component]. */
function* texts(doc) {
  if (doc.title) yield [doc.title.text, doc.title.line, 'title'];
  if (doc.conclusion) yield [doc.conclusion.text, doc.conclusion.line, 'conclusion'];
  for (const r of doc.reasons) yield [r.text, r.line, 'reasons'];
  for (const p of [...doc.panels, ...doc.folds]) yield [p.title, p.line, 'panel'];
  for (const b of doc.proses) for (const t of b.tokens) yield [t.raw, t.line, t.type === 'code' ? 'code' : 'prose'];
  for (const d of doc.directives) {
    for (const [k, v] of Object.entries(d.args)) if (['title', 'label', 'next', 'noreply'].includes(k)) yield [v, d.line, `@${d.name}`];
    for (const r of d.rows) yield [r.cells.join(' '), r.line, `@${d.name}`];
  }
}

export function validate(doc, design, ctx = {}) {
  const B = design.budgets;
  const out = [];
  const file = ctx.file || doc.file;
  const add = (severity) => (line, component, message, fix) => out.push({ file, line, severity, component, message, fix });
  const err = add('error');
  const warn = add('warning');
  const kind = doc.meta?.args.kind;

  // structure
  if (!doc.meta) err(1, '@meta', 'missing', 'start the draft with "@meta kind=<implementation|pr|research|explainer|status|plan>"');
  else if (!doc.metaFirst) err(doc.meta.line, '@meta', 'not the first block', 'move @meta to the top of the draft');
  const metas = doc.directives.filter((d) => d.name === 'meta');
  for (const m of metas.slice(1)) err(m.line, '@meta', 'given more than once', 'keep one @meta at the top');
  if (!doc.title) err(1, 'title', 'missing "# Title"', 'add one "# Title" line after @meta');
  if (doc.title && !doc.conclusion) err(doc.title.line, 'conclusion', 'no conclusion paragraph after the title', 'write the answer in 1-3 sentences right under the title');
  const needs = doc.directives.filter((d) => d.name === 'needs');
  for (const n of needs.slice(1)) err(n.line, '@needs', 'more than one @needs', 'merge everything the reader must do into one @needs');

  // ids: one namespace
  const ids = new Map();
  const claim = (id, line, what) => {
    if (!id) return;
    if (!ID.pattern.test(id)) return err(line, what, `id "${id}" is not valid`, 'use lowercase letters, digits and -, starting with a letter');
    const first = ids.get(id);
    if (first) {
      const other = first.what === 'panel' ? `the panel heading {#${id}}` : first.what === 'title' ? 'the title' : `${first.what} id=${id}`;
      const fix = what === 'panel' || what === 'title' ? `{#${id}-${what}}` : `id=${id}-${what.slice(1)}`;
      return err(line, what, `duplicate id "${id}": ${other} at line ${first.line} already uses it`, `ids share one namespace across panels, diagrams, step lists and sources; rename this one, e.g. ${fix}`);
    }
    ids.set(id, { line, what });
  };
  if (doc.title?.id) claim(doc.title.id, doc.title.line, 'title');
  for (const p of doc.panels) claim(p.id, p.line, 'panel');
  for (const f of doc.folds) claim(f.id, f.line, 'panel');
  for (const d of doc.directives) if (d.args.id && BY_NAME[d.name]?.args.id) claim(d.args.id, d.line, `@${d.name}`);
  // @questions / @examples items: Q4 is reachable as #q4
  const itemRows = (d) => (d.name === 'questions' || d.name === 'examples' ? d.rows.filter((r) => r.shape !== 'option' && ITEM.test(r.cells[0] ?? '')) : []);
  for (const d of doc.directives) for (const r of itemRows(d)) claim(r.cells[0].toLowerCase(), r.line, `@${d.name}`);

  // what a #link can reach: every claimed id plus the slug a panel without {#id} gets when rendered
  const anchors = new Set([...ids.keys(), ...doc.panels.filter((p) => !p.id).map((p) => slug(p.title))]);
  // the Q/V/E items each anchor holds: an item's own id, or the panel its block sits in
  const holds = new Map();
  for (const d of doc.directives) for (const r of itemRows(d)) holds.set(r.cells[0].toLowerCase(), new Set([r.cells[0]]));
  const held = (blocks) => new Set(flat(blocks).flatMap((b) => (b.type === 'directive' ? itemRows(b).map((r) => r.cells[0]) : [])));
  for (const p of doc.panels) holds.set(p.id || slug(p.title), held(p.blocks));
  for (const f of doc.folds) if (f.id) holds.set(f.id, held(f.blocks));
  const sources = new Map(doc.directives.filter((d) => d.name === 'source' && d.args.id).map((d) => [d.args.id, d]));
  const diagrams = new Map(doc.directives.filter((d) => (d.name === 'graph' || d.name === 'sequence') && d.args.id).map((d) => [d.args.id, d]));
  const citeCheck = (text, line, component) => {
    for (const m of String(text).matchAll(CITE)) if (!sources.has(m[1])) err(line, component, `unknown source "${m[1]}"`, `add "@source id=${m[1] || '<id>'} title=…" or fix the id`);
  };
  const phaseCheck = (text, line, component) => {
    for (const m of String(text).matchAll(PHASE)) {
      const p = /^(\d+)\/(\d+)(?:\s+\S.*)?$/.exec(m[1].trim());
      if (!p || +p[1] < 1 || +p[1] > +p[2] || +p[2] > PHASE_MAX) err(line, component, `phase "${m[0]}" is not n/N with 1 ≤ n ≤ N ≤ ${PHASE_MAX}`, 'write {phase:3/7 build}: the current phase number, the count, the current name');
    }
  };

  // directives: args, rows, cells
  for (const d of doc.directives) {
    const spec = BY_NAME[d.name];
    const comp = `@${d.name}`;
    if (spec.notKinds?.includes(kind)) err(d.line, comp, `not allowed in a ${kind} report`, d.name === 'status' ? 'a PR recap carries no status; the reviewer owns the verdict' : 'remove it');
    for (const [k, v] of Object.entries(d.args)) {
      const a = spec.args[k];
      if (!a) {
        err(d.line, comp, `unknown argument "${k}"`, `allowed: ${Object.keys(spec.args).join(', ') || 'none'}`);
        continue;
      }
      if (a.values && !a.values.includes(v)) err(d.line, comp, `${k}="${v}" is not allowed`, `use one of ${a.values.join(', ')}`);
      if (a.pattern && !a.pattern.test(v)) err(d.line, comp, `${k}="${v}" is not valid`, `write ${a.hint}`);
      else if (MARKDOWN_ARGS[d.name]?.includes(k) && hasHtml(v)) err(d.line, comp, `${k}= holds raw HTML`, 'write Markdown; use `code` for literal tags');
    }
    for (const [k, a] of Object.entries(spec.args)) if (a.required && !(k in d.args)) err(d.line, comp, `argument "${k}" is required`, `add ${k}=${a.values ? a.values[0] : '…'}`);
    if (!spec.rows) {
      if (d.rows.length) err(d.rows[0].line, comp, 'takes no rows', `remove the | rows or end @${d.name} with a blank line`);
      continue;
    }
    if (!d.rows.length) err(d.line, comp, 'has no rows', `add rows like: ${spec.example.split('\n')[1] ?? '| … |'}`);
    const columns = d.name === 'compare' ? (d.args.columns || '').split(',').map((s) => s.trim()).filter(Boolean) : null;
    for (const r of d.rows) {
      const shape = spec.rows.find((s) => s.shape === r.shape);
      if (!shape) {
        err(r.line, comp, `cannot tell what row "${r.cells[0]}" is`, spec.rows.map((s) => `${s.shape}: ${s.match}`).join('; '));
        continue;
      }
      const max = columns ? 1 + columns.length : shape.cells.length;
      const min = columns ? max : shape.cells.filter((c) => !c.optional).length;
      while (r.cells.length > min && r.cells.at(-1) === '' && r.cells.length > max) r.cells.pop();
      if (r.cells.length < min || r.cells.length > max) {
        err(r.line, comp, `${shape.shape} row has ${r.cells.length} cell${r.cells.length === 1 ? '' : 's'}, expected ${min === max ? min : `${min} to ${max}`}`, `write | ${(columns ? ['criterion', ...columns] : shape.cells.map((c) => c.name)).join(' | ')} |`);
        continue;
      }
      shape.cells.forEach((c, i) => {
        const v = r.cells[i];
        if (v === undefined || v === '') {
          if (!c.optional) err(r.line, comp, `cell "${c.name}" is empty`, `fill in ${c.name}`);
          return;
        }
        if (c.values && !c.values.includes(v)) err(r.line, comp, `${c.name} "${v}" is not allowed`, `use one of ${c.values.join(', ')}`);
        if (c.number && !/^-?\d+(\.\d+)?$/.test(v)) err(r.line, comp, `${c.name} "${v}" is not a number`, 'write a plain number; put the unit in unit=');
        if (c.name === 'why') for (const s of sentences(v)) if (words(s) > B['why-words']) warn(r.line, comp, `why sentence of ${words(s)} words (limit ${B['why-words']})`, 'give one reason in a short sentence; move detail into the panel it links to');
      });
      if (d.name === 'examples' && !/^E\d+$/.test(r.cells[0])) err(r.line, comp, `example id "${r.cells[0]}" is not E<n>`, 'number examples E1, E2, …');
      // code and test may wait until the work exists, which `check` says
      if (d.name === 'trace' && r.cells[2] !== 'check') for (const i of [3, 4]) if (!r.cells[i]) err(r.line, comp, `cell "${shape.cells[i].name}" is empty`, `fill in ${shape.cells[i].name}, or set the status to check`);
      const markdown = !PLAIN.has(d.name);
      for (const c of r.cells) {
        if (markdown && hasHtml(c)) err(r.line, comp, 'raw HTML is not allowed', 'write Markdown; use `code` for literal tags');
        citeCheck(c, r.line, comp);
        if (d.name === 'compare') phaseCheck(c, r.line, comp);
      }
    }
  }

  // references
  for (const d of doc.directives) {
    const comp = `@${d.name}`;
    if (d.graph) {
      const g = d.graph;
      const nodes = new Map();
      for (const n of g.nodes) {
        if (!ID.pattern.test(n.id)) err(n.line, comp, `node id "${n.id}" is not valid`, 'use lowercase letters, digits and -');
        if (nodes.has(n.id)) err(n.line, comp, `duplicate node "${n.id}"`, 'give each node its own id');
        nodes.set(n.id, n);
      }
      const groups = new Set(g.groups.map((x) => x.id));
      for (const n of g.nodes) {
        if (n.group && !groups.has(n.group)) err(n.line, comp, `unknown group "${n.group}"`, `add "| group ${n.group} | Label |" or fix the group id`);
        if (n.source && !sources.has(n.source)) err(n.line, comp, `unknown source "${n.source}"`, `add "@source id=${n.source} …"`);
        if ((n.label || '').length > B['label-chars']) warn(n.line, comp, `label over ${B['label-chars']} characters (it wraps)`, 'shorten the label; put detail in the steps');
      }
      for (const e of g.edges) {
        for (const end of [e.from, e.to]) if (!nodes.has(end)) err(e.line, comp, `edge refers to unknown node "${end}"`, `add a node row "| ${end} | Label |" or fix the id`);
        if ((e.label || '').length > B['label-chars']) warn(e.line, comp, `edge label over ${B['label-chars']} characters`, 'shorten the label');
      }
      if (g.nodes.length > B['hard-nodes'] || g.edges.length > B['hard-edges'])
        err(d.line, comp, `${g.nodes.length} nodes / ${g.edges.length} edges is over the hard budget (${B['hard-nodes']} / ${B['hard-edges']})`, 'split the diagram or drop detail the text does not need');
      else if (g.nodes.length > B['soft-nodes'] || g.edges.length > B['soft-edges'])
        warn(d.line, comp, `${g.nodes.length} nodes / ${g.edges.length} edges is over the soft budget (${B['soft-nodes']} / ${B['soft-edges']})`, 'consider splitting the diagram');
    }
    if (d.sequence) {
      const s = d.sequence;
      const actors = new Set(s.actors.map((a) => a.id));
      const msgs = s.items.filter((x) => x.type === 'msg');
      for (const m of msgs) {
        for (const end of [m.from, m.to]) if (!actors.has(end)) err(m.line, comp, `message refers to unknown actor "${end}"`, `add "| actor ${end} | Label |" or fix the id`);
        if (m.label.length > B['label-chars']) warn(m.line, comp, `message over ${B['label-chars']} characters`, 'shorten the message');
      }
      // fragments: alt/opt/loop … else … end, each operand holding a message, nested at most seq-fragment-depth deep
      const open = [];
      for (const it of s.items) {
        if (it.type === 'frag') {
          if ((it.guard || '').length > B['label-chars']) warn(it.line, comp, `guard over ${B['label-chars']} characters`, 'shorten the condition');
          if (!it.guard) err(it.line, comp, `${it.op} has no guard`, `write its condition: | ${it.op} | ${it.op === 'loop' ? 'each candidate' : 'token is valid'} |`);
          if (open.length >= B['seq-fragment-depth'])
            err(it.line, comp, `${it.op} nests ${open.length + 1} fragments deep (budget ${B['seq-fragment-depth']})`, 'move the inner fragment into its own sequence, or describe it in the message label');
          open.push({ it, operands: [{ it, msgs: 0 }] });
        } else if (it.type === 'else') {
          if ((it.guard || '').length > B['label-chars']) warn(it.line, comp, `guard over ${B['label-chars']} characters`, 'shorten the condition');
          if (open.at(-1)?.it.op === 'alt') open.at(-1).operands.push({ it, msgs: 0 });
          else err(it.line, comp, `else outside an alt${open.length ? ` (inside ${open.at(-1).it.op})` : ''}`, 'start the alternatives with | alt | guard | above it, or remove the else row');
        } else if (it.type === 'end') {
          const f = open.pop();
          if (!f) err(it.line, comp, 'end closes no fragment', 'remove it, or open one above with | alt | guard |, | opt | guard | or | loop | guard |');
          else for (const o of f.operands) if (!o.msgs) err(o.it.line, comp, `${o.it.type === 'else' ? 'else' : f.it.op} operand holds no message`, 'add a message row under it, or remove the operand');
        } else if (it.type === 'phase') {
          if (open.length) err(it.line, comp, `phase inside ${open.at(-1).it.op}`, 'put the phase row before the fragment opens or after its | end |');
        } else for (const f of open) f.operands.at(-1).msgs++;
      }
      for (const f of open) err(f.it.line, comp, `${f.it.op} is never closed`, 'add | end | after its last message');
      // a fragment row takes about a message row of height, so operand rows count toward the message budget
      const rowCount = msgs.length + s.items.filter((x) => x.type === 'frag' || x.type === 'else').length;
      const what = rowCount > msgs.length ? `${rowCount} messages and fragment rows` : `${msgs.length} messages`;
      if (s.actors.length > 2 * B['seq-actors'] || rowCount > 2 * B['seq-messages'])
        err(d.line, comp, `${s.actors.length} actors / ${what} is over twice the budget (${B['seq-actors']} / ${B['seq-messages']})`, 'split the sequence into phases');
      else if (s.actors.length > B['seq-actors'] || rowCount > B['seq-messages'])
        warn(d.line, comp, `${s.actors.length} actors / ${what} is over the budget (${B['seq-actors']} / ${B['seq-messages']})`, 'consider splitting the sequence');
    }
    if (d.name === 'steps' && d.args.diagram) {
      const target = diagrams.get(d.args.diagram);
      if (!target) err(d.line, comp, `diagram "${d.args.diagram}" does not exist`, 'point diagram= at a @graph or @sequence id');
      else {
        const known = new Set(target.graph ? target.graph.nodes.map((n) => n.id) : target.sequence.actors.map((a) => a.id));
        for (const r of d.rows) if (r.cells[2] && !known.has(r.cells[2])) err(r.line, comp, `step refers to unknown node "${r.cells[2]}" in ${d.args.diagram}`, 'use a node id from that diagram');
      }
    } else if (d.name === 'steps') for (const r of d.rows) if (r.cells[2]) err(r.line, comp, 'a step names a node but @steps has no diagram=', 'add diagram=<id> or drop the node cell');
    if (d.name === 'about' && d.args.diagram) {
      const target = diagrams.get(d.args.diagram);
      if (!target?.graph) err(d.line, comp, target ? `diagram "${d.args.diagram}" is a @sequence` : `diagram "${d.args.diagram}" does not exist`, 'point diagram= at a @graph id');
      else {
        const known = new Set(target.graph.nodes.map((n) => n.id));
        for (const r of d.rows) if (r.cells[0] && !known.has(r.cells[0])) err(r.line, comp, `unknown node "${r.cells[0]}" in ${d.args.diagram}`, 'use a node id from that diagram');
      }
    }
    if (d.name === 'claims') for (const r of d.rows) for (const id of (r.cells[1] || '').split(',').map((s) => s.trim()).filter(Boolean)) if (!sources.has(id)) err(r.line, comp, `unknown source "${id}"`, `add "@source id=${id} …" or fix the id`);
    if (d.name === 'code' && d.args.source) {
      const s = sources.get(d.args.source);
      if (!s) err(d.line, comp, `unknown source "${d.args.source}"`, 'point source= at a @source with path= and lines=');
      else if (!s.args.path || !s.args.lines) err(d.line, comp, `source "${d.args.source}" has no path= and lines=`, 'give the @source path= and lines=a:b');
    }
    if (d.name === 'source') {
      if (!!d.args.url === !!d.args.path) err(d.line, comp, 'needs exactly one of url= or path=', 'give url= for the web or path= (+ lines=) for the repository');
      if (d.args.lines && !d.args.path) err(d.line, comp, 'lines= needs path=', 'add path=');
      if (d.args.url && !d.args.checked) warn(d.line, comp, 'does not say what was checked', 'add checked="<the quote, table or section you read>", or checked=unverified if you did not open it');
      if (d.args.checked === UNVERIFIED && d.args.strength === 'primary') err(d.line, comp, 'an unverified source marked strength=primary', 'open the source and write what you checked in checked=, or drop strength=primary');
    }
    if (d.name === 'claims')
      for (const r of d.rows) {
        if (r.cells[2] !== 'primary') continue;
        const ids = (r.cells[1] || '').split(',').map((s) => s.trim()).filter((id) => sources.get(id)?.args.checked === UNVERIFIED);
        if (ids.length) err(r.line, comp, `a primary claim rests on the unverified source${ids.length > 1 ? 's' : ''} ${ids.join(', ')}`, 'open the source and record what you checked, or lower the claim to secondary or inference');
      }
    if (d.name === 'bars') {
      if (d.args.origin?.startsWith('source:') && !sources.has(d.args.origin.slice(7))) err(d.line, comp, `unknown source "${d.args.origin.slice(7)}"`, 'add the @source or use measured/estimated/illustrative');
      const series = (d.args.series || '').split(',').filter(Boolean);
      if (series.length > 2) err(d.line, comp, 'more than 2 series', 'keep at most 2 series');
      if (d.rows.some((r) => r.cells[2]) && series.length < 2) err(d.line, comp, 'rows have a second value but series= names fewer than 2 series', 'add series="Before,After"');
    }
    if (d.name === 'needs')
      for (const r of d.rows) {
        const max = kind === 'plan' && r.cells[0] === 'decide' ? B['plan-decide-words'] : B['needs-words'];
        if (r.cells[1] && words(r.cells[1]) > max) warn(r.line, comp, `instruction over ${max} words`, 'start with the verb; move detail to the why cell');
        const a = r.cells[3];
        const item = ['decide', 'check'].includes(r.cells[0]) && ITEM.exec(r.cells[1] ?? '')?.[1];
        if (!a) {
          if (item) err(r.line, comp, `${item} has no link`, `add #${item.toLowerCase()} in the anchor cell, and the ${item} item to a @${item[0] === 'E' ? 'examples' : 'questions'} block`);
          continue;
        }
        const m = ANCHOR.exec(a);
        if (!m) err(r.line, comp, `anchor "${a}" is not a link to this page`, 'write #<id> of a panel, diagram, step list or source on this page');
        else if (!anchors.has(m[1])) err(r.line, comp, `anchor "${a}" points at no id on this page`, `use one of ${[...anchors].map((x) => `#${x}`).join(', ') || '(none: add {#id} to a panel heading)'}`);
        else if (item && !holds.get(m[1])?.has(item))
          err(r.line, comp, `anchor "${a}" does not hold ${item}`, holds.has(item.toLowerCase()) ? `link #${item.toLowerCase()}` : `add a row "| ${item} | … |" to a @${item[0] === 'E' ? 'examples' : 'questions'} block and link #${item.toLowerCase()}`);
      }
    if (d.name === 'questions') {
      let q = null;
      const close = () => {
        if (!q) return;
        const recs = q.options.filter((o) => o.cells[3]);
        if (!q.options.length) err(q.line, comp, `${q.cells[0]} has no options`, `add rows "| option | Label | What happens | recommended |" under ${q.cells[0]}`);
        else if (recs.length !== 1) err(q.line, comp, `${q.cells[0]} has ${recs.length} recommended options`, 'mark exactly one option recommended');
        if (q.options.length > B.options) warn(q.line, comp, `${q.cells[0]} has ${q.options.length} options; at most ${B.options}`, 'drop the options nobody would pick');
        if (q.cells[1] && !q.cells[1].trim().endsWith('?')) warn(q.line, comp, `${q.cells[0]} is not a question`, 'write the question in full, ending in ?');
      };
      for (const r of d.rows) {
        if (r.shape === 'question') {
          close();
          q = { ...r, options: [] };
        } else if (r.shape === 'option') {
          if (q) q.options.push(r);
          else err(r.line, comp, 'an option before any question', 'start with a question row "| Q1 | The question? | axis | why |"');
        }
      }
      close();
    }
    const tiles = kind === 'status' ? B['status-stats'] : B.stats;
    if (d.name === 'stats' && d.rows.length > tiles) warn(d.line, comp, `${d.rows.length} tiles; at most ${tiles} read at a glance`, 'keep the numbers that decide');
    if (d.name === 'log' && d.rows.length > B['log-rows']) warn(d.line, comp, `${d.rows.length} events; at most ${B['log-rows']}`, 'keep the newest events');
    if (d.name === 'gauges') {
      let g = null;
      const close = () => {
        if (!g?.segs.length) return;
        const sum = g.segs.reduce((a, r) => a + Number(r.cells[2]), 0);
        if (sum > Number(g.cells[2]) * 1.001) err(g.line, comp, `segments of "${g.cells[0]}" add up to ${sum}, past max ${g.cells[2]}`, 'fix the segment values or max');
      };
      for (const r of d.rows) {
        if (r.shape === 'segment') {
          if (g) g.segs.push(r);
          else err(r.line, comp, 'a segment before any gauge', 'start with a gauge row "| label | value | max | unit | warn | crit | note |"');
          continue;
        }
        close();
        g = { ...r, segs: [] };
        const [, , max, , w, c] = r.cells.map(Number);
        if (!(max > 0)) err(r.line, comp, `max "${r.cells[2]}" is not above 0`, 'give the capacity the value is measured against');
        if (r.cells[4] && r.cells[5] && w >= c) err(r.line, comp, `warn ${r.cells[4]} is not below crit ${r.cells[5]}`, 'warn is the lower threshold; higher is worse');
      }
      close();
    }
    if (d.name === 'options' && d.rows.length > B.options) warn(d.line, comp, `${d.rows.length} options; at most ${B.options}`, 'drop the options nobody would pick');
    if (['trace', 'compare'].includes(d.name)) {
      if (d.rows.length > B['table-rows']) warn(d.line, comp, `${d.rows.length} rows; rows past ${B['table-rows']} fold under "N more"`, 'put the rows that matter first');
      const cols = d.name === 'compare' ? 1 + (d.args.columns || '').split(',').length : 5;
      if (cols > B['table-cols']) warn(d.line, comp, `${cols} columns; over ${B['table-cols']} is hard to read`, 'split the table');
    }
  }

  // prose: raw HTML, citations, tables, sentence length
  for (const b of doc.proses) {
    for (const t of b.tokens) {
      walk([t], (x) => {
        if (x.type === 'html') err(t.line, 'prose', 'raw HTML is not allowed', 'write Markdown; use `code` for literal tags');
        if (x.type === 'link' && x.href?.startsWith('source:') && !sources.has(x.href.slice(7))) err(t.line, 'prose', `unknown source "${x.href.slice(7)}"`, `add "@source id=${x.href.slice(7)} …" or fix the id`);
      });
      if (t.type === 'table') {
        if (t.header.length > B['table-cols']) warn(t.line, 'table', `${t.header.length} columns; over ${B['table-cols']} is hard to read`, 'split the table');
        if (t.rows.length > B['table-rows'] && !b.folded) warn(t.line, 'table', `${t.rows.length} rows; rows past ${B['table-rows']} fold under "N more"`, 'put the rows that matter first, or move the table into a fold');
        // header on t.line, the delimiter row under it, then one line per row
        for (const c of t.header) phaseCheck(c.text, t.line, 'table');
        t.rows.forEach((r, j) => r.forEach((c) => phaseCheck(c.text, t.line + 2 + j, 'table')));
      }
      if (t.type === 'paragraph') for (const s of sentences(t.text)) if (words(s) > B['sentence-words']) warn(t.line, 'prose', `sentence of ${words(s)} words (limit ${B['sentence-words']})`, 'split it in two');
    }
  }
  if (doc.conclusion) {
    const ss = sentences(doc.conclusion.text);
    if (ss.length > 3) warn(doc.conclusion.line, 'conclusion', `${ss.length} sentences; at most 3`, 'keep the answer; move the rest into reasons or a panel');
    for (const s of ss) if (words(s) > B['sentence-words']) warn(doc.conclusion.line, 'conclusion', `sentence of ${words(s)} words (limit ${B['sentence-words']})`, 'split it in two');
    walk(doc.conclusion.tokens, (x) => x.type === 'html' && err(doc.conclusion.line, 'conclusion', 'raw HTML is not allowed', 'write Markdown'));
    citeCheck(doc.conclusion.text, doc.conclusion.line, 'conclusion');
  }
  if (doc.reasons.length > 4) warn(doc.reasonsLine, 'reasons', `${doc.reasons.length} reasons; at most 4`, 'keep the four that carry the conclusion');
  // the first phone screen holds the answer and the start of @needs
  if (needs[0]) {
    const need = needs[0];
    const before = [doc.conclusion?.text, ...doc.reasons.map((r) => r.text), ...doc.proses.flatMap((b) => b.tokens.filter((t) => t.line < need.line && t.type !== 'code').map((t) => t.raw))];
    const n = before.reduce((a, s) => a + words(plain(s || '')), 0);
    if (n > B['pre-needs-words']) warn(need.line, '@needs', `${n} words of prose before @needs (at most ${B['pre-needs-words']})`, 'cut the conclusion and reasons to the answer; move detail into a panel under @needs');
  }
  // a heading, a needs-you instruction or a stage name leads with the words that carry it
  for (const [text, line, comp] of [
    ...[...doc.panels, ...doc.folds].map((p) => [p.title, p.line, 'panel']),
    ...doc.directives.flatMap((d) => (d.name === 'needs' ? d.rows.map((r) => [r.cells[1], r.line, '@needs']) : d.name === 'stages' ? d.rows.map((r) => [r.cells[0], r.line, '@stages']) : [])),
  ]) {
    const m = FILLER.exec(plain(text || '').trim());
    if (m) warn(line, comp, `"${m[0]}" comes before the subject`, 'start with the words that carry the line: its subject, or in @needs the verb');
  }
  for (const [text, line, comp] of [
    [doc.title?.text, doc.title?.line, 'title'],
    ...[...doc.panels, ...doc.folds].map((p) => [p.title, p.line, 'panel']),
    ...doc.reasons.map((r) => [r.text, r.line, 'reasons']),
  ]) {
    if (text && hasHtml(text)) err(line, comp, 'raw HTML is not allowed', 'write Markdown; use `code` for literal tags');
    if (text) citeCheck(text, line, comp);
  }

  // kind rules
  const rules = KIND_RULES[kind];
  if (rules) {
    const at = doc.meta.line;
    for (const [what, has] of rules.required) if (!has(doc)) err(at, `kind ${kind}`, `needs ${what}`, `add ${what}; see templates/${kind}.vr.md`);
    for (const [what, has] of rules.recommended) if (!has(doc)) warn(at, `kind ${kind}`, `usually has ${what}`, `add ${what} if it helps the reader`);
  }

  // the kinds.md "Never" rules a machine can check (tagged "(checked)" there)
  const PHRASES = { pr: [VERDICT, 'verdict words', 'describe what changed and what to check; the reviewer owns the verdict'], implementation: [PERCENT, 'a percent-complete number', 'say what is done and what is left'], status: [PERCENT, 'a percent-complete number', 'say what is done and what is left'] };
  for (const [re, what, fix] of [PHRASES[kind], kind === 'status' && [ALMOST, '"almost done"', 'name the stages still running and what they wait on']].filter(Boolean))
    for (const [text, line, comp] of texts(doc)) {
      if (comp === '@log') continue; // a log quotes what happened; it claims nothing
      const m = re.exec(plain(text || ''));
      if (m) err(line, comp, `${what} "${m[1] ?? m[0]}" in a ${kind} report`, fix);
    }
  for (const [text, line, comp] of texts(doc)) {
    if (['@log', '@source', 'code'].includes(comp)) continue; // a quote, a cited title or code is not our wording
    const m = PROMO.exec(plain(text || ''));
    if (m) warn(line, comp, `promotional word "${m[1]}"`, 'state the measured fact instead (what, how much, compared with what)');
    for (const [id, re, fix] of COPY_TELLS) {
      const t = re.exec(plain(text || ''));
      if (t) warn(line, comp, `copy tell "${t[1]}" (${id})`, fix);
    }
  }
  if (doc.directives.find((d) => d.name === 'status')?.args.state === 'done')
    for (const t of doc.directives.filter((d) => d.name === 'trace')) for (const r of t.rows) if (r.cells[2] === 'not-met') err(r.line, '@status', `state=done while ${r.cells[0]} is not-met`, 'set @status state=partial, or meet the requirement first');
  if (kind === 'status')
    for (const d of doc.directives.filter((b) => b.name === 'stages' && b.folded)) for (const r of d.rows) if (['blocked', 'incomplete'].includes(r.cells[1])) err(r.line, '@stages', `${r.cells[1]} stage "${r.cells[0]}" hidden in a folded panel`, 'move @stages to an open panel; a failed stage must be seen');
  if (kind === 'explainer')
    for (const p of doc.panels) for (const d of flat(p.blocks).filter((b) => b.name === 'graph' || b.name === 'sequence').slice(1)) err(d.line, `@${d.name}`, `a second diagram in the panel "${p.title}"`, 'give each diagram its own question panel');

  gitChecks(doc, design, ctx, err, sources);
  fileChecks(doc, design, ctx, err);
  const seen = new Set();
  return out.filter((d) => !seen.has(`${d.line}|${d.component}|${d.message}`) && seen.add(`${d.line}|${d.component}|${d.message}`)).sort((a, b) => a.line - b.line || (a.severity === b.severity ? 0 : a.severity === 'error' ? -1 : 1));
}

/** A file the draft names: relative paths resolve under --repo-root and never leave it, symlinks included. */
function localFile(root, path, anywhere) {
  if (isAbsolute(path) && anywhere) return existsSync(path) && statSync(path).isFile() ? { file: path } : { error: `${path} does not exist`, fix: 'fix path=' };
  if (!root) return { error: 'needs --repo-root', fix: `run vr with --repo-root <checkout>${anywhere ? ', or give an absolute path' : ''}` };
  const p = resolve(root, path);
  if (!existsSync(p)) return { error: `${path} does not exist under --repo-root`, fix: 'fix path= (relative to --repo-root)' };
  const real = realpathSync(p);
  if (!real.startsWith(realpathSync(root) + sep)) return { error: `${path} is outside --repo-root`, fix: 'point path= at a file inside --repo-root' };
  if (!statSync(real).isFile()) return { error: `${path} is not a file`, fix: 'point path= at a file, not a directory' };
  return { file: real };
}

/** Offset of the first JSON error: the shortest prefix that fails for a reason other than ending early (V8 does not always say). */
function jsonErrorAt(text) {
  const bad = (k) => {
    try {
      JSON.parse(text.slice(0, k));
      return false;
    } catch (e) {
      const at = /position (\d+)/.exec(e.message);
      return !/end of JSON|Unterminated/.test(e.message) && !(at && Number(at[1]) >= k);
    }
  };
  let lo = 0;
  let hi = text.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (bad(mid)) hi = mid;
    else lo = mid + 1;
  }
  return Math.max(0, lo - 1);
}

/** @json and @image content: read, measured against the budgets and attached as `block.evidence`. */
function fileChecks(doc, design, ctx, err) {
  const B = design.budgets;
  let pageBytes = 0;
  for (const d of doc.directives) {
    const comp = `@${d.name}`;
    if (d.name === 'json') {
      if (!!d.args.path === !!d.body) {
        err(d.line, comp, d.body ? 'has both path= and a fenced block' : 'has no content', 'give path= or a fenced ```json block right under the directive, not both');
        continue;
      }
      let text;
      let at = d.line;
      if (d.body) {
        text = d.body.text;
        at = d.body.line;
      } else {
        const f = localFile(ctx.repoRoot, d.args.path, false);
        if (f.error) {
          err(d.line, comp, f.error, f.fix);
          continue;
        }
        // measure before reading, so a huge file is refused without loading it
        const size = statSync(f.file).size;
        if (size > B['json-bytes']) {
          err(d.line, comp, `${size} bytes; at most ${B['json-bytes']}`, 'show the part of the value the text talks about');
          continue;
        }
        text = readFileSync(f.file, 'utf8');
      }
      const bytes = Buffer.byteLength(text);
      if (bytes > B['json-bytes']) {
        err(d.line, comp, `${bytes} bytes; at most ${B['json-bytes']}`, 'show the part of the value the text talks about');
        continue;
      }
      try {
        d.evidence = { value: JSON.parse(text) };
      } catch (e) {
        const line = at + (text.slice(0, jsonErrorAt(text)).match(/\n/g) || []).length;
        err(line, comp, `not valid JSON: ${e.message.replace(/\s+/g, ' ')}`, 'fix the JSON at this line');
      }
    }
    if (d.name === 'image' && d.args.path) {
      if (d.args.alt !== undefined && !d.args.alt.trim()) err(d.line, comp, 'alt= is empty', 'say what the image shows, for readers who cannot see it');
      const type = IMAGE_TYPES[extname(d.args.path).slice(1).toLowerCase()];
      if (!type) {
        err(d.line, comp, `${d.args.path} is not an image this page can inline`, `use one of ${Object.keys(IMAGE_TYPES).join(', ')}`);
        continue;
      }
      const f = localFile(ctx.repoRoot, d.args.path, true);
      if (f.error) {
        err(d.line, comp, f.error, f.fix);
        continue;
      }
      const size = statSync(f.file).size;
      pageBytes += size;
      if (size > B['image-bytes']) err(d.line, comp, `${size} bytes; at most ${B['image-bytes']} per image`, 'crop or compress the image (webp or a smaller png)');
      else if (pageBytes > B['page-image-bytes']) err(d.line, comp, `images reach ${pageBytes} bytes; at most ${B['page-image-bytes']} per page`, 'drop or shrink an image');
      else d.evidence = { src: `data:${type};base64,${readFileSync(f.file).toString('base64')}` };
    }
  }
}

/**
 * Resolve git evidence and attach it to the blocks (`block.evidence`) for the renderer.
 * `@changes` is checked against git only when @meta names base= or head=; otherwise its rows are a plain list.
 * Every missing prerequisite (--repo-root, base=/head=) is reported in the same run.
 */
function gitChecks(doc, design, ctx, err, sources) {
  const meta = doc.meta?.args || {};
  const at = doc.meta?.line ?? 1;
  const ranged = !!(meta.base || meta.head);
  for (const d of doc.directives) if (d.name === 'changes' && !ranged) d.evidence = { plain: true, rows: d.rows.map((r) => ({ path: r.cells[0], note: r.cells[1] })), others: [] };
  const ev = doc.directives.filter((d) => (d.name === 'changes' && ranged) || ['code', 'diff'].includes(d.name) || (d.name === 'source' && d.args.path));
  if (!ev.length) return;
  const root = ctx.repoRoot;
  let blocked = !root;
  if (!root) for (const d of ev) err(d.line, `@${d.name}`, 'needs --repo-root', 'run vr with --repo-root <git checkout>');
  if (ranged && !(meta.base && meta.head) && ev.some((d) => d.name === 'changes' || d.name === 'diff')) {
    err(at, '@meta', `${meta.base ? 'base=' : 'head='} without ${meta.base ? 'head=' : 'base='}`, 'give both base= and head=, or neither to list @changes without git');
    blocked = true;
  }
  for (const d of ev)
    if (d.name === 'diff' && !ranged) {
      err(d.line, '@diff', 'needs @meta base= and head=', 'add base=<rev> head=<rev> to @meta');
      blocked = true;
    }
  if (blocked) return;
  let head = null;
  let base = null;
  let mb = null;
  try {
    if (meta.head) head = G.resolve(root, meta.head);
    if (meta.base) base = G.resolve(root, meta.base);
    if (head && base) mb = G.mergeBase(root, base, head);
  } catch (e) {
    if (e.fatal) throw e;
    err(at, '@meta', `git cannot resolve base/head: ${e.message}`, 'use a branch, tag or sha that exists in --repo-root');
    return;
  }
  doc.git = { root, base, head, mergeBase: mb };
  let files = null;
  const readSource = (s) => {
    const path = s.args.path;
    if (head) {
      if (!G.existsAt(root, head, path)) return { error: `${path} does not exist at head ${head.slice(0, 8)}` };
      return { text: G.showFile(root, head, path), label: `${path} @ ${head.slice(0, 8)}` };
    }
    const p = resolve(root, path);
    if (!existsSync(p)) return { error: `${path} does not exist in the working tree` };
    // the draft names the path: never read outside the checkout, symlinks included
    const real = realpathSync(p);
    if (!real.startsWith(realpathSync(root) + sep)) return { error: `${path} is outside --repo-root` };
    return { text: readFileSync(real, 'utf8'), label: `${path} (working tree)` };
  };
  for (const d of ev) {
    const comp = `@${d.name}`;
    try {
      if (d.name === 'changes') {
        files ??= G.changedFiles(root, mb, head);
        const by = new Map(files.map((f) => [f.path, f]));
        const listed = new Set();
        const rows = [];
        for (const r of d.rows) {
          const f = by.get(r.cells[0]) ?? files.find((x) => x.oldPath === r.cells[0]);
          if (!f) err(r.line, comp, `${r.cells[0]} is not in the diff between base and head`, 'list only files git diff shows; check the path');
          else {
            listed.add(f.path);
            rows.push({ ...f, note: r.cells[1] });
          }
        }
        d.evidence = { rows, others: files.filter((f) => !listed.has(f.path)) };
      } else if (d.name === 'source') {
        const got = readSource(d);
        if (got.error) {
          err(d.line, comp, got.error, 'fix path= or the head revision');
          continue;
        }
        const total = got.text.split('\n').length - (got.text.endsWith('\n') ? 1 : 0);
        if (d.args.lines) {
          const [a, b] = d.args.lines.split(':').map(Number);
          if (a < 1 || b < a || b > total) {
            err(d.line, comp, `lines=${d.args.lines} is outside ${d.args.path} (${total} lines)`, `use a range inside 1:${total}`);
            continue;
          }
        }
        d.evidence = { label: got.label, text: got.text, head };
      } else if (d.name === 'code') {
        const s = sources.get(d.args.source);
        if (!s?.args.path || !s.args.lines) continue; // reported above
        const got = readSource(s);
        if (got.error) continue; // reported on the @source
        const [a, b] = s.args.lines.split(':').map(Number);
        const all = got.text.split('\n');
        if (b > all.length) continue;
        if (b - a + 1 > design.budgets['code-lines']) {
          err(d.line, comp, `${b - a + 1} lines; at most ${design.budgets['code-lines']}`, `narrow @source ${s.args.id} lines= to the lines that matter`);
          continue;
        }
        const mark = d.args.mark ? Number(d.args.mark) : null;
        if (mark && (mark < a || mark > b)) err(d.line, comp, `mark=${mark} is outside lines ${a}:${b}`, 'mark a line inside the range');
        d.evidence = { path: s.args.path, label: got.label, start: a, lines: all.slice(a - 1, b), mark };
      } else if (d.name === 'diff' && d.args.lines && d.args.path) {
        const [a, b] = d.args.lines.split(':').map(Number);
        const hunks = G.diffHunks(root, mb, head, d.args.path).filter((h) => h.newStart <= b && Math.max(h.newEnd, h.newStart) >= a);
        if (!hunks.length) err(d.line, comp, `no change in ${d.args.path}:${a}-${b} between base and head`, 'point lines= at changed lines (head numbering)');
        else d.evidence = { path: d.args.path, hunks };
      }
    } catch (e) {
      if (e.fatal) throw e;
      err(d.line, comp, `git failed: ${e.message}`, 'check --repo-root and the revisions in @meta');
    }
  }
}
