import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { PLUGIN_ERRORS, UML } from '../src/uml/plugins.mjs';
import { umlFiles, CHOOSER } from '../src/uml/manifest.mjs';
import { render } from '../src/index.mjs';

test('every UML plugin loads', () => {
  assert.deepEqual(PLUGIN_ERRORS, []);
});

test('references/uml.md and references/uml/*.md are exactly `vr uml` (regenerate with: vr uml --write)', () => {
  for (const [name, text] of Object.entries(umlFiles())) assert.equal(readFileSync(new URL(`../../references/${name}`, import.meta.url), 'utf8'), text, name);
});

test('every UML directive answers a question in the chooser, and the chooser names no missing directive', () => {
  const chosen = new Set(CHOOSER.map(([n]) => n));
  assert.deepEqual(Object.keys(UML).filter((n) => !chosen.has(n)), []);
  assert.deepEqual([...chosen].filter((n) => !UML[n]), []);
});

test('the public API renders a draft to HTML and Markdown, and refuses one with errors', async () => {
  const ok = await render('@meta kind=explainer date=2026-12-27\n\n# How does an order move?\n\nOne state machine.\n\n## Which states can an order be in? {#states}\n\n' + UML.states.directive.example + '\n');
  assert.equal(ok.errors, undefined);
  assert.match(ok.html, /<svg [^>]*vr-uml-states/);
  assert.match(ok.markdown, /Diagram: /);
  const bad = await render('@meta kind=explainer\n\n# T\n\nC.\n\n## Q {#q}\n\n@states id=Bad title=x\n');
  assert.ok(bad.errors.length > 0);
  assert.equal(bad.html, undefined);
});
