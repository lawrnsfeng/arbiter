import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { spec, DIRECTIVES } from '../src/registry.mjs';
import { parse } from '../src/parse.mjs';

test('references/draft-language.md is exactly `vr spec` (regenerate with: vr spec > references/draft-language.md)', () => {
  assert.equal(readFileSync(new URL('../../references/draft-language.md', import.meta.url), 'utf8'), spec());
});

test('every registry example parses without parser errors', () => {
  for (const d of DIRECTIVES) {
    const { diagnostics, doc } = parse(`${d.example}\n`);
    assert.deepEqual(diagnostics, [], d.name);
    assert.equal(doc.directives[0].name, d.name);
  }
});
