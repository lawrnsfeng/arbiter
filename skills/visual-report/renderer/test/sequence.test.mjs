import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadDesign } from '../src/tokens.mjs';
import { parse } from '../src/parse.mjs';
import { format } from '../src/validate.mjs';
import { paintSequence, sequenceTwin } from '../src/paint-sequence.mjs';
import { check, MINIMAL } from './helpers.mjs';

const design = loadDesign();
const s = {
  id: 'login',
  title: 'Login',
  actors: [
    { id: 'u', label: 'Browser' },
    { id: 'api', label: 'API' },
    { id: 'db', label: 'Database' },
  ],
  items: [
    { type: 'msg', from: 'u', to: 'api', label: 'POST /login', style: 'call' },
    { type: 'phase', label: 'Check password' },
    { type: 'msg', from: 'api', to: 'db', label: 'select user', style: 'call' },
    { type: 'msg', from: 'db', to: 'api', label: 'row', style: 'return' },
    { type: 'msg', from: 'api', to: 'u', label: 'set cookie', style: 'return' },
  ],
};

/** The sequence IR of a draft's rows, as the renderer gets it. */
const seq = (rows) => parse(`@sequence id=s title=S\n${rows.trim()}\n`).doc.directives[0].sequence;
const num = (re, svg) => Number(re.exec(svg)[1]);
// coordinates are rounded to 0.1px when painted
const near = (a, b, msg) => assert.ok(Math.abs(a - b) < 0.15, `${msg ?? ''} ${a} ≠ ${b}`);
const lifeline = (svg, a) => num(new RegExp(`data-node="${a}"[^>]*><path class="lifeline" d="M([\\d.]+)`), svg);
/** Bars inside an actor's group: {x, y, h}, in drawing order. */
const bars = (svg, a) =>
  [...new RegExp(`<g class="actor" data-node="${a}".*?</g>`).exec(svg)[0].matchAll(/<rect class="bar" x="([\d.]+)" y="([\d.]+)" width="10" height="([\d.]+)"/g)].map((m) => ({
    x: +m[1],
    y: +m[2],
    h: +m[3],
  }));
/** Message n's path d, its ends and its row y (a self-message starts 12px above its row). */
const msg = (svg, n) => {
  const d = new RegExp(`data-n="${n}"[^>]*><path class="hit" d="([^"]+)"`).exec(svg)[1];
  const [x1, y] = d.slice(1).split(/[ H]/).map(Number);
  return { d, x1, y: d.includes('V') ? y + 12 : y, x2: Number(/H([\d.]+)$/.exec(d)?.[1]) };
};

test('three actors and four messages give four message paths, returns dashed with open heads', () => {
  const svg = paintSequence(s, design);
  const msgs = svg.match(/<path class="msg[^"]*"[^>]*>/g);
  assert.equal(msgs.length, 4);
  assert.equal(msgs.filter((m) => m.includes('msg dashed')).length, 2);
  assert.ok(msgs.filter((m) => m.includes('msg dashed')).every((m) => m.includes('-ao)')));
  assert.ok(msgs.filter((m) => m.startsWith('<path class="msg"')).every((m) => m.includes('-af)')));
  assert.equal((svg.match(/class="lifeline"/g) || []).length, 3);
  assert.match(svg, /class="phase"/);
  assert.doesNotMatch(svg, /style=/);
});

test('an async message is a solid line with an open head; every message carries its ends, kind and number for selection', () => {
  const a = { ...s, items: [...s.items, { type: 'msg', from: 'api', to: 'db', label: 'audit', style: 'async' }] };
  const svg = paintSequence(a, design);
  assert.match(svg, /<g class="m" data-from="api" data-to="db" data-kind="async" data-n="5"><path class="hit"[^>]*\/><path class="msg" [^>]*-ao\)"/);
  assert.equal((svg.match(/<g class="m" /g) || []).length, 5);
  // the lifeline sits inside its actor, so selecting the actor highlights its lifeline too
  assert.match(svg, /<g class="actor" data-node="db"[^>]*><path class="lifeline"/);
  // async starts no activation bar on the receiver beyond the one its earlier call opened and the return closed
  assert.equal(bars(svg, 'db').length, 1);
});

test('the text twin keeps message order and marks returns', () => {
  assert.deepEqual(sequenceTwin(s), ['Browser → API: POST /login', '— Check password —', 'API → Database: select user', 'Database → API: row (return)', 'API → Browser: set cookie (return)']);
});

