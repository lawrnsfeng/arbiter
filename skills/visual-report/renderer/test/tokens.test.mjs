import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { loadDesign, parseDesign, cssVars, themes } from '../src/tokens.mjs';
import { fontFaces, measure, useFonts, FONTS } from '../src/fonts.mjs';

test('shipped DESIGN.md parses, with its scheme layered over the house colours', () => {
  const d = loadDesign();
  assert.equal(d.theme.scheme, 'carbon-acid');
  assert.equal(d.theme.mode, 'dark');
  assert.equal(d.colors.canvas, '#ffffff'); // the house light palette stays under a dark scheme
  assert.equal(d.colors['canvas-dark'], '#080808'); // carbon-acid's dark canvas replaces the house one
  assert.deepEqual([d.typography.heading, d.typography.body, d.typography.mono], ['instrument-serif', 'newsreader', 'geist-mono']);
  assert.equal(d.diagram['layer-gap'], 64);
  assert.equal(d.budgets['hard-nodes'], 30);
});

test('--theme picks another scheme; none keeps the house colours; an unknown one names the shipped ones', () => {
  assert.equal(loadDesign(undefined, { theme: 'badwolf' }).colors['canvas-dark'], '#1c1b1a');
  assert.equal(loadDesign(undefined, { theme: 'none' }).colors['canvas-dark'], '#0a0a0b');
  assert.throws(() => loadDesign(undefined, { theme: 'nope' }), /unknown theme "nope" \(shipped: .*badwolf/);
  assert.ok(themes().length >= 12);
});

test('a dark-mode design makes the dark palette the default and keeps light behind the toggle', () => {
  const css = cssVars(loadDesign());
  const root = css.slice(0, css.indexOf('}'));
  assert.match(root, /--c-canvas:#080808/);
  assert.match(root, /color-scheme:dark/);
  assert.doesNotMatch(css, /prefers-color-scheme/);
  assert.match(css, /:root\[data-theme=light\]\{[^}]*--c-canvas:#ffffff/);
  assert.match(root, /--c-blocked-on:#[0-9a-f]{6}/);
  assert.match(root, /--t-heading:"Instrument Serif"/);
});

test('auto mode follows the system scheme', () => {
  const d = loadDesign(undefined, { theme: 'none' });
  d.theme.mode = 'auto';
  assert.match(cssVars(d), /@media \(prefers-color-scheme: dark\)\{:root:not\(\[data-theme=light\]\)\{[^}]*--c-canvas:#0a0a0b/);
});

test('fonts embed once per face and measure with real glyph widths', () => {
  const d = loadDesign();
  const faces = fontFaces(d);
  assert.equal((faces.match(/font-family:"Newsreader";font-style:normal/g) || []).length, 2); // 400 and 600
  assert.equal((faces.match(/font-family:"Newsreader";font-style:italic/g) || []).length, 2); // UML sets abstract names in italic
  assert.equal((faces.match(/font-family:"Instrument Serif"/g) || []).length, 1); // ships 400 only
  useFonts(d);
  // a proportional face: "iiii" is far narrower than "MMMM"; mono: equal
  assert.ok(measure('iiii', 14) < measure('MMMM', 14) / 2);
  assert.equal(Math.round(measure('iiii', 14, { mono: true })), Math.round(measure('MMMM', 14, { mono: true })));
  assert.ok(Object.keys(FONTS).length >= 17);
});

test('an unknown font id or mode is rejected with the known ones', () => {
  const text = (body) => `---\ntheme:\n  scheme: none\n  mode: dark\ncolors:\n  ink: "#000"\ntypography:\n  heading: newsreader\n  body: ${body}\n  mono: geist-mono\nspacing:\n  sm: 8px\nradius:\n  sm: 4px\ndiagram:\n  font-size: 14\nbudgets:\n  table-rows: 10\n---\n`;
  const file = join(mkdtempSync(join(tmpdir(), 'vr-tok-')), 'D.md');
  writeFileSync(file, text('comic-sans'));
  assert.throws(() => loadDesign(file), /body "comic-sans" is not a known font/);
  writeFileSync(file, text('inter').replace('mode: dark', 'mode: sepia'));
  assert.throws(() => loadDesign(file), /theme mode "sepia"/);
});

test('a malformed line throws an error naming its line', () => {
  const text = '---\ncolors:\n  ink: "#000"\nthis is wrong\n---\n';
  assert.throws(() => parseDesign(text, 'X.md'), /X\.md:4: /);
});

test('an unknown section is rejected', () => {
  assert.throws(() => parseDesign('---\nshadows:\n  a: 1\n---\n', 'X.md'), /X\.md:2: unknown section "shadows"/);
});
