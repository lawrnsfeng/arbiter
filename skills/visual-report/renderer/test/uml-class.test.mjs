import { test } from 'node:test';
import assert from 'node:assert/strict';
import { check, design } from './helpers.mjs';
import { UML } from '../src/uml/plugins.mjs';
import { token, end, member } from '../src/uml/class-model.mjs';
import { checkGeometry } from '../src/uml/common.mjs';

const P = UML.classes;
const draft = (rows, args = 'id=c title="Classes"') => `@meta kind=explainer date=2026-12-27\n\n# Classes\n\nOne diagram.\n\n## How? {#how}\n\n@classes ${args}\n${rows.trim()}\n`;
const model = (rows) => check(draft(rows)).doc.directives.find((d) => d.name === 'classes').uml;
const messages = (rows) => {
  const { errors, warnings } = check(draft(rows));
  return { errors: errors.map((e) => e.message), warnings: warnings.map((w) => w.message) };
};
const render = async (rows) => P.render(model(rows), design);

test('relation tokens: every UML line end, and the combinations UML forbids', () => {
  assert.deepEqual([token('--|>').kind, token('--|>').b, token('--|>').dashed], ['generalization', 'triangle', false]);
  assert.deepEqual([token('..|>').kind, token('..|>').dashed], ['realization', true]);
  assert.deepEqual([token('*--').kind, token('*--').a], ['composition', 'diamond-filled']);
  assert.deepEqual([token('o--').kind, token('o--').a], ['aggregation', 'diamond']);
  assert.deepEqual([token('x-->').a, token('x-->').b], ['cross', 'open']);
  assert.deepEqual([token('<-->').a, token('<-->').b], ['open', 'open']);
  assert.deepEqual([token('+--').kind, token('+--').a], ['nesting', 'circle']);
  assert.equal(token('-()').kind, 'provided');
  assert.equal(token('-(').kind, 'required');
  assert.equal(token('..>').kind, 'dependency');
  for (const bad of ['o--|>', '..()', '*..', '+-->', '==>', '-->>']) assert.ok(token(bad).error, bad);
});

test('end cells split into role, multiplicity with its property strings, and qualifier', () => {
  assert.deepEqual(end('lineItems 1..* {ordered}'), { role: 'lineItems', mult: '1..* {ordered}', qualifier: undefined });
  assert.deepEqual(end('[sku] 0..1'), { role: undefined, mult: '0..1', qualifier: 'sku' });
  assert.deepEqual(end('*'), { role: undefined, mult: '*', qualifier: undefined });
  assert.equal(end(''), null);
});

test('member lines: name run, technical run, {static} underlines and {abstract} italicises', () => {
  assert.deepEqual(member('+ {static} next: Integer = 1'), { text: '+ next: Integer = 1', name: '+ next', rest: ': Integer = 1', static: true, abstract: false });
  const op = member('# {abstract} price(in qty: Integer): Money {query}');
  assert.deepEqual([op.name, op.rest, op.abstract], ['# price', '(in qty: Integer): Money {query}', true]);
  assert.deepEqual([member('status = in transit', true).name, member('status = in transit', true).rest], ['status', ' = in transit']);
  assert.deepEqual([member('GOLD').name, member('GOLD').rest], ['GOLD', '']);
});

test('a generalization row parses although --|> holds the table separator', () => {
  const m = model('| class a | A |\n| class b | B |\n| a --|> b | {complete} |');
  assert.deepEqual(m.relations.map((r) => [r.from, r.kind, r.to, r.label]), [['a', 'generalization', 'b', '{complete}']]);
  assert.deepEqual(messages('| class a | A |\n| class b | B |\n| a ..|> b |').errors, []);
});

test('check reports authoring errors with the element they concern', () => {
  const { errors } = messages(`
| attr | + early: Integer |
| class a | A |
| object o | o : A |
| op | + run() |
| a -- ghost |
| a -- a | | | | assoc |
| a ..> a | «use» | 1 | |
| a -() a | Port |
| constraint a | {xor} | b |
| a ~~ b |
`);
  const want = [/attr row before any element/, /an object has no operations/, /unknown element "ghost"/, /association class "assoc" is not declared/, /a dependency has no role names/, /"a" is a declared element/, /names at least two/, /no relation between "a" and "b"/, /cannot tell what row/];
  for (const w of want) assert.ok(errors.some((e) => w.test(e)), `${w} not in ${JSON.stringify(errors)}`);
});

test('element and relation budgets warn at soft and fail at hard', () => {
  const rows = (n) => Array.from({ length: n }, (_, i) => `| class c${i} | C${i} |`).join('\n');
  assert.ok(messages(rows(design.budgets['soft-nodes'] + 1)).warnings.some((w) => /soft budget/.test(w)));
  assert.ok(messages(rows(design.budgets['hard-nodes'] + 1)).errors.some((e) => /hard budget/.test(e)));
});

