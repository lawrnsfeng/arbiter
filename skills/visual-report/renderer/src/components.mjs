// One HTML render function per directive. Classes only; page.css owns the look.
import { UML } from './uml/plugins.mjs';
import { esc } from './escape.mjs';
import { paintChurn, paintSpark, sparkValues } from './paint-charts.mjs';
import { changed } from './paint-graph.mjs';
import { nodeTag } from './layout-elk.mjs';
import { needsOrder } from './registry.mjs';
import { tableBox } from './md.mjs';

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

// one numbering for every item; a check also gets a box to tick
function needs(d, R) {
  const order = needsOrder(R.kind);
  const rows = [...d.rows].sort((a, b) => order[a.cells[0]] - order[b.cells[0]]);
  const items = rows.map((r, i) => {
    const [type, what, why, anchor] = r.cells;
    // the label around the box is the 24×24 px hit area (WCAG 2.5.8)
    const box = type === 'check' ? `<label class="tick"><input type="checkbox" id="need-${i}" aria-label="done: ${esc(what)}"></label> ` : '';
    const link = anchor && /^#[\w-]+$/.test(anchor) ? ` <a class="more" href="#${esc(R.ctx.anchor(anchor.slice(1)))}">details</a>` : '';
    return `<li class="need need-${type}"><span class="num" aria-hidden="true">${i + 1}</span><div>${box}<span class="kind">${esc(type)}</span> <b class="what">${R.md.inline(what)}</b><p class="why">${R.md.inline(why)}${link}</p></div></li>`;
  });
  return `<section class="needs" aria-labelledby="needs-h"><h2 id="needs-h">Needs you</h2><ol>${items.join('')}</ol></section>`;
}

const optionList = (opts, R, word) =>
  `<ol class="options">${[...opts]
    .sort((a, b) => Number(!!b[2]) - Number(!!a[2]))
    .map(([label, then, rec]) => `<li${rec ? ' class="rec"' : ''}><b>${R.md.inline(label)}</b>${rec ? ` <span class="recommended">${word}</span>` : ''}<p>${R.md.inline(then)}</p></li>`)
    .join('')}</ol>`;

/** Question rows with the option rows under each; a V item's marked option is what the owner model decided. */
export function groupQuestions(rows) {
  const qs = [];
  for (const r of rows) {
    if (r.shape === 'question') qs.push({ id: r.cells[0], text: r.cells[1], axis: r.cells[2], why: r.cells[3], options: [] });
    else if (r.shape === 'option' && qs.length) qs.at(-1).options.push(r.cells.slice(1));
  }
  return qs;
}

const questions = (d, R) =>
  `<ol class="questions">${groupQuestions(d.rows)
    .map(
      (q) =>
        `<li class="q" id="${esc(q.id.toLowerCase())}"><p class="qh"><span class="qid">${esc(q.id)}</span> <b>${R.md.inline(q.text)}</b></p><p class="qmeta">${q.axis !== 'none' ? `<span class="axis">axis: ${esc(q.axis)}</span> · ` : ''}${R.md.inline(q.why)}</p>${optionList(q.options, R, q.id[0] === 'V' ? 'Decided' : 'Recommended')}</li>`,
    )
    .join('')}</ol>`;

export const EXAMPLE = { approved: ['✔', 'approved', 'done'], unconfirmed: ['○', 'unconfirmed', 'check'] };
const examples = (d, R) =>
  `<ol class="examples">${d.rows
    .map((r) => r.cells)
    .map(([id, given, when, then, st]) => {
      const parts = when ? [['Given', given], ['When', when], ['Then', then]] : [['Input', given], ['Outcome', then]];
      return `<li class="ex" id="${esc(id.toLowerCase())}"><p class="qh"><span class="qid">${esc(id)}</span> ${chip(...EXAMPLE[st])}</p><dl class="gwt">${parts.map(([k, v]) => `<div><dt>${k}</dt><dd>${R.md.inline(v)}</dd></div>`).join('')}</dl></li>`;
    })
    .join('')}</ol>`;

