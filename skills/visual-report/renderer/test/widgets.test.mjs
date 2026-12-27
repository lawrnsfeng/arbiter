import { test } from 'node:test';
import assert from 'node:assert/strict';
import { check, design, MINIMAL } from './helpers.mjs';
import { renderPage } from '../src/page.mjs';
import { renderTwin } from '../src/twin.mjs';

const lineOf = (text, needle) => text.split('\n').findIndex((l) => l.includes(needle)) + 1;

async function page(text) {
  const { doc, errors, warnings } = check(text);
  assert.deepEqual(errors, []);
  return { warnings, html: await renderPage(doc, design), md: renderTwin(doc, { design }) };
}

test('stats: change shows a direction arrow from its sign, trend draws a sparkline, the twin says both in words', async () => {
  const t = `${MINIMAL.status}\n## Numbers {#n}\n\n@stats\n| Tests | 214 | | done | +6 vs main | 190,198,214 |\n| Memory | 9.1 GB | | partial | −2.4 GB vs 08:00 |\n| Queue | 4 | | | 0 vs yesterday |\n| Lanes | 2 | | | same vs yesterday |\n`;
  const { html, md } = await page(t);
  assert.match(html, /<div class="v">214<\/div><svg class="spark"[^>]*aria-label="trend of 3: first 190, min 190, max 214, last 214">.*?<\/svg><div class="l">Tests<\/div><div class="d"><span class="arrow" aria-hidden="true">↑<\/span> \+6 vs main<\/div>/);
  assert.match(html, /<div class="l">Memory<\/div><div class="d"><span class="arrow" aria-hidden="true">↓<\/span> −2\.4 GB vs 08:00<\/div>/);
  assert.match(html, /<div class="l">Queue<\/div><div class="d"><span class="arrow" aria-hidden="true">→<\/span> 0 vs yesterday<\/div>/);
  // no leading number: no arrow, the words stand alone
  assert.match(html, /<div class="l">Lanes<\/div><div class="d">same vs yesterday<\/div>/);
  assert.match(md, /- \*\*214\*\* Tests, \+6 vs main ✔ done, trend 190 → 214 \(min 190, max 214\)/);
});

test('stats: a change with no baseline and a malformed trend are errors at their rows; a bare tile warns in status', () => {
  const t = `${MINIMAL.status}\n## Numbers {#n}\n\n@stats\n| Tests | 214 | | done | +6 |\n| Memory | 9 | note | | | 3 |\n| Queue | 4 |\n`;
  const { errors, warnings } = check(t);
  assert.deepEqual(errors.map((e) => [e.line, e.message]), [
    [lineOf(t, '| Tests | 214'), 'change "+6" names no baseline'],
    [lineOf(t, '| Memory | 9'), 'trend "3" is not 2 to 30 numbers'],
  ]);
  assert.deepEqual(warnings.filter((w) => w.component === '@stats').map((w) => [w.line, w.message]), [[lineOf(t, '| Queue | 4'), 'tile "Queue" has no note, state or change']]);
});

test('a {spark:} table cell renders beside its number; a bad list is an error, a lone sparkline warns', async () => {
  const ok = `${MINIMAL.status}\n## Items {#i}\n\n| Item | Gate time |\n|---|---|\n| a | 41 min {spark:30,35,41} |\n`;
  const { html, md } = await page(ok);
  assert.match(html, /<td>41 min <svg class="spark"[^>]*><polyline points="2,14 32,8\.5 62,2"\/><circle cx="62" cy="2" r="2"\/><\/svg><\/td>/);
  assert.match(md, /\| a \| 41 min trend 30 → 41 \(min 30, max 41\) \|/);
  const bad = `${MINIMAL.status}\n## Items {#i}\n\n| Item | Gate time |\n|---|---|\n| a | 41 {spark:5} |\n| b | {spark:1,2,3} |\n`;
  const { errors, warnings } = check(bad);
  assert.deepEqual(errors.map((e) => [e.line, e.message]), [[lineOf(bad, '| a |'), 'sparkline "{spark:5}" is not 2 to 30 numbers']]);
  assert.deepEqual(warnings.filter((w) => w.component === 'table').map((w) => [w.line, w.message]), [[lineOf(bad, '| b |'), 'a sparkline with no number beside it']]);
});

test('bars: a note prints beside its row as text and in the twin; a third note warns', async () => {
  const t = `${MINIMAL.research}\n## Size {#s}\n\n@bars id=sz title="Size" unit=MB origin=measured\n| elk | 8.2 | | render time only |\n| dagre | 1.4 |\n`;
  const { html, md } = await page(t);
  assert.match(html, /<text class="blabel noted"[^>]*>elk<\/text>/);
  assert.match(html, /8\.2 MB<tspan class="bnote" dx="10">render time only<\/tspan><\/text>/);
  assert.match(html, /<desc[^>]*>elk: 8\.2 MB \(render time only\); dagre: 1\.4 MB\./);
  assert.match(md, /\| elk \| 8\.2 \| render time only \|\n\| dagre \| 1\.4 \|  \|/);
  const many = `${t.trim()}\n| a | 1 | | x |\n| b | 2 | | y |\n`;
  assert.deepEqual(check(many).warnings.filter((w) => w.component === '@bars').map((w) => [w.line, w.message]), [[lineOf(many, '| b | 2'), '3 notes; at most 2']]);
});

