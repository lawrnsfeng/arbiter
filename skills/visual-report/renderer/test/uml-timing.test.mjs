import { test } from 'node:test';
import assert from 'node:assert/strict';
import { design, check } from './helpers.mjs';
import { UML } from '../src/uml/plugins.mjs';
import { checkGeometry, checkEdges } from '../src/uml/common.mjs';

const P = UML.timing;
const draft = (rows, args = 'unit=s tick=1 end=10') => `@meta kind=explainer date=2026-12-27\n\n# Timing\n\nOne diagram.\n\n## Which? {#p}\n\nRows.\n\n@timing id=t title="T" ${args}\n${rows.trim()}\n`;
const model = (rows, args) => check(draft(rows, args)).doc.directives.find((d) => d.name === 'timing').uml;
const diags = (rows, args) => check(draft(rows, args));

const DOOR = `
| lifeline user | :User | state | Idle; Waiting; Inside |
| lifeline door | :Door | value |
| user @ 0 | Idle |
| user @ 2 | Waiting |
| user @ 6 | Inside |
| door @ 0 | Locked |
| door @ 5 | Open |
| door @ 8 | Locked |
| user@2 > door@3 | code | call |
| door@5 > user@6 | open | reply |
| duration user | 2..6 | {d..3*d} |
| duration door | 5..8 | d |
| time door | 5 | t = now |
`;

test('timing: a state line steps across its levels, a value lifeline is a row of hexagons, on one time axis', async () => {
  assert.deepEqual(diags(DOOR).errors, []);
  const { svg, geometry } = await P.render(model(DOOR), design);
  assert.deepEqual(checkGeometry(geometry), []);
  assert.deepEqual(checkEdges(svg, geometry), []);
  // the stepped line: one horizontal run per state, a vertical step between runs
  const d = /<path class="u-timeline" d="([^"]+)"/.exec(svg)[1];
  assert.equal((d.match(/ V/g) || []).length, 2);
  assert.equal((d.match(/ H/g) || []).length, 3);
  // levels top to bottom in the declared order: Idle above Waiting above Inside
  const levels = [...new Set(d.match(/V([\d.]+)/g).map((x) => +x.slice(1)))];
  assert.ok(levels[0] < levels[1], `Waiting ${levels[0]} above Inside ${levels[1]}`);
  // three value bands with their values inside, the crossings at the change times
  assert.equal((svg.match(/class="u-band"/g) || []).length, 3);
  for (const v of ['Locked', 'Open']) assert.ok(geometry.texts.some((t) => t.str === v && /^door:v\d$/.test(t.owner)), v);
  // ticks 0..10 and the unit on the axis
  for (const t of ['0', '5', '10', 'time (s)']) assert.ok(geometry.texts.some((x) => x.str === t), t);
  // a duration constraint has arrowheads at both ends, an observation none; a reply is dashed
  assert.match(svg, /<path class="u-dim" d="[^"]+" marker-start="url\(#uml-t-open\)" marker-end="url\(#uml-t-open\)"\/>/);
  assert.equal((svg.match(/class="u-dim" d="[^"]+"\/>/g) || []).length, 2);
  assert.match(svg, /<path class="edge u-tmsg dashed" data-from="door" data-to="user"/);
  assert.match(svg, /<path class="edge u-tmsg" data-from="user" data-to="door"[^>]*marker-end="url\(#uml-t-filled\)"/);
  // the time scale is linear: tick 10 is twice as far from 0 as tick 5
  const tx = (t) => geometry.texts.find((x) => x.str === t && x.owner === 'sd:t');
  const c = (t) => tx(t).x + tx(t).w / 2;
  assert.ok(Math.abs(c('10') - c('0') - 2 * (c('5') - c('0'))) < 0.5);
});

test('timing: check names unknown states, impossible messages and values that cannot fit', () => {
  const base = '| lifeline a | :A | state | Off; On |\n| lifeline b | :B | value |\n| a @ 0 | Off |\n| b @ 0 | Low |\n';
  const has = (rows, re, args) => assert.ok(diags(`${base}${rows}`, args).errors.some((d) => re.test(d.message)), `${rows} → ${re}`);
  has('| a @ 2 | Dim |', /state "Dim" is not one of a's states/);
  has('| a@5 > b@3 | late |', /arrives at 3, before it is sent at 5/);
  has('| a @ 2 | On |\n| a @ 2 | Off |', /"a" changes twice at 2/);
  has('| duration a | 4..2 | {d} |', /not t1..t2 with t1 < t2/);
  has('| a @ 12 | On |', /end=10 cuts off time 12/);
  has('| lifeline c | :C |', /lifeline "c" has no state or value/);
  has('| b @ 0.01 | An extremely long value name that cannot fit |', /needs more room than/, 'unit=s end=10');
  has('| a@1 > c@2 | x |', /unknown lifeline "c"/);
});

test('timing: the axis picks its own step without tick=', async () => {
  const rows = '| lifeline a | :A | state | Off; On |\n| a @ 0 | Off |\n| a @ 120 | On |\n| a @ 480 | Off |';
  const { geometry } = await P.render(model(rows, 'unit=ms'), design);
  const ticks = geometry.texts.filter((t) => t.owner === 'sd:t' && /^\d+$/.test(t.str)).map((t) => +t.str);
  assert.ok(ticks.length >= 5 && ticks.length <= 13, `${ticks.length} ticks`);
  assert.ok(ticks.at(-1) >= 480);
});

test('timing: the text version gives each lifeline its states with times, then messages and constraints', () => {
  const lines = P.twin(model(DOOR));
  assert.ok(lines.includes(':User (states): Idle from 0 s, Waiting from 2 s, Inside from 6 s.'));
  assert.ok(lines.includes(':User sends code at 2 s, :Door receives it at 3 s.'));
  assert.ok(lines.includes('Duration constraint on :User from 2 to 6 s: {d..3*d}.'));
  assert.ok(lines.includes('Time observation on :Door at 5 s: t = now.'));
});
