import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadDesign } from '../src/tokens.mjs';
import { parse } from '../src/parse.mjs';
import { format } from '../src/validate.mjs';
import { UML } from '../src/uml/plugins.mjs';
import { checkGeometry } from '../src/uml/common.mjs';
import { check, MINIMAL } from './helpers.mjs';

const design = loadDesign();
const P = UML.sequence;
/** The sequence model of a draft's rows, as the renderer gets it. */
const seq = (rows) => parse(`@sequence id=s title=S\n${rows.trim()}\n`).doc.directives[0].uml;
const draw = async (rows) => (await P.render(seq(rows), design)).svg;
const num = (re, svg) => Number(re.exec(svg)[1]);
// coordinates are rounded to 0.1px when painted
const near = (a, b, msg) => assert.ok(Math.abs(a - b) < 0.15, `${msg ?? ''} ${a} ≠ ${b}`);
const BAR = 12;
const NEST = 6;
const group = (svg, a) => new RegExp(`<g class="n actor" data-node="${a}"[^>]*>.*?</g>`).exec(svg)[0];
const lifeline = (svg, a) => num(/<path class="sq-life" d="M([\d.]+)/, group(svg, a));
/** Bars inside a lifeline's group: {x, y, end}, in drawing order. */
const bars = (svg, a) => [...group(svg, a).matchAll(/<rect class="sq-act" x="([\d.]+)" y="([\d.]+)" width="12" height="([\d.]+)"/g)].map((m) => ({ x: +m[1], y: +m[2], end: +m[2] + +m[3] }));
/** Message n's path: its ends and its row y (a self message's first point). */
const msg = (svg, n) => {
  const d = new RegExp(`data-n="${n}"[^>]*><path class="hit" d="([^"]+)"`).exec(svg)[1];
  const [x1, y] = /^M(-?[\d.]+) (-?[\d.]+)/.exec(d).slice(1).map(Number);
  const self = /L(-?[\d.]+) (-?[\d.]+)$/.exec(d);
  return self ? { d, x1, y, x2: +self[1], yEnd: +self[2], self: true } : { d, x1, y, x2: Number(/H(-?[\d.]+)$/.exec(d)[1]), yEnd: y, self: false };
};
const line = (svg, n) => new RegExp(`<g class="m"[^>]*data-n="${n}"[^>]*>.*?</g>`).exec(svg)[0];

const login = `| actor u | Browser |
| actor api | API |
| actor db | Database |
| u > api | POST /login |
| phase | Check password |
| api > db | select user |
| db > api | row | return |
| api > u | set cookie | return |`;

test('calls are solid with filled heads, replies dashed with open heads, inside an sd frame with lifelines', async () => {
  const svg = await draw(login);
  const paths = svg.match(/<path class="edge sq-msg[^"]*"[^>]*>/g);
  assert.equal(paths.length, 4);
  const replies = paths.filter((m) => m.includes('sq-dashed'));
  assert.equal(replies.length, 2);
  assert.ok(replies.every((m) => m.includes('-open)')));
  assert.ok(paths.filter((m) => !m.includes('sq-dashed')).every((m) => m.includes('-filled)')));
  assert.equal((svg.match(/class="sq-life"/g) || []).length, 3);
  assert.match(svg, /class="sq-phase"/);
  assert.match(svg, />sd S</);
  assert.doesNotMatch(svg, /style=/);
});

test('async is solid with an open head, create dashed with an open head; every message carries its ends, kind and number', async () => {
  const svg = await draw(`${login}\n| api > db | audit | async |\n| actor t | Token |\n| api > t | new() | create |`);
  assert.match(line(svg, 5), /<g class="m" data-from="api" data-to="db" data-kind="async" data-n="5"><path class="hit"[^>]*\/><path class="edge sq-msg" data-from="api" data-to="db" [^>]*-open\)"/);
  assert.match(line(svg, 6), /class="edge sq-msg sq-dashed"[^>]*-open\)"/);
  assert.equal((svg.match(/<g class="m" /g) || []).length, 6);
  // the lifeline and its bars sit inside its group, so selecting the lifeline highlights them too
  assert.match(group(svg, 'db'), /class="sq-life"/);
  // async starts no bar beyond the one the earlier call opened and the return closed
  assert.equal(bars(svg, 'db').length, 1);
});

test('a created lifeline\'s head sits on the create message, which ends at the head\'s side', async () => {
  const svg = await draw('| actor a | A |\n| actor b | b:Basket |\n| a > a | prepare |\n| a > b | new() | create |\n| a > b | add(item) |');
  const m = msg(svg, 2);
  const head = /<rect class="box sq-head" x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"/.exec(group(svg, 'b'));
  near(m.x2, +head[1], 'the create arrow ends at the head');
  near(m.y, +head[2] + +head[4] / 2, 'the head is centred on the create row');
  const top = /<rect class="box sq-head" x="[\d.]+" y="([\d.]+)"/.exec(group(svg, 'a'))[1];
  assert.ok(+head[2] > +top + 40, 'the created head starts mid-diagram');
});

test('a delete message ends its target in an X where the lifeline stops; destroy ends a lifeline by itself', async () => {
  const svg = await draw('| actor a | A |\n| actor b | B |\n| actor c | C |\n| a > b | go |\n| a > b | close | delete |\n| destroy c |');
  const y = msg(svg, 2).y;
  assert.match(line(svg, 2), /class="sq-x"/);
  assert.match(group(svg, 'b'), new RegExp(`class="sq-life" d="M[\\d.]+ [\\d.]+ V${y}"`));
  assert.match(group(svg, 'c'), /class="sq-x"/);
  // b's bar from "go" ends at its destruction
  assert.ok(bars(svg, 'b')[0].end <= y);
});

test('found and lost messages end in a dot; gates run to the frame edge', async () => {
  const svg = await draw('| actor a | A |\n| actor b | B |\n| * > a | start() |\n| a > b | go | async |\n| b > * | ping | async |\n| a > ] | done |\n| [ > b | poke | async |');
  assert.match(line(svg, 1), /class="sq-dot" cx="([\d.]+)"/);
  assert.ok(num(/class="sq-dot" cx="([\d.]+)"/, line(svg, 1)) < lifeline(svg, 'a'));
  assert.ok(num(/class="sq-dot" cx="([\d.]+)"/, line(svg, 3)) > lifeline(svg, 'b'));
  const sd = /<rect class="u-frame sq-sd" x="([\d.]+)" y="[\d.]+" width="([\d.]+)"/.exec(svg);
  near(msg(svg, 4).x2, +sd[1] + +sd[2], 'the out gate is on the right frame edge');
  near(msg(svg, 5).x1, +sd[1], 'the in gate is on the left frame edge');
  // the found call opens a bar on its receiver
  assert.equal(bars(svg, 'a').length, 1);
});

test('the text twin lists the lifelines, keeps message order and marks every kind', () => {
  assert.deepEqual(P.twin(seq(login)), ['Lifelines: Browser, API, Database', 'Browser → API: POST /login', '— Check password —', 'API → Database: select user', 'Database → API: row (return)', 'API → Browser: set cookie (return)']);
  assert.deepEqual(P.twin(seq('| actor a | Clerk | actor |\n| * > a | start |\n| a > * | gone | async |\n| [ > a | in |')).slice(0, 4), ['Lifelines: Clerk (actor)', '(found) → Clerk: start', 'Clerk → (lost): gone (async)', '(frame edge) → Clerk: in']);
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
const frames = (svg) =>
  [...svg.matchAll(/<g class="sq-frag" data-op="(\w+)"><rect class="u-frame" x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"\/>(.*?)<\/g>/g)].map((m) => ({
    op: m[1],
    l: +m[2],
    t: +m[3],
    r: +m[2] + +m[4],
    b: +m[3] + +m[5],
    seps: (m[6].match(/class="sq-sep"/g) || []).length,
  }));

test('an alt nested in a loop draws two frames, the loop around the alt, with a dashed split and every guard', async () => {
  const { svg, geometry } = await P.render(nested, design);
  const fs = frames(svg);
  assert.deepEqual(
    fs.map((f) => [f.op, f.seps]),
    [
      ['loop', 0],
      ['alt', 1],
    ],
  );
  const [loop, alt] = fs;
  assert.ok(loop.l < alt.l && loop.t < alt.t && loop.r > alt.r && loop.b > alt.b, 'the loop frame encloses the alt frame');
  // frames span the touched lifelines only, clear of their bars: the Finder lifeline stays outside both
  assert.ok(lifeline(svg, 'f') < loop.l && lifeline(svg, 't') - BAR > alt.l && lifeline(svg, 'v') + BAR < alt.r);
  // the bracketed guard keeps one pair of brackets; else carries its own guard, on a plate
  for (const g of ['[each candidate]', '[ok]', '[rejected]']) assert.match(svg, new RegExp(`<rect class="u-plate"[^>]*/><text class="u-body sq-guard"[^>]*>${g.replace(/[[\]]/g, '\\$&')}</text>`));
  assert.doesNotMatch(svg, /\[\[ok\]\]/);
  // each message is inside its frame, the async tally below the loop
  assert.ok(msg(svg, 2).y > alt.t + 30 && msg(svg, 3).y < alt.b && msg(svg, 4).y > loop.b);
  assert.match(svg, /data-n="2" data-in="loop \[each candidate\] › alt \[ok\]"/);
  assert.match(svg, /data-n="3" data-in="loop \[each candidate\] › alt \[rejected\]"/);
  assert.match(svg, /data-n="1" data-in="loop \[each candidate\]"/);
  assert.doesNotMatch(svg, /data-n="4" data-in/);
  assert.deepEqual(checkGeometry(geometry), []);
  // nested frames are nodes with their parent, for the geometry checks
  const alt2 = geometry.nodes.find((n) => n.id === 'frag-2');
  assert.equal(alt2.parent, 'frag-1');
});

test('the text twin and <desc> indent fragment bodies and close each fragment by name', async () => {
  const n = '\u00a0';
  assert.deepEqual(P.twin(nested), [
    'Lifelines: Finder, Tally, Verifier',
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
  assert.match((await P.render(nested, design)).svg, /<desc [^>]*>Lifelines: Finder, Tally, Verifier; loop \[each candidate\]:; Tally → Verifier: ask for a vote; alt \[ok\]:;/);
});

test('every operator draws its own pentagon: loop bounds, ignore and consider with their message list, par operands without guards', async () => {
  const svg = await draw('| actor a | A |\n| actor b | B |\n| loop(1,3) | declined |\n| a > b | try |\n| end |\n| ignore | ping, pong |\n| par |\n| a > b | x | async |\n| else |\n| b > a | y | async |\n| end |\n| end |\n| consider | {alert} |\n| a > b | alert | async |\n| end |');
  for (const t of ['loop(1,3)', 'ignore {ping, pong}', 'par', 'consider {alert}']) assert.match(svg, new RegExp(`class="u-tag"[^>]*>${t.replace(/[(){}]/g, '\\$&')}</text>`));
  assert.match(svg, />\[declined\]</);
  assert.doesNotMatch(svg, />\[else\]</);
});

test('a ref frame spans exactly the lifelines it names, its name centred', async () => {
  const { svg, geometry } = await P.render(seq('| actor a | A |\n| actor b | B |\n| actor c | C |\n| a > b | go |\n| ref b c | Reserve stock |\n| ref | Audit |'), design);
  const refs = geometry.nodes.filter((n) => n.id.startsWith('ref-'));
  assert.equal(refs.length, 2);
  const [bc, all] = refs;
  assert.ok(bc.x < lifeline(svg, 'b') && bc.x > lifeline(svg, 'a') && bc.x + bc.w > lifeline(svg, 'c'));
  assert.ok(all.x < lifeline(svg, 'a'));
  assert.match(svg, /class="u-name" x="[\d.]+" y="[\d.]+" text-anchor="middle">Reserve stock</);
});

test('notes, state invariants, time and duration constraints and a general ordering render without overlaps', async () => {
  const { svg, geometry } = await P.render(
    seq(`
| actor u | User | actor |
| actor atm | :ATM |
| state atm | Idle |
| u > atm | insert | async | card |
| time | t=now |
| atm > u | askPin | async | ask |
| note | shown at once |
| u > atm | pin | async | pin |
| time | {t..t+3} | receive |
| duration card pin | {0..9 s} |
| order ask pin |
| state atm | {tries <= 3} |
| note atm | logs every try |
`),
    design,
  );
  assert.deepEqual(checkGeometry(geometry), []);
  for (const t of ['Idle', 't=now', 'shown at once', '{t..t+3}', '{0..9 s}', '{tries &lt;= 3}', 'logs every try']) assert.ok(svg.includes(`>${t}</text>`), t);
  assert.match(svg, /class="sq-ord"/);
  assert.match(svg, /class="sq-fig"/);
  assert.equal(geometry.nodes.filter((n) => n.id.startsWith('note-')).length, 2);
});

test('a return in each alt operand ends the same activation, at the last answer', async () => {
  const svg = (await P.render(nested, design)).svg;
  const [v] = bars(svg, 'v');
  assert.equal(bars(svg, 'v').length, 1);
  assert.equal(v.y, msg(svg, 1).y);
  near(v.end, msg(svg, 3).y);
  // the else operand's return leaves from the bar's left edge, not the lifeline
  near(msg(svg, 3).x1, lifeline(svg, 'v') - BAR / 2);
});

test('activations stack: a nested call into an active lifeline and a self call each sit one step right, messages meet bar edges', async () => {
  const svg = await draw(`
| actor u | Browser |
| actor api | API |
| actor db | Database |
| u > api | POST /login |
| api > api | check rate |
| api > db | select user |
| db > api | row | return |
| api > api | hash | return |
| api > u | cookie | return |
`);
  const x = lifeline(svg, 'api');
  const [outer, self] = bars(svg, 'api');
  near(outer.x, x - BAR / 2);
  assert.deepEqual([outer.y, outer.end], [msg(svg, 1).y, msg(svg, 6).y]);
  // the self call's bar starts where the loop comes back, one step right, and ends where its return leaves
  near(self.x, x - BAR / 2 + NEST);
  assert.deepEqual([self.y, self.end], [msg(svg, 2).yEnd, msg(svg, 5).y]);
  near(msg(svg, 1).x2, x - BAR / 2);
  // select user leaves the nested bar's right edge; the row returns to it
  near(msg(svg, 3).x1, x + NEST + BAR / 2);
  near(msg(svg, 4).x2, x + NEST + BAR / 2);
  // the self return loops from the nested bar back to the outer bar's right edge
  near(msg(svg, 5).x1, x + NEST + BAR / 2);
  near(msg(svg, 5).x2, x + BAR / 2);
  near(msg(svg, 6).x1, x - BAR / 2);
  assert.equal(bars(svg, 'db').length, 1);
  assert.equal(bars(svg, 'u').length, 0);
});

test('recursion nests one step per level', async () => {
  const svg = await draw('| actor a | A |\n| actor p | P |\n| a > p | price |\n| p > p | priceFor(2) |\n| p > p | priceFor(1) |\n| p > p | base | return |\n| p > p | x | return |\n| p > a | y | return |');
  const x = lifeline(svg, 'p');
  assert.deepEqual(
    bars(svg, 'p').map((b) => Math.round((b.x - x + BAR / 2) / NEST)),
    [0, 1, 2],
  );
});

test('a call with no return ends at the last message its receiver touched before the caller sent again, else at the next message', async () => {
  const svg = await draw(`
| actor a | A |
| actor b | B |
| actor c | C |
| a > b | start |
| b > c | ask |
| c > b | answer | return |
| a > c | next |
| c > c | note |
`);
  const [b] = bars(svg, 'b');
  near(b.y, msg(svg, 1).y);
  near(b.end, msg(svg, 3).y);
  const cs = bars(svg, 'c');
  const next = cs.find((x) => x.y === msg(svg, 4).y);
  // the unanswered self call is a short nested bar below its loop, and the bar it runs on reaches past it
  const note = cs.find((x) => x.y === msg(svg, 5).yEnd);
  near(note.end - note.y, 24);
  near(next.end, note.end);
  const idle = await draw('| actor a | A |\n| actor b | B |\n| actor c | C |\n| a > b | go |\n| a > c | other |');
  near(bars(idle, 'b')[0].end, msg(idle, 2).y);
  const tail = await draw('| actor a | A |\n| actor b | B |\n| a > b | go |');
  near(bars(tail, 'b')[0].end - bars(tail, 'b')[0].y, 18);
});

test('the wider of a frame and its guards sets the svg width, and a wide sequence scrolls on a phone', async () => {
  const wide = await draw('| actor a | A |\n| actor b | B |\n| opt | a guard much longer than the two narrow columns it spans here |\n| a > b | go |\n| end |');
  const W = num(/viewBox="0 0 (\d+)/, wide);
  const [f] = frames(wide);
  assert.ok(f.r <= W);
  const plate = /<rect class="u-plate" x="([\d.]+)" y="[\d.]+" width="([\d.]+)"[^>]*\/><text class="u-body sq-guard"/.exec(wide);
  assert.ok(+plate[1] + +plate[2] < f.r, 'the frame holds its guard');
  assert.match(wide, /class="vr-graph vr-uml vr-uml-sequence vr-x"/);
});

/** A minimal explainer with one sequence panel; returns the errors of the draft with `rows` as the sequence body. */
const seqErrors = (rows) => {
  const text = `${MINIMAL.explainer}\n## How does a call run? {#flow}\n\n@sequence id=calls title="Calls"\n| actor a | A |\n| actor b | B |\n${rows.trim()}\n`;
  return { text, errors: check(text).errors };
};
const lineOf = (text, needle) => text.split('\n').findIndex((l) => l.includes(needle)) + 1;

for (const [name, rows, needle, re] of [
  ['else outside an alt', '| loop | each |\n| a > b | go |\n| else | x |\n| a > b | go |\n| end |', '| else |', /else outside an alt, par, strict or seq \(inside loop\)/],
  ['end with no open fragment', '| a > b | go |\n| end |', '| end |', /end closes no fragment/],
  ['an unclosed fragment', '| a > b | go |\n| opt | cached |\n| b > a | hit | return |', '| opt |', /opt is never closed/],
  ['an empty operand', '| alt | ok |\n| a > b | go |\n| else | failed |\n| end |', '| else |', /else operand holds no message/],
  ['an empty fragment', '| loop | each |\n| end |\n| a > b | go |', '| loop |', /loop operand holds no message/],
  ['an alt with no guard', '| alt |\n| a > b | go |\n| end |', '| alt |', /alt has no guard/],
  ['a loop with no guard', '| loop | |\n| a > b | go |\n| end |', '| loop |', /loop has no guard/],
  ['a break with no guard', '| break |\n| a > b | go |\n| end |', '| break |', /break has no guard/],
  ['a par with a guard', '| par | x |\n| a > b | go |\n| end |', '| par |', /par takes no guard/],
  ['an ignore with no messages', '| ignore |\n| a > b | go |\n| end |', '| ignore |', /ignore names no messages/],
  ['a phase inside a fragment', '| opt | cached |\n| phase | Warm |\n| a > b | go |\n| end |', '| phase |', /phase inside opt/],
  ['fragments three deep', '| loop | x |\n| opt | y |\n| alt | z |\n| a > b | go |\n| end |\n| end |\n| end |', '| alt |', /alt nests 3 fragments deep \(budget 2\)/],
  ['a message to an unknown lifeline', '| a > c | go |', '| a > c |', /unknown lifeline "c"/],
  ['a create after the lifeline took part', '| a > b | go |\n| a > b | new | create |', '| new |', /created after it already took part/],
  ['a use after destruction', '| a > b | bye | delete |\n| a > b | again |', '| again |', /used after it is destroyed/],
  ['a note with nothing to attach to', '| note | hello |', '| note |', /attaches to the message just above/],
  ['a duration naming an unknown message', '| a > b | go | call | m1 |\n| duration m1 m2 | {0..1 s} |', '| duration', /unknown message "m2"/],
  ['an ordering that runs backwards', '| a > b | go | call | m1 |\n| b > a | back | async | m2 |\n| order m2 m1 |', '| order', /"m1" does not come after "m2"/],
  ['found message both ends', '| * > [ | x |', '| * > [', /lifeline at one end/],
]) {
  test(`a sequence with ${name} is one error at its row, with a fix`, () => {
    const { text, errors } = seqErrors(rows);
    assert.equal(errors.length, 1, errors.map(format).join('\n'));
    assert.equal(errors[0].line, lineOf(text, needle));
    assert.match(errors[0].message, re);
    assert.ok(errors[0].fix.length > 3);
  });
}

test('alt with a guardless else, opt, loop(1,*) without a guard and par operands nested two deep pass', () => {
  assert.deepEqual(seqErrors('| loop(1,*) |\n| alt | ok |\n| a > b | go |\n| else |\n| b > a | no | return |\n| end |\n| end |\n| par |\n| a > b | x | async |\n| else |\n| b > a | y | async |\n| end |').errors.map(format), []);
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

test('a call left unanswered in one alt operand ends just above the else separator, not in the next operand', async () => {
  const svg = await draw('| actor a | A |\n| actor b | B |\n| actor c | C |\n| alt | x |\n| a > b | c |\n| else | y |\n| a > c | x |\n| end |');
  const sep = num(/<path class="sq-sep" d="M[\d.]+ ([\d.]+)/, svg);
  const [b] = bars(svg, 'b');
  assert.ok(b.end < sep && b.end > sep - 10, `${b.end} vs separator ${sep}`);
  // and the one left open in the last operand stops above the bottom edge
  const [alt] = frames(svg);
  const [c] = bars(svg, 'c');
  assert.ok(c.end < alt.b && c.end > alt.b - 10);
});

test("a return inside an opt reopens the caller's bar after the opt, so a later return still leaves the bar", async () => {
  const svg = await draw('| actor a | A |\n| actor b | B |\n| a > b | go |\n| opt | cached |\n| b > a | hit | return |\n| end |\n| b > a | fresh | return |');
  const bs = bars(svg, 'b');
  assert.equal(bs.length, 1);
  near(bs[0].end, msg(svg, 3).y);
  near(msg(svg, 3).x1, lifeline(svg, 'b') - BAR / 2);
});

test("a loop body that returns does not end the caller's bar for good", async () => {
  const svg = await draw('| actor a | A |\n| actor b | B |\n| a > b | go |\n| loop | each page |\n| b > a | page | return |\n| end |\n| b > a | done | return |');
  const [b] = bars(svg, 'b');
  near(b.end, msg(svg, 3).y);
});

test('message labels sit on canvas plates and never overlap, across every corpus-sized mix of rows', async () => {
  const { svg, geometry } = await P.render(seq(P.directive.example.split('\n').slice(1).join('\n')), design);
  assert.deepEqual(checkGeometry(geometry), []);
  assert.match(svg, /<rect class="u-plate"[^>]*\/><text class="u-body mlabel"/);
});

test('a guard over label-chars warns at its row', () => {
  const long = 'x'.repeat(design.budgets['label-chars'] + 1);
  const { text } = seqErrors(`| opt | ${long} |\n| a > b | go |\n| end |`);
  const { warnings, errors } = check(text);
  assert.deepEqual(errors.map(format), []);
  const w = warnings.find((x) => /guard over/.test(x.message));
  assert.equal(w.line, lineOf(text, '| opt |'));
});
