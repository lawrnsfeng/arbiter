import { test } from 'node:test';
import assert from 'node:assert/strict';
import { design, check } from './helpers.mjs';
import { UML } from '../src/uml/plugins.mjs';
import { checkGeometry, checkEdges } from '../src/uml/common.mjs';
import { seqCompare } from '../src/uml/communication.plugin.mjs';

const P = UML.communication;
const draft = (rows) => `@meta kind=explainer date=2026-12-27\n\n# Messages\n\nOne diagram.\n\n## Which? {#p}\n\nRows.\n\n@communication id=c title="C"\n${rows.trim()}\n`;
const model = (rows) => check(draft(rows)).doc.directives.find((d) => d.name === 'communication').uml;
const diags = (rows) => check(draft(rows));

const PRICE = `
| lifeline clerk | :Clerk | actor |
| lifeline order | :Order |
| lifeline line | line[i]:Order Line |
| lifeline product | :Product |
| clerk > order | 1 | total := price() |
| order > line | 1.1 | sub := price() | *[i=1..n] |
| line > product | 1.1.1 | p := unitPrice() |
| order > line | 1.2 | lineCount() |
| order > order | 1.3 | applyDiscount() |
| order > clerk | 2 | priced(total) | | async |
| order -- product | «local» |
`;

test('communication: sequence numbers order by their parts, not as text', () => {
  const sorted = ['10', '2', '1.10', '1.2', '1b', '1a', '1.1.1', '1', '1.1'].sort(seqCompare);
  assert.deepEqual(sorted, ['1', '1.1', '1.1.1', '1.2', '1.10', '1a', '1b', '2', '10']);
});

test('communication: messages sit beside their links, one arrow per direction, nothing overlapping', async () => {
  const { errors } = diags(PRICE);
  assert.deepEqual(errors, []);
  const { svg, geometry } = await P.render(model(PRICE), design);
  assert.deepEqual(checkGeometry(geometry), []);
  assert.deepEqual(checkEdges(svg, geometry), []);
  // sequence expressions as UML writes them: number, recurrence, colon, message
  for (const t of ['1: total := price()', '1.1 *[i=1..n]: sub := price()', '1.1.1: p := unitPrice()', '1.3: applyDiscount()', '2: priced(total)']) assert.ok(geometry.texts.some((x) => x.str === t), t);
  // order → line carries two messages in one direction: one arrow, both texts, in number order
  const arrows = [...svg.matchAll(/<path class="u-msg[^"]*" data-from="([a-z]+)" data-to="([a-z]+)"[^>]*marker-end="url\(#uml-c-(\w+)\)"/g)].map((x) => `${x[1]}>${x[2]}:${x[3]}`);
  assert.equal(arrows.filter((a) => a.startsWith('order>line')).length, 1);
  const y = (t) => geometry.texts.find((x) => x.str === t).y;
  assert.ok(y('1.1 *[i=1..n]: sub := price()') < y('1.2: lineCount()'));
  // a call has a filled head, a signal an open one; the self link is a loop on its lifeline
  assert.ok(arrows.includes('clerk>order:filled') && arrows.includes('order>clerk:open'));
  assert.match(svg, /<path class="edge u-link" data-from="order" data-to="order"/);
  // a link with no messages still draws, with its label
  assert.match(svg, /<path class="edge u-link" data-from="order" data-to="product"/);
  assert.ok(geometry.texts.some((x) => x.str === '«local»'));
  // every lifeline is selectable
  for (const id of ['clerk', 'order', 'line', 'product']) assert.match(svg, new RegExp(`<g class="n u-lifeline" data-node="${id}"`));
});

test('communication: check names bad numbers, recurrences and references', () => {
  const base = '| lifeline a | :A |\n| lifeline b | :B |\n';
  const has = (rows, re, sev = 'errors') => assert.ok(diags(`${base}${rows}`)[sev].some((d) => re.test(d.message)), `${rows} → ${re}`);
  has('| a > b | 1.x | go() |', /sequence number "1.x" is not valid/);
  has('| a > b | 1 | go() |\n| b > a | 1 | back() |', /"1" is used twice/);
  has('| a > b | 1 | go() | i=1..n |', /recurrence "i=1..n" is not a guard or an iteration/);
  has('| a > c | 1 | go() |', /unknown lifeline "c"/);
  has('| a > b | 2.1 | go() |', /nested in 2, which no message has/, 'warnings');
  has('| a -- b |\n| b -- a | x |', /declared twice/);
  // concurrent threads 1a / 1b are a valid parent for 1a.1
  assert.deepEqual(diags(`${base}| a > b | 1a | go() |\n| b > a | 1a.1 | back() | *\\|\\|[i=1..n] |`).errors, []);
});

test('communication: the text version lists messages in number order', () => {
  const lines = P.twin(model(PRICE));
  const i = (s) => lines.findIndex((l) => l.startsWith(s));
  assert.ok(i('1:') < i('1.1:') && i('1.1:') < i('1.1.1:') && i('1.1.1:') < i('1.2:') && i('1.3:') < i('2:'));
  assert.ok(lines.includes('1.1: :Order calls line[i]:Order Line: sub := price(), repeated *[i=1..n].'));
  assert.ok(lines.includes('2: :Order signals :Clerk: priced(total).'));
});
