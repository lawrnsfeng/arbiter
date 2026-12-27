import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { build } from '../design-system.mjs';
import { DIRECTIVES, NODE_KINDS, BADGES } from '../src/registry.mjs';
import { loadDesign } from '../src/tokens.mjs';

test('the design system renders every directive example, node kind, badge and colour token, none failing', async () => {
  const out = mkdtempSync(join(tmpdir(), 'vr-ds-test-'));
  try {
    const r = await build({ out });
    assert.deepEqual(r.failed, []);
    const html = readFileSync(r.file, 'utf8');
    for (const d of DIRECTIVES) assert.match(html, new RegExp(`id="c-${d.name}"`), `@${d.name} has no panel`);
    for (const k of NODE_KINDS) assert.ok(html.includes(`${k} box`), `node kind ${k} missing`);
    for (const g of Object.values(BADGES)) assert.ok(html.includes(g), `badge ${g} missing`);
    for (const k of Object.keys(loadDesign().colors).filter((k) => !k.endsWith('-dark'))) assert.ok(html.includes(`var(--c-${k})`), `colour ${k} missing`);
    assert.equal(JSON.parse(readFileSync(join(out, 'stamp.json'), 'utf8')).stamp, r.stamp);
    assert.ok(html.includes(`data-stamp="${r.stamp}"`));
  } finally {
    rmSync(out, { recursive: true, force: true });
  }
});
