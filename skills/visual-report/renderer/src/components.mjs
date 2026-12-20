// One HTML render function per directive. Classes only; page.css owns the look.
import { esc } from './escape.mjs';
import { paintChurn } from './paint-charts.mjs';
import { changed } from './paint-graph.mjs';
import { nodeTag } from './layout-elk.mjs';

export const STATUS = { done: ['✔', 'done'], partial: ['▲', 'partial'], blocked: ['✖', 'blocked'], incomplete: ['–', 'incomplete'], running: ['◐', 'running'] };
export const TRACE = { met: ['✔', 'met', 'done'], 'at-risk': ['▲', 'at risk', 'partial'], 'not-met': ['✖', 'not met', 'blocked'], check: ['○', 'check', 'check'], 'not-measured': ['–', 'not measured', 'none'] };
export const STAGE = { ...STATUS, pending: ['○', 'pending'], skipped: ['–', 'skipped'] };
const STAGE_TONE = { pending: 'none', skipped: 'none' };
export const CHANGE = { added: ['+', 'added'], modified: ['~', 'modified'], removed: ['−', 'removed'], renamed: ['→', 'renamed'] };
const CALLOUT = { note: 'ℹ', warning: '▲', question: '?' };

export const chip = (glyph, word, tone) => `<span class="st st-${tone}"><span class="g" aria-hidden="true">${glyph}</span> ${esc(word)}</span>`;
export const statusChip = (s) => chip(STATUS[s][0], STATUS[s][1], s);
const traceChip = (s) => chip(TRACE[s][0], TRACE[s][1], TRACE[s][2]);
const stageChip = (s) => chip(STAGE[s][0], STAGE[s][1], STAGE_TONE[s] ?? s);

function needs(d, R) {
  const order = { fix: 0, check: 1, decide: 2 };
  const rows = [...d.rows].sort((a, b) => order[a.cells[0]] - order[b.cells[0]]);
  const items = rows.map((r, i) => {
    const [type, what, why, anchor] = r.cells;
    const box = type === 'check' ? `<input type="checkbox" id="need-${i}" aria-label="done: ${esc(what)}">` : `<span class="num" aria-hidden="true">${i + 1}</span>`;
    const link = anchor && /^#[\w-]+$/.test(anchor) ? ` <a class="more" href="${esc(anchor)}">details</a>` : '';
    return `<li class="need need-${type}">${box}<div><span class="kind">${esc(type)}</span> <b class="what">${R.md.inline(what)}</b><p class="why">${R.md.inline(why)}${link}</p></div></li>`;
  });
  return `<section class="needs" aria-labelledby="needs-h"><h2 id="needs-h">Needs you</h2><ol>${items.join('')}</ol></section>`;
}

const stats = (d, R) =>
  `<div class="stats">${d.rows
    .map((r) => r.cells)
    .map(([label, value, note, state]) => `<div class="stat${state ? ` stat-${state}` : ''}"><div class="v">${R.md.inline(value)}</div><div class="l">${R.md.inline(label)}</div>${note ? `<div class="n">${R.md.inline(note)}</div>` : ''}${state ? statusChip(state) : ''}</div>`)
    .join('')}</div>`;

const facts = (d, R) => `<dl class="facts">${d.rows.map((r) => `<div><dt>${R.md.inline(r.cells[0])}</dt><dd>${R.md.inline(r.cells[1])}</dd></div>`).join('')}</dl>`;

const callout = (d, R) =>
  `<aside class="callout c-${d.args.level}"><p class="ct"><span class="g" aria-hidden="true">${CALLOUT[d.args.level]}</span> ${esc(d.args.title || d.args.level[0].toUpperCase() + d.args.level.slice(1))}</p>${d.rows.map((r) => `<p>${R.md.inline(r.cells[0])}</p>`).join('')}</aside>`;

export const steps = (d, R) =>
  `<ol class="steps"${d.args.diagram ? ` data-diagram="${esc(d.args.diagram)}"` : ''}${d.args.id ? ` id="${esc(d.args.id)}"` : ''}>${d.rows
    .map((r) => `<li${r.cells[2] ? ` data-node="${esc(r.cells[2])}" tabindex="0"` : ''}><b>${R.md.inline(r.cells[0])}</b><p>${R.md.inline(r.cells[1])}</p></li>`)
    .join('')}</ol>`;