/** A JSON value as nested <details>: native, keyboard-operable, no script; the top level starts open. */
function jsonNode(key, v, top) {
  const k = key === null ? '' : typeof key === 'number' ? `<span class="ji">${key}</span> ` : `<span class="jk">${esc(JSON.stringify(key))}</span>: `;
  if (v === null || typeof v !== 'object') return `<li>${k}<span class="jv j-${v === null ? 'null' : typeof v}">${esc(JSON.stringify(v))}</span></li>`;
  const arr = Array.isArray(v);
  const entries = arr ? v.map((x, i) => [i, x]) : Object.entries(v);
  if (!entries.length) return `<li>${k}<span class="jv">${arr ? '[]' : '{}'}</span></li>`;
  const n = entries.length;
  const sum = arr ? `[ ${n} item${n === 1 ? '' : 's'} ]` : `{ ${n} key${n === 1 ? '' : 's'} }`;
  return `<li><details${top ? ' open' : ''}><summary>${k}<span class="jt">${sum}</span></summary><ul>${entries.map(([ck, cv]) => jsonNode(ck, cv, false)).join('')}</ul></details></li>`;
}
const json = (d) =>
  d.evidence ? `<figure class="json"><figcaption>${esc(d.args.title)}${d.args.path ? ` <code>${esc(d.args.path)}</code>` : ''}</figcaption><ul class="jtree">${jsonNode(null, d.evidence.value, true)}</ul></figure>` : '';

const image = (d, R) =>
  d.evidence ? `<figure class="image"><img src="${d.evidence.src}" alt="${esc(d.args.alt)}" loading="lazy">${d.args.caption ? `<figcaption>${R.md.inline(d.args.caption)}</figcaption>` : ''}</figure>` : '';

/** ↑ / ↓ / → from the sign of a change cell's leading number; none when it has no number. Direction only, never good or bad. */
export const changeArrow = (c) => {
  const m = /^\s*([+−-])?\s*(\d+(?:[.,]\d+)?)/.exec(c);
  if (!m) return '';
  return Number(m[2].replace(',', '.')) === 0 ? '→' : m[1] === '+' ? '↑' : m[1] ? '↓' : '';
};

const stats = (d, R) =>
  `<div class="stats">${d.rows
    .map((r) => r.cells)
    .map(([label, value, note, state, change, trend]) => {
      const arrow = change ? changeArrow(change) : '';
      return [
        `<div class="stat${state ? ` stat-${state}` : ''}"><div class="v">${R.md.inline(value)}</div>`,
        trend ? paintSpark(sparkValues(trend)) : '',
        `<div class="l">${R.md.inline(label)}</div>`,
        change ? `<div class="d">${arrow ? `<span class="arrow" aria-hidden="true">${arrow}</span> ` : ''}${R.md.inline(change)}</div>` : '',
        note ? `<div class="n">${R.md.inline(note)}</div>` : '',
        state ? statusChip(state) : '',
        '</div>',
      ].join('');
    })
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
    if (!f.kind) return `<li class="chg chg-plain"><code class="p">${esc(f.path)}</code><span class="note">${R.md.inline(f.note)}</span></li>`;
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
  const t = (rs, sort) => tableBox(`<table class="${cls}"><thead><tr>${head.map((h) => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rs.join('')}</tbody></table>`, sort);
  if (rows.length <= cap) return t(rows);
  return `${t(rows.slice(0, cap), true)}<details class="more"><summary>${rows.length - cap} more rows</summary>${t(rows.slice(cap))}</details>`;
}

const trace = (d, R) =>
  table(
    ['ID', 'Requirement', 'Status', 'Code', 'Test'],
    // data-label names each cell when a phone stacks the row into a card
    d.rows
      .map((r) => r.cells)
      .map(
        ([id, req, st, code, tst]) =>
          `<tr class="tr-${st}"><td data-label="ID"><code>${esc(id)}</code></td><td data-label="Requirement">${R.md.inline(req)}</td><td data-label="Status">${traceChip(st)}</td><td data-label="Code"${code ? '' : ' class="empty"'}>${R.md.inline(code)}</td><td data-label="Test"${tst ? '' : ' class="empty"'}>${R.md.inline(tst)}</td></tr>`,
      ),
    R,
    'trace cards',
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

const options = (d, R) => `${optionList(d.rows.map((r) => r.cells), R, 'Recommended')}<p class="noreply"><b>If you don't reply:</b> ${R.md.inline(d.args.noreply)}</p>`;

function code(d) {
  const ev = d.evidence;
  if (!ev) return '';
  const body = ev.lines
    .map((l, i) => {
      const n = ev.start + i;
      const line = `<span class="ln" aria-hidden="true">${n}</span>${esc(l)}`;
      // one block per line, so a wrapped line hangs past its number on a phone
      return n === ev.mark ? `<mark class="cl">${line}</mark>` : `<span class="cl">${line}</span>`;
    })
    .join('');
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
        `<span class="cl hunk">@@ line ${h.newStart} @@</span>` +
        h.lines.map((l) => `<span class="cl ${cls[l.t]}"><span class="ln" aria-hidden="true">${l.new ?? ''}</span><span class="sg">${sign[l.t]}</span>${esc(l.text)}</span>`).join(''),
    )
    .join('');
  return `<figure class="excerpt diff"><figcaption><code>${esc(ev.path)}</code> base → head</figcaption><div class="codeblock"><pre><code>${body}</code></pre></div></figure>`;
}