test('line: series 2 dashed, last points dotted, notes numbered under the chart, text version per series', async () => {
  const t = `${MINIMAL.status}\n## Memory {#m}\n\n@line id=mem title="Memory" unit=GB series="Used,Committed" origin=measured\n| 08:00 | 10 | 16 |\n| 08:20 | 12 | 22 | arm B starts |\n| 08:40 | 11 | 21 |\n`;
  const { html, md } = await page(t);
  const fig = html.slice(html.indexOf('<figure class="diagram fig-line" id="fig-mem">'), html.indexOf('</figure>', html.indexOf('id="fig-mem"')));
  assert.match(fig, /<polyline class="ln s1" points="[^"]+"\/><circle class="pt s1"/);
  assert.match(fig, /<polyline class="ln s2" points="[^"]+"\/><circle class="pt s2"/);
  // the axis starts at zero and the top tick carries the unit
  assert.match(fig, />0<\/text>/);
  assert.match(fig, />30 GB<\/text>/);
  assert.match(fig, /<g class="lnote">.*<text[^>]*>1<\/text><\/g>/);
  assert.match(fig, /<ol class="chart-notes"><li><b>08:20<\/b> arm B starts<\/li><\/ol><p class="origin">Origin: measured<\/p>/);
  assert.match(fig, /<li>Used: first 10 GB, min 10 GB, max 12 GB, last 11 GB \(08:00 to 08:40\)<\/li><li>Committed: first 16 GB, min 16 GB, max 22 GB, last 21 GB \(08:00 to 08:40\)<\/li><li>Note 1 at 08:20: arm B starts<\/li>/);
  assert.match(md, /- Used: first 10 GB, min 10 GB, max 12 GB, last 11 GB \(08:00 to 08:40\)\n/);
  assert.match(md, /<details><summary>Readings<\/summary>\n\n\| {2}\| Used \| Committed \| Note \|/);
});

test('line: one point, a second value without two series and a missing origin are errors', () => {
  const t = `${MINIMAL.status}\n## Memory {#m}\n\n@line id=mem title="Memory"\n| 08:00 | 10 | 12 |\n`;
  const msgs = check(t).errors.map((e) => e.message);
  assert.ok(msgs.includes('argument "origin" is required'));
  assert.ok(msgs.includes('rows have a second value but series= names fewer than 2 series'));
  assert.ok(msgs.includes('a line needs at least 2 points'));
});

test('==fact== is a marker highlight in prose and the twin; a second one in a panel warns', async () => {
  const t = `${MINIMAL.status}\n## Disk {#d}\n\nFree disk fell to ==6 GB at 09:20== and recovered.\n`;
  const { html, md } = await page(t);
  assert.match(html, /Free disk fell to <mark class="hl">6 GB at 09:20<\/mark> and recovered\./);
  assert.match(md, /Free disk fell to \*\*6 GB at 09:20\*\* and recovered\./);
  const two = `${t}\nThen ==it fell again==.\n`;
  assert.deepEqual(check(two).warnings.filter((w) => /highlights/.test(w.message)).map((w) => [w.line, w.message]), [[lineOf(two, 'Then =='), '2 highlights in the panel "Disk"']]);
  // == with spaces inside, as in code or comparisons, stays literal
  assert.doesNotMatch((await page(`${MINIMAL.status}\n## Eq {#e}\n\nWhen a == b == c holds.\n`)).html, /<mark/);
});

test('a table over table-rows is marked sortable on its first part only; a short one is not', async () => {
  const rows = (n) => Array.from({ length: n }, (_, i) => `| item ${i} | ${i} |`).join('\n');
  const t = `${MINIMAL.status}\n## Items {#i}\n\n| Item | N |\n|---|---|\n${rows(12)}\n\n## Few {#f}\n\n| Item | N |\n|---|---|\n${rows(3)}\n`;
  const html = (await page(t)).html.split('<footer>')[0];
  const items = html.slice(html.indexOf('id="i"'), html.indexOf('id="f"'));
  assert.equal((items.match(/<div class="tablebox" data-sort>/g) || []).length, 1);
  assert.match(items, /<div class="tablebox" data-sort>.*<\/div><details class="more"><summary>2 more rows<\/summary><div class="tablebox">/s);
  assert.doesNotMatch(html.slice(html.indexOf('id="f"')), /data-sort/);
});
