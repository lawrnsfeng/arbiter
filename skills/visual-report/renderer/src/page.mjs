// Assembles one offline HTML page: inlined CSS/JS under a hash-pinned CSP, no external requests.
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { esc, safeUrl } from './escape.mjs';
import { cssVars } from './tokens.mjs';
import { fontFaces } from './fonts.mjs';
import { makeMd } from './md.mjs';
import { RENDER, figure, steps as renderSteps, statusChip, STATUS, TRACE, CHANGE } from './components.mjs';
import { layoutGraph } from './layout-elk.mjs';
import { paintGraph, twin } from './paint-graph.mjs';
import { paintBars, paintLine, lineSummary } from './paint-charts.mjs';
import { UNVERIFIED } from './registry.mjs';
import { UML } from './uml/plugins.mjs';
import { readdirSync } from 'node:fs';

const asset = (name) => readFileSync(new URL(`../assets/${name}`, import.meta.url), 'utf8');
const sha = (s) => createHash('sha256').update(s, 'utf8').digest('base64');
// every UML stylesheet, common first
const UML_CSS = readdirSync(new URL('../assets/uml/', import.meta.url)).filter((f) => f.endsWith('.css')).sort((a, b) => (a === 'common.css' ? -1 : b === 'common.css' ? 1 : a.localeCompare(b))).map((f) => asset(`uml/${f}`)).join('\n');
// a diagram wider than this reads too small beside its steps, so the steps go below it
const TOUR_MAX = 640;
export const slug = (s) => String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'panel';

/** Citation numbers in order of first use; shared by page and twin. */
export function citer() {
  const order = [];
  const cite = (id) => {
    let i = order.indexOf(id);
    if (i < 0) i = order.push(id) - 1;
    return i + 1;
  };
  return { order, cite };
}

/**
 * Layout and paint every diagram once; attaches d.svg and d.twinLines, and to graphs their @about rows and node paths.
 * Layout warnings (a lost direction=, a graph over the width limit) land in doc.layoutDiagnostics as validate-shaped warnings.
 */
export async function prepareDiagrams(doc, design) {
  doc.layoutDiagnostics = [];
  const sources = new Map(doc.directives.filter((d) => d.name === 'source').map((d) => [d.args.id, d]));
  const about = doc.directives.filter((d) => d.name === 'about');
  for (const d of doc.directives) {
    if (d.graph) {
      for (const n of d.graph.nodes) n.sub = sources.get(n.source)?.args.path;
      d.graph.about = about.filter((a) => a.args.diagram === d.args.id).flatMap((a) => a.rows);
      const layout = await layoutGraph(d.graph, design);
      for (const w of layout.warnings) doc.layoutDiagnostics.push({ file: doc.file, line: d.line, severity: 'warning', component: '@graph', ...w });
      d.svg = paintGraph(layout, d.graph, design);
      d.twinLines = twin(d.graph);
    } else if (d.uml) {
      d.svg = (await UML[d.name].render(d.uml, design)).svg;
      d.twinLines = UML[d.name].twin(d.uml);
    } else if (d.name === 'bars' || d.name === 'line') {
      const series = (d.args.series || '').split(',').map((s) => s.trim()).filter(Boolean);
      const rows = d.rows.map(({ cells: [label, v1, v2, note] }) => ({ label, x: label, values: [v1, v2].filter((c) => c !== undefined && c !== '').map(Number), note }));
      const spec = { id: d.args.id, title: d.args.title, rows, series, unit: d.args.unit, origin: d.args.origin };
      if (d.name === 'bars') {
        d.svg = paintBars(spec, design);
        d.twinLines = rows.map((r) => `${r.label}: ${r.values.map((v, i) => `${series[i] ? `${series[i]} ` : ''}${v}${d.args.unit ? ` ${d.args.unit}` : ''}`).join(', ')}${r.note ? ` (${r.note})` : ''}`);
      } else {
        d.svg = paintLine(spec, design);
        d.twinLines = [...lineSummary(rows, series, d.args.unit), ...rows.filter((r) => r.note).map((r, k) => `Note ${k + 1} at ${r.x}: ${r.note}`)];
      }
      d.twinLines.push(`Origin: ${d.args.origin}`);
    }
  }
}

