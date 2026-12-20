import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadDesign } from '../src/tokens.mjs';
import { layoutGraph, cost, bands } from '../src/layout-elk.mjs';
import { paintGraph } from '../src/paint-graph.mjs';

const design = loadDesign();
const g = {
  id: 'arch',
  title: 'Nine nodes',
  groups: [
    { id: 'a', label: 'Entry' },
    { id: 'b', label: 'Review' },
    { id: 'c', label: 'Evidence' },
  ],
  nodes: [
    { id: 'cli', label: 'CLI', group: 'a' },
    { id: 'cfg', label: 'Config loader', group: 'a' },
    { id: 'pipe', label: 'Pipeline', group: 'b' },
    { id: 'agents', label: 'Finder agents', group: 'b' },
    { id: 'verify', label: 'Verifier', group: 'b', kind: 'decision' },
    { id: 'gates', label: 'Gates', group: 'c' },
    { id: 'sandbox', label: 'Sandbox', group: 'c', kind: 'external' },
    { id: 'tools', label: 'Tools', group: 'c' },
    { id: 'db', label: 'Run directory', kind: 'store' },
  ],
  edges: [
    { from: 'cli', to: 'cfg', label: 'reads' },
    { from: 'cli', to: 'pipe', label: 'starts' },
    { from: 'pipe', to: 'agents' },
    { from: 'agents', to: 'verify', label: 'candidates' },
    { from: 'pipe', to: 'gates' },
    { from: 'gates', to: 'sandbox', style: 'dashed' },
    { from: 'gates', to: 'tools' },
    { from: 'verify', to: 'db', label: 'writes', style: 'emphasis' },
  ],
};

const overlap = (p, q) => p.x < q.x + q.w && q.x < p.x + p.w && p.y < q.y + q.h && q.y < p.y + p.h;

test('a 9-node, 3-group graph lays out without node overlaps, with routed edges and groups around their children', async () => {
  const l = await layoutGraph(g, design);
  const ids = Object.keys(l.nodes);
  assert.equal(ids.length, 9);
  for (let i = 0; i < ids.length; i++)
    for (let j = i + 1; j < ids.length; j++) assert.equal(overlap(l.nodes[ids[i]], l.nodes[ids[j]]), false, `${ids[i]} overlaps ${ids[j]}`);
  for (const [id, e] of Object.entries(l.edges)) assert.ok(e.points.length >= 2, `${id} has no route`);
  assert.equal(Object.keys(l.edges).length, g.edges.length);
  for (const n of g.nodes.filter((x) => x.group)) {
    const b = l.nodes[n.id];
    const gr = l.groups[n.group];
    assert.ok(b.x >= gr.x && b.y >= gr.y && b.x + b.w <= gr.x + gr.w + 0.5 && b.y + b.h <= gr.y + gr.h + 0.5, `${n.id} outside ${n.group}`);
  }
});

test('the painter writes no style attributes and escapes hostile labels', async () => {
  const bad = structuredClone(g);
  bad.nodes[0].label = '</text><script>alert(1)</script>';
  bad.edges[0].label = '<img src=x onerror=alert(1)>';
  const svg = paintGraph(await layoutGraph(bad, design), bad, design);
  assert.doesNotMatch(svg, /style=/);
  assert.doesNotMatch(svg, /<script/);
  assert.doesNotMatch(svg, /<img/);
  assert.match(svg, /&lt;\/text&gt;&lt;script&gt;/);
  assert.match(svg, /id="arch-cli" data-node="cli"/);
});

test('change marks fade unchanged nodes and draw a legend only for the states present', async () => {
  const ch = structuredClone(g);
  ch.nodes[2].change = 'added';
  ch.nodes[3].change = 'removed';
  const svg = paintGraph(await layoutGraph(ch, design), ch, design);
  assert.match(svg, /class="n n-service ch-added"/);
  assert.match(svg, /class="label strike"/);
  assert.match(svg, /class="n n-service faded"/);
  assert.match(svg, /legend ch-added/);
  assert.match(svg, /legend ch-removed/);
  assert.doesNotMatch(svg, /legend ch-modified/);
});

