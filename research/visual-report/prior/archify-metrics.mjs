// Score archify's rendered SVG with the bake-off metrics (same code as the engine columns).
import { readFileSync } from 'node:fs';
import { metrics } from '../bakeoff/metrics.mjs';
for (const f of ['architecture', 'pr-change']) {
  const h = readFileSync(new URL(`archify-${f}.html`, import.meta.url), 'utf8');
  const i = h.indexOf('<svg', h.indexOf('diagram-container'));
  const svg = h.slice(i, h.indexOf('</svg>', i));
  const num = (s, k) => Number(s.match(new RegExp(`\\s${k}="([-\\d.]+)"`))[1]);
  const box = (s) => ({ x: num(s, 'x'), y: num(s, 'y'), w: num(s, 'width'), h: num(s, 'height') });
  const nodes = {};
  for (const m of svg.matchAll(/<g id="node-[^"]*" data-node-id="([^"]+)"[\s\S]*?(<rect [^>]*class="c-mask"[^>]*>)/g)) nodes[m[1]] = box(m[2]);
  const edges = {};
  for (const m of svg.matchAll(/<path data-edge-from="([^"]+)" data-edge-to="([^"]+)"[^>]*data-edge-id="([^"]+)"[^>]*data-composition-points="([^"]+)"/g))
    edges[m[3]] = { points: m[4].split(';').map((p) => p.split(',').map(Number)), label: null };
  for (const m of svg.matchAll(/<g data-detail="[^"]*" data-edge-from[^>]*data-edge-id="([^"]+)"[^>]*>\s*(<rect [^>]*>)/g)) if (edges[m[1]]) edges[m[1]].label = box(m[2]);
  const [, , width, height] = svg.match(/viewBox="([^"]+)"/)[1].split(/\s+/).map(Number);
  const g = JSON.parse(readFileSync(new URL(`../bakeoff/fixtures/${f}.json`, import.meta.url), 'utf8'));
  console.log(f, JSON.stringify({ nodes: Object.keys(nodes).length, edges: Object.keys(edges).length, ...metrics({ width, height, nodes, edges }, { ...g, edges: g.edges.map((e, k) => ({ ...e, id: `e${k}` })) }) }));
}