export const GAUGE = { ok: ['✔', 'ok', 'done'], high: ['▲', 'high', 'partial'], critical: ['✖', 'critical', 'blocked'] };
/** ok / high / critical from the thresholds (higher is worse); null when the gauge has none. */
export const gaugeState = (v, warn, crit) => (crit && v >= +crit ? 'critical' : warn && v >= +warn ? 'high' : warn || crit ? 'ok' : null);
/** A gauge's rows: each gauge row with the segment rows under it. */
export const groupGauges = (rows) => {
  const out = [];
  for (const r of rows) {
    if (r.shape === 'segment') out.at(-1)?.segs.push(r.cells.slice(1));
    else out.push({ cells: r.cells, segs: [] });
  }
  return out;
};
const amount = (v, unit) => `${v}${unit ? (unit === '%' ? '%' : ` ${unit}`) : ''}`;
export const gaugeText = ([, v, max, unit]) => (unit === '%' && +max === 100 ? amount(v, unit) : `${v} of ${amount(max, unit)}`);

/** Bullet graphs: grey bands split at the thresholds, the value bar (or stacked segments) on them; every number is also text. */
function gauges(d, R) {
  const items = groupGauges(d.rows).map(({ cells, segs }) => {
    const [label, value, max, unit, warn, crit, note] = cells;
    const pct = (x) => Math.max(0, Math.min(100, (100 * Number(x)) / Number(max))).toFixed(2);
    const state = gaugeState(Number(value), warn, crit);
    let x = 0;
    const bars = segs.length
      ? segs.map(([, v], i) => {
          const w = Number(pct(v));
          const r = `<rect class="seg seg-${(i % 5) + 1}" x="${x.toFixed(2)}" y="0" width="${w.toFixed(2)}" height="12"/>`;
          x += w;
          return r;
        })
      : [`<rect class="val" x="0" y="3.5" width="${pct(value)}" height="5"/>`];
    // up to three bands of one grey, darker past each threshold (Few's bullet graph): the ranges never rest on hue
    const cuts = [0, ...[warn, crit].filter(Boolean).map(pct), 100].map(Number);
    const bands = cuts.slice(1).map((c, i) => `<rect class="band band-${i + 1}" x="${cuts[i].toFixed(2)}" y="0" width="${(c - cuts[i]).toFixed(2)}" height="12"/>`);
    const svg = `<svg class="gbar" viewBox="0 0 100 12" preserveAspectRatio="none" aria-hidden="true" focusable="false">${bands.join('')}${bars.join('')}<rect class="track" x="0" y="0" width="100" height="12"/></svg>`;
    const marks = [warn && `high from ${amount(warn, unit)}`, crit && `critical from ${amount(crit, unit)}`].filter(Boolean).join(' · ');
    const sub = [note && R.md.inline(note), marks && esc(marks)].filter(Boolean).join(' · ');
    const legend = segs.length ? `<ul class="glegend">${segs.map(([n, v], i) => `<li><i class="sw seg-${(i % 5) + 1}" aria-hidden="true"></i>${R.md.inline(n)} ${esc(amount(v, unit))}</li>`).join('')}</ul>` : '';
    return `<li class="gauge"><span class="gl">${R.md.inline(label)}</span>${svg}<span class="gv">${esc(gaugeText(cells))}${state ? ` ${chip(...GAUGE[state])}` : ''}</span>${sub || legend ? `<div class="gs">${legend}${sub ? `<p>${sub}</p>` : ''}</div>` : ''}</li>`;
  });
  return `<figure class="gauges">${d.args.title ? `<figcaption>${esc(d.args.title)}</figcaption>` : ''}<ul>${items.join('')}</ul></figure>`;
}