test('generalizations into one class share one arrowhead and the general class sits above', async () => {
  const { svg, geometry } = await render('| abstract p | P |\n| class a | A |\n| class b | B |\n| class c | C |\n| a --|> p |\n| b --|> p |\n| c --|> p |');
  const starts = [...svg.matchAll(/class="edge c-generalization"[^>]* d="M([\d.]+) ([\d.]+)/g)].map((m) => `${m[1]},${m[2]}`);
  assert.equal(starts.length, 3);
  assert.equal(new Set(starts).size, 1, 'three lines, one shared start at the triangle');
  const by = Object.fromEntries(geometry.nodes.map((n) => [n.id, n]));
  for (const k of ['a', 'b', 'c']) assert.ok(by.p.y + by.p.h < by[k].y, `${k} below P`);
  assert.match(svg, /class="u-italic"[^>]*>P</);
});

test('a labelled generalization opens a second set with its own arrowhead', async () => {
  const { svg } = await render('| class p | P |\n| class a | A |\n| class b | B |\n| class c | C |\n| class d | D |\n| a --|> p | sex {complete, disjoint} |\n| b --|> p |\n| c --|> p | role {overlapping} |\n| d --|> p |');
  const starts = new Set([...svg.matchAll(/class="edge c-generalization"[^>]* d="M([\d.]+) ([\d.]+)/g)].map((m) => `${m[1]},${m[2]}`));
  assert.equal(starts.size, 2);
  assert.match(svg, />sex \{complete, disjoint\}</);
});

test('qualifier, template box, association class and {xor} land in the figure without overlaps', async () => {
  const { svg, geometry } = await render(`
| class bank | Bank |
| class person | Person |
| class company | Company |
| class account | Account |
| class job | Job |
| class list | List | | T |
| bank --> account | | [number] | 0..1 |
| person -- company | | * | employer 0..1 | job |
| account -- person | | * | 0..1 |
| account -- company | | * | 0..1 |
| constraint account | {xor} | person, company |
`);
  assert.deepEqual(checkGeometry(geometry), []);
  const by = Object.fromEntries(geometry.nodes.map((n) => [n.id, n]));
  const q = geometry.nodes.find((n) => n.id.endsWith('~qs'));
  assert.ok(q, 'qualifier box recorded');
  assert.ok(Math.abs(q.y - (by.bank.y + by.bank.h)) < 1.5, 'qualifier sits on the bank box edge');
  assert.ok(by['list~tpl'] && by['list~tpl'].x + by['list~tpl'].w > by.list.x + by.list.w, 'template box overhangs the top right corner');
  assert.match(svg, /class="edge dashed c-link" data-from="job"/);
  assert.match(svg, /class="c-constraint"/);
  assert.match(svg, />\{xor\}</);
});

test('balls, sockets and an assembly: the socket cup closes around the ball', async () => {
  const { svg, geometry } = await render('| class a | A |\n| class b | B |\n| a -() port | Port |\n| b -( port |\n| b -( clock | Clock |');
  assert.deepEqual(checkGeometry(geometry), []);
  assert.equal((svg.match(/class="c-ball"/g) || []).length, 1);
  assert.equal((svg.match(/class="c-socket"/g) || []).length, 2, 'one cup on the ball, one on its own');
  assert.match(svg, />Clock</);
  assert.doesNotMatch(svg, /marker-end="url\([^)]*\)"[^>]*c-required/);
});

test('a reflexive association loops off the top-right corner with one end label set at each end', async () => {
  const { svg, geometry } = await render('| class p | Person |\n| attr | + name: String |\n| p -- p | | manager 0..1 | reports * |');
  assert.deepEqual(checkGeometry(geometry), []);
  const box = geometry.nodes.find((n) => n.id === 'p');
  const d = /class="edge c-association" data-from="p" data-to="p" d="M([\d.]+) ([\d.]+)[^"]* L([\d.]+) ([\d.]+)"/.exec(svg);
  assert.ok(d, 'loop drawn');
  assert.ok(Math.abs(+d[1] - (box.x + box.w)) < 1, 'leaves the right side');
  assert.ok(Math.abs(+d[4] - box.y) < 1, 'comes down into the top');
  const at = (s) => geometry.texts.find((t) => t.str === s);
  assert.ok(at('manager').x >= box.x + box.w, 'a-end labels right of the box');
  assert.ok(at('reports').y + at('reports').h <= box.y, 'b-end labels above the box');
});

test('objects print name : Class underlined with slots, and reject operations', async () => {
  const { svg } = await render('| object o | o1042 : Order |\n| attr | status = placed |\n| object p | : Product |\n| o -- p | | | items |');
  assert.match(svg, /<tspan class="u-name u-ul">o1042 : Order<\/tspan>/);
  assert.match(svg, />status<\/tspan><tspan class="u-mono"> = placed</);
});

test('the text version names every element and relation with its ends', () => {
  const lines = P.twin(model(`
| abstract c | Customer |
| class o | Order |
| attr | + number: String |
| c -- o | places > | 1 | orders * |
| note n | Prepaid only. | o |
`));
  assert.deepEqual(lines, ['Customer: abstract class', 'Order: class; attributes + number: String', 'Note on Order: Prepaid only.', 'Customer (1) – Order (orders *): association "places >"']);
});

test('the directive example renders cleanly', async () => {
  const ex = P.directive.example;
  const { doc, errors, warnings } = check(`@meta kind=explainer date=2026-12-27\n\n# Example\n\nOne diagram.\n\n## How? {#how}\n\n${ex}\n`);
  assert.deepEqual([...errors, ...warnings].filter((d) => d.component === '@classes'), []);
  const { geometry } = await P.render(doc.directives.find((d) => d.name === 'classes').uml, design);
  assert.deepEqual(checkGeometry(geometry), []);
});
