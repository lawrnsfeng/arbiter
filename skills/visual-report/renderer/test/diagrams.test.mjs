import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, mkdtempSync, writeFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { loadDesign } from '../src/tokens.mjs';
import { layoutGraph } from '../src/layout-elk.mjs';
import { paintGraph } from '../src/paint-graph.mjs';
import { UML } from '../src/uml/plugins.mjs';
import { PHONE_WIDTH } from '../src/measure.mjs';
import { MINIMAL } from './helpers.mjs';

const VR = new URL('../bin/vr.mjs', import.meta.url).pathname;
const run = (...a) => spawnSync(process.execPath, [VR, ...a], { encoding: 'utf8' });

const design = loadDesign();
const svgs = (html) => [...html.matchAll(/<svg [^>]*>/g)].map((m) => ({ cls: /class="([^"]*)"/.exec(m[0])[1], w: Number(/width="(\d+)"/.exec(m[0])[1]) }));

const rollout = {
  id: 'rollout',
  title: 'Rollout order',
  direction: 'right',
  nodes: [
    { id: 'keep', label: 'Keep N newest?', kind: 'decision' },
    { id: 'retention', label: 'Retention setting', kind: 'requirement' },
    { id: 'sweep', label: 'Nightly sweep', kind: 'requirement', change: 'added' },
    { id: 'backup', label: 'backup service', kind: 'module', change: 'modified' },
  ],
  edges: [
    { from: 'keep', to: 'retention' },
    { from: 'retention', to: 'sweep', label: 'first' },
    { from: 'sweep', to: 'backup' },
  ],
};

test('a left-to-right graph wider than the phone column also paints a narrower top-down copy with its own ids', async () => {
  const l = await layoutGraph(rollout, design);
  assert.equal(l.direction, 'right');
  const html = paintGraph(l, rollout, design);
  const [wide, narrow] = svgs(html);
  assert.match(wide.cls, /\bvr-wide\b/);
  assert.match(narrow.cls, /\bvr-narrow\b/);
  assert.ok(wide.w > PHONE_WIDTH, `wide ${wide.w}`);
  assert.ok(narrow.w < wide.w, `narrow ${narrow.w} vs wide ${wide.w}`);
  const ids = [...html.matchAll(/ id="([^"]+)"/g)].map((m) => m[1]);
  assert.equal(new Set(ids).size, ids.length, 'duplicate ids');
  // both copies keep every node selectable by data-node, and each copy's arrows point at its own markers
  for (const n of rollout.nodes) assert.equal(html.split(`data-node="${n.id}"`).length - 1, 2);
  assert.match(html, /id="rollout-n-sweep"/);
  assert.match(html.slice(html.indexOf('vr-narrow')), /marker-end="url\(#rollout-n-ah\)"/);
});

test('a graph that fits the phone column paints once, with no variant or scroll marks', async () => {
  const small = { id: 's', nodes: [{ id: 'a', label: 'A' }, { id: 'b', label: 'B' }], edges: [{ from: 'a', to: 'b' }], direction: 'down' };
  const html = paintGraph(await layoutGraph(small, design), small, design);
  const all = svgs(html);
  assert.equal(all.length, 1);
  assert.doesNotMatch(all[0].cls, /vr-wide|vr-narrow|vr-x/);
});

test('a sequence wider than the phone column is marked to scroll; a narrow one is not', async () => {
  const seq = (n) => ({
    id: 'q',
    title: 'Q',
    lifelines: Array.from({ length: n }, (_, i) => ({ id: `a${i}`, label: `Actor ${i}`, kind: 'object' })),
    items: [{ type: 'msg', from: 'a0', to: `a${n - 1}`, label: 'call', style: 'call' }],
  });
  const paint = async (n) => (await UML.sequence.render(seq(n), design)).svg;
  assert.match(svgs(await paint(4))[0].cls, /\bvr-x\b/);
  assert.doesNotMatch(svgs(await paint(2))[0].cls, /\bvr-x\b/);
});

// WCAG 2 contrast of the change-mark text tokens the diagram stylesheet ships, in both themes
const hex = (c) => [1, 3, 5].map((i) => Number.parseInt(c.slice(i, i + 2), 16));
const lum = (rgb) => {
  const [r, g, b] = rgb.map((v) => (v / 255 <= 0.03928 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const ratio = (a, b) => {
  const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
};
const mix = (a, b, p) => a.map((v, i) => Math.round(v * p + b[i] * (1 - p)));

test('change-mark labels and badge numbers read at 4.5:1 or more on canvas and on tinted boxes, light and dark', () => {
  const css = readFileSync(new URL('../assets/diagram.css', import.meta.url), 'utf8');
  const C = design.colors;
  for (const mark of ['added', 'modified', 'removed']) {
    const m = new RegExp(`--c-${mark}-ink: color-mix\\(in srgb, var\\(--c-${mark}\\) (\\d+)%, var\\(--c-ink\\)\\)`).exec(css);
    assert.ok(m, `--c-${mark}-ink missing`);
    for (const dark of [false, true]) {
      const t = (k) => hex(C[dark && C[`${k}-dark`] ? `${k}-dark` : k]);
      const ink = mix(t(mark), t('ink'), Number(m[1]) / 100);
      const tinted = mix(t(mark), t('canvas'), 0.1);
      for (const [bg, where] of [[t('canvas'), 'canvas'], [tinted, 'tinted box']]) {
        const r = ratio(ink, bg);
        assert.ok(r >= 4.5, `${mark} ${dark ? 'dark' : 'light'} on ${where}: ${r.toFixed(2)}:1`);
      }
    }
  }
  assert.match(css, /\.vr-graph:not\(\.vr-uml\) \.ch-modified \.ktag \{ fill: var\(--c-modified-ink\); \}/);
  assert.match(css, /\.badge-t \{ fill: var\(--c-canvas\);/);
});

test('vr check and vr render warn, at the @graph line, when direction= is too wide and loses', () => {
  const chain = Array.from({ length: 10 }, (_, i) => `| s${i} | Stage number ${i} |`).join('\n');
  const links = Array.from({ length: 9 }, (_, i) => `| s${i} > s${i + 1} | then |`).join('\n');
  const draft = MINIMAL.explainer
    .replace('@graph id=parts title="Parts"', '@graph id=parts title="Parts" direction=right')
    .replace('| cli > pipe | starts |', `| cli > pipe | starts |\n${chain}\n| pipe > s0 | runs |\n${links}`);
  const dir = mkdtempSync(join(tmpdir(), 'vr-diag-'));
  const file = join(dir, 'wide.vr.md');
  writeFileSync(file, draft);
  const line = draft.split('\n').findIndex((l) => l.startsWith('@graph')) + 1;
  const want = new RegExp(`wide\\.vr\\.md:${line}: warning: @graph: direction=right lays out \\d+px wide, over 1000px; drawn down \\(\\d+px\\) instead\\. Fix: drop direction=right, or split the diagram`);
  const check = run('check', file);
  assert.equal(check.status, 0, check.stderr);
  assert.match(check.stderr, want);
  const render = run('render', file, '--out-dir', join(dir, 'out'));
  assert.equal(render.status, 0, render.stderr);
  assert.match(render.stderr, want);
});
