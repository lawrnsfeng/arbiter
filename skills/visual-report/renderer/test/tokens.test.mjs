import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadDesign, parseDesign, cssVars } from '../src/tokens.mjs';

test('shipped DESIGN.md parses into nested maps with numeric diagram and budget values', () => {
  const d = loadDesign();
  assert.equal(d.colors.canvas, '#ffffff');
  assert.equal(d.typography.mono.includes('Cascadia Mono'), true);
  assert.equal(d.diagram['layer-gap'], 64);
  assert.equal(d.budgets['hard-nodes'], 30);
  assert.equal(d.spacing.md, '16px');
});

test('cssVars puts -dark values only in the dark blocks', () => {
  const css = cssVars(loadDesign());
  const root = css.slice(0, css.indexOf('}'));
  assert.match(root, /--c-canvas:#ffffff/);
  assert.doesNotMatch(root, /canvas-dark/);
  assert.match(css, /prefers-color-scheme: dark\)\{:root:not\(\[data-theme=light\]\)\{[^}]*--c-canvas:#0f1115/);
  assert.match(css, /:root\[data-theme=dark\]\{[^}]*--c-ink:#e8eaee/);
});

test('a malformed line throws an error naming its line', () => {
  const text = '---\ncolors:\n  ink: "#000"\nthis is wrong\n---\n';
  assert.throws(() => parseDesign(text, 'X.md'), /X\.md:4: /);
});

test('an unknown section is rejected', () => {
  assert.throws(() => parseDesign('---\nshadows:\n  a: 1\n---\n', 'X.md'), /X\.md:2: unknown section "shadows"/);
});
