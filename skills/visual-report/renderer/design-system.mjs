#!/usr/bin/env node
// The living design system: `node design-system.mjs [--out DIR] [--design PATH] [--watch]`.
// Every token comes from DESIGN.md and every component from the registry, rendered by the real renderer, so a new
// directive, node kind, badge or token shows up on the next build. --watch rebuilds on any renderer or design change,
// and the page reloads itself when served over http.
import { parseArgs } from 'node:util';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, rmSync, watch, writeFileSync, renameSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { deflateSync } from 'node:zlib';
import { parse } from './src/parse.mjs';
import { validate, format } from './src/validate.mjs';
import { loadDesign, DEFAULT_DESIGN, themes, cssVars, THEMES_DIR } from './src/tokens.mjs';
import { FONTS, ROLES, faceCss } from './src/fonts.mjs';
import { renderPage } from './src/page.mjs';
import { DIRECTIVES, NODE_KINDS, CHANGE, BADGES, PHASE_MAX, SPARK_MAX } from './src/registry.mjs';
import { esc } from './src/escape.mjs';
import { loadCorpus, corpusPanels, caseId, CORPUS_DIR } from './src/uml/corpus.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));

/** A small PNG (rows of a mock list) for the @image specimen; one zlib stream, no dependency. */
function png(w, h, rgbAt) {
  const raw = Buffer.alloc((w * 3 + 1) * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) rgbAt(x, y).forEach((v, i) => (raw[y * (w * 3 + 1) + 1 + x * 3 + i] = v));
  const crcTable = Array.from({ length: 256 }, (_, n) => {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    return c >>> 0;
  });
  const crc = (b) => {
    let c = 0xffffffff;
    for (const x of b) c = crcTable[(c ^ x) & 0xff] ^ (c >>> 8);
    return (c ^ 0xffffffff) >>> 0;
  };
  const chunk = (type, data) => {
    const t = Buffer.concat([Buffer.from(type), data]);
    const out = Buffer.alloc(t.length + 8);
    out.writeUInt32BE(data.length, 0);
    t.copy(out, 4);
    out.writeUInt32BE(crc(t), t.length + 4);
    return out;
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0);
  ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8;
  ihdr[9] = 2;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr), chunk('IDAT', deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]);
}

/** A throwaway repo holding the files the registry examples cite (src/cart.ts, src/old-cart.ts, docs/restore-screen.png). */
function specimenRepo() {
  const dir = mkdtempSync(join(tmpdir(), 'vr-design-'));
  const git = (...a) => execFileSync('git', a, { cwd: dir, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }).trim();
  const put = (p, s) => {
    mkdirSync(dirname(join(dir, p)), { recursive: true });
    writeFileSync(join(dir, p), s);
  };
  const cart = (perLine) =>
    Array.from({ length: 64 }, (_, i) => {
      const n = i + 1;
      if (n === 40) return perLine ? '  return lines.reduce((t, l) => t + round(l.price * l.qty), 0);' : '  return round(lines.reduce((t, l) => t + l.price * l.qty, 0));';
      if (n === 42) return perLine ? '  // each line rounds before the sum, as the invoice does' : '  // the sum rounds once';
      return `export const step${n} = ${n};`;
    }).join('\n') + '\n';
  git('init', '-q', '-b', 'main');
  git('config', 'user.name', 'Design system');
  git('config', 'user.email', 'design@example.invalid');
  git('config', 'commit.gpgsign', 'false');
  put('src/cart.ts', cart(false));
  put('src/old-cart.ts', 'export const legacy = true;\n');
  git('add', '-A');
  git('commit', '-q', '-m', 'base');
  const base = git('rev-parse', 'HEAD');
  put('src/cart.ts', cart(true));
  rmSync(join(dir, 'src/old-cart.ts'));
  const [ink, line, accent] = [[27, 27, 31], [214, 217, 224], [0, 114, 178]];
  put('docs/restore-screen.png', png(320, 132, (x, y) => (y % 44 < 4 ? line : y % 44 > 14 && y % 44 < 22 ? (x < 160 ? ink : [255, 255, 255]) : y % 44 > 28 && y % 44 < 34 && x < 96 ? accent : [255, 255, 255])));
  git('add', '-A');
  git('commit', '-q', '-m', 'head');
  return { dir, base, head: git('rev-parse', 'HEAD'), cleanup: () => rmSync(dir, { recursive: true, force: true }) };
}

