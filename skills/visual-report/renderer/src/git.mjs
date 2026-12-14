// Git evidence. Every call is execFileSync('git', argv): no shell, so draft text never reaches a shell.
import { execFileSync } from 'node:child_process';

export class GitError extends Error {}

export function git(root, args, { buffer = false } = {}) {
  try {
    return execFileSync('git', args, { cwd: root, encoding: buffer ? 'buffer' : 'utf8', stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 64 << 20 });
  } catch (e) {
    if (e.code === 'ENOENT') throw Object.assign(new GitError('git not found on PATH'), { fatal: true });
    throw new GitError(String(e.stderr || e.message).trim().split('\n')[0]);
  }
}

export function resolve(root, rev) {
  if (rev.startsWith('-')) throw new GitError(`"${rev}" is not a revision`);
  return git(root, ['rev-parse', '--verify', '--quiet', `${rev}^{commit}`]).trim();
}

export const mergeBase = (root, a, b) => git(root, ['merge-base', a, b]).trim();

/** Changed files between two commits: kind (added|modified|removed|renamed), churn, binary flag. */
export function changedFiles(root, from, to) {
  const byPath = new Map();
  const ns = git(root, ['diff', '--name-status', '--find-renames', '-z', `${from}..${to}`]).split('\0');
  for (let i = 0; i < ns.length - 1; ) {
    const st = ns[i++];
    if (!st) continue;
    const kind = { A: 'added', D: 'removed', R: 'renamed', C: 'added' }[st[0]] ?? 'modified';
    if (st[0] === 'R' || st[0] === 'C') {
      const old = ns[i++];
      const path = ns[i++];
      byPath.set(path, { path, oldPath: st[0] === 'R' ? old : undefined, kind, add: 0, del: 0, binary: false });
    } else {
      const path = ns[i++];
      byPath.set(path, { path, kind, add: 0, del: 0, binary: false });
    }
  }
  const num = git(root, ['diff', '--numstat', '--find-renames', '-z', `${from}..${to}`]).split('\0');
  for (let i = 0; i < num.length - 1; ) {
    const rec = num[i++];
    if (!rec) continue;
    const [a, d, p] = rec.split('\t');
    let path = p;
    if (p === '') {
      i++; // old path
      path = num[i++];
    }
    const f = byPath.get(path);
    if (!f) continue;
    if (a === '-') f.binary = true;
    else {
      f.add = Number(a);
      f.del = Number(d);
    }
  }
  return [...byPath.values()];
}

export function existsAt(root, rev, path) {
  try {
    git(root, ['cat-file', '-e', `${rev}:${path}`]);
    return true;
  } catch {
    return false;
  }
}

export const showFile = (root, rev, path) => git(root, ['show', `${rev}:${path}`]);

/** Unified diff hunks of one file: [{oldStart, newStart, newEnd, lines:[{t:' '|'+'|'-', text, old?, new?}]}]. */
export function diffHunks(root, from, to, path) {
  const out = git(root, ['diff', '--no-color', '--find-renames', '-U3', `${from}..${to}`, '--', path]);
  const hunks = [];
  let h = null;
  let o = 0;
  let n = 0;
  for (const line of out.split('\n')) {
    const m = /^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(line);
    if (m) {
      o = Number(m[1]);
      n = Number(m[3]);
      h = { oldStart: o, newStart: n, newEnd: n + Number(m[4] ?? 1) - 1, lines: [] };
      hunks.push(h);
      continue;
    }
    if (!h || line.startsWith('\\')) continue;
    const t = line[0];
    if (t === '+') h.lines.push({ t, text: line.slice(1), new: n++ });
    else if (t === '-') h.lines.push({ t, text: line.slice(1), old: o++ });
    else if (t === ' ') h.lines.push({ t, text: line.slice(1), old: o++, new: n++ });
  }
  return hunks;
}
