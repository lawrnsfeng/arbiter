import { test } from 'node:test';
import assert from 'node:assert/strict';
import { check, design } from './helpers.mjs';
import { UML } from '../src/uml/plugins.mjs';
import { checkGeometry } from '../src/uml/common.mjs';

const P = UML.deployment;
const run = (rows) => {
  const r = check(`@meta kind=explainer date=2026-12-27\n\n# T\n\nOne diagram.\n\n## Q? {#q}\n\nText.\n\n@deployment id=d title="T"\n${rows}\n`);
  return { ...r, uml: r.doc.directives.find((d) => d.name === 'deployment')?.uml };
};
const msgs = (r) => r.errors.map((e) => e.message);

test('deployment: authoring errors name the problem', () => {
  const cases = [
    ['| artifact a | a.jar |\n| node n | N | a |', /an artifact cannot contain a node/],
    ['| node n | N |\n| n -o n |', /cannot tell what row/],
    ['| node n | N |\n| artifact a | a.jar | x |', /unknown element "x"/],
    ['| node n | N |\n| node m | M |\n| n -- m |\n| m -- q |', /unknown element "q"/],
  ];
  for (const [rows, re] of cases) assert.ok(msgs(run(rows)).some((m) => re.test(m)), `${rows} → ${msgs(run(rows)).join('; ')}`);
});

test('deployment: a node holding others may still show its tagged values', () => {
  assert.deepEqual(run('| node n | web : Server | | {os = Linux} |\n| artifact a | a.war | n |').errors, []);
});

test('deployment: 3-D nodes keep their depth inside the measured box, instances are underlined', async () => {
  const { errors, uml } = run('| device p | : Phone |\n| node n | web01 : Server | | {cpu = 8} |\n| env e | «container» Tomcat | n |\n| artifact a | shop.war | e |\n| p -- n | HTTPS | * | 1 |');
  assert.deepEqual(errors, []);
  const { svg, geometry } = await P.render(uml, design);
  assert.deepEqual(checkGeometry(geometry), []);
  for (const id of ['p', 'n', 'e']) {
    const b = geometry.nodes.find((x) => x.id === id);
    const g = new RegExp(`data-node="${id}">(.*?)</g>`).exec(svg)[1];
    // the depth faces' corners, from their M / L / H / V commands
    const xs = [];
    const ys = [];
    for (const [, d] of g.matchAll(/<path class="us-(?:top|side)" d="([^"]+)"/g))
      for (const [, c, a, b] of d.matchAll(/([MLHV])(-?[\d.]+)(?: (-?[\d.]+))?/g)) {
        if (c === 'V') ys.push(+a);
        else xs.push(+a);
        if (c === 'M' || c === 'L') ys.push(+b);
      }
    assert.ok(Math.min(...xs) >= b.x - 0.1 && Math.max(...xs) <= b.x + b.w + 0.1 && Math.min(...ys) >= b.y - 0.1 && Math.max(...ys) <= b.y + b.h + 0.1, `${id} depth leaves its box`);
  }
  assert.match(svg, /class="u-name u-ul"[^>]*>web01 : Server</);
  assert.match(svg, /class="u-name u-ul"[^>]*>: Phone</);
  assert.doesNotMatch(svg, /u-ul"[^>]*>Tomcat</);
  assert.match(svg, /«container»/);
  assert.doesNotMatch(svg, /«executionEnvironment»/);
});

test('deployment: «deploy» and «manifest» come from one-word dependency labels; the text version says what runs where', async () => {
  const { uml } = run('| node n | AppServer |\n| artifact a | shop.war |\n| component c | Orders |\n| a ..> n | deploy |\n| a ..> c | manifest |\n| a -- n | HTTP |');
  const { svg } = await P.render(uml, design);
  assert.match(svg, /«deploy»/);
  assert.match(svg, /«manifest»/);
  const t = P.twin(uml);
  assert.ok(t.includes('shop.war depends on AppServer («deploy»)'));
  assert.ok(t.includes('shop.war communicates with AppServer (HTTP)'));
});

test('deployment: the example renders clean', async () => {
  const r = check(`@meta kind=explainer date=2026-12-27\n\n# T\n\nOne diagram.\n\n## Q? {#q}\n\nText.\n\n${P.directive.example}\n`);
  assert.deepEqual(r.errors, []);
  const { geometry } = await P.render(r.doc.directives.find((d) => d.name === 'deployment').uml, design);
  assert.deepEqual(checkGeometry(geometry), []);
});
