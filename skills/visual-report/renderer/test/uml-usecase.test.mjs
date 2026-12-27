import { test } from 'node:test';
import assert from 'node:assert/strict';
import { design, check } from './helpers.mjs';
import { UML } from '../src/uml/plugins.mjs';
import { checkGeometry, checkEdges } from '../src/uml/common.mjs';

const P = UML.usecases;
const draft = (rows) => `@meta kind=explainer date=2026-12-27\n\n# Use cases\n\nOne diagram.\n\n## Which? {#p}\n\nRows.\n\n@usecases id=u title="U"\n${rows.trim()}\n`;
const model = (rows) => check(draft(rows)).doc.directives.find((d) => d.name === 'usecases').uml;
const errors = (rows) => check(draft(rows)).errors.map((e) => e.message);

const LIB = `
| actor member | Member |
| actor clerk | Clerk |
| actor staff | Staff |
| actor bank | Payment Service | right | box |
| system desk | Lending Desk |
| usecase borrow | Borrow Book | desk | due-date check |
| usecase identify | Identify Member | desk |
| usecase fine | Pay Late Fine | desk |
| usecase search | Search Catalogue | desk | | abstract |
| usecase title | Search by Title | desk |
| member -- borrow | 1 | 0..* |
| clerk -- borrow |
| clerk --\\|> staff |
| borrow include identify |
| fine extend borrow | member owes fines | due-date check |
| fine --> bank |
| title --\\|> search |
| member -- search |
`;

test('usecases: a library case is valid and renders inside the budgets with nothing overlapping', async () => {
  assert.deepEqual(errors(LIB), []);
  const { svg, geometry } = await P.render(model(LIB), design);
  assert.deepEqual(checkGeometry(geometry), []);
  assert.deepEqual(checkEdges(svg, geometry), []);
  // every actor and use case is selectable, the subject too
  for (const id of ['member', 'clerk', 'staff', 'bank', 'desk', 'borrow', 'identify', 'fine', 'search', 'title']) assert.match(svg, new RegExp(`class="n [^"]*" data-node="${id}"`), id);
  // include and extend: dashed with an open head; generalization: a hollow triangle; navigable association: open head
  assert.match(svg, /<path class="edge dashed" data-from="borrow" data-to="identify"[^>]*marker-end="url\(#uml-u-open\)"/);
  assert.match(svg, /<path class="edge dashed" data-from="fine" data-to="borrow"[^>]*marker-end="url\(#uml-u-open\)"/);
  assert.match(svg, /data-from="clerk" data-to="staff"[^>]*marker-end="url\(#uml-u-triangle\)"/);
  assert.match(svg, /data-from="fine" data-to="bank"[^>]*marker-end="url\(#uml-u-open\)"/);
  assert.doesNotMatch(svg, /data-from="member" data-to="borrow"[^>]*marker-end/);
  // the extend's condition note, the extension point compartment, the abstract name, the «actor» box
  assert.match(svg, /Condition: \{member owes fines\}/);
  assert.match(svg, /extension point: due-date check/);
  assert.match(svg, />extension points</);
  assert.match(svg, /class="u-italic"[^>]*>Search Catalogue</);
  assert.match(svg, />«actor»</);
  // multiplicities sit beside the line, as free labels
  assert.ok(['1', '0..*'].every((m) => geometry.texts.some((t) => t.str === m && t.owner === null)));
  // the secondary actor stands right of the subject, the primary ones left of it
  const n = (id) => geometry.nodes.find((x) => x.id === id);
  assert.ok(n('bank').x >= n('desk').x + n('desk').w);
  assert.ok(n('member').x + n('member').w <= n('desk').x);
});

test('usecases: check names each authoring mistake with a fix', () => {
  const base = '| actor a | A |\n| actor b | B |\n| system s | S |\n| usecase u | U | s | p1 |\n| usecase v | V | s |\n';
  assert.ok(errors(`${base}| a -- b |`).some((m) => /links an actor and a use case, not two actors/.test(m)));
  assert.ok(errors(`${base}| v extend u | cond | p2 |`).some((m) => /extension point "p2" is not declared on "u"/.test(m)));
  assert.ok(errors(`${base}| usecase w | W | nowhere |`).some((m) => /unknown system "nowhere"/.test(m)));
  assert.ok(errors(`${base}| a --\\|> u |`).some((m) => /two actors or two use cases/.test(m)));
  assert.ok(errors(`${base}| a include u |`).some((m) => /include relates two use cases/.test(m)));
  assert.ok(errors(`${base}| a -- x |`).some((m) => /unknown "x"/.test(m)));
  assert.ok(errors(`${base}| actor a | Again |`).some((m) => /duplicate id "a"/.test(m)));
  assert.ok(errors(`${base}| note n | Text | ghost |`).some((m) => /attaches to unknown "ghost"/.test(m)));
  const fix = check(draft(`${base}| v extend u | cond | p2 |`)).errors.find((e) => /p2/.test(e.message)).fix;
  assert.match(fix, /p1; p2/);
});

test('usecases: a deep actor hierarchy too wide for columns stacks its actors and still fits', async () => {
  const rows = `
| actor a1 | Senior Finance Manager |
| actor a2 | Finance Manager |
| actor a3 | Team Lead |
| actor a4 | Support Agent |
| actor a5 | Employee |
| actor c | Customer | right |
| system s | Refund Desk With A Long Name |
| usecase u1 | Request a Refund | s |
| usecase u2 | Approve a Refund | s |
| usecase u3 | Approve a Small Refund | s |
| usecase u4 | Approve a Large Refund | s |
| usecase u5 | Audit All Refunds | s |
| a1 --\\|> a2 |
| a2 --\\|> a3 |
| a3 --\\|> a4 |
| a4 --\\|> a5 |
| u3 --\\|> u2 |
| u4 --\\|> u2 |
| u5 include u2 |
| a4 -- u1 |
| a1 -- u5 |
| a2 -- u4 |
| a3 -- u3 |
| c -- u1 |
`;
  assert.deepEqual(errors(rows), []);
  const { svg, geometry } = await P.render(model(rows), design);
  assert.deepEqual(checkGeometry(geometry), []);
  assert.deepEqual(checkEdges(svg, geometry), []);
});

test('usecases: the text version states every relation in words', () => {
  const lines = P.twin(model(LIB));
  for (const l of ['Clerk is a kind of Staff.', 'Borrow Book includes Identify Member.', 'Pay Late Fine extends Borrow Book at due-date check when member owes fines.', 'Pay Late Fine navigates to Payment Service.', 'Member takes part in Borrow Book (1 to 0..*).'])
    assert.ok(lines.includes(l), l);
});
