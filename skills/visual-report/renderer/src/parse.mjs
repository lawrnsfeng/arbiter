// Draft (*.vr.md) → document model. Every block keeps its 1-based source line for diagnostics.
import { Lexer } from 'marked';
import { BY_NAME } from './registry.mjs';

const DIRECTIVE = /^@([a-z][a-z0-9-]*)(?:\s+(.*))?$/;
const HEADING = /^(#{1,2})\s+(.*?)\s*(?:\{#([^}\s]*)((?:\s+[a-z]+)*)\})?\s*$/;
// `### Title {fold}` or `### Title {#id fold}`: a fold inside a panel; a plain `### ` ends it
const SUBFOLD = /^###\s+(.*?)\s*\{(?:#([^}\s]*)\s+)?fold\}\s*$/;
const H3 = /^###\s/;
const FENCE = /^\s{0,3}(`{3,}|~{3,})/;

export function splitRow(line) {
  let s = line.trim();
  if (s.startsWith('|')) s = s.slice(1);
  if (s.endsWith('|') && !s.endsWith('\\|')) s = s.slice(0, -1);
  const cells = [];
  let cur = '';
  for (let i = 0; i < s.length; i++) {
    if (s[i] === '\\' && s[i + 1] === '|') {
      cur += '|';
      i++;
    } else if (s[i] === '|') {
      cells.push(cur.trim());
      cur = '';
    } else cur += s[i];
  }
  cells.push(cur.trim());
  return cells;
}

/** `key=value key="quoted \" value"` → {args, error} */
export function parseArgs(text) {
  const args = {};
  const re = /\s*([a-z][a-z0-9-]*)=(?:"((?:[^"\\]|\\.)*)"|(\S+))/y;
  let i = 0;
  const s = text || '';
  while (i < s.length) {
    if (/^\s*$/.test(s.slice(i))) break;
    re.lastIndex = i;
    const m = re.exec(s);
    if (!m) return { args, error: `cannot read arguments at "${s.slice(i).trim().slice(0, 30)}"; write key=value or key="quoted value"` };
    if (m[1] in args) return { args, error: `argument "${m[1]}" given twice` };
    args[m[1]] = m[2] !== undefined ? m[2].replace(/\\(.)/g, '$1') : m[3];
    i = re.lastIndex;
  }
  return { args, error: null };
}

/** Line of each top-level token, from the running count of newlines in `raw`. */
function lexWithLines(text, firstLine) {
  const tokens = new Lexer({ gfm: true }).lex(text);
  let line = firstLine;
  for (const t of tokens) {
    const lead = t.raw.length - t.raw.replace(/^\n+/, '').length;
    t.line = line + lead;
    line += (t.raw.match(/\n/g) || []).length;
  }
  return tokens;
}

function graphRow(cells) {
  const c0 = cells[0] ?? '';
  if (/^group\s+/.test(c0)) return 'group';
  if (c0.includes(' > ')) return 'edge';
  return 'node';
}

function sequenceRow(cells) {
  const c0 = cells[0] ?? '';
  if (/^actor\s+/.test(c0)) return 'actor';
  if (c0 === 'phase') return 'phase';
  if (['alt', 'loop', 'opt'].includes(c0)) return 'fragment';
  if (c0 === 'else' || c0 === 'end') return c0;
  if (c0.includes(' > ')) return 'message';
  return null;
}

const aboutRow = (cells) => (['note', 'ask', 'open'].includes(cells[1]) ? cells[1] : null);
const questionRow = (cells) => (cells[0] === 'option' ? 'option' : /^[QV]\d+$/.test(cells[0] ?? '') ? 'question' : null);
const gaugeRow = (cells) => (cells[0] === 'segment' ? 'segment' : 'gauge');
const ROW_SHAPE = { graph: graphRow, sequence: sequenceRow, about: aboutRow, questions: questionRow, gauges: gaugeRow };

/** A panel's blocks with the blocks of its folds in place. */
export const flat = (blocks) => blocks.flatMap((b) => (b.type === 'fold' ? flat(b.blocks) : [b]));

/** Build the graph / sequence IR from rows (shape errors are reported by the validator). */
function buildDiagram(b) {
  const v = (x) => (x === undefined || x === '' ? undefined : x);
  if (b.name === 'graph') {
    const g = { id: b.args.id, title: b.args.title, direction: b.args.direction, nodes: [], edges: [], groups: [] };
    for (const r of b.rows) {
      const c = r.cells;
      if (r.shape === 'group') g.groups.push({ id: c[0].replace(/^group\s+/, '').trim(), label: c[1], line: r.line });
      else if (r.shape === 'edge') {
        const [from, to] = c[0].split(' > ').map((x) => x.trim());
        g.edges.push({ from, to, label: v(c[1]), style: v(c[2]), line: r.line });
      } else g.nodes.push({ id: c[0], label: v(c[1]) ?? c[0], kind: v(c[2]), group: v(c[3]), change: v(c[4]), source: v(c[5]), emph: !!v(c[6]), line: r.line });
    }
    b.graph = g;
  } else if (b.name === 'sequence') {
    const s = { id: b.args.id, title: b.args.title, actors: [], items: [] };
    for (const r of b.rows) {
      const c = r.cells;
      if (r.shape === 'actor') s.actors.push({ id: c[0].replace(/^actor\s+/, '').trim(), label: c[1], line: r.line });
      else if (r.shape === 'phase') s.items.push({ type: 'phase', label: c[1], line: r.line });
      // a guard written with its brackets keeps one pair
      else if (r.shape === 'fragment') s.items.push({ type: 'frag', op: c[0], guard: v(c[1]?.replace(/^\[(.*)\]$/, '$1').trim()), line: r.line });
      else if (r.shape === 'else') s.items.push({ type: 'else', guard: v(c[1]?.replace(/^\[(.*)\]$/, '$1').trim()), line: r.line });
      else if (r.shape === 'end') s.items.push({ type: 'end', line: r.line });
      else if (r.shape === 'message') {
        const [from, to] = c[0].split(' > ').map((x) => x.trim());
        s.items.push({ type: 'msg', from, to, label: c[1] ?? '', style: v(c[2]) ?? 'call', line: r.line });
      }
    }
    b.sequence = s;
  }
}

export function parse(text, file = 'draft.vr.md') {
  const diagnostics = [];
  const err = (line, component, message, fix) => diagnostics.push({ file, line, severity: 'error', component, message, fix });
  const lines = text.replace(/\r\n?/g, '\n').split('\n');
  const doc = { file, meta: null, title: null, conclusion: null, reasons: [], head: [], panels: [], folds: [], directives: [], proses: [], uses: {} };
  let target = doc.head;
  let panel = null;
  let folded = false; // inside a folded panel or a fold: the reader opened it, so long tables show whole
  let prose = null; // {start, lines[]}
  let fence = null;
  let firstBlock = null;

  const flushProse = () => {
    if (!prose) return;
    const body = prose.lines.join('\n');
    if (body.trim()) {
      const tokens = lexWithLines(body, prose.start).filter((t) => t.type !== 'space');
      const block = { type: 'prose', tokens, line: tokens[0]?.line ?? prose.start, folded };
      target.push(block);
      doc.proses.push(block);
      firstBlock ??= block;
    }
    prose = null;
  };

  for (let i = 0; i < lines.length; i++) {
    const n = i + 1;
    const line = lines[i];
    if (fence) {
      prose.lines.push(line);
      if (line.trim().startsWith(fence)) fence = null;
      continue;
    }
    const f = FENCE.exec(line);
    if (f) {
      if (!prose) prose = { start: n, lines: [] };
      prose.lines.push(line);
      fence = f[1][0].repeat(3);
      continue;
    }
    const sf = SUBFOLD.exec(line);
    if (sf) {
      flushProse();
      if (!panel) {
        err(n, 'fold', 'a "### … {fold}" outside a panel', 'put it under a "## " panel heading');
        continue;
      }
      const fold = { type: 'fold', title: sf[1], id: sf[2], line: n, blocks: [] };
      panel.blocks.push(fold);
      target = fold.blocks;
      folded = true;
      doc.folds.push(fold);
      continue;
    }
    if (H3.test(line) && panel && target !== panel.blocks) {
      flushProse();
      target = panel.blocks;
      folded = panel.fold;
    }
    const h = HEADING.exec(line);
    if (h) {
      flushProse();
      const id = h[3];
      const flags = (h[4] || '').trim().split(/\s+/).filter(Boolean);
      if (h[1] === '#') {
        if (doc.title) err(n, 'title', 'a second "# " title', 'use "## " for panels; a draft has one title');
        else doc.title = { text: h[2], id, line: n };
        firstBlock ??= doc.title;
        continue;
      }
      if (!doc.title) err(n, 'panel', 'a panel before the "# " title', 'put "# Title" before the first "## " panel');
      const bad = flags.filter((x) => x !== 'fold');
      if (bad.length) err(n, 'panel', `unknown panel flag "${bad[0]}"`, 'the only flag is fold, as in {#id fold}');
      panel = { id, title: h[2], fold: flags.includes('fold'), line: n, blocks: [] };
      doc.panels.push(panel);
      target = panel.blocks;
      folded = panel.fold;
      continue;
    }
    const d = DIRECTIVE.exec(line);
    if (d) {
      flushProse();
      const name = d[1];
      const { args, error } = parseArgs(d[2]);
      const block = { type: 'directive', name, args, rows: [], line: n, folded };
      if (error) err(n, `@${name}`, error, 'quote values that contain spaces: key="two words"');
      while (i + 1 < lines.length && lines[i + 1].trim().startsWith('|')) {
        i++;
        block.rows.push({ cells: splitRow(lines[i]), line: i + 1 });
      }
      // a directive with a body takes the fenced block right under it as its content
      const bf = BY_NAME[name]?.body && !block.rows.length && i + 1 < lines.length && FENCE.exec(lines[i + 1]);
      if (bf) {
        // closes on the opener's character, at least as many of it, and nothing after (CommonMark)
        const closes = new RegExp(`^\\s{0,3}\\${bf[1][0]}{${bf[1].length},}\\s*$`);
        const close = bf[1];
        const start = ++i;
        while (i + 1 < lines.length && !closes.test(lines[i + 1])) i++;
        block.body = { text: lines.slice(start + 1, i + 1).join('\n'), line: start + 2 };
        if (i + 1 >= lines.length) err(start + 1, `@${name}`, 'a fenced code block is not closed', `close it with ${close}`);
        else i++;
      }
      if (!BY_NAME[name]) {
        err(n, `@${name}`, `unknown directive "@${name}"`, 'run `vr spec` for the list of directives');
        continue;
      }
      for (const r of block.rows) r.shape = ROW_SHAPE[name] ? ROW_SHAPE[name](r.cells) : BY_NAME[name].rows?.[0]?.shape ?? null;
      buildDiagram(block);
      firstBlock ??= block;
      if (name === 'meta') doc.meta ??= block;
      target.push(block);
      doc.directives.push(block);
      doc.uses[name] = true;
      continue;
    }
    if (!prose) {
      if (!line.trim()) continue;
      prose = { start: n, lines: [] };
    }
    prose.lines.push(line);
  }
  flushProse();
  if (fence) err(lines.length, 'code', 'a fenced code block is not closed', `close it with ${fence}`);

  doc.metaFirst = firstBlock === doc.meta && !!doc.meta;
  // conclusion = first paragraph after the title in the head; an immediately following list = reasons
  if (doc.title) {
    for (const b of doc.head) {
      if (b.type !== 'prose' || b.line < doc.title.line) continue;
      const k = b.tokens.findIndex((t) => t.type === 'paragraph');
      if (k < 0) continue;
      const p = b.tokens[k];
      doc.conclusion = { text: p.text, tokens: p.tokens, line: p.line };
      const next = b.tokens[k + 1];
      const take = next?.type === 'list' ? 2 : 1;
      if (take === 2) doc.reasons = next.items.map((it, j) => ({ text: it.text, tokens: it.tokens, line: next.line + j }));
      if (take === 2) doc.reasonsLine = next.line;
      b.tokens.splice(k, take);
      break;
    }
  }
  return { doc, diagnostics };
}
