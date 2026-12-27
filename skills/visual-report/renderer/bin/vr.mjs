#!/usr/bin/env node
// vr: validate and render visual-report drafts; attach the markdown twin to a GitHub PR.
import { parseArgs } from 'node:util';
import { realpathSync, readFileSync, writeFileSync, renameSync, mkdirSync, copyFileSync, existsSync, mkdtempSync, rmSync, readdirSync, statSync, lstatSync } from 'node:fs';
import { basename, join, resolve } from 'node:path';
import { tmpdir, homedir } from 'node:os';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { loadDesign, DEFAULT_DESIGN } from '../src/tokens.mjs';
import { START, END } from '../src/twin.mjs';
import { KINDS } from '../src/registry.mjs';
import { render as renderDraft, check, format, spec, umlManifest } from '../src/index.mjs';
import { umlFiles } from '../src/uml/manifest.mjs';

const USAGE = `usage:
  vr render <draft.vr.md> [--repo-root DIR] [--out-dir DIR] [--design PATH] [--theme ID] [--copy-to DIR [--keep-days N]]
  vr check <draft.vr.md> [--repo-root DIR] [--design PATH] [--theme ID]
  vr spec
  vr uml [directive] [--write]
  vr pr-attach <pr-number> --md <file> [--repo OWNER/NAME] [--dry-run]`;

class Usage extends Error {}
const die = (msg) => {
  throw new Usage(msg);
};

/** Read the draft and check the CLI's paths; the rendering itself is the library's (src/index.mjs). */
function load(file, opts) {
  if (!file) die('missing draft path');
  if (!existsSync(file)) die(`no such file: ${file}`);
  let design;
  try {
    design = loadDesign(opts.design ? resolve(opts.design) : DEFAULT_DESIGN, { theme: opts.theme });
  } catch (e) {
    die(e.message);
  }
  const repoRoot = opts['repo-root'] ? resolve(opts['repo-root']) : undefined;
  if (repoRoot && !existsSync(repoRoot)) die(`no such directory: ${repoRoot}`);
  return { text: readFileSync(file, 'utf8'), lib: { file, design, repoRoot } };
}

const slugOf = (file) => basename(file).replace(/\.vr\.md$|\.md$/, '');

/** Write via a temp file in the same directory, then rename: a failed run never leaves half a file. */
function atomicWrite(path, data) {
  const tmp = `${path}.tmp-${process.pid}`;
  writeFileSync(tmp, data);
  renameSync(tmp, path);
}

async function render(file, opts) {
  const { text, lib } = load(file, opts);
  const r = await renderDraft(text, lib);
  for (const d of r.diagnostics) console.error(format(d));
  if (r.errors) {
    console.error(`vr: ${r.errors.length} error${r.errors.length > 1 ? 's' : ''}; nothing written`);
    return 1;
  }
  const copyTo = opts['copy-to'] && resolve(opts['copy-to']);
  if (copyTo && !existsSync(copyTo)) die(`no such directory: ${copyTo}`);
  const keepDays = opts['keep-days'] === undefined ? undefined : Number(opts['keep-days']);
  if (keepDays !== undefined && (!copyTo || !Number.isInteger(keepDays) || keepDays < 1)) {
    die('--keep-days needs --copy-to and a whole number of days, at least 1');
  }
  const slug = slugOf(file);
  const stamp = new Date().toISOString().replace(/[-:]/g, '').replace('T', '-').slice(0, 15);
  const base = process.env.XDG_DATA_HOME || join(homedir(), '.local', 'share');
  const outDir = resolve(opts['out-dir'] || join(base, 'visual-report', `${r.kind}-${slug}-${stamp}`));
  mkdirSync(outDir, { recursive: true });
  const { html, markdown: md } = r;
  const htmlPath = join(outDir, `${slug}.html`);
  const mdPath = join(outDir, `${slug}.md`);
  atomicWrite(htmlPath, html);
  atomicWrite(mdPath, md);
  const draftCopy = join(outDir, `${slug}.vr.md`);
  if (resolve(file) !== draftCopy) copyFileSync(file, draftCopy);
  console.log(htmlPath);
  console.log(mdPath);
  if (copyTo) {
    const kindDir = join(copyTo, r.kind);
    mkdirSync(kindDir, { recursive: true });
    const target = join(kindDir, `${slug}.html`);
    atomicWrite(target, html);
    console.log(target);
    if (keepDays !== undefined) prune(copyTo, keepDays);
  }
  return 0;
}

/** Delete the .html reports older than `days` in the copy-to dir's kind folders (KINDS only); nothing else is touched. */
function prune(root, days) {
  const cutoff = Date.now() - days * 86_400_000;
  for (const kind of KINDS) {
    const dir = join(root, kind);
    // a symlinked kind folder points outside <copy-to>: never prune through it
    if (!existsSync(dir) || !lstatSync(dir).isDirectory()) continue;
    for (const f of readdirSync(dir, { withFileTypes: true })) {
      const p = join(dir, f.name);
      if (f.isFile() && f.name.endsWith('.html') && statSync(p).mtimeMs < cutoff) rmSync(p);
    }
  }
}

