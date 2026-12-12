#!/usr/bin/env node
// Renders the five templates against a fixture repo: `node gallery.mjs [--out DIR] [--copy-to DIR]`.
import { parseArgs } from 'node:util';
import { readFileSync, writeFileSync, mkdirSync, mkdtempSync, rmSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { spawnSync, execFileSync } from 'node:child_process';
import { makeFixtureRepo } from './test/fixture-repo.mjs';

const { values } = parseArgs({ options: { out: { type: 'string', default: '/tmp/vr-gallery' }, 'copy-to': { type: 'string' } } });
const out = resolve(values.out);
const templates = new URL('../templates/', import.meta.url).pathname;
const vr = new URL('./bin/vr.mjs', import.meta.url).pathname;
const repo = makeFixtureRepo();
const drafts = mkdtempSync(join(tmpdir(), 'vr-drafts-'));
let failed = 0;
try {
  const sha = (rev) => execFileSync('git', ['rev-parse', rev], { cwd: repo.dir, encoding: 'utf8' }).trim();
  const [base, head] = [sha(repo.base), sha(repo.head)];
  mkdirSync(out, { recursive: true });
  for (const kind of ['implementation', 'pr', 'research', 'explainer', 'status']) {
    let text = readFileSync(join(templates, `${kind}.vr.md`), 'utf8');
    text = text.replace(/^(@meta .*?)\bbase=\S+/m, `$1base=${base}`).replace(/^(@meta .*?)\bhead=\S+/m, `$1head=${head}`);
    const draft = join(drafts, `${kind}.vr.md`);
    writeFileSync(draft, text);
    const args = [vr, 'render', draft, '--repo-root', repo.dir, '--out-dir', out];
    if (values['copy-to']) args.push('--copy-to', values['copy-to']);
    const r = spawnSync(process.execPath, args, { encoding: 'utf8' });
    process.stdout.write(r.stdout);
    process.stderr.write(r.stderr);
    if (r.status !== 0) failed++;
  }
} finally {
  repo.cleanup();
  rmSync(drafts, { recursive: true, force: true });
}
process.exit(failed ? 1 : 0);