export const LOG = { info: ['ℹ', 'info', 'optional'], done: ['✔', 'done', 'done'], warn: ['▲', 'warn', 'partial'], fail: ['✖', 'fail', 'blocked'] };
// the whole log shows: it is bounded by log-rows and belongs in a fold
const LOG_FIRST = { fail: 0, warn: 1 };
const log = (d, R) =>
  tableBox(
    `<table class="log cards"><thead><tr><th>Time</th><th>Level</th><th>Subject</th><th>What happened</th></tr></thead><tbody>${d.rows
      .map((r) => r.cells)
      // failures first, then warnings, then the rest; each group keeps the draft's order (newest first)
      .sort((a, b) => (LOG_FIRST[a[1]] ?? 2) - (LOG_FIRST[b[1]] ?? 2))
      .map(([t, lv, s, text]) => `<tr class="lv-${lv}"><td data-label="Time"><code>${esc(t)}</code></td><td data-label="Level">${chip(...LOG[lv])}</td><td data-label="Subject"${s ? '' : ' class="empty"'}>${R.md.inline(s)}</td><td data-label="What">${R.md.inline(text)}</td></tr>`)
      .join('')}</tbody></table>`,
  );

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
  if (d.name === 'bars' || d.name === 'line') {
    const o = d.args.origin;
    const notes = d.name === 'line' ? d.rows.map((r) => r.cells).filter((c) => c[3]) : [];
    caption = `${notes.length ? `<ol class="chart-notes">${notes.map((c) => `<li><b>${esc(c[0])}</b> ${esc(c[3])}</li>`).join('')}</ol>` : ''}<p class="origin">Origin: ${o.startsWith('source:') ? `source <a class="cite" href="#src-${esc(o.slice(7))}">[${R.ctx.cite(o.slice(7))}]</a>` : esc(o)}</p>`;
  }
  const scroll = `<div class="scroll" tabindex="0" role="region" aria-label="${esc(title)}">${d.svg}</div>`;
  // beside the graph only when both fit the 1100px column; a wider graph keeps the full width and the panel goes under it
  const wide = Number(/width="(\d+)"/.exec(d.svg)?.[1] ?? 0) > PANEL_BESIDE_MAX;
  const body = d.graph
    ? `<div class="fig-body${wide ? ' stacked' : ''}">${scroll}${inspector(d, R)}</div>`
    : d.uml
      ? `${scroll}<p class="insp-status js-only" aria-live="polite">${esc(UML[d.name].hint ?? 'Select an element to see what it links to.')}</p>`
      : scroll;
  return `<figure class="diagram fig-${d.name}" id="fig-${esc(id)}"><figcaption>${esc(title)}</figcaption>${body}${caption}<details class="twin"><summary>Text version</summary><ul>${d.twinLines.map((l) => `<li>${esc(l)}</li>`).join('')}</ul></details></figure>`;
}

export const RENDER = { ...Object.fromEntries(Object.keys(UML).map((n) => [n, figure])), needs, stats, facts, callout, steps, changes, trace, compare, claims, options, questions, examples, json, image, code, diff, stages, gauges, log, graph: figure, bars: figure, line: figure, source: () => '', meta: () => '', status: () => '', about: () => '' };
