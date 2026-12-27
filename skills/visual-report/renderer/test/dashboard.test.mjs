import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { check, design, MINIMAL } from './helpers.mjs';
import { renderPage } from '../src/page.mjs';
import { renderTwin } from '../src/twin.mjs';
import { loadDesign, themes, contrast, onColor, FILLS } from '../src/tokens.mjs';

const lineOf = (text, needle) => text.split('\n').findIndex((l) => l.includes(needle)) + 1;
const rows = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join('\n');

async function page(text) {
  const { doc, errors, warnings } = check(text);
  assert.deepEqual(errors, []);
  return { doc, warnings, html: await renderPage(doc, design), md: renderTwin(doc, { design }) };
}

const table = (n) => `| Item | State |\n|---|---|\n${rows(n, (i) => `| item ${i} | {good:done} |`)}`;

test('a ### {fold} inside a panel is its own fold: every table row shows and no row warning', async () => {
  const t = `${MINIMAL.status}\n## Which items are open? {#items}\n\n${table(12)}\n\n### Finished before this run {#before fold}\n\n${table(30)}\n\n### Still open\n\nPlain text after the fold.\n`;
  const { html, warnings, md } = await page(t);
  const sub = html.slice(html.indexOf('<details class="subfold" id="before">'));
  assert.ok(sub.length < html.length, 'the fold renders as details#before');
  assert.match(sub, /<summary><h3>Finished before this run<\/h3><\/summary>/);
  assert.equal((sub.slice(0, sub.indexOf('</details>')).match(/<tr>/g) || []).length, 31, 'header + 30 rows, none folded under "more"');
  // the open table still folds its rows past table-rows and warns; the folded one does neither
  assert.match(html, /2 more rows/);
  assert.deepEqual(warnings.filter((w) => /rows past/.test(w.message)).map((w) => w.line), [lineOf(t, '| Item | State |')]);
  // a plain ### ends the fold: its text sits after </details>, in the panel
  assert.ok(html.indexOf('Plain text after the fold.') > html.indexOf('</details>', html.indexOf('id="before"')));
  assert.match(md, /<details><summary>Finished before this run<\/summary>/);
});

test('a fold heading outside a panel is an error at its line', () => {
  const t = MINIMAL.status.replace('@needs', '### Early {fold}\n\n@needs');
  const { errors } = check(t);
  assert.deepEqual(errors.map((e) => [e.line, e.message]), [[lineOf(t, '### Early'), 'a "### … {fold}" outside a panel']]);
});

test('a blocked stage hidden in a fold of an open panel is an error', () => {
  const t = `${MINIMAL.status}\n## Stages {#st}\n\n### Detail {fold}\n\n@stages\n| Build | blocked | disk full | |\n`;
  const { errors } = check(t);
  assert.deepEqual(errors.map((e) => [e.line, e.component]), [[lineOf(t, '| Build | blocked'), '@stages']]);
});

