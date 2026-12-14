// A throwaway git repo: `main` = base commit, `feature` = head commit with a modify, add, delete, rename and binary change.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, writeFileSync, mkdirSync, rmSync, renameSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';

const lines = (n, f) => Array.from({ length: n }, (_, i) => f(i + 1)).join('\n') + '\n';

export function makeFixtureRepo() {
  const dir = mkdtempSync(join(tmpdir(), 'vr-fixture-'));
  const git = (...a) => execFileSync('git', a, { cwd: dir, stdio: ['ignore', 'pipe', 'pipe'] }).toString();
  const put = (p, s) => {
    mkdirSync(dirname(join(dir, p)), { recursive: true });
    writeFileSync(join(dir, p), s);
  };
  git('init', '-q', '-b', 'main');
  git('config', 'user.name', 'Fixture');
  git('config', 'user.email', 'fixture@example.invalid');
  git('config', 'commit.gpgsign', 'false');
  put('src/cart.js', lines(20, (i) => `export const line${i} = ${i};`));
  put('src/old.js', 'export const legacy = true;\n');
  put('src/util.js', lines(12, (i) => `export const util${i} = ${i};`));
  put('README.md', '# Shop\n');
  put('assets/logo.bin', Buffer.from([0, 1, 2, 3, 0, 255]));
  git('add', '-A');
  git('commit', '-q', '-m', 'base');
  git('checkout', '-q', '-b', 'feature');
  put('src/cart.js', lines(24, (i) => (i >= 5 && i <= 7 ? `export const line${i} = ${i} * 2; // rounded per line` : `export const line${i} = ${i};`)));
  rmSync(join(dir, 'src/old.js'));
  renameSync(join(dir, 'src/util.js'), join(dir, 'src/helpers.js'));
  put('src/checkout.js', lines(8, (i) => `export const step${i} = '${i}';`));
  put('assets/logo.bin', Buffer.from([0, 9, 9, 9, 0, 255, 7]));
  git('add', '-A');
  git('commit', '-q', '-m', 'feature');
  return { dir, base: 'main', head: 'feature', cleanup: () => rmSync(dir, { recursive: true, force: true }) };
}