function changes(d, R) {
  const ev = d.evidence;
  if (!ev) return '';
  const cap = R.design.budgets['changes-rows'];
  const all = [...ev.rows, ...ev.others];
  const max = Math.max(1, ...all.map((f) => f.add + f.del));
  const row = (f) => {
    // a plain @changes row (no git range) has no kind or churn
    if (!f.kind) return `<li class="chg"><code class="p">${esc(f.path)}</code><span class="note">${R.md.inline(f.note)}</span></li>`;
    const [g, w] = CHANGE[f.kind];
    const path = f.oldPath ? `${esc(f.oldPath)} → ${esc(f.path)}` : esc(f.path);
    const churn = f.binary ? '<span class="churn-t">binary</span>' : `${paintChurn(f.add, f.del, max)}<span class="churn-t">+${f.add} −${f.del}</span>`;
    return `<li class="chg chg-${f.kind}"><span class="k"><span class="g" aria-hidden="true">${g}</span> ${w}</span><code class="p">${path}</code><span class="ch">${churn}</span>${f.note !== undefined ? `<span class="note">${R.md.inline(f.note)}</span>` : ''}</li>`;
  };
  const grouped = (files) => {
    const dirs = new Map();
    for (const f of files) {
      const dir = f.path.includes('/') ? f.path.slice(0, f.path.lastIndexOf('/') + 1) : './';
      if (!dirs.has(dir)) dirs.set(dir, []);
      dirs.get(dir).push(f);
    }
    return [...dirs].map(([dir, fs]) => `<li class="dir"><span class="dn">${esc(dir)}</span><ul>${fs.map(row).join('')}</ul></li>`).join('');
  };
  const shown = ev.rows.slice(0, cap);
  const folded = ev.rows.slice(cap);
  let html = `<ul class="changes">${grouped(shown)}</ul>`;
  if (folded.length) html += `<details class="more"><summary>${folded.length} more listed files</summary><ul class="changes">${grouped(folded)}</ul></details>`;
  if (ev.others.length) html += `<details class="more"><summary>Other changed files: ${ev.others.length}</summary><ul class="changes">${grouped(ev.others)}</ul></details>`;
  return html;
}

function table(head, rows, R, cls) {
  const cap = R.design.budgets['table-rows'];
  const t = (rs) => `<div class="scroll" tabindex="0"><table class="${cls}"><thead><tr>${head.map((h) => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rs.join('')}</tbody></table></div>`;
  if (rows.length <= cap) return t(rows);
  return `${t(rows.slice(0, cap))}<details class="more"><summary>${rows.length - cap} more rows</summary>${t(rows.slice(cap))}</details>`;
}

const trace = (d, R) =>
  table(
    ['ID', 'Requirement', 'Status', 'Code', 'Test'],
    d.rows.map((r) => r.cells).map(([id, req, st, code, tst]) => `<tr class="tr-${st}"><td><code>${esc(id)}</code></td><td>${R.md.inline(req)}</td><td>${traceChip(st)}</td><td>${R.md.inline(code)}</td><td>${R.md.inline(tst)}</td></tr>`),
    R,
    'trace',
  );

const compare = (d, R) => {
  const cols = d.args.columns.split(',').map((s) => s.trim());
  return table(['', ...cols], d.rows.map((r) => `<tr><th scope="row">${R.md.inline(r.cells[0])}</th>${r.cells.slice(1).map((c) => `<td>${R.md.cell(c)}</td>`).join('')}</tr>`), R, 'compare');
};

const STRENGTH_TONE = { primary: 'done', secondary: 'optional', vendor: 'partial', inference: 'check' };
const strengthChip = (s) => (s ? `<span class="strength s-${STRENGTH_TONE[s]}">${esc(s)}</span>` : '');

