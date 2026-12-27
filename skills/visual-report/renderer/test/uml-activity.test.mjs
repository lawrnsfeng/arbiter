import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parse } from '../src/parse.mjs';
import { validate } from '../src/validate.mjs';
import { loadDesign } from '../src/tokens.mjs';
import { checkGeometry } from '../src/uml/common.mjs';
import activity from '../src/uml/activity.plugin.mjs';

const design = loadDesign();
const run = (block) => {
  const { doc, diagnostics } = parse(`@meta kind=explainer date=2026-12-27\n\n# Case\n\nThis draft shows one case.\n\n## Panel {#p}\n\nOne panel.\n\n${block}\n`, 'case.vr.md');
  const all = [...diagnostics, ...validate(doc, design, { file: 'case.vr.md' })].filter((d) => d.component === '@activity');
  return { model: doc.directives.find((d) => d.name === 'activity')?.uml, errors: all.filter((d) => d.severity === 'error').map((d) => d.message), warnings: all.filter((d) => d.severity === 'warning').map((d) => d.message) };
};
const rendered = async (block) => {
  const r = run(block);
  assert.deepEqual(r.errors, []);
  const out = await activity.render(r.model, design);
  assert.doesNotMatch(out.svg, /NaN|undefined/);
  assert.deepEqual(checkGeometry(out.geometry), []);
  return { ...r, ...out, node: (id) => out.geometry.nodes.find((n) => n.id === id) };
};
const head = '@activity id=t title="T"';

test('every row keyword and flow token maps to its row shape', () => {
  const cases = { 'a --> b': 'flow', 'a ~~> b': 'interrupt', 'a !~> b': 'handler', 'action x': 'action', 'flowfinal x': 'flowfinal', 'pin p': 'pin', 'expansion e': 'expansion', 'lane l': 'lane', 'band b': 'band', 'nonsense x': null, 'a > b': null };
  for (const [c0, shape] of Object.entries(cases)) assert.equal(activity.rowShape([c0]), shape, c0);
});

test('structural errors name the node and say what a control node needs', () => {
  const { errors, warnings } = run(`${head}
| initial s |
| fork f |
| action a | A |
| join j |
| decision d |
| action b | B |
| final e |
| s --> f |
| f --> a |
| a --> j |
| j --> d |
| d --> b | [x] |
| d --> e |
| e --> s |
| b --> b |`);
  assert.ok(errors.includes('fork "f" has 1 incoming and 1 outgoing flows'));
  assert.ok(errors.includes('join "j" has 1 incoming and 1 outgoing flows'));
  assert.ok(errors.includes('initial node "s" has an incoming flow'));
  assert.ok(errors.includes('activity final "e" has an outgoing flow'));
  assert.ok(errors.includes('"b" flows to itself'));
  assert.ok(warnings.includes('branch d --> e has no guard'));
});

test('containers: lanes holding lanes, unknown ids, two [else] branches, frameless parameters, misplaced pins', () => {
  const { errors } = run(`${head}
| lane a | A |
| lane a1 | A1 | a |
| param p | x : X | in |
| decision d | | a |
| action x | X | a1 |
| action y | Y | nowhere |
| pin q | d | out |
| d --> x | [else] |
| d --> y | [else] |
| x --> ghost |`);
  assert.ok(errors.includes('lane "a" holds other lanes'));
  assert.ok(errors.includes('in= names "nowhere", which is not declared'));
  assert.ok(errors.includes('decision "d" has two [else] branches'));
  assert.ok(errors.includes('parameter nodes need the activity frame'));
  assert.ok(errors.includes('a pin sits on an action or an expansion region, not on decision "d"'));
  assert.ok(errors.includes('"ghost" is not declared'));
  assert.ok(errors.includes('action "y" is in no lane'));
});

test('an interrupting edge must leave an interruptible region; a handler body must be an action', () => {
  const { errors } = run(`${head}
| region r |
| accept c | Cancel | r |
| action a | A | r |
| action out | Out |
| merge m |
| a ~~> out |
| c ~~> a |
| out !~> m | Oops |
| c --> m |
| a --> m |
| m --> out |`);
  assert.ok(errors.includes('interrupting edge ends inside the region it interrupts'));
  assert.ok(!errors.some((e) => e.includes('"a" does not start')));
  assert.ok(errors.includes('exception handler body "m" is not an action'));
  const free = run(`${head}\n| action a | A |\n| action b | B |\n| a ~~> b |`);
  assert.ok(free.errors.includes('interrupting edge from "a" does not start in an interruptible region'));
});

test('node budgets: past hard-nodes is an error', () => {
  const rows = Array.from({ length: design.budgets['hard-nodes'] + 1 }, (_, i) => `| action a${i} | Step ${i} |`).join('\n');
  assert.ok(run(`${head}\n${rows}`).errors.some((e) => e.startsWith(`${design.budgets['hard-nodes'] + 1} nodes`)));
});