const nested = seq(`
| actor f | Finder |
| actor t | Tally |
| actor v | Verifier |
| loop | each candidate |
| t > v | ask for a vote |
| alt | [ok] |
| v > t | TRUE_POSITIVE | return |
| else | rejected |
| v > t | FALSE_POSITIVE | return |
| end |
| end |
| t > f | tally | async |
`);

test('an alt nested in a loop draws two frames, the loop around the alt, with a dashed split and every guard', () => {
  const svg = paintSequence(nested, design);
  const frames = [...svg.matchAll(/<g class="frag" data-op="(\w+)"><rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"\/>(.*?)<\/g>/g)].map((m) => ({
    op: m[1],
    l: +m[2],
    t: +m[3],
    r: +m[2] + +m[4],
    b: +m[3] + +m[5],
    seps: (m[6].match(/class="sep"/g) || []).length,
  }));
  assert.deepEqual(
    frames.map((f) => [f.op, f.seps]),
    [
      ['loop', 0],
      ['alt', 1],
    ],
  );
  const [loop, alt] = frames;
  assert.ok(loop.l < alt.l && loop.t < alt.t && loop.r > alt.r && loop.b > alt.b, 'the loop frame encloses the alt frame');
  // frames span the touched lifelines only: the Finder lifeline stays outside both
  assert.ok(lifeline(svg, 'f') < loop.l && lifeline(svg, 't') > alt.l && lifeline(svg, 'v') < alt.r);
  // the bracketed guard keeps one pair of brackets; else carries its own guard
  for (const g of ['[each candidate]', '[ok]', '[rejected]']) assert.ok(svg.includes(`<text class="guard"`) && svg.includes(`>${g}</text>`), g);
  assert.doesNotMatch(svg, /\[\[ok\]\]/);
  // each message is below its operand's guard and inside its frame
  assert.ok(msg(svg, 2).y > alt.t + 32 && msg(svg, 3).y < alt.b && msg(svg, 4).y > loop.b);
  assert.match(svg, /data-n="2" data-in="loop \[each candidate\] › alt \[ok\]"/);
  assert.match(svg, /data-n="3" data-in="loop \[each candidate\] › alt \[rejected\]"/);
  assert.match(svg, /data-n="1" data-in="loop \[each candidate\]"/);
  assert.doesNotMatch(svg, /data-n="4" data-in/);
});

test('the text twin and <desc> indent fragment bodies and close each fragment by name', () => {
  const n = '\u00a0';
  assert.deepEqual(sequenceTwin(nested), [
    'loop [each candidate]:',
    `${n.repeat(3)}Tally → Verifier: ask for a vote`,
    `${n.repeat(3)}alt [ok]:`,
    `${n.repeat(6)}Verifier → Tally: TRUE_POSITIVE (return)`,
    `${n.repeat(3)}else [rejected]:`,
    `${n.repeat(6)}Verifier → Tally: FALSE_POSITIVE (return)`,
    `${n.repeat(3)}end alt`,
    'end loop',
    'Tally → Finder: tally (async)',
  ]);
  assert.match(paintSequence(nested, design), /<desc [^>]*>loop \[each candidate\]:; Tally → Verifier: ask for a vote; alt \[ok\]:;/);
});

test('a return in each alt operand ends the same activation, at the last answer', () => {
  const svg = paintSequence(nested, design);
  const [v] = bars(svg, 'v');
  assert.equal(bars(svg, 'v').length, 1);
  assert.equal(v.y, msg(svg, 1).y - 2);
  assert.equal(v.y + v.h, msg(svg, 3).y + 2);
  // the else operand's return leaves from the bar's left edge, not the lifeline
  near(msg(svg, 3).x1, lifeline(svg, 'v') - 5);
});