function blocks(list, R) {
  const out = [];
  const diagrams = new Set(list.filter((b) => b.type === 'directive' && (b.graph || b.uml)).map((b) => b.args.id));
  const paired = new Map(list.filter((b) => b.name === 'steps' && diagrams.has(b.args.diagram)).map((b) => [b.args.diagram, b]));
  for (const b of list) {
    if (b.type === 'prose') {
      if (b.tokens.length) out.push(R.md.block(b.tokens, b.folded));
      continue;
    }
    if (b.type === 'fold') {
      out.push(`<details class="subfold"${b.id ? ` id="${esc(b.id)}"` : ''}><summary><h3>${R.md.inline(b.title)}</h3></summary><div class="pbody">${blocks(b.blocks, R)}</div></details>`);
      continue;
    }
    if (b.name === 'steps' && paired.get(b.args.diagram) === b) continue;
    if ((b.graph || b.uml) && paired.has(b.args.id)) {
      const wide = Number(/width="(\d+)"/.exec(b.svg)?.[1] ?? 0) > TOUR_MAX;
      out.push(`<div class="tour${wide ? ' stacked' : ''}"><div class="tour-fig">${figure(b, R)}</div><div class="tour-steps">${renderSteps(paired.get(b.args.id), R)}</div></div>`);
      continue;
    }
    out.push(RENDER[b.name](b, R));
  }
  return out.join('\n');
}

const LEGEND = () => {
  const s = Object.entries(STATUS).map(([k, [g, w]]) => `<li>${statusChip(k)}</li>`).join('');
  const t = Object.values(TRACE).map(([g, w, tone]) => `<li><span class="st st-${tone}"><span class="g" aria-hidden="true">${g}</span> ${w}</span></li>`).join('');
  const c = Object.entries(CHANGE).map(([k, [g, w]]) => `<li class="chg-${k}"><span class="k"><span class="g" aria-hidden="true">${g}</span> ${w}</span></li>`).join('');
  return `<details class="legend-fold"><summary>How to read this</summary><p>Status is always a glyph and a word; colour only repeats it.</p><h3>Work status</h3><ul class="legend">${s}</ul><h3>Requirement status</h3><ul class="legend">${t}</ul><h3>File changes</h3><ul class="legend">${c}</ul><p>Diagrams: select a box (click, or Tab then Enter) to see what it sends to and receives from; outgoing links turn solid and heavy, incoming links dashed and heavy. Esc clears. Once any box carries a change mark, changed boxes are tinted and numbered, and boxes more than one link from a change fade. Every diagram has a text version under it.</p></details>`;
};

