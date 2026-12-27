import { test } from 'node:test';
import assert from 'node:assert/strict';
import { splitRow } from '../src/parse.mjs';
import { loadDesign } from '../src/tokens.mjs';
import { checkGeometry } from '../src/uml/common.mjs';
import P from '../src/uml/state.plugin.mjs';
import { check as checkDraft } from './helpers.mjs';

const design = loadDesign();
const model = (text, args = {}) => {
  const rows = text.trim().split('\n').map((l, i) => {
    const cells = splitRow(l);
    return { cells, shape: P.rowShape(cells), line: i + 1 };
  });
  return P.build(rows, { id: 's', title: 'T', ...args });
};
const errors = (text, args) => P.check(model(text, args), { design }).filter((x) => x.severity === 'error').map((x) => x.message);
const render = (text, args) => P.render(model(text, args), design);
const num = (s) => Number(s);

test('row shapes: transitions, notes, elements, behaviours; anything else is unknown', () => {
  assert.equal(P.rowShape(['a --> b', 'go']), 'transition');
  assert.equal(P.rowShape(['note n1', 'text', 'a']), 'note');
  assert.equal(P.rowShape(['deep-history h', '', 'c']), 'element');
  assert.equal(P.rowShape(['entry-point e', 'retry', 'c']), 'element');
  assert.equal(P.rowShape(['paid', 'entry / send receipt']), 'behavior');
  assert.equal(P.rowShape(['paid']), null);
  assert.equal(P.rowShape(['widget w', 'x']), null);
});

test('the directive example validates and renders inside the width budget', async () => {
  const { errors: errs } = checkDraft(`@meta kind=explainer date=2026-12-27\n\n# T\n\nOne diagram.\n\n## Q {#q}\n\nP.\n\n${P.directive.example}\n`);
  assert.deepEqual(errs.map((e) => e.message), []);
  const m = model(P.directive.example.split('\n').slice(1).join('\n'), { direction: 'right' });
  assert.deepEqual(checkGeometry((await P.render(m, design)).geometry), []);
});

test('check: pseudostate rules of UML 2.5.1 ch. 14', () => {
  const e = errors(`
| initial i |
| state a | A |
| state b | B |
| choice c |
| fork f |
| join j |
| final x |
| i --> a | go |
| a --> c |
| c --> a | [ok] |
| c --> b | |
| x --> a |
| a --> f |
| f --> b |
| b --> j |
| j --> a |`);
  assert.ok(e.some((m) => /from initial "i" has a trigger or guard/.test(m)));
  assert.ok(e.some((m) => /branch from choice "c" has no guard/.test(m)));
  assert.ok(e.some((m) => /leaves final state "x"/.test(m)));
  assert.ok(e.some((m) => /fork "f" has 1 outgoing/.test(m)));
  assert.ok(e.some((m) => /join "j" has 1 incoming/.test(m)));
});

test('check: two [else] branches, unbalanced guard, region as an end', () => {
  const e = errors(`
| state a | A |
| region r | | a |
| state b | B | r |
| choice c |
| a --> c |
| c --> a | [else] |
| c --> b | [ else ] |
| a --> r | go [x |`);
  assert.ok(e.some((m) => /two \[else\]/.test(m)));
  assert.ok(e.some((m) => /unbalanced \[ \]/.test(m)));
  assert.ok(e.some((m) => /cannot enter region r/.test(m)));
});

test('check: nesting — regions, submachines, cycles, history, points', () => {
  const e = errors(`
| state c | C |
| region r1 | | c |
| region r2 | | c |
| state a | A | r1 |
| state b | B | r2 |
| state loose | L | c |
| a --> b | go |
| state s | S : Flow |
| state inner | I | s |
| state p | P | q |
| state q | Q | p |
| history h |
| entry-point e | in |
| state z | Z | nowhere |`);
  assert.ok(e.some((m) => /crosses from region "r1" to region "r2" of "c"/.test(m)));
  assert.ok(e.some((m) => /"loose" is directly in "c", which has regions/.test(m)));
  assert.ok(e.some((m) => /inside submachine state "s"/.test(m)));
  assert.ok(e.some((m) => /"p" is nested inside itself/.test(m)));
  assert.ok(e.some((m) => /shallow history "h" is not inside a composite/.test(m)));
  assert.ok(e.some((m) => /entry point "e" sits on no border/.test(m)));
  assert.ok(e.some((m) => /in unknown "nowhere"/.test(m)));
});

test('check: a fork into two regions of one state is legal; transitions inside one region are too', () => {
  assert.deepEqual(errors(`
| initial i |
| state c | C |
| region r1 | | c |
| region r2 | | c |
| state a | A | r1 |
| state a2 | A2 | r1 |
| state b | B | r2 |
| fork f |
| i --> f |
| f --> a |
| f --> b |
| a --> a2 | next |`), []);
});