test('activations stack: a nested call into an active lifeline and a self-call each sit one step right, messages meet bar edges', () => {
  const svg = paintSequence(
    seq(`
| actor u | Browser |
| actor api | API |
| actor db | Database |
| u > api | POST /login |
| api > api | check rate |
| api > db | select user |
| db > api | row | return |
| api > api | hash | return |
| api > u | cookie | return |
`),
    design,
  );
  const x = lifeline(svg, 'api');
  const [outer, self] = bars(svg, 'api');
  // outer bar: from the POST to the cookie reply; the self-call bar nests 5px right until its own return
  near(outer.x, x - 5);
  assert.deepEqual([outer.y, outer.y + outer.h], [msg(svg, 1).y - 2, msg(svg, 6).y + 2]);
  near(self.x, x);
  assert.deepEqual([self.y, self.y + self.h], [msg(svg, 2).y - 2, msg(svg, 5).y + 2]);
  // POST ends at the outer bar's left edge (2px short for the arrowhead)
  near(msg(svg, 1).x2, x - 5 - 2);
  // select user leaves the nested self bar's right edge; the row returns to it
  near(msg(svg, 3).x1, x + 10);
  near(msg(svg, 4).x2, x + 10 + 2);
  // the self return loops from the nested bar back to the outer bar's right edge
  near(msg(svg, 5).x1, x + 10);
  near(msg(svg, 5).x2, x + 5 + 2);
  // the cookie reply leaves the outer bar, which the self return closed down to
  near(msg(svg, 6).x1, x - 5);
  assert.equal(bars(svg, 'db').length, 1);
  assert.equal(bars(svg, 'u').length, 0);
});

test('a call with no return ends at the last message its receiver touched before the caller sent again, else at the next message', () => {
  const svg = paintSequence(
    seq(`
| actor a | A |
| actor b | B |
| actor c | C |
| a > b | start |
| b > c | ask |
| c > b | answer | return |
| a > c | next |
| c > c | note |
`),
    design,
  );
  // b's bar: no return to a; a sends "next", so it ends at the last message b touched (c's answer)
  const [b] = bars(svg, 'b');
  assert.deepEqual([b.y, b.y + b.h], [msg(svg, 1).y - 2, msg(svg, 3).y + 2]);
  // c's bar from "next" is never answered: it ends at the last message c touched (its own note)
  const cs = bars(svg, 'c');
  const next = cs.find((x) => x.y === msg(svg, 4).y - 2);
  assert.equal(next.y + next.h, msg(svg, 5).y + 2);
  // the unanswered self-call is a short nested bar on its own row
  const note = cs.find((x) => x.y === msg(svg, 5).y - 2);
  assert.equal(note.h, 8 + 4);
  near(note.x, lifeline(svg, 'c') - 5 + 5);
  // a receiver that touches nothing before its caller sends again: the bar ends at the next message
  const idle = paintSequence(seq('| actor a | A |\n| actor b | B |\n| actor c | C |\n| a > b | go |\n| a > c | other |'), design);
  assert.equal(bars(idle, 'b')[0].y + bars(idle, 'b')[0].h, msg(idle, 2).y + 2);
  // a call with nothing after it ends 8px below its row
  const tail = paintSequence(seq('| actor a | A |\n| actor b | B |\n| a > b | go |'), design);
  assert.equal(bars(tail, 'b')[0].h, 8 + 4);
});