test('a layout wider than 1000px is retried top-down, even against direction=, which then warns', async () => {
  const chain = {
    id: 'chain',
    nodes: Array.from({ length: 12 }, (_, i) => ({ id: `n${i}`, label: `Stage number ${i}` })),
    edges: Array.from({ length: 11 }, (_, i) => ({ from: `n${i}`, to: `n${i + 1}`, label: 'then' })),
  };
  const auto = await layoutGraph(chain, design);
  assert.equal(auto.direction, 'down');
  assert.ok(auto.width <= 1000, `width ${auto.width}`);
  assert.deepEqual(auto.warnings, []);
  const lost = await layoutGraph({ ...chain, direction: 'right' }, design);
  assert.equal(lost.direction, 'down');
  assert.ok(lost.width <= 1000, `width ${lost.width}`);
  assert.equal(lost.warnings.length, 1);
  assert.match(lost.warnings[0].message, /^direction=right lays out \d+px wide, over 1000px; drawn down \(\d+px\) instead$/);
  assert.match(lost.warnings[0].fix, /drop direction=right/);
});

test('direction= is kept when neither direction fits 1000px, with a width warning', async () => {
  // 7 parallel 7-stage chains: wide both left to right and top down
  const nodes = [];
  const edges = [];
  for (let i = 0; i < 7; i++)
    for (let j = 0; j < 7; j++) {
      nodes.push({ id: `n${i}_${j}`, label: `Pipeline stage ${i}.${j}` });
      if (j) edges.push({ from: `n${i}_${j - 1}`, to: `n${i}_${j}` });
    }
  const l = await layoutGraph({ id: 'grid', nodes, edges, direction: 'right' }, design);
  assert.equal(l.direction, 'right');
  assert.ok(l.width > 1000);
  assert.deepEqual(
    l.warnings.map((w) => w.message),
    [`${l.width}px wide in either direction, over 1000px; readers must scroll`],
  );
});

test('change marks number the changed nodes in row order, tag them in words and count them in the legend', async () => {
  const ch = structuredClone(g);
  ch.nodes[2].change = 'modified';
  ch.nodes[2].kind = 'module';
  ch.nodes[2].sub = 'arbiter/pipeline.py';
  ch.nodes[5].change = 'added';
  const l = await layoutGraph(ch, design);
  const svg = paintGraph(l, ch, design);
  assert.match(svg, /id="arch-pipe"[^>]*>.*?<text class="ktag"[^>]*>~ CHANGED · MODULE<\/text>.*?<text class="sub"[^>]*>arbiter\/pipeline\.py<\/text>.*?<text class="badge-t"[^>]*>1<\/text>/);
  assert.match(svg, /id="arch-gates"[^>]*>.*?<text class="badge-t"[^>]*>2<\/text>/);
  assert.match(svg, /1 added<\/text>/);
  assert.match(svg, /1 changed<\/text>/);
  // cfg is two links from pipe and gates, so it fades; cli is one link from pipe, so it stays
  assert.match(svg, /id="arch-cfg"[^>]*class="n n-service faded"/);
  assert.match(svg, /id="arch-cli"[^>]*class="n n-service"/);
  assert.ok(l.nodes.pipe.h > l.nodes.agents.h, 'tag and path make the box taller');
});

test('cost counts proper crossings, and a diagonal segment as one more bend', () => {
  const c = cost({ edges: { a: { points: [[0, 0], [10, 10]] }, b: { points: [[0, 10], [10, 0]] }, c: { points: [[20, 0], [20, 5], [20, 10], [30, 10]] } } });
  assert.deepEqual(c, { crossings: 1, bends: 3 });
});

test('a group alone on its stretch of the main axis widens to a full band; overlapping groups keep their size', () => {
  const l = { direction: 'down', width: 500, height: 400, groups: { a: { x: 100, y: 10, w: 100, h: 80 }, b: { x: 50, y: 120, w: 90, h: 80 }, c: { x: 300, y: 150, w: 90, h: 80 } }, nodes: {} };
  bands(l, { nodes: [] });
  assert.deepEqual(l.groups.a, { x: 8, y: 10, w: 484, h: 80 });
  assert.deepEqual(l.groups.b, { x: 50, y: 120, w: 90, h: 80 });
});