test('check: behaviours and the protocol variant', () => {
  const e = errors(`
| state a | A |
| a | entry / log |
| a | entry |
| a | [x] / y |
| a | entry [x] / y |
| a --> a | go / act |`, { machine: 'M', protocol: 'yes' });
  assert.ok(e.some((m) => /protocol state machine has no entry, exit or do/.test(m)));
  assert.ok(e.some((m) => /"entry" is not "label \/ behaviour"/.test(m)));
  assert.ok(e.some((m) => /internal transition "\[x\] \/ y" has no trigger/.test(m)));
  assert.ok(e.some((m) => /"entry \[x\]" uses a reserved word/.test(m)));
  assert.ok(e.some((m) => /protocol transition "go \/ act" has an effect/.test(m)));
  assert.deepEqual(errors('| state a | A |\n| a --> a | [p] go() / [q] |', { machine: 'M', protocol: 'yes' }), []);
  assert.ok(errors('| state a | A |', { protocol: 'yes' }).some((m) => /needs the machine name/.test(m)));
});

test('render: entry and exit points sit centred on their composite border', async () => {
  const { svg, geometry } = await render(`
| state c | C |
| entry-point in | retry | c |
| exit-point out | abort | c |
| state a | A | c |
| state o | Outside |
| o --> in | |
| in --> a | |
| a --> out | |
| out --> o | back |`, { direction: 'down' });
  const c = geometry.nodes.find((n) => n.id === 'c');
  for (const id of ['in', 'out']) {
    const p = geometry.nodes.find((n) => n.id === id);
    const cy = p.y + p.h / 2;
    assert.ok(Math.abs(cy - (id === 'in' ? c.y : c.y + c.h)) < 0.6, `${id} centre ${cy} is not on the border of c (${c.y}..${c.y + c.h})`);
  }
  assert.match(svg, /class="st-px"/, 'the exit point carries its cross');
  assert.ok(geometry.texts.some((t) => t.str === 'retry' && t.owner === null));
  assert.deepEqual(checkGeometry(geometry), []);
});

test('render: orthogonal regions split by one dashed line each, children kept inside', async () => {
  const { svg, geometry } = await render(`
| state c | Concurrent |
| region r1 | first | c |
| region r2 | second | c |
| region r3 | third | c |
| initial i1 | | r1 |
| state a | A | r1 |
| initial i2 | | r2 |
| state b | B | r2 |
| initial i3 | | r3 |
| state d | D | r3 |
| i1 --> a |
| i2 --> b |
| i3 --> d |`);
  assert.equal((svg.match(/class="st-sep"/g) || []).length, 2);
  const box = (id) => geometry.nodes.find((n) => n.id === id);
  for (const [kid, reg] of [['a', 'r1'], ['b', 'r2'], ['d', 'r3']]) {
    const k = box(kid);
    const r = box(reg);
    assert.ok(k.x >= r.x && k.y >= r.y && k.x + k.w <= r.x + r.w && k.y + k.h <= r.y + r.h, `${kid} outside ${reg}`);
  }
  assert.deepEqual(checkGeometry(geometry), []);
});

test('render: a guard line ends on the choice diamond rim, not its bounding box', async () => {
  const { svg, geometry } = await render(`
| state a | A |
| choice c |
| state b | B |
| state d | D |
| a --> c | go |
| c --> b | [yes] |
| c --> d | [else] |`, { direction: 'down' });
  const ch = geometry.nodes.find((n) => n.id === 'c');
  const [cx, cy, h] = [ch.x + ch.w / 2, ch.y + ch.h / 2, ch.w / 2];
  let seen = 0;
  for (const m of svg.matchAll(/<path class="edge" data-from="(\w+)" data-to="(\w+)" d="([^"]+)"/g)) {
    const pts = [...m[3].matchAll(/(-?[\d.]+) (-?[\d.]+)/g)].map((q) => [num(q[1]), num(q[2])]);
    const end = m[1] === 'c' ? pts[0] : m[2] === 'c' ? pts.at(-1) : null;
    if (!end) continue;
    seen++;
    assert.ok(Math.abs(Math.abs(end[0] - cx) + Math.abs(end[1] - cy) - h) < 1, `edge ${m[1]}->${m[2]} ends at ${end}, off the diamond rim`);
  }
  assert.equal(seen, 3);
});

test('render: submachine icon, stm frame with {protocol}, history glyph text', async () => {
  const { svg, geometry } = await render(`
| initial i |
| state s | Pay : PaymentFlow |
| state c | C |
| deep-history h | | c |
| state a | A | c |
| i --> s |
| s --> h | [done] |`, { machine: 'Order', protocol: 'yes' });
  assert.match(svg, /class="st-icon"/);
  assert.ok(geometry.texts.some((t) => t.str === 'stm Order {protocol}'));
  assert.ok(geometry.texts.some((t) => t.str === 'H*' && t.owner === 'h'));
  assert.ok(geometry.texts.some((t) => t.str === 'Pay : PaymentFlow' && t.owner === 's'));
  assert.deepEqual(checkGeometry(geometry), []);
});

test('twin: one fact per line, completion transitions named', () => {
  const lines = P.twin(model(`
| initial i |
| state a | Active |
| a | do / work |
| state s | Pay : Flow |
| exit-point x | fail | s |
| final f |
| i --> a |
| a --> s |
| x --> f | |
| note n | Why. | a |`));
  assert.ok(lines.includes('Active (state): do / work'));
  assert.ok(lines.includes('Submachine state Pay, running Flow'));
  assert.ok(lines.includes('Exit point fail on Pay : Flow'));
  assert.ok(lines.includes('Active → Pay : Flow (completion)'));
  assert.ok(lines.includes('initial pseudostate i → Active'));
  assert.ok(lines.includes('Note on Active: Why.'));
});
