import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync, readFileSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { attach } from '../bin/vr.mjs';
import { MINIMAL } from './helpers.mjs';

const VR = new URL('../bin/vr.mjs', import.meta.url).pathname;
const run = (...a) => spawnSync(process.execPath, [VR, ...a], { encoding: 'utf8' });

test('attach replaces the marked block or appends it, and is idempotent', () => {
  const block = '<!-- visual-report:start -->\nnew\n<!-- visual-report:end -->';
  const once = attach('Intro text.', block);
  assert.equal(once, `Intro text.\n\n${block}\n`);
  assert.equal(attach(once, block), once);
  const old = 'Intro\n\n<!-- visual-report:start -->\nold\n<!-- visual-report:end -->\n\nOutro';
  assert.equal(attach(old, block), `Intro\n\n${block}\n\nOutro`);
});

test('render: errors write nothing and exit 1; a valid draft writes html, md and the draft copy', () => {
  const dir = mkdtempSync(join(tmpdir(), 'vr-cli-'));
  const bad = join(dir, 'bad.vr.md');
  writeFileSync(bad, MINIMAL.explainer.replace('| cli > pipe | starts |', '| cli > zz | starts |'));
  const r1 = run('render', bad, '--out-dir', join(dir, 'out1'));
  assert.equal(r1.status, 1);
  assert.match(r1.stderr, /bad\.vr\.md:\d+: error: @graph: edge refers to unknown node "zz"/);
  assert.equal(existsSync(join(dir, 'out1')), false);
  const good = join(dir, 'good.vr.md');
  writeFileSync(good, MINIMAL.explainer);
  const r2 = run('render', good, '--out-dir', join(dir, 'out2'));
  assert.equal(r2.status, 0, r2.stderr);
  assert.deepEqual(r2.stdout.trim().split('\n'), [join(dir, 'out2', 'good.html'), join(dir, 'out2', 'good.md')]);
  assert.ok(readFileSync(join(dir, 'out2', 'good.vr.md'), 'utf8').includes('# How a review runs'));
});

test('usage errors exit 2', () => {
  assert.equal(run('render', '/no/such/file.vr.md').status, 2);
  assert.equal(run('frobnicate').status, 2);
  assert.equal(run('pr-attach', '7').status, 2);
});

test('attach refuses a body whose markers are unpaired or repeated, instead of eating text', () => {
  const block = '<!-- visual-report:start -->\nv2\n<!-- visual-report:end -->';
  assert.equal(attach('Intro\n<!-- visual-report:start --> stray\nIMPORTANT USER TEXT', block), null);
  assert.equal(attach(`${block}\n${block}`, block), null);
});

test('render with a missing --copy-to directory writes nothing', () => {
  const dir = mkdtempSync(join(tmpdir(), 'vr-cli-'));
  const good = join(dir, 'good.vr.md');
  writeFileSync(good, MINIMAL.explainer);
  const r = run('render', good, '--out-dir', join(dir, 'out'), '--copy-to', join(dir, 'nope'));
  assert.equal(r.status, 2);
  assert.equal(existsSync(join(dir, 'out')), false);
});