test('swimlanes: every node lies inside its lane, every lane spans the full height, flows run down', async () => {
  const r = await rendered(`${head}
| lane c | Customer |
| lane s | Sales |
| initial i | | c |
| action a | Place order | c |
| action b | Take order | s |
| action d | Confirm | c |
| final f | | s |
| i --> a |
| a --> b |
| b --> d |
| d --> f |`);
  const [lc, ls] = [r.node('c'), r.node('s')];
  assert.equal(lc.y, ls.y);
  assert.equal(lc.h, ls.h);
  for (const [id, lane] of [['a', lc], ['b', ls], ['d', lc], ['f', ls]]) {
    const n = r.node(id);
    assert.ok(n.x >= lane.x && n.x + n.w <= lane.x + lane.w, `${id} inside its lane`);
    assert.equal(n.parent, lane.id);
  }
  assert.ok(r.node('a').y < r.node('b').y && r.node('b').y < r.node('d').y && r.node('d').y < r.node('f').y);
});

test('a decision-to-merge loop comes back into the merge from the side and keeps its guard on a plate', async () => {
  const r = await rendered(`${head}
| initial i |
| merge m |
| action a | Try |
| decision d |
| final f |
| i --> m |
| m --> a |
| a --> d |
| d --> m | [retry] |
| d --> f | [done] |`);
  const m = r.node('m');
  const loop = /<path class="edge" data-from="d" data-to="m" d="([^"]+)"/.exec(r.svg)[1];
  const [dx, dy] = (/translate\(([-\d.]+) ([-\d.]+)\)/.exec(r.svg) ?? [0, '0', '0']).slice(1).map(Number);
  const end = loop.trim().split(/\s+/).slice(-2).map((v) => Number(v.replace(/^L/, ''))).map((v, i) => v + (i ? dy : dx));
  assert.ok(Math.abs(end[0] - (m.x + m.w)) < 1 && Math.abs(end[1] - (m.y + m.h / 2)) < 1, `loop ends at the merge's right corner, got ${end}`);
  assert.ok(r.geometry.texts.some((t) => t.str === '[retry]' && t.owner === null));
});

test('pins, object nodes and the frame with parameter nodes render inside the budget', async () => {
  const r = await rendered(`@activity id=t title="T" name="Handle order"
| param o | order : Order | in |
| param res | done : Receipt | out |
| action a | Check |
| pin ai | a | in | order |
| pin ao | a | out | ok |
| object x | Order [checked] {ordering=FIFO} |
| call b | Bill |
| action h | Handle decline |
| o --> ai |
| ao --> x |
| x --> b |
| b !~> h | Declined |
| b --> res |`);
  const frame = r.node('t~frame');
  for (const p of ['o', 'res']) {
    const n = r.node(p);
    assert.equal(n.parent, 't~frame');
    assert.ok(n.y < frame.y || n.y + n.h > frame.y + frame.h, `${p} straddles the frame border`);
  }
  assert.ok(r.node('ai~pin').y < r.node('a').y && r.node('ao~pin').y + 10 > r.node('a').y + r.node('a').h);
  assert.match(r.svg, /class="edge a-interrupt" data-from="b" data-to="h"/);
  assert.ok(r.geometry.texts.some((t) => t.str === 'Declined'));
  assert.ok(r.geometry.texts.some((t) => t.str === '[checked]' && t.owner === 'x'));
});

test('left-to-right flow with 2-D partitions and an expansion region keeps every text in place', async () => {
  const r = await rendered(`@activity id=t title="T" flow=right
| lane a | Shop |
| lane b | Bank |
| band d1 | Day 1 |
| band d2 | Day 2 |
| initial i | | a, d1 |
| action x | Send lines | a, d1 |
| pin xo | x | out | lines |
| expansion e | stream | b, d2 |
| pin ei | e | in |
| pin eo | e | out |
| action y | Book line | e |
| action z | Total | a, d2 |
| final f | | a, d2 |
| i --> x |
| xo --> ei |
| ei --> y |
| y --> eo |
| eo --> z |
| z --> f |`);
  assert.ok(r.node('x').x < r.node('e').x && r.node('e').x < r.node('z').x, 'the flow runs left to right');
  assert.equal(r.node('y').parent, 'e');
  assert.ok(r.geometry.texts.some((t) => t.str === '«stream»' && t.owner === 'e'));
  assert.ok(r.node('d1~band').x < r.node('d2~band').x, 'bands become columns when the flow runs right');
});

test('the text version states one fact per line', () => {
  const { model } = run(`${head}\n| lane s | Sales |\n| action a | Take order | s |\n| join j | | s |\n| a --> j | [ok] |`);
  const lines = activity.twin(model);
  assert.ok(lines.includes('Lane Sales'));
  assert.ok(lines.includes('Action "Take order" in lane Sales'));
  assert.ok(lines.includes('Flow: Take order → join j [ok]'));
});

test('three branches leave a decision from three different vertices, each orthogonal', async () => {
  const r = await rendered(`${head}
| initial i |
| decision d |
| action a | Ask for prepayment |
| action b | Refuse |
| fork f |
| action c | Pick |
| action e | Bill |
| join j |
| final z |
| i --> d |
| d --> a | [low] |
| d --> b | [else] |
| d --> f | [ok] |
| f --> c |
| f --> e |
| c --> j |
| e --> j |
| a --> z |
| b --> z |
| j --> z |`);
  const starts = [...r.svg.matchAll(/class="edge" data-from="d" data-to="[a-z]" d="M([\d.]+) ([\d.]+)/g)].map((m) => `${m[1]},${m[2]}`);
  assert.equal(starts.length, 3);
  assert.equal(new Set(starts).size, 3, `branches share a vertex: ${starts}`);
});