const panelId = (name) => `c-${name}`;

/** The specimen draft: one panel per directive with its registry example, plus panels built from the vocabularies. */
function draft(repo, skip) {
  const half = Math.ceil(NODE_KINDS.length / 2);
  const kinds = NODE_KINDS.map((k, i) => `| n${i} | ${k} box | ${k} | ${i < half ? 'a' : 'b'} |`);
  const edges = NODE_KINDS.slice(1).map((_, i) => (i === half - 1 ? null : `| n${i} > n${i + 1} | ${i % 3 === 1 ? 'dashed | dashed' : i % 3 === 2 ? 'emphasis | emphasis' : 'plain |'} |`)).filter(Boolean);
  // change marks fade nodes far from a change, so they get their own diagram: one changed box per mark plus a neighbour
  const marks = CHANGE.flatMap((c, i) => [`| m${i} | ${c} box | module | | ${c} |`, `| u${i} | unchanged neighbour | service |`, `| m${i} > u${i} | |`]);
  const out = [
    `@meta kind=explainer repo=acme/shop base=${repo.base} head=${repo.head} date=2026-12-26`,
    '',
    '# Every visual-report component, rendered by the renderer itself',
    '',
    'Each panel below is one directive from the registry, drawn from its own example. Tokens come from DESIGN.md.',
    '',
    '@source id=cart title="Cart totals" path=src/cart.ts lines=36:46',
    '',
    '## Which node kinds can a diagram use? {#ui}',
    '',
    'Every node kind in `NODE_KINDS`, and the three edge styles.',
    '',
    '@graph id=kinds title="Node kinds and edge styles"',
    '| group a | Kinds, part 1 |',
    '| group b | Kinds, part 2 |',
    ...kinds,
    ...edges,
    '',
    '## How does a diagram mark a change? {#c-marks}',
    '',
    `Change marks (\`CHANGE\`: ${CHANGE.join(', ')}) tint, tag and number a box; nodes more than one link from a change fade.`,
    '',
    '@graph id=marks title="Change marks"',
    ...marks,
    '',
    '## Which inline marks work in prose and cells? {#c-inline}',
    '',
    '| Mark | Draft | Renders as |',
    '|---|---|---|',
    ...Object.keys(BADGES).map((k) => `| Badge \`${k}\` | \`{${k}:text}\` | {${k}:${k}} |`),
    `| Phase, at most ${PHASE_MAX} | \`{phase:3/7 build}\` | {phase:3/7 build} |`,
    `| Sparkline, 2 to ${SPARK_MAX} points | \`{spark:3,5,4,8}\` | 8 {spark:3,5,4,8} |`,
    '| Highlight, one per panel | `==fact==` | ==the one fact== |',
    '',
  ];
  for (const d of DIRECTIVES) {
    if (d.name === 'meta' || skip.has(d.name)) continue;
    out.push(`## @${d.name} {#${panelId(d.name)}}`, '', d.example, '');
  }
  // the UML conformance corpus: every case, one panel each
  out.push(corpusPanels(loadCorpus().filter((c) => !skip.has(caseId(c)))));
  return out.join('\n');
}

const sha8 = (s) => createHash('sha256').update(s).digest('hex').slice(0, 12);

