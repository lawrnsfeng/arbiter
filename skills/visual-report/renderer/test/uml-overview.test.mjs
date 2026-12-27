import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parse } from '../src/parse.mjs';
import { validate } from '../src/validate.mjs';
import { loadDesign } from '../src/tokens.mjs';
import { checkGeometry } from '../src/uml/common.mjs';
import overview from '../src/uml/overview.plugin.mjs';

const design = loadDesign();
const run = (block) => {
  const { doc, diagnostics } = parse(`@meta kind=explainer date=2026-12-27\n\n# Case\n\nThis draft shows one case.\n\n## Panel {#p}\n\nOne panel.\n\n${block}\n`, 'case.vr.md');
  const all = [...diagnostics, ...validate(doc, design, { file: 'case.vr.md' })].filter((d) => d.component === '@overview');
  return { model: doc.directives.find((d) => d.name === 'overview')?.uml, errors: all.filter((d) => d.severity === 'error').map((d) => d.message), warnings: all.filter((d) => d.severity === 'warning').map((d) => d.message) };
};

test('message rows belong to the sd row above them; a stray or self message is an error', () => {
  const { model, errors } = run(`@overview id=o title="O"
| :A > :B | lost |
| initial i |
| sd s | Talk |
| :A > :B | hello |
| :B > :A | hi | return |
| :A > :A | think |
| ref r | Other |
| sd empty | Nothing |
| i --> s |
| s --> r |
| r --> empty |`);
  const s = model.els.find((e) => e.id === 's');
  assert.deepEqual(s.messages.map((x) => x.label), ['hello', 'hi', 'think']);
  assert.ok(errors.includes('message row outside an sd node'));
  assert.ok(errors.includes('self message :A > :A in an inline interaction'));
  assert.ok(errors.includes('inline interaction "empty" has no messages'));
});

test('control nodes keep the activity rules: a join needs two flows in, a decision guarded branches', () => {
  const { errors, warnings } = run(`@overview id=o title="O"
| initial i |
| ref a | A |
| join j |
| decision d |
| final f |
| i --> a |
| a --> j |
| j --> d |
| d --> f | [x] |
| d --> a |`);
  assert.ok(errors.includes('join "j" has 1 incoming and 1 outgoing flows'));
  assert.ok(warnings.includes('branch d --> a has no guard'));
});

test('an inline interaction is a small sequence diagram inside the overview sd frame', async () => {
  const { model, errors } = run(`@overview id=o title="O" name="Buy" lifelines=":Shop, :Bank"
| initial i |
| sd pay | Pay |
| :Shop > :Bank | authorise(card) |
| :Bank > :Shop | ok | return |
| :Shop > :Bank | log | async |
| ref ship | Ship order |
| final f |
| i --> pay |
| pay --> ship |
| ship --> f |`);
  assert.deepEqual(errors, []);
  const { svg, geometry } = await overview.render(model, design);
  assert.doesNotMatch(svg, /NaN|undefined/);
  assert.deepEqual(checkGeometry(geometry), []);
  assert.ok(geometry.texts.some((t) => t.str === 'sd Buy lifelines :Shop, :Bank' && t.owner === 'o~frame'));
  assert.ok(geometry.texts.some((t) => t.str === 'sd Pay' && t.owner === 'pay'));
  assert.ok(geometry.texts.some((t) => t.str === 'ref' && t.owner === 'ship'));
  assert.equal((svg.match(/class="o-head"/g) || []).length, 2);
  assert.match(svg, /class="o-msg"[^>]*marker-end="url\(#uml-o-filled\)"/);
  assert.match(svg, /class="o-msg dashed"[^>]*marker-end="url\(#uml-o-open\)"/);
  const pay = geometry.nodes.find((n) => n.id === 'pay');
  const msg = geometry.texts.find((t) => t.str === 'authorise(card)');
  assert.ok(msg.x >= pay.x && msg.x + msg.w <= pay.x + pay.w, 'message label stays inside its sd frame');
  for (const n of geometry.nodes.filter((x) => x.id !== 'o~frame')) assert.equal(n.parent, 'o~frame');
});

test('the text version lists interactions, their messages and the guarded flows', () => {
  const { model } = run(`@overview id=o title="O"\n| sd s | Talk |\n| :A > :B | hello |\n| decision d |\n| ref r | Next |\n| final f |\n| s --> d |\n| d --> r | [yes] |\n| d --> f | [else] |\n| r --> f |`);
  const lines = overview.twin(model);
  assert.ok(lines.includes('Inline interaction sd Talk'));
  assert.ok(lines.includes('In Talk: :A → :B: hello'));
  assert.ok(lines.includes('Flow: decision d → ref Next [yes]'));
});