test('the wider of a frame and its guards sets the svg width, and a wide sequence still scrolls on a phone', () => {
  const wide = paintSequence(seq('| actor a | A |\n| actor b | B |\n| opt | a guard much longer than the two columns it spans |\n| a > b | go |\n| end |'), design);
  const W = num(/viewBox="0 0 (\d+)/, wide);
  const rect = /<g class="frag" data-op="opt"><rect x="([\d.]+)" y="[\d.]+" width="([\d.]+)"/.exec(wide);
  assert.ok(+rect[1] + +rect[2] <= W);
  assert.match(wide, /class="vr-seq vr-x"/);
});

/** A minimal explainer with one sequence panel; returns the errors of the draft with `rows` as the sequence body. */
const seqErrors = (rows) => {
  const text = `${MINIMAL.explainer}\n## How does a call run? {#flow}\n\n@sequence id=calls title="Calls"\n| actor a | A |\n| actor b | B |\n${rows.trim()}\n`;
  return { text, errors: check(text).errors };
};
const lineOf = (text, needle) => text.split('\n').findIndex((l) => l.includes(needle)) + 1;

for (const [name, rows, needle, re] of [
  ['else outside an alt', '| loop | each |\n| a > b | go |\n| else | x |\n| a > b | go |\n| end |', '| else |', /else outside an alt \(inside loop\)/],
  ['end with no open fragment', '| a > b | go |\n| end |', '| end |', /end closes no fragment/],
  ['an unclosed fragment', '| a > b | go |\n| opt | cached |\n| b > a | hit | return |', '| opt |', /opt is never closed/],
  ['an empty operand', '| alt | ok |\n| a > b | go |\n| else | failed |\n| end |', '| else |', /else operand holds no message/],
  ['an empty fragment', '| loop | each |\n| end |\n| a > b | go |', '| loop |', /loop operand holds no message/],
  ['an alt with no guard', '| alt |\n| a > b | go |\n| end |', '| alt |', /alt has no guard/],
  ['a loop with no guard', '| loop | |\n| a > b | go |\n| end |', '| loop |', /loop has no guard/],
  ['a phase inside a fragment', '| opt | cached |\n| phase | Warm |\n| a > b | go |\n| end |', '| phase |', /phase inside opt/],
  ['fragments three deep', '| loop | x |\n| opt | y |\n| alt | z |\n| a > b | go |\n| end |\n| end |\n| end |', '| alt |', /alt nests 3 fragments deep \(budget 2\)/],
]) {
  test(`a sequence with ${name} is one error at its row, with a fix`, () => {
    const { text, errors } = seqErrors(rows);
    assert.equal(errors.length, 1, errors.map(format).join('\n'));
    assert.equal(errors[0].line, lineOf(text, needle));
    assert.match(errors[0].message, re);
    assert.ok(errors[0].fix.length > 3);
  });
}

test('alt with a guardless else, opt and loop nested two deep pass', () => {
  assert.deepEqual(seqErrors('| loop | each |\n| alt | ok |\n| a > b | go |\n| else |\n| b > a | no | return |\n| end |\n| end |').errors.map(format), []);
});

test('fragment rows count toward the message budget', () => {
  const rows = Array.from({ length: 7 }, () => '| opt | x |\n| a > b | go |\n| end |').join('\n');
  const { warnings } = check(seqErrors(rows).text);
  assert.equal(
    warnings.some((w) => /14 messages and fragment rows is over the budget/.test(w.message)),
    false,
  );
  const more = Array.from({ length: 8 }, () => '| opt | x |\n| a > b | go |\n| end |').join('\n');
  assert.ok(check(seqErrors(more).text).warnings.some((w) => /16 messages and fragment rows is over the budget/.test(w.message)));
});

test('a call left unanswered in one alt operand ends at the else separator, not in the next operand', () => {
  const svg = paintSequence(seq('| actor a | A |\n| actor b | B |\n| actor c | C |\n| alt | x |\n| a > b | c |\n| else | y |\n| a > c | x |\n| end |'), design);
  const sep = num(/<path class="sep" d="M[\d.]+ ([\d.]+)/, svg);
  const [b] = bars(svg, 'b');
  assert.equal(b.y + b.h, sep + 2);
  assert.ok(b.y + b.h < msg(svg, 2).y - 2, 'the bar stops above the else operand');
});

test('a return inside an opt reopens the caller\'s bar after the opt, so a later return still leaves the bar', () => {
  const svg = paintSequence(seq('| actor a | A |\n| actor b | B |\n| a > b | go |\n| opt | cached |\n| b > a | hit | return |\n| end |\n| b > a | fresh | return |'), design);
  const bs = bars(svg, 'b');
  assert.equal(bs.length, 1);
  assert.equal(bs[0].y + bs[0].h, msg(svg, 3).y + 2);
  near(msg(svg, 3).x1, lifeline(svg, 'b') - 5);
});

test('a loop body that returns does not end the caller\'s bar for good', () => {
  const svg = paintSequence(seq('| actor a | A |\n| actor b | B |\n| a > b | go |\n| loop | each page |\n| b > a | page | return |\n| end |\n| b > a | done | return |'), design);
  const [b] = bars(svg, 'b');
  assert.equal(b.y + b.h, msg(svg, 3).y + 2);
});

test('each guard sits on a canvas plate as wide as its text, so a bar never shows through it', () => {
  const svg = paintSequence(nested, design);
  const plates = [...svg.matchAll(/<rect class="guard-bg" x="([\d.]+)" y="[\d.]+" width="([\d.]+)" height="[\d.]+"\/><text class="guard" x="([\d.]+)"[^>]*>([^<]+)</g)];
  assert.deepEqual(
    plates.map((m) => m[4]),
    ['[each candidate]', '[ok]', '[rejected]'],
  );
  for (const m of plates) assert.ok(+m[1] < +m[3] && +m[2] > 10);
});

test('a guard over label-chars warns at its row', () => {
  const long = 'x'.repeat(design.budgets['label-chars'] + 1);
  const { text } = seqErrors(`| opt | ${long} |\n| a > b | go |\n| end |`);
  const { warnings, errors } = check(text);
  assert.deepEqual(errors.map(format), []);
  const w = warnings.find((x) => /guard over/.test(x.message));
  assert.equal(w.line, lineOf(text, '| opt |'));
});
