import { test } from 'node:test';
import assert from 'node:assert/strict';
import { check, design } from './helpers.mjs';
import { UML } from '../src/uml/plugins.mjs';
import { checkGeometry } from '../src/uml/common.mjs';

const P = UML.components;
const draft = (rows, args = 'id=c title="T"') => `@meta kind=explainer date=2026-12-27\n\n# T\n\nOne diagram.\n\n## Q? {#q}\n\nText.\n\n@components ${args}\n${rows}\n`;
const run = (rows) => {
  const r = check(draft(rows));
  return { ...r, uml: r.doc.directives.find((d) => d.name === 'components')?.uml };
};
const msgs = (r) => r.errors.map((e) => e.message);

test('components: authoring errors name the problem', () => {
  const cases = [
    ['| component a | A |\n| a ..> b |', /unknown element "b"/],
    ['| part p | p : P |', /a part must sit inside/],
    ['| collaboration s | Sale |\n| part p | p : P | s |', /a collaboration cannot contain a part/],
    ['| component a | A |\n| port x | x | nope |', /unknown element "nope"/],
    ['| component a | A |\n| component b | B |\n| a -o b |', /-o must point at an interface/],
    ['| component a | A |\n| component b | B |\n| interface i | I |\n| a -o i |\n| b -o i |', /provided twice/],
    ['| component a | A |\n| component b | B | a | x; y |\n| component c | C | b |', /holds elements and also lists compartments/],
    ['| component a | A | b |\n| component b | B | a |', /nested inside itself/],
    ['| component a | A |\n| component a | B |', /used twice/],
  ];
  for (const [rows, re] of cases) assert.ok(msgs(run(rows)).some((m) => re.test(m)), `${rows} → ${msgs(run(rows)).join('; ')}`);
});

test('components: a row that is neither element nor relation is rejected', () => {
  assert.ok(msgs(run('| component a | A |\n| a ~~ a |')).some((m) => /cannot tell what row/.test(m)));
});

test('components: assembly draws the socket round the ball, and the text version names it', async () => {
  const { errors, uml } = run('| component shop | Shop |\n| component pay | Payments |\n| interface i | Payment |\n| pay -o i |\n| shop -( i |');
  assert.deepEqual(errors, []);
  const { svg, geometry } = await P.render(uml, design);
  assert.match(svg, /class="us-ball"/);
  assert.match(svg, /class="us-socket"/);
  assert.deepEqual(checkGeometry(geometry), []);
  assert.ok(P.twin(uml).includes('Assembly: Shop plugs into Payment provided by Payments'));
  // the client's line stops on the socket (radius 12) and the provider's on the ball (radius 7)
  const ball = /<circle class="us-ball" cx="([\d.]+)" cy="([\d.]+)"/.exec(svg).slice(1).map(Number);
  for (const [from, r] of [['shop', 12], ['pay', 7]]) {
    const d = new RegExp(`d="([^"]+)" data-from="${from}" data-to="i"`).exec(svg)[1];
    const end = d.trim().split(/[ LMQ]+/).filter(Boolean).map(Number).slice(-2);
    assert.ok(Math.abs(Math.hypot(end[0] - ball[0], end[1] - ball[1]) - r) < 0.6, `${from} ends ${Math.hypot(end[0] - ball[0], end[1] - ball[1])} from the centre`);
  }
});

test('components: an interface with operations is the «interface» box, provided = realization, required = «use»', async () => {
  const { uml } = run('| component a | A |\n| component b | B |\n| interface i | Auth | | login(u : User) |\n| a -o i |\n| b -( i |');
  const { svg } = await P.render(uml, design);
  assert.doesNotMatch(svg, /us-ball/);
  assert.match(svg, /data-from="a" data-to="i" marker-end="url\(#u-c-triangle\)"/);
  assert.match(svg, /class="edge dashed"[^>]*data-from="b" data-to="i" marker-end="url\(#u-c-open\)"/);
  assert.match(svg, /«use»/);
  assert.match(svg, /«interface»/);
});

test('components: ports sit centred on their owner\'s border', async () => {
  const { uml } = run('| component a | A |\n| port p | p | a | W |\n| port q | q | a | E |\n| component x | X | a |\n| p --> x |\n| x --> q |');
  const { svg, geometry } = await P.render(uml, design);
  assert.deepEqual(checkGeometry(geometry), []);
  const a = geometry.nodes.find((n) => n.id === 'a');
  const port = (id) => new RegExp(`data-node="${id}"><rect class="box us-port" x="([\\d.]+)" y="([\\d.]+)"`).exec(svg).slice(1).map(Number);
  assert.ok(Math.abs(port('p')[0] + 6 - a.x) < 0.6);
  assert.ok(Math.abs(port('q')[0] + 6 - (a.x + a.w)) < 0.6);
});

test('components: a collaboration ellipse holds its roles and a use binds them', async () => {
  const { errors, uml } = run('| collaboration s | Sale |\n| role b | buyer : Customer | s |\n| role v | seller : Shop | s |\n| b -- v |\n| use u | x : Sale |\n| class c | Customer |\n| u .. c | buyer |');
  assert.deepEqual(errors, []);
  const { svg, geometry } = await P.render(uml, design);
  assert.deepEqual(checkGeometry(geometry), []);
  const e = /<ellipse class="box us-dash" cx="([\d.]+)" cy="([\d.]+)" rx="([\d.]+)" ry="([\d.]+)"/.exec(svg).slice(1).map(Number);
  // every corner of every role lies inside the ellipse
  for (const id of ['b', 'v']) {
    const n = geometry.nodes.find((x) => x.id === id);
    for (const [x, y] of [[n.x, n.y], [n.x + n.w, n.y], [n.x, n.y + n.h], [n.x + n.w, n.y + n.h]]) assert.ok(((x - e[0]) / e[2]) ** 2 + ((y - e[1]) / e[3]) ** 2 <= 1.0001, `${id} corner outside`);
  }
});

test('components: the example renders clean', async () => {
  const r = check(`@meta kind=explainer date=2026-12-27\n\n# T\n\nOne diagram.\n\n## Q? {#q}\n\nText.\n\n${P.directive.example}\n`);
  assert.deepEqual(r.errors, []);
  const { geometry } = await P.render(r.doc.directives.find((d) => d.name === 'components').uml, design);
  assert.deepEqual(checkGeometry(geometry), []);
});