const claims = (d, R) =>
  `<ol class="claims">${d.rows
    .map((r) => {
      const ids = r.cells[1].split(',').map((s) => s.trim()).filter(Boolean);
      const cites = ids.map((id) => `<a class="cite" href="#src-${esc(id)}" aria-label="source ${R.ctx.cite(id)}">[${R.ctx.cite(id)}]</a>`).join('');
      return `<li><span class="claim">${R.md.inline(r.cells[0])}</span> ${cites} ${strengthChip(r.cells[2])}</li>`;
    })
    .join('')}</ol>`;

const options = (d, R) => {
  const rows = [...d.rows].sort((a, b) => Number(!!b.cells[2]) - Number(!!a.cells[2]));
  return `<ol class="options">${rows
    .map((r) => `<li${r.cells[2] ? ' class="rec"' : ''}><b>${R.md.inline(r.cells[0])}</b>${r.cells[2] ? ' <span class="recommended">Recommended</span>' : ''}<p>${R.md.inline(r.cells[1])}</p></li>`)
    .join('')}</ol><p class="noreply"><b>If you don't reply:</b> ${R.md.inline(d.args.noreply)}</p>`;
};

function code(d) {
  const ev = d.evidence;
  if (!ev) return '';
  const body = ev.lines
    .map((l, i) => {
      const n = ev.start + i;
      const line = `<span class="ln" aria-hidden="true">${n}</span>${esc(l)}`;
      return n === ev.mark ? `<mark>${line}</mark>` : line;
    })
    .join('\n');
  return `<figure class="excerpt"><figcaption><code>${esc(ev.label)}</code> lines ${ev.start}–${ev.start + ev.lines.length - 1}</figcaption><div class="codeblock"><pre><code${d.args.language ? ` data-lang="${esc(d.args.language)}"` : ''}>${body}</code></pre></div></figure>`;
}

function diff(d) {
  const ev = d.evidence;
  if (!ev) return '';
  const cls = { '+': 'add', '-': 'del', ' ': 'ctx' };
  const sign = { '+': '+', '-': '−', ' ': ' ' };
  const body = ev.hunks
    .map(
      (h) =>
        `<span class="hunk">@@ line ${h.newStart} @@</span>\n` +
        h.lines.map((l) => `<span class="${cls[l.t]}"><span class="ln" aria-hidden="true">${l.new ?? ''}</span><span class="sg">${sign[l.t]}</span>${esc(l.text)}</span>`).join('\n'),
    )
    .join('\n');
  return `<figure class="excerpt diff"><figcaption><code>${esc(ev.path)}</code> base → head</figcaption><div class="codeblock"><pre><code>${body}</code></pre></div></figure>`;
}

const stages = (d, R) =>
  `<ol class="stages">${d.rows
    .map((r) => `<li class="stage-${r.cells[1]}">${stageChip(r.cells[1])}<b>${R.md.inline(r.cells[0])}</b>${r.cells[2] ? `<span class="detail">${R.md.inline(r.cells[2])}</span>` : ''}${r.cells[3] ? `<span class="elapsed">${esc(r.cells[3])}</span>` : ''}</li>`)
    .join('')}</ol>`;

/**
 * The panel beside a @graph: a change list when the graph has change marks, then one entry per component
 * (tag, name, path, links both ways, @about notes, answered and open questions, an Ask button).
 * Without JS every entry shows; page.js shows the selected one.
 */
