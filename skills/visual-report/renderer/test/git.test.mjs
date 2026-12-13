import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { makeFixtureRepo } from './fixture-repo.mjs';
import { check, MINIMAL } from './helpers.mjs';
import * as G from '../src/git.mjs';

let repo;
before(() => (repo = makeFixtureRepo()));
after(() => repo.cleanup());

test('changedFiles derives kind and churn from numstat and name-status', () => {
  const mb = G.mergeBase(repo.dir, 'main', 'feature');
  const by = Object.fromEntries(G.changedFiles(repo.dir, mb, 'feature').map((f) => [f.path, f]));
  assert.equal(by['src/cart.js'].kind, 'modified');
  assert.deepEqual([by['src/cart.js'].add, by['src/cart.js'].del], [7, 3]);
  assert.equal(by['src/checkout.js'].kind, 'added');
  assert.equal(by['src/checkout.js'].add, 8);
  assert.equal(by['src/old.js'].kind, 'removed');
  assert.equal(by['src/helpers.js'].kind, 'renamed');
  assert.equal(by['src/helpers.js'].oldPath, 'src/util.js');
  assert.equal(by['assets/logo.bin'].binary, true);
  assert.equal(Object.keys(by).length, 5);
});

test('@code excerpt equals the file lines at head, with the mark kept', () => {
  const t = `${MINIMAL.implementation}\n@source id=cart title=Cart path=src/cart.js lines=4:8\n\n@code source=cart language=js mark=5\n`;
  const { doc, errors } = check(t, { repoRoot: repo.dir });
  assert.deepEqual(errors, []);
  const code = doc.directives.find((d) => d.name === 'code').evidence;
  const head = execFileSync('git', ['show', 'feature:src/cart.js'], { cwd: repo.dir }).toString().split('\n');
  assert.deepEqual(code.lines, head.slice(3, 8));
  assert.equal(code.mark, 5);
  assert.match(code.label, /^src\/cart\.js @ [0-9a-f]{8}$/);
});

test('@code over the line budget is an error that asks for a narrower range', () => {
  const t = `${MINIMAL.implementation}\n@source id=cart title=Cart path=src/cart.js lines=1:20\n\n@code source=cart\n`;
  const { errors } = check(t, { repoRoot: repo.dir });
  assert.equal(errors.length, 1);
  assert.match(errors[0].message, /20 lines; at most 12/);
});

test('@source lines past the end of the file', () => {
  const t = `${MINIMAL.implementation}\n@source id=cart title=Cart path=src/cart.js lines=20:40\n`;
  const { errors } = check(t, { repoRoot: repo.dir });
  assert.equal(errors.length, 1);
  assert.match(errors[0].message, /outside src\/cart\.js \(24 lines\)/);
});

test('@diff keeps the hunks overlapping the range and errors on an unchanged range', () => {
  const ok = check(`${MINIMAL.implementation}\n@diff path=src/cart.js lines=4:8\n`, { repoRoot: repo.dir });
  assert.deepEqual(ok.errors, []);
  const ev = ok.doc.directives.find((d) => d.name === 'diff').evidence;
  assert.ok(ev.hunks[0].lines.some((l) => l.t === '+' && l.new === 5));
  const empty = check(`${MINIMAL.implementation}\n@diff path=src/cart.js lines=14:16\n`, { repoRoot: repo.dir });
  assert.equal(empty.errors.length, 1);
  assert.match(empty.errors[0].message, /no change in src\/cart\.js:14-16 between base and head/);
});

test('@changes lists unlisted changed files as others', () => {
  const { doc } = check(MINIMAL.implementation, { repoRoot: repo.dir });
  const ev = doc.directives.find((d) => d.name === 'changes').evidence;
  assert.deepEqual(ev.rows.map((r) => [r.path, r.kind]), [['src/cart.js', 'modified']]);
  assert.equal(ev.others.length, 4);
});

test('a working-tree @source path outside --repo-root is refused', async () => {
  const { mkdtempSync, writeFileSync, mkdirSync } = await import('node:fs');
  const { join } = await import('node:path');
  const { tmpdir } = await import('node:os');
  const dir = mkdtempSync(join(tmpdir(), 'vr-trav-'));
  mkdirSync(join(dir, 'repo'));
  writeFileSync(join(dir, 'secret.txt'), 'TOPSECRET\n');
  const t = `${MINIMAL.explainer}\n@source id=s title=S path=../secret.txt lines=1:1\n\n@code source=s\n`;
  const { doc, errors } = check(t, { repoRoot: join(dir, 'repo') });
  assert.ok(errors.some((e) => /\.\.\/secret\.txt is outside --repo-root/.test(e.message)));
  assert.equal(doc.directives.find((d) => d.name === 'code').evidence, undefined);
});