/** Swatches, type scale, spacing, radius and the numeric tokens, all read from the design file. */
function tokensHtml(design) {
  const colors = Object.entries(design.colors).filter(([k]) => !k.endsWith('-dark'));
  const sw = colors
    .map(([k, v]) => {
      const dark = design.colors[`${k}-dark`];
      return `<li><span class="ds-sw" style="background:var(--c-${esc(k)})"></span><b>${esc(k)}</b><code>${esc(v)}</code>${dark ? `<code class="ds-dk">dark ${esc(dark)}</code>` : ''}</li>`;
    })
    .join('');
  const t = design.typography;
  const sizes = Object.entries(t).filter(([k]) => k.endsWith('-size'));
  // each size in the face and treatment the page gives it
  const look = (k) =>
    /^h[12]-/.test(k) ? 'font-family:var(--t-heading);color:var(--c-ink-strong)'
    : /^h3-/.test(k) ? 'font-weight:var(--t-weight-heading);color:var(--c-ink-strong)'
    : /^(mono|stat)-/.test(k) ? 'font-family:var(--t-mono);color:var(--c-ink-strong)'
    : /^eyebrow-/.test(k) ? 'font-family:var(--t-mono);text-transform:uppercase;letter-spacing:.12em;color:var(--c-ink-muted)'
    : '';
  const type = sizes
    .map(([k, v]) => `<li><code>${esc(k)} ${esc(v)}</code><span style="font-size:var(--t-${esc(k)});line-height:1.15;${look(k)}">Totals round per line</span></li>`)
    .join('');
  const other = Object.entries(t).filter(([k]) => !k.endsWith('-size'));
  const scale = (sec, pre) =>
    Object.entries(design[sec])
      .map(([k, v]) => `<li><code>${esc(k)} ${esc(v)}</code><span class="ds-bar" style="width:var(--${pre}-${esc(k)});${pre === 'r' ? `border-radius:var(--r-${esc(k)});width:48px;height:32px` : ''}"></span></li>`)
      .join('');
  const table = (sec) =>
    `<table class="ds-t"><thead><tr><th>Token</th><th>Value</th></tr></thead><tbody>${Object.entries(design[sec])
      .map(([k, v]) => `<tr><td><code>${esc(k)}</code></td><td><code>${esc(v)}</code></td></tr>`)
      .join('')}</tbody></table>`;
  return `<section class="panel" id="tokens" aria-labelledby="tokens-h"><h2 id="tokens-h">Which tokens set the look?</h2><div class="pbody">
<p>Read from <code>DESIGN.md</code> front matter. Swatches paint the live CSS variable, so the theme toggle switches them.</p>
<h3>Colours (${colors.length})</h3><ul class="ds-sws">${sw}</ul>
<h3>Type</h3><ul class="ds-type">${type}</ul>
<p class="ds-note">${other.map(([k, v]) => `<code>${esc(k)}</code> ${esc(v)}`).join(' · ')}</p>
<h3>Spacing</h3><ul class="ds-scale">${scale('spacing', 's')}</ul>
<h3>Radius</h3><ul class="ds-scale ds-rad">${scale('radius', 'r')}</ul>
<details class="ds-fold"><summary>Diagram geometry (${Object.keys(design.diagram).length})</summary>${table('diagram')}</details>
<details class="ds-fold"><summary>Budgets (${Object.keys(design.budgets).length})</summary>${table('budgets')}</details>
</div></section>`;
}

/** The choices a design can make instead of the default: every shipped scheme (live switch) and every font. */
function optionsHtml(design, designPath) {
  const ids = ['none', ...themes()];
  const card = (id) => {
    const d = loadDesign(designPath, { theme: id });
    const dark = d.theme.mode !== 'light';
    const c = (k) => d.colors[dark && d.colors[`${k}-dark`] ? `${k}-dark` : k];
    const dots = ['accent', 'done', 'partial', 'blocked', 'check', 'running'].map((k) => `<i style="background:${esc(c(k))}"></i>`).join('');
    const name = id === 'none' ? 'House colours' : d.theme.name ?? id;
    const note = id === 'none' ? 'the colours in DESIGN.md with no scheme on top' : d.theme.note ?? '';
    return `<li><button type="button" class="ds-scheme" data-scheme="${esc(id)}" style="background:${esc(c('canvas'))};color:${esc(c('ink'))};border-color:${esc(c('hairline'))}"><span class="ds-dots">${dots}</span><b style="color:${esc(c('ink-strong'))}">${esc(name)}</b><small>${esc(note)}</small><code>${esc(id)} · ${esc(d.theme.mode)}</code></button></li>`;
  };
  const fonts = Object.entries(FONTS)
    .filter(([, [family]]) => family)
    .map(([id, [family, generic]]) => {
      const role = ROLES.filter((r) => design.typography[r] === id);
      return `<li${role.length ? ' class="ds-on"' : ''}><span class="ds-fs" style="font-family:'${esc(family)}',${generic}">Totals round per line · 0123456789</span><code>${esc(id)}${role.length ? ` · ${role.join(', ')}` : ''}</code></li>`;
    })
    .join('');
  return `<section class="panel" id="options" aria-labelledby="options-h"><h2 id="options-h">Which other looks can a design pick?</h2><div class="pbody">
<p>The default is <b>${esc(design.theme.name ?? design.theme.scheme)}</b> with ${ROLES.map((r) => `<code>${esc(design.typography[r])}</code> for ${r}`).join(', ')}. Every other choice stays available. A scheme comes from <code>themes/&lt;id&gt;.md</code>: set <code>theme.scheme</code> in DESIGN.md, or pass <code>vr render --theme &lt;id&gt;</code> for one report. Fonts are <code>typography.heading</code>, <code>body</code> and <code>mono</code>.</p>
<h3>Colour schemes (${ids.length}) · select one to repaint this page</h3><ul class="ds-schemes">${ids.map(card).join('')}</ul>
<h3>Fonts (${Object.values(FONTS).filter(([f]) => f).length}) · any font can take any role</h3><ul class="ds-fonts">${fonts}</ul>
</div></section>`;
}

