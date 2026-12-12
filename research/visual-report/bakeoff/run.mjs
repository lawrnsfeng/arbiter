// Diagram engine bake-off: every fixture through every engine, into out/bakeoff.html + out/metrics.json.
// ELK, dagre and Graphviz share the renderer's sizing and painter; beautiful-mermaid and D2 keep their own look.
import { readFileSync, writeFileSync, mkdirSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { loadDesign, cssVars } from '../../../skills/visual-report/renderer/src/tokens.mjs';
import { paintGraph } from '../../../skills/visual-report/renderer/src/paint-graph.mjs';
import { esc } from '../../../skills/visual-report/renderer/src/escape.mjs';
import * as elk from './adapters/elk.mjs';
import * as dagre from './adapters/dagre.mjs';
import * as graphviz from './adapters/graphviz.mjs';
import * as mermaid from './adapters/beautiful-mermaid.mjs';
import * as d2 from './adapters/d2.mjs';
import { metrics } from './metrics.mjs';

const here = (p) => fileURLToPath(new URL(p, import.meta.url));
const design = loadDesign();
const fixtures = readdirSync(here('fixtures')).filter((f) => f.endsWith('.json')).sort()
  .map((f) => JSON.parse(readFileSync(here(`fixtures/${f}`), 'utf8')));
const OWN = { elk, dagre, graphviz };
const REF = { 'beautiful-mermaid': mermaid, d2 };

const results = {};
const cells = {};
for (const g of fixtures) {
  results[g.id] = {};
  cells[g.id] = {};
  for (const [name, a] of Object.entries(OWN)) {
    const layout = await a.layout(g, design);
    const m = metrics(layout, g);
    results[g.id][name] = m;
    const svg = paintGraph(layout, { ...g, id: `${g.id}-${name}` }, design);
    cells[g.id][name] = { svg, caption: `${m.crossings} crossings · ${m.bends} bends (+${m.diagonals} diagonal) · ${m.labelOverlaps} label overlaps · ${m.edgeThroughNode} edges through nodes · ${m.sharedTrackPx} px shared track · ${m.width}×${m.height} px${m.fits1000 ? '' : ' · wider than 1000 px'}` };
  }
  for (const [name, a] of Object.entries(REF)) {
    try {
      const svg = await a.render(g);
      // <img> isolates the tool's own <style> and ids from the page and from each other.
      cells[g.id][name] = { img: `data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}`, caption: 'own look, own layout (reference)' };
    } catch (err) {
      cells[g.id][name] = { error: String(err?.message || err) };
    }
  }
}
await d2.dispose();

// Raw rule (as planned): ship ELK unless dagre or graphviz has ≥25% fewer (crossings + bends) on ≥2 of 3 fixtures.
// Corrected rule: bends count diagonal segments too (orthogonal house style), and crossings come first: a rival with
// more crossings than ELK on a fixture cannot win it. Both qualifying → the lower summed score.
function applyRule(scoreKey, crossingsFirst) {
  const wins = {};
  for (const rival of ['dagre', 'graphviz']) {
    wins[rival] = fixtures.filter((g) => {
      const [r, e] = [results[g.id][rival], results[g.id].elk];
      return (!crossingsFirst || r.crossings <= e.crossings) && r[scoreKey] <= 0.75 * e[scoreKey];
    }).map((g) => g.id);
  }
  const total = (e) => fixtures.reduce((s, g) => s + results[g.id][e][scoreKey], 0);
  const ship = Object.keys(wins).filter((e) => wins[e].length >= 2).sort((a, b) => total(a) - total(b))[0] || 'elk';
  return { wins, ship };
}
const decision = {
  raw: { rule: 'ship elk unless dagre or graphviz has >=25% fewer (crossings + bends) on >=2 of 3 fixtures', ...applyRule('score', false) },
  corrected: { rule: 'as raw, but bends += segments neither horizontal nor vertical, and a rival with more crossings than elk on a fixture cannot win it', ...applyRule('orthoScore', true) },
};
decision.ship = decision.corrected.ship;

const engines = [...Object.keys(OWN), ...Object.keys(REF)];
const cell = (c, name) => {
  if (c.error) return `<figure class="cell"><figcaption><b>${esc(name)}</b></figcaption><p class="err">Failed: ${esc(c.error)}</p></figure>`;
  const body = c.svg ? `<div class="scroll">${c.svg}</div>` : `<div class="scroll"><img alt="${esc(name)} reference rendering" src="${c.img}"></div>`;
  return `<figure class="cell"><figcaption><b>${esc(name)}</b> <span>${esc(c.caption)}</span></figcaption>${body}</figure>`;
};
const pageCss = `
body{margin:0;padding:var(--s-lg);background:var(--c-canvas);color:var(--c-ink);font:var(--t-body-size)/var(--t-body-line) var(--t-sans)}
h1{font-size:var(--t-h1-size);margin:0 0 var(--s-sm)} h2{font-size:var(--t-h2-size);margin:var(--s-xl) 0 var(--s-sm)}
p.lede{color:var(--c-ink-muted);max-width:80ch}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(640px,1fr));gap:var(--s-md)}
.cell{margin:0;border:1px solid var(--c-hairline);border-radius:var(--r-md);padding:var(--s-sm);min-width:0}
.cell figcaption{font-size:var(--t-small-size);margin-bottom:var(--s-xs)} .cell figcaption span{color:var(--c-ink-muted);font-family:var(--t-mono)}
.scroll{overflow-x:auto} .scroll svg,.scroll img{display:block;max-width:100%;height:auto}
.err{font-family:var(--t-mono);font-size:var(--t-small-size);color:var(--c-blocked)}
table{border-collapse:collapse;font-size:var(--t-small-size)} th,td{border-bottom:1px solid var(--c-hairline);padding:4px 10px;text-align:right} th:first-child,td:first-child{text-align:left}
td{font-family:var(--t-mono)}`;
const rows = fixtures.flatMap((g) => Object.entries(results[g.id]).map(([e, m]) =>
  `<tr><td>${esc(g.id)}</td><td>${e}</td><td>${m.crossings}</td><td>${m.bends}</td><td>${m.diagonals}</td><td>${m.score}</td><td>${m.orthoScore}</td><td>${m.labelOverlaps}</td><td>${m.edgeThroughNode}</td><td>${m.sharedTrackPx}</td><td>${m.width}×${m.height}</td><td>${m.aspect}</td><td>${m.fits1000 ? 'yes' : 'no'}</td></tr>`)).join('');
const html = `<!doctype html><html lang="en" data-theme="light"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>visual-report diagram engine bake-off</title><style>${cssVars(design)}${readFileSync(here('../../../skills/visual-report/renderer/assets/diagram.css'), 'utf8')}${pageCss}</style></head><body>
<h1>Diagram engine bake-off</h1>
<p class="lede">Three fixtures in the renderer's graph IR, each laid out by ${engines.join(', ')}. ELK, dagre and Graphviz use the same node sizes and the same house painter, so only layout differs; beautiful-mermaid and D2 render with their own look as a reference. Raw rule (${esc(decision.raw.rule)}) picks <b>${decision.raw.ship}</b>; corrected rule (${esc(decision.corrected.rule)}) picks <b>${decision.corrected.ship}</b>. Shipped: <b>${decision.ship}</b>.</p>
<table><thead><tr><th>fixture</th><th>engine</th><th>crossings</th><th>bends</th><th>diagonal segments</th><th>crossings + bends (raw)</th><th>crossings + bends + diagonals</th><th>label overlaps</th><th>edges through nodes</th><th>shared track px</th><th>size px</th><th>aspect</th><th>≤ 1000 px wide</th></tr></thead><tbody>${rows}</tbody></table>
${fixtures.map((g) => `<h2>${esc(g.id)}: ${esc(g.title)} (${g.nodes.length} nodes, ${g.edges.length} edges)</h2><div class="grid">${engines.map((e) => cell(cells[g.id][e], e)).join('')}</div>`).join('\n')}
</body></html>`;

mkdirSync(here('out'), { recursive: true });
writeFileSync(here('out/bakeoff.html'), html);
writeFileSync(here('out/metrics.json'), `${JSON.stringify({ design: 'skills/visual-report/DESIGN.md', results, decision, errors: Object.fromEntries(fixtures.flatMap((g) => engines.filter((e) => cells[g.id][e].error).map((e) => [`${g.id}/${e}`, cells[g.id][e].error]))) }, null, 2)}\n`);
console.log(JSON.stringify({ results, decision }, null, 1));