function inspector(d, R) {
  const g = d.graph;
  const gid = esc(g.id);
  const name = Object.fromEntries(g.nodes.map((n) => [n.id, n.label || n.id]));
  const link = (id) => `<a href="#${gid}-${esc(id)}" data-select="${esc(id)}">${esc(name[id])}</a>`;
  const rows = (id, shape) => g.about.filter((r) => r.shape === shape && r.cells[0] === id).map((r) => r.cells);
  const ends = (es, end) => es.map((e) => `${link(e[end])}${e.label ? ` <span class="elab">(${esc(e.label)})</span>` : ''}`).join(', ');
  const marked = changed(g);
  const ledger = marked.length
    ? `<ol class="ledger" aria-label="Changes in this diagram">${marked
        .map((n, i) => {
          const note = rows(n.id, 'note')[0];
          return `<li class="ch-${n.change}"><span class="num">${i + 1}</span><span class="k"><span class="g" aria-hidden="true">${CHANGE[n.change][0]}</span> ${CHANGE[n.change][1]}</span> ${link(n.id)}${note ? `<span class="lnote">${R.md.inline(note[2])}</span>` : ''}</li>`;
        })
        .join('')}</ol>`
    : '';
  const entry = (n) => {
    const out = g.edges.filter((e) => e.from === n.id);
    const inc = g.edges.filter((e) => e.to === n.id);
    const asks = rows(n.id, 'ask');
    const open = rows(n.id, 'open');
    const tag = nodeTag(n);
    return [
      `<li class="comp" data-node="${esc(n.id)}"><h3>${tag ? `<span class="ktag">${esc(tag)}</span>` : ''}${esc(name[n.id])}</h3>`,
      n.sub || n.source ? `<p class="sub">${n.sub ? `<code>${esc(n.sub)}</code>` : ''}${n.source ? ` <a class="cite" href="#src-${esc(n.source)}">[${R.ctx.cite(n.source)}]</a>` : ''}</p>` : '',
      out.length ? `<p class="links"><b>Sends to</b> ${ends(out, 'to')}</p>` : '',
      inc.length ? `<p class="links"><b>Receives from</b> ${ends(inc, 'from')}</p>` : '',
      out.length || inc.length ? '' : '<p class="links">No links.</p>',
      ...rows(n.id, 'note').map((c) => `<p class="note">${R.md.inline(c[2])}</p>`),
      asks.length ? `<dl class="qa">${asks.map((c) => `<dt>${R.md.inline(c[2])}</dt><dd>${R.md.inline(c[3])}</dd>`).join('')}</dl>` : '',
      open.length ? `<ul class="open">${open.map((c) => `<li><span class="g" aria-hidden="true">?</span> ${R.md.inline(c[2])} <em>open question</em></li>`).join('')}</ul>` : '',
      '<button type="button" class="ask" data-ask>Ask about this</button></li>',
    ].join('');
  };
  return `<aside class="inspector" aria-label="Components of ${esc(g.title || g.id)}"><p class="insp-status js-only" aria-live="polite">Select a component to see its links${g.about.length ? ', notes and questions' : ''}.</p>${ledger}<ol class="comp-dir">${g.nodes.map(entry).join('')}</ol></aside>`;
}
const PANEL_BESIDE_MAX = 720;

/** Diagrams: d.svg and d.twinLines are prepared by page.mjs (layout is async). */
export function figure(d, R) {
  const id = d.args.id;
  const title = d.args.title || id;
  let caption = '';
  if (d.name === 'bars') {
    const o = d.args.origin;
    caption = `<p class="origin">Origin: ${o.startsWith('source:') ? `source <a class="cite" href="#src-${esc(o.slice(7))}">[${R.ctx.cite(o.slice(7))}]</a>` : esc(o)}</p>`;
  }
  const scroll = `<div class="scroll" tabindex="0" role="region" aria-label="${esc(title)}">${d.svg}</div>`;
  // beside the graph only when both fit the 1100px column; a wider graph keeps the full width and the panel goes under it
  const wide = Number(/width="(\d+)"/.exec(d.svg)?.[1] ?? 0) > PANEL_BESIDE_MAX;
  const body = d.graph ? `<div class="fig-body${wide ? ' stacked' : ''}">${scroll}${inspector(d, R)}</div>` : scroll;
  return `<figure class="diagram fig-${d.name}" id="fig-${esc(id)}"><figcaption>${esc(title)}</figcaption>${body}${caption}<details class="twin"><summary>Text version</summary><ul>${d.twinLines.map((l) => `<li>${esc(l)}</li>`).join('')}</ul></details></figure>`;
}

export const RENDER = { needs, stats, facts, callout, steps, changes, trace, compare, claims, options, code, diff, stages, graph: figure, sequence: figure, bars: figure, source: () => '', meta: () => '', status: () => '', about: () => '' };