async function checkCmd(file, opts) {
  const { text, lib } = load(file, opts);
  const { diagnostics: all, errors } = await check(text, lib);
  for (const d of all) console.error(format(d));
  console.error(errors.length ? `vr: ${errors.length} error${errors.length > 1 ? 's' : ''}` : 'vr: ok');
  return errors.length ? 1 : 0;
}

const count = (s, m) => s.split(m).length - 1;

/** Replace the one marked block in a PR body, or append it; idempotent. null when the body's markers are not one clean pair. */
export function attach(body, block) {
  const b = block.trim();
  const [starts, ends] = [count(body, START), count(body, END)];
  if (!starts && !ends) return body.trimEnd() ? `${body.trimEnd()}\n\n${b}\n` : `${b}\n`;
  const i = body.indexOf(START);
  const j = body.indexOf(END);
  if (starts !== 1 || ends !== 1 || j < i) return null;
  return body.slice(0, i) + b + body.slice(j + END.length);
}

function gh(args) {
  try {
    return execFileSync('gh', args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
  } catch (e) {
    if (e.code === 'ENOENT') die('gh not found on PATH');
    throw new Error(`gh ${args[0]} ${args[1]} failed: ${String(e.stderr).trim()}`);
  }
}

function prAttach(n, opts) {
  if (!/^\d+$/.test(n || '')) die('pr-attach needs a PR number');
  if (!opts.md) die('pr-attach needs --md <file>');
  if (!existsSync(opts.md)) die(`no such file: ${opts.md}`);
  const block = readFileSync(opts.md, 'utf8');
  const s = block.indexOf(START);
  const e = block.indexOf(END);
  if (s < 0 || e < s || count(block, START) !== 1 || count(block, END) !== 1) die(`${opts.md} needs exactly one ${START} … ${END} block; pass the .md that vr render wrote`);
  const repo = opts.repo ? ['--repo', opts.repo] : [];
  const body = gh(['pr', 'view', n, ...repo, '--json', 'body', '-q', '.body']).replace(/\n$/, '');
  const next = attach(body, block.slice(s, e + END.length));
  if (next === null) die(`PR #${n}'s body has unpaired or repeated visual-report markers; fix the body by hand first`);
  if (opts['dry-run']) {
    process.stdout.write(next.endsWith('\n') ? next : `${next}\n`);
    return 0;
  }
  const dir = mkdtempSync(join(tmpdir(), 'vr-pr-'));
  try {
    writeFileSync(join(dir, 'body.md'), next);
    gh(['pr', 'edit', n, ...repo, '--body-file', join(dir, 'body.md')]);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
  console.log(`updated PR #${n}`);
  return 0;
}

async function main(argv) {
  const [cmd, ...rest] = argv;
  const { values: opts, positionals } = parseArgs({
    args: rest,
    allowPositionals: true,
    options: {
      'repo-root': { type: 'string' },
      'out-dir': { type: 'string' },
      design: { type: 'string' },
      theme: { type: 'string' },
      'copy-to': { type: 'string' },
      'keep-days': { type: 'string' },
      md: { type: 'string' },
      repo: { type: 'string' },
      'dry-run': { type: 'boolean' },
      write: { type: 'boolean' },
    },
  });
  switch (cmd) {
    case 'render':
      return render(positionals[0], opts);
    case 'check':
      return checkCmd(positionals[0], opts);
    case 'spec':
      process.stdout.write(spec());
      return 0;
    case 'uml':
      if (opts.write) {
        // the committed copies agents read: references/uml.md and references/uml/<directive>.md
        const refs = fileURLToPath(new URL('../../references/', import.meta.url));
        mkdirSync(join(refs, 'uml'), { recursive: true });
        for (const [name, text] of Object.entries(umlFiles())) atomicWrite(join(refs, name), text);
        console.log(`wrote ${Object.keys(umlFiles()).length} files under ${refs}`);
        return 0;
      }
      process.stdout.write(umlManifest(positionals[0]));
      return 0;
    case 'pr-attach':
      return prAttach(positionals[0], opts);
    default:
      die(cmd ? `unknown command "${cmd}"` : 'missing command');
  }
}

if (process.argv[1] && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main(process.argv.slice(2)).then(
    (code) => process.exit(code),
    (e) => {
      if (e instanceof Usage || e.code === 'ERR_PARSE_ARGS_UNKNOWN_OPTION' || e.fatal) {
        console.error(`vr: ${e.message}\n${USAGE}`);
        process.exit(2);
      }
      console.error(`vr: ${e.message}`);
      process.exit(1);
    },
  );
}
