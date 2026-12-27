// Fonts: the catalogue a design may pick from, the @font-face rules that embed them, and their real glyph widths.
// Every font is SIL OFL from @fontsource, embedded as Latin woff2 so the page stays offline. `system` embeds nothing.
import { readFileSync, existsSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import * as fontkit from 'fontkit';

const require = createRequire(import.meta.url);

// id -> [CSS family, generic fallback]; the id is also the @fontsource package and file prefix
export const FONTS = {
  'instrument-serif': ['Instrument Serif', 'serif'],
  newsreader: ['Newsreader', 'serif'],
  'source-serif-4': ['Source Serif 4', 'serif'],
  'geist-sans': ['Geist', 'sans-serif'],
  inter: ['Inter', 'sans-serif'],
  'space-grotesk': ['Space Grotesk', 'sans-serif'],
  'ibm-plex-sans': ['IBM Plex Sans', 'sans-serif'],
  'instrument-sans': ['Instrument Sans', 'sans-serif'],
  'source-sans-3': ['Source Sans 3', 'sans-serif'],
  figtree: ['Figtree', 'sans-serif'],
  'dm-sans': ['DM Sans', 'sans-serif'],
  onest: ['Onest', 'sans-serif'],
  'schibsted-grotesk': ['Schibsted Grotesk', 'sans-serif'],
  'atkinson-hyperlegible-next': ['Atkinson Hyperlegible Next', 'sans-serif'],
  'geist-mono': ['Geist Mono', 'monospace'],
  'jetbrains-mono': ['JetBrains Mono', 'monospace'],
  'ibm-plex-mono': ['IBM Plex Mono', 'monospace'],
  system: [null, null],
};
const SYSTEM = { heading: 'system-ui, -apple-system, "Segoe UI", Arial, sans-serif', body: 'system-ui, -apple-system, "Segoe UI", Arial, sans-serif', mono: 'ui-monospace, "Cascadia Mono", Consolas, Menlo, monospace' };
// the weights each role uses; a font without one falls back to its nearest weight
export const ROLE_WEIGHTS = { heading: [400, 600], body: [400, 600], mono: [400, 600] };
export const ROLES = Object.keys(ROLE_WEIGHTS);

const dirOf = (id) => join(dirname(require.resolve(`@fontsource/${id}/package.json`)), 'files');
const fileOf = (id, w, style = 'normal') => join(dirOf(id), `${id}-latin-${w}-${style}.woff2`);

/** The weight actually shipped nearest to the wanted one, in that style. */
function nearest(id, w, style = 'normal') {
  const have = [100, 200, 300, 400, 500, 600, 700, 800, 900].filter((x) => existsSync(fileOf(id, x, style)));
  return have.sort((a, b) => Math.abs(a - w) - Math.abs(b - w) || b - a)[0];
}
/** Whether font `id` ships an italic face (UML sets abstract names in italic). */
const hasItalic = (id) => nearest(id, 400, 'italic') !== undefined;

/** The font id per role, from the design's typography section. */
export const pick = (design) => Object.fromEntries(ROLES.map((r) => [r, design.typography[r]]));

/** CSS font-family stack per role. */
export function stacks(design) {
  return Object.fromEntries(
    Object.entries(pick(design)).map(([role, id]) => {
      const [family, generic] = FONTS[id];
      return [role, family ? `"${family}", ${SYSTEM[role].replace(/, (sans-serif|monospace)$/, '')}, ${generic}` : SYSTEM[role]];
    }),
  );
}

/** One @font-face rule for font `id` at its weight nearest `want`, as a data: URL. */
export function faceCss(id, want = 400, style = 'normal') {
  const w = nearest(id, want, style);
  return `@font-face{font-family:"${FONTS[id][0]}";font-style:${style};font-weight:${w};font-display:block;src:url(data:font/woff2;base64,${readFileSync(fileOf(id, w, style)).toString('base64')}) format("woff2")}`;
}

/** @font-face rules for the picked fonts and weights, as data: URLs. */
export function fontFaces(design) {
  const seen = new Set();
  const out = [];
  for (const [role, id] of Object.entries(pick(design))) {
    const family = FONTS[id][0];
    if (!family) continue;
    for (const want of ROLE_WEIGHTS[role]) {
      const w = nearest(id, want);
      if (seen.has(`${id}:${w}`)) continue;
      seen.add(`${id}:${w}`);
      out.push(faceCss(id, w));
      if (role === 'body' && hasItalic(id)) out.push(faceCss(id, w, 'italic'));
    }
  }
  return out.join('\n');
}

// ---- measuring: diagrams lay out before any browser sees them, so widths come from the font files themselves

const cache = new Map();
function face(id, w, style) {
  const key = `${id}:${w}:${style}`;
  if (!cache.has(key)) cache.set(key, fontkit.create(readFileSync(fileOf(id, w, style))));
  return cache.get(key);
}

// estimate for `system`: em per character class
const NARROW = new Set("ilj.,:;'|!".split(''));
const WIDE = new Set('mwMW@'.split(''));
function estimate(str, mono) {
  let em = 0;
  for (const ch of String(str)) {
    const cp = ch.codePointAt(0);
    if (mono) em += 0.6;
    else if (NARROW.has(ch)) em += 0.3;
    else if (WIDE.has(ch)) em += 0.85;
    else if ((cp >= 0x2e80 && cp <= 0x9fff) || (cp >= 0xac00 && cp <= 0xd7af) || (cp >= 0xff00 && cp <= 0xffef)) em += 1;
    else if (/[A-Z0-9]/.test(ch)) em += 0.62;
    else em += 0.55;
  }
  return em;
}

let active = { body: 'system', mono: 'system' };
/** Measure with this design's body and mono fonts from now on. */
export function useFonts(design) {
  active = pick(design);
}

/** Width in px of `str` set in the active body (or mono) font at `size`, at `weight`, upright or italic. */
export function measure(str, size, { mono = false, weight = 400, italic = false } = {}) {
  const id = mono ? active.mono : active.body;
  if (!FONTS[id]?.[0]) return estimate(str, mono) * size;
  const style = italic && !mono && hasItalic(id) ? 'italic' : 'normal';
  const f = face(id, nearest(id, weight, style), style);
  // glyphs missing from the Latin subset (CJK, emoji) count as one em, like the estimate
  let units = 0;
  for (const g of f.layout(String(str)).glyphs) units += g.id === 0 ? f.unitsPerEm : g.advanceWidth;
  return (units / f.unitsPerEm) * size;
}