const EXTRA_CSS = `
.ds-schemes{list-style:none;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:var(--s-sm)}
.ds-scheme{all:unset;box-sizing:border-box;cursor:pointer;display:grid;gap:4px;width:100%;height:100%;padding:12px 14px;border:1px solid;border-radius:var(--r-lg)}
.ds-scheme b{font:600 15px var(--t-body)}.ds-scheme small{font:13px/1.35 var(--t-body);opacity:.85}.ds-scheme code{all:unset;font:11px var(--t-mono);opacity:.7}
.ds-scheme[aria-pressed=true]{outline:3px solid var(--c-accent);outline-offset:2px}
.ds-dots{display:flex;gap:4px}.ds-dots i{width:14px;height:14px;border-radius:3px}
.ds-fonts{list-style:none;padding:0}.ds-fonts li{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 16px;align-items:baseline;padding:8px 0;border-bottom:1px solid var(--c-hairline)}
.ds-fonts .ds-fs{font-size:22px;color:var(--c-ink-strong)}.ds-fonts code{font-size:12px;color:var(--c-ink-muted)}.ds-fonts li.ds-on code{color:var(--c-accent)}
.ds-sws{list-style:none;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:var(--s-sm)}
.ds-sws li{display:grid;grid-template-columns:40px 1fr;column-gap:var(--s-sm);align-items:center;font-size:var(--t-small-size)}
.ds-sw{grid-row:span 3;width:40px;height:40px;border-radius:var(--r-sm);border:1px solid var(--c-hairline)}
.ds-sws code{font-size:12px;color:var(--c-ink-muted);background:none;border:0;padding:0}.ds-dk{opacity:.8}
.ds-type,.ds-scale{list-style:none;padding:0}.ds-type li,.ds-scale li{display:grid;grid-template-columns:200px 1fr;align-items:center;gap:var(--s-md);padding:4px 0;border-bottom:1px solid var(--c-hairline)}
.ds-bar{display:block;height:12px;background:var(--c-accent)}.ds-rad .ds-bar{background:var(--c-surface);border:1px solid var(--c-ink-muted)}
.ds-note{font-size:var(--t-small-size);color:var(--c-ink-muted)}
.ds-spec{margin:0 0 var(--s-md);font-size:var(--t-small-size);color:var(--c-ink-muted)}
.ds-src summary{cursor:pointer;font-size:var(--t-small-size);color:var(--c-accent)}
.ds-src pre{font-size:12px;overflow:auto;background:var(--c-surface);padding:var(--s-sm);border-radius:var(--r-sm)}
.ds-fail{border:1px dashed var(--c-blocked);padding:var(--s-md);border-radius:var(--r-sm)}
.ds-live{position:fixed;right:12px;bottom:12px;font:12px var(--t-mono);color:var(--c-ink-muted);background:var(--c-canvas);border:1px solid var(--c-hairline);padding:2px 8px;border-radius:var(--r-sm)}`;