test('gauges: bullet bar on grey bands split at the thresholds, state in words, stacked segments with a text legend', async () => {
  const t = `${MINIMAL.status}\n## Machine {#machine}\n\n@gauges title="Resources"\n| CPU pressure | 60 | 100 | % | 25 | 50 | avg10 |\n| Disk used | 300 | 400 | GB | 300 | 380 | |\n| Load | 2 | 32 | | 16 | 24 | |\n| Memory | 20 | 40 | GB | | | |\n| segment | in use | 10 |\n| segment | reserve | 10 |\n`;
  const { html, md } = await page(t);
  const g = (label) => html.slice(html.indexOf(`<span class="gl">${label}</span>`)).split('<li class="gauge">')[0].split('</figure>')[0];
  assert.match(g('CPU pressure'), /<rect class="band band-1" x="0\.00" y="0" width="25\.00" height="12"\/><rect class="band band-2" x="25\.00" y="0" width="25\.00" height="12"\/><rect class="band band-3" x="50\.00" y="0" width="50\.00" height="12"\/><rect class="val" x="0" y="3\.5" width="60\.00"/);
  assert.doesNotMatch(html, /<circle|<path class="arc/, 'never a dial');
  assert.match(g('CPU pressure'), /<span class="gv">60% <span class="st st-blocked">.*critical<\/span>/);
  assert.match(g('CPU pressure'), /avg10 · high from 25% · critical from 50%/);
  // reaching warn exactly is high; under warn is ok
  assert.match(g('Disk used'), /300 of 400 GB <span class="st st-partial">.*high/);
  assert.match(g('Load'), /2 of 32 <span class="st st-done">.*ok/);
  // segments stack left to right; no thresholds means no state chip
  assert.match(g('Memory'), /<rect class="band band-1" x="0\.00" y="0" width="100\.00" height="12"\/><rect class="seg seg-1" x="0\.00" y="0" width="25\.00" height="12"\/><rect class="seg seg-2" x="25\.00" y="0" width="25\.00"/);
  assert.match(g('Memory'), /<span class="gv">20 of 40 GB<\/span>/);
  assert.match(g('Memory'), /<ul class="glegend"><li>.*in use 10 GB<\/li><li>.*reserve 10 GB<\/li><\/ul>/);
  assert.doesNotMatch(html, /\sstyle=/);
  assert.match(md, /- \*\*CPU pressure:\*\* 60% ✖ critical \(high from 25 · critical from 50 · avg10\)/);
  assert.match(md, /- \*\*Memory:\*\* 20 of 40 GB \(in use 10 · reserve 10\)/);
});

test('gauges: segments past max and warn not below crit are errors at the gauge row', () => {
  const t = `${MINIMAL.status}\n@gauges\n| Memory | 30 | 40 | GB |\n| segment | a | 30 |\n| segment | b | 20 |\n| CPU | 1 | 100 | % | 50 | 50 |\n`;
  const { errors } = check(t);
  assert.deepEqual(
    errors.map((e) => [e.line, e.message]),
    [
      [lineOf(t, '| Memory | 30'), 'segments of "Memory" add up to 50, past max 40'],
      [lineOf(t, '| CPU | 1'), 'warn 50 is not below crit 50'],
    ],
  );
});

test('@log: 80 events all show, failures then warnings first, with level chips; past log-rows warns; a quoted percent is not a claim', async () => {
  const log = (n) => `@log\n${rows(n, (i) => `| 12-20 ${String(i % 60).padStart(2, '0')}:00 | ${i ? 'info' : 'fail'} | #${i} | step ${i} |`)}`;
  const t = `${MINIMAL.status}\n## Log {#log fold}\n\n${log(80)}\n| 12-19 09:00 | warn | | build 50% complete |\n`;
  const { html, warnings, md } = await page(t);
  assert.deepEqual((html.match(/<tr class="lv-\w+/g) || []).map((x) => x.slice(14)).slice(0, 3), ['fail', 'warn', 'info']);
  assert.equal((html.match(/<tr class="lv-/g) || []).length, 81);
  assert.ok(html.indexOf('step 1<') < html.indexOf('step 2<'), 'the rest keeps the draft order');
  assert.match(html, /<tr class="lv-fail"><td data-label="Time"><code>12-20 00:00<\/code><\/td><td data-label="Level"><span class="st st-blocked"><span class="g" aria-hidden="true">✖<\/span> fail<\/span>/);
  assert.match(html, /<td data-label="Subject" class="empty"><\/td><td data-label="What">build 50% complete<\/td>/);
  assert.deepEqual(warnings.filter((w) => w.component === '@log'), []);
  assert.match(md, /\| 12-20 00:00 \| ✖ fail \| #0 \| step 0 \|/);
  const over = `${MINIMAL.status}\n${log(design.budgets['log-rows'] + 1)}\n`;
  assert.match(check(over).warnings.map((w) => w.message).join('\n'), /101 events; at most 100/);
  // the same words outside the log are a percent-complete claim
  const claim = MINIMAL.status.replace('No errors so far.', 'Build 50% complete.');
  assert.match(check(claim).errors.map((e) => e.message).join('\n'), /percent-complete number "50% complete"/);
});

test('table cells: state chips and a phase indicator, as text in the twin', async () => {
  const t = `${MINIMAL.status}\n## Items {#items}\n\n| Item | Status | Phase |\n|---|---|---|\n| a | {run:running} | {phase:3/7 edge hunt} |\n| b | {wait:queued} | {phase:1/7} |\n| c | {bad:failed} | \\{good:literal} |\n`;
  const { html, md } = await page(t);
  assert.match(html, /<span class="badge b-run"><span aria-hidden="true">◐<\/span> running<\/span>/);
  assert.match(html, /<span class="badge b-wait"><span aria-hidden="true">○<\/span> queued<\/span>/);
  assert.match(html, /<span class="badge b-bad"><span aria-hidden="true">✖<\/span> failed<\/span>/);
  assert.match(html, /<span class="phase"><span class="pips" aria-hidden="true"><i class="on"><\/i><i class="on"><\/i><i class="cur"><\/i><i><\/i><i><\/i><i><\/i><i><\/i><\/span> <span class="pn">3 of 7: edge hunt<\/span><\/span>/);
  assert.match(html, /<span class="pn">1 of 7<\/span>/);
  assert.doesNotMatch(html.slice(html.indexOf('id="items"')).split('</section>')[0], /%/, 'counted phases, never a percent');
  // an escaped brace stays literal text
  assert.match(html, /<td>\{good:literal\}<\/td>/);
  assert.match(md, /\| a \| ◐ running \| phase 3 of 7: edge hunt \|/);
});

test('a phase past its count is an error at its row, not the header', () => {
  const t = `${MINIMAL.status}\n## Items {#items}\n\n| Item | Phase |\n|---|---|\n| a | {phase:1/7 plan} |\n| b | {phase:8/7 ship} |\n`;
  const { errors } = check(t);
  assert.deepEqual(errors.map((e) => [e.line, e.component]), [[lineOf(t, '| b |'), 'table']]);
  // an escaped brace is quoted text, not a phase
  assert.deepEqual(check(t.replace('{phase:8/7 ship}', '\\{phase:8/7 ship}')).errors, []);
});

test('@meta updated= shows under the title with a slot for its age; a malformed time is an error', async () => {
  const meta = (v) => MINIMAL.status.replace(/^@meta .*$/m, `@meta kind=status${v}`);
  const { html, md } = await page(meta(' updated=2026-12-20T22:10:17+07:00'));
  assert.match(html, /<\/h1>\n<p class="updated">Updated <time datetime="2026-12-20T22:10:17\+07:00">2026-12-20 22:10 \+07:00<\/time><span class="age" data-age><\/span><\/p>/);
  assert.match(md, /updated 2026-12-20T22:10:17\+07:00/);
  const msgs = (v) => check(meta(v)).errors.map((e) => e.message).join('\n');
  assert.match(msgs(' updated=yesterday'), /updated="yesterday" is not valid/);
  assert.match(msgs(' updated=2026-12-20T22:10'), /updated="2026-12-20T22:10" is not valid/, 'a time without its zone');
  assert.match(msgs(''), /needs @meta updated= \(time and zone\)/);
});

// WCAG 2 contrast: chip glyphs are text (4.5:1); chip edges, gauge bars and stacked segments carry data (3:1)
const hex = (c) => [1, 3, 5].map((i) => Number.parseInt(c.slice(i, i + 2), 16));
const lum = (rgb) => {
  const [r, g, b] = rgb.map((v) => (v / 255 <= 0.03928 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const ratio = (a, b) => {
  const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
};
const mix = (a, b, p) => a.map((v, i) => Math.round(v * p + b[i] * (1 - p)));

test('tokens contrast: status -ink chips read at 4.5:1 on canvas and their tint; gauge bars and segments reach 3:1, light and dark', () => {
  const css = readFileSync(new URL('../assets/page.css', import.meta.url), 'utf8');
  const C = design.colors;
  const pct = (re) => Number(re.exec(css)?.[1] ?? NaN);
  for (const dark of [false, true]) {
    const t = (k) => hex(C[dark && C[`${k}-dark`] ? `${k}-dark` : k]);
    const canvas = t('canvas');
    for (const s of ['done', 'partial', 'blocked', 'check', 'optional', 'none', 'running']) {
      const p = pct(new RegExp(`--c-${s}-ink: color-mix\\(in srgb, var\\(--c-${s}\\) (\\d+)%, var\\(--c-ink\\)\\)`));
      assert.ok(p > 0, `--c-${s}-ink missing`);
      const ink = mix(t(s), t('ink'), p / 100);
      const tint = mix(ink, canvas, 0.12);
      for (const [bg, where] of [[canvas, 'canvas'], [tint, 'chip tint']]) assert.ok(ratio(ink, bg) >= 4.5, `${s}-ink ${dark ? 'dark' : 'light'} on ${where}: ${ratio(ink, bg).toFixed(2)}:1`);
    }
    const band3 = mix(t('ink-muted'), canvas, pct(/\.band-3 \{ fill: color-mix\(in srgb, var\(--c-ink-muted\) (\d+)%/) / 100);
    assert.ok(ratio(t('ink'), band3) >= 3, `gauge value on the darkest band ${dark ? 'dark' : 'light'}: ${ratio(t('ink'), band3).toFixed(2)}:1`);
    assert.ok(ratio(t('ink-muted'), canvas) >= 3, 'gauge track outline');
  }
  assert.match(css, /\.gbar \.val \{ fill: var\(--c-ink\); \}/);
  for (let i = 1; i <= 5; i++) assert.match(css, new RegExp(`\\.seg-${i} \\{ fill: var\\(--c-\\w+-ink\\);`));
  assert.match(css, /\.st-done \{ --fill: var\(--c-done\); --on: var\(--c-done-on\); \}/);
  assert.match(css, /\.b-good \{ --fill: var\(--c-done\); --on: var\(--c-done-on\); \}/);
});

test('every solid fill in every shipped scheme carries text at 4.5:1 or more, light and dark', () => {
  for (const id of themes()) {
    const C = loadDesign(undefined, { theme: id }).colors;
    for (const dark of [false, true])
      for (const k of FILLS) {
        const fill = C[dark && C[`${k}-dark`] ? `${k}-dark` : k];
        assert.ok(contrast(fill, onColor(fill)) >= 4.5, `${id} ${k} ${dark ? 'dark' : 'light'} ${fill}: ${contrast(fill, onColor(fill)).toFixed(2)}:1`);
      }
  }
});

test('status-coloured text takes an -ink token: no color, --tone or diagram glyph fill uses a raw status or mark colour', () => {
  const raw = /(color|--tone):\s*var\(--c-(done|partial|blocked|check|optional|none|running|added|modified|removed|series-\d)\)/g;
  for (const f of ['page.css', 'diagram.css']) {
    const css = readFileSync(new URL(`../assets/${f}`, import.meta.url), 'utf8');
    assert.deepEqual([...css.matchAll(raw)].map((m) => m[0]), [], f);
  }
  const page = readFileSync(new URL('../assets/page.css', import.meta.url), 'utf8');
  assert.match(page, /\.need-fix \.kind \{ color: var\(--c-blocked-ink\); \}/);
  assert.match(readFileSync(new URL('../assets/diagram.css', import.meta.url), 'utf8'), /\.vr-graph:not\(\.vr-uml\) \.glyph \{ fill: var\(--c-done-ink\);/);
});