export async function renderPage(doc, design, ctx = {}) {
  await prepareDiagrams(doc, design);
  const { order, cite } = citer();
  const meta = doc.meta.args;
  const kind = meta.kind;
  // a diagram renders as #fig-<id> and a source as #src-<id>; a @needs link names the bare id
  const prefixed = new Map(doc.directives.filter((d) => d.args.id && ['graph', 'bars', 'line', 'source', ...Object.keys(UML)].includes(d.name)).map((d) => [d.args.id, `${d.name === 'source' ? 'src' : 'fig'}-${d.args.id}`]));
  const R = { md: makeMd({ cite }, design), design, ctx: { cite, anchor: (id) => prefixed.get(id) ?? id }, kind };
  const status = doc.directives.find((d) => d.name === 'status');
  const g = doc.git;
  const metaLine = [
    meta.repo && esc(meta.repo),
    g?.base && g?.head ? `<code>${g.base.slice(0, 8)}..${g.head.slice(0, 8)}</code>` : meta.head ? `<code>${esc(meta.head)}</code>` : '',
    meta.date && esc(meta.date),
    esc(kind),
  ].filter(Boolean);
  // when the data was read, with its age (page.js) so a page opened later reads as old
  const gen = meta.updated;
  const zone = gen?.slice(16).replace(/^:\d\d/, '');
  const updated = gen ? `<p class="updated">Updated <time datetime="${esc(gen)}">${esc(gen.slice(0, 16).replace('T', ' '))}${zone ? ` ${esc(zone)}` : ''}</time><span class="age" data-age></span></p>` : '';

  const header = [
    meta.sample === 'true' ? '<p class="sample">Sample data: made up to show the layout, not a real result.</p>' : '',
    '<div class="topbar"><p class="metaline">' + metaLine.join(' · ') + '</p><div class="tools"><button type="button" data-open-all>Open all</button><button type="button" data-theme-toggle>Theme: auto</button></div></div>',
    `<h1${doc.title.id ? ` id="${esc(doc.title.id)}"` : ''}>${R.md.inline(doc.title.text)}</h1>`,
    updated,
    status && kind !== 'pr'
      ? `<p class="status">${statusChip(status.args.state)}${status.args.label ? ` <span class="slabel">${R.md.inline(status.args.label)}</span>` : ''}${status.args.next ? `<span class="next"><b>Next:</b> ${R.md.inline(status.args.next)}</span>` : ''}</p>`
      : '',
    `<p class="conclusion">${R.md.inline(doc.conclusion.text)}</p>`,
    doc.reasons.length ? `<ul class="reasons">${doc.reasons.map((r) => `<li>${R.md.inline(r.text)}</li>`).join('')}</ul>` : '',
  ];
  const needs = doc.directives.find((d) => d.name === 'needs');
  const headBlocks = doc.head.filter((b) => b !== needs && !(b.type === 'prose' && !b.tokens.length));
  const needsHtml = needs ? RENDER.needs(needs, R) : kind === 'research' || kind === 'explainer' ? '' : '<p class="nothing">✔ Nothing needs you.</p>';
  const panels = doc.panels.map((p) => ({ ...p, id: p.id || slug(p.title) }));
  const nav =
    panels.length >= 4 ? `<nav class="toc" aria-label="Contents"><h2>Contents</h2><ol>${panels.map((p) => `<li><a href="#${esc(p.id)}">${R.md.inline(p.title)}</a></li>`).join('')}</ol></nav>` : '';
  const head = blocks(headBlocks, R);
  const body = panels
    .map((p, i) => {
      const inner = blocks(p.blocks, R);
      // every other panel sits on a surface band, for rhythm down a long page
      const cls = `panel${i % 2 ? ' alt' : ''}`;
      return p.fold
        ? `<details class="${cls}" id="${esc(p.id)}"><summary><h2>${R.md.inline(p.title)}</h2></summary><div class="pbody">${inner}</div></details>`
        : `<section class="${cls}" id="${esc(p.id)}" aria-labelledby="${esc(p.id)}-h"><h2 id="${esc(p.id)}-h">${R.md.inline(p.title)}</h2><div class="pbody">${inner}</div></section>`;
    })
    .join('\n');

  // sources: cited ones by first citation, then uncited in document order
  const sources = doc.directives.filter((d) => d.name === 'source');
  for (const s of sources) cite(s.args.id);
  const byId = new Map(sources.map((s) => [s.args.id, s]));
  const srcHtml = order.length
    ? `<section class="sources" aria-labelledby="src-h"><h2 id="src-h">Sources</h2><ol>${order
        .map((id) => byId.get(id))
        .filter(Boolean)
        .map((s) => {
          const u = s.args.url && safeUrl(s.args.url);
          const where = u ? `<a href="${esc(u)}" rel="noopener noreferrer">${esc(u)}</a>` : `<code>${esc(s.evidence?.label ?? s.args.path)}${s.args.lines ? `:${esc(s.args.lines)}` : ''}</code>`;
          const checked = s.args.checked ? ` <span class="checked">${s.args.checked === UNVERIFIED ? 'not opened' : `checked: ${esc(s.args.checked)}`}</span>` : '';
          return `<li id="src-${esc(s.args.id)}"><b>${esc(s.args.title)}</b> · ${where}${s.args.strength ? ` <span class="strength">${esc(s.args.strength)}</span>` : ''}${checked}</li>`;
        })
        .join('')}</ol></section>`
    : '';

  const css = `${fontFaces(design)}\n${cssVars(design)}\n${asset('page.css')}\n${asset('diagram.css')}\n${UML_CSS}`;
  const js = asset('page.js');
  const csp = `default-src 'none'; style-src 'sha256-${sha(css)}'; script-src 'sha256-${sha(js)}'; img-src data:; font-src data:; base-uri 'none'; form-action 'none'`;
  const title = doc.title.text.replace(/[`*_]/g, '');
  return `<!doctype html>
<html lang="en" data-kind="${esc(kind)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="${csp}">
<meta name="generator" content="visual-report">
<title>${esc(title)}</title>
<style>${css}</style>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<div class="page">
<header class="band">${header.join('\n')}</header>
<main id="main">
${needsHtml}
${head}
${nav}
${body}
</main>
<footer>
${srcHtml}
${LEGEND()}
</footer>
</div>
<script>${js}</script>
</body>
</html>
`;
}