// scheme switch: swaps one late stylesheet holding that scheme's variables; the choice survives reloads
const SCHEME_JS = `(()=>{const S=JSON.parse(document.getElementById('ds-schemes').textContent);const st=document.getElementById('ds-scheme');const K='ds-scheme-pick';
const set=(id)=>{st.textContent=S[id]||'';for(const b of document.querySelectorAll('.ds-scheme'))b.setAttribute('aria-pressed',b.dataset.scheme===id);if(id)localStorage.setItem(K,id)};
document.addEventListener('click',(e)=>{const b=e.target.closest('.ds-scheme');if(b)set(b.dataset.scheme)});set(localStorage.getItem(K)||document.documentElement.dataset.scheme)})();`;

// polls stamp.json when served over http; a changed stamp reloads at the same scroll position
const LIVE_JS = `(()=>{const k='ds-scroll';const y=sessionStorage.getItem(k);if(y){sessionStorage.removeItem(k);requestAnimationFrame(()=>scrollTo(0,+y))}
if(!location.protocol.startsWith('http'))return;const el=document.createElement('div');el.className='ds-live';el.textContent='live';document.body.append(el);
let cur=document.documentElement.dataset.stamp;setInterval(async()=>{try{const s=(await (await fetch('stamp.json',{cache:'no-store'})).json()).stamp;if(s&&s!==cur){sessionStorage.setItem(k,scrollY);location.reload()}}catch{}},1500)})();`;

/** Build once: render the specimen, drop any directive whose example no longer renders, then dress the page. */
export async function build({ out, designPath = DEFAULT_DESIGN }) {
  const design = loadDesign(designPath);
  const repo = specimenRepo();
  const failed = new Map();
  try {
    let html;
    for (;;) {
      const text = draft(repo, new Set(failed.keys()));
      const { doc, diagnostics } = parse(text, 'design-system.vr.md');
      const errors = [...diagnostics, ...validate(doc, design, { file: 'design-system.vr.md', repoRoot: repo.dir })].filter((d) => d.severity === 'error');
      if (!errors.length) {
        html = await renderPage(doc, design);
        break;
      }
      // blame each error on the directive panel it sits in; an error outside any panel is a generator bug
      const lines = text.split('\n');
      const newly = new Set();
      for (const e of errors) {
        const head = lines.slice(0, e.line).reverse().find((l) => /^## .*\{#(c|u)-[a-z0-9-]+\}$/.test(l));
        if (!head) throw new Error(`design system draft: ${format(e)}`);
        // a directive panel is blamed by name, a corpus case by its panel id
        const name = head.startsWith('## @') ? head.slice(4).split(' ')[0] : /\{#(u-[a-z0-9-]+)\}$/.exec(head)[1];
        if (!failed.has(name)) newly.add(name);
        failed.set(name, [...(failed.get(name) ?? []), format(e)]);
      }
      if (!newly.size) throw new Error(`design system draft did not converge: ${[...failed.keys()].join(', ')}`);
    }
    const stamp = sha8(html + JSON.stringify(design) + [...failed.keys()].join() + themes().join());
    // per directive: what it is and the draft that made the panel, inserted under the panel heading
    for (const d of DIRECTIVES) {
      const id = panelId(d.name);
      const spec = `<p class="ds-spec">${esc(d.describe)}</p><details class="ds-src"><summary>Draft source</summary><pre><code>${esc(d.example)}</code></pre></details>`;
      if (failed.has(d.name)) {
        const fail = `<section class="panel" id="${id}"><h2>@${esc(d.name)}</h2><div class="pbody">${spec}<div class="ds-fail"><b>✖ Its registry example does not render here:</b><pre>${esc(failed.get(d.name).join('\n'))}</pre></div></div></section>`;
        html = html.replace('</main>', `${fail}\n</main>`);
      } else if (d.name === 'meta') {
        html = html.replace('<nav class="toc"', `<section class="panel" id="${id}"><h2>@meta</h2><div class="pbody">${spec}<p>Rendered as the metaline and header at the top of this page.</p></div></section>\n<nav class="toc"`);
      } else {
        // header directives (@status, @needs) render at the top of the page, not inside their panel
        const where = ['status', 'needs'].includes(d.name) ? '<p>Rendered in the page header at the top: the status chip under the title, the needs list first in the body.</p>' : '';
        html = html.replace(new RegExp(`(<h2 id="${id}-h">.*?</h2><div class="pbody">)`), `$1${spec}${where}`);
      }
    }
    // corpus cases that failed: a red card with the diagnostics, so one broken case never hides the rest
    for (const c of loadCorpus().filter((x) => failed.has(caseId(x))))
      html = html.replace('</main>', `<section class="panel" id="${caseId(c)}"><h2>${esc(c.title)}</h2><div class="pbody"><p class="ds-spec">${esc(c.blurb)}</p><div class="ds-fail"><b>✖ This UML case does not render (${esc(c.type)}/${esc(c.name)}):</b><pre>${esc(failed.get(caseId(c)).join('\n'))}</pre></div></div></section>\n</main>`);
    // every scheme's variables, for the live switch; every catalogue font at 400, for the specimens
    const schemes = Object.fromEntries(['none', ...themes()].map((id) => [id, cssVars(loadDesign(designPath, { theme: id }))]));
    const samples = Object.keys(FONTS).filter((id) => FONTS[id][0]).map((id) => faceCss(id, 400)).join('\n');
    html = html
      .replace(/<meta http-equiv="Content-Security-Policy"[^>]*>\n/, '')
      .replace('<html lang="en"', `<html lang="en" data-stamp="${stamp}" data-scheme="${esc(design.theme.scheme)}"`)
      .replace('</style>', `${EXTRA_CSS}</style>\n<style>${samples}</style>\n<style id="ds-scheme"></style>`)
      .replace('<main id="main">', `<main id="main">\n${tokensHtml(design)}\n${optionsHtml(design, designPath)}`)
      .replace('</body>', `<script type="application/json" id="ds-schemes">${JSON.stringify(schemes).replace(/</g, '\\u003c')}</script>\n<script>${SCHEME_JS}</script>\n<script>${LIVE_JS}</script>\n</body>`)
      .replace(/<title>[^<]*<\/title>/, '<title>visual-report design system</title>');
    mkdirSync(out, { recursive: true });
    const write = (name, data) => {
      const p = join(out, name);
      writeFileSync(`${p}.tmp`, data);
      renameSync(`${p}.tmp`, p);
    };
    write('index.html', html);
    write('stamp.json', JSON.stringify({ stamp, directives: DIRECTIVES.map((d) => d.name), failed: [...failed.keys()] }));
    return { file: join(out, 'index.html'), stamp, failed: [...failed.keys()] };
  } finally {
    repo.cleanup();
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const { values } = parseArgs({ options: { out: { type: 'string', default: '/tmp/vr-design-system' }, design: { type: 'string' }, watch: { type: 'boolean' } } });
  const opts = { out: resolve(values.out), designPath: values.design ? resolve(values.design) : DEFAULT_DESIGN };
  // a registry or painter edit needs fresh modules, so each watched rebuild runs in a child process
  const once = () => {
    try {
      const r = execFileSync(process.execPath, [fileURLToPath(import.meta.url), '--out', opts.out, ...(values.design ? ['--design', opts.designPath] : [])], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
      process.stdout.write(`${new Date().toISOString().slice(11, 19)} ${r}`);
    } catch (e) {
      const lines = String(e.stderr).trim().split('\n');
      process.stderr.write(`${new Date().toISOString().slice(11, 19)} build failed, page kept: ${lines.find((l) => /Error\b/.test(l)) ?? lines.at(-1)}\n`);
    }
  };
  if (values.watch) {
    once();
    let timer;
    for (const p of [join(HERE, 'src'), join(HERE, 'assets'), dirname(opts.designPath), THEMES_DIR, CORPUS_DIR]) {
      watch(p, { recursive: true }, (_, f) => {
        if (f && !/\.(mjs|css|js|md)$/.test(f)) return;
        clearTimeout(timer);
        timer = setTimeout(once, 300);
      });
    }
    console.log(`watching ${join(HERE, 'src')}, ${join(HERE, 'assets')} and ${opts.designPath}`);
  } else {
    const r = await build(opts);
    console.log(`${r.file} stamp ${r.stamp}${r.failed.length ? ` · examples not rendering: ${r.failed.join(', ')}` : ''}`);
  }
}
