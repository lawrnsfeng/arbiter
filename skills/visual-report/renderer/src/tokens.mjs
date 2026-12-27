// Loads the house DESIGN.md front matter (a small YAML subset), layers a colour scheme from themes/ over it, and turns
// the result into CSS custom properties.
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { FONTS, ROLES, stacks } from './fonts.mjs';

export const DEFAULT_DESIGN = fileURLToPath(new URL('../../DESIGN.md', import.meta.url));
export const THEMES_DIR = fileURLToPath(new URL('../../themes/', import.meta.url));

const SECTIONS = ['theme', 'colors', 'typography', 'spacing', 'radius', 'diagram', 'budgets'];
const NUMERIC = new Set(['diagram', 'budgets']);
const PREFIX = { colors: 'c', typography: 't', spacing: 's', radius: 'r', diagram: 'd' };
export const MODES = ['dark', 'light', 'auto'];
// solid fills that carry text (chips, badges, change numbers): each gets an -on text colour picked for contrast
export const FILLS = ['accent', 'done', 'partial', 'blocked', 'check', 'optional', 'none', 'running', 'added', 'modified', 'removed'];

function scalar(raw, numeric) {
  let v = raw.trim();
  if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) {
    return v.length >= 2 ? v.slice(1, -1) : null;
  }
  v = v.replace(/\s+#.*$/, '');
  if (numeric && /^-?\d+(\.\d+)?$/.test(v)) return Number(v);
  return v;
}

/** Parse front matter; a theme file (partial) may hold any subset of the sections. */
export function parseDesign(text, file = 'DESIGN.md', { partial = false } = {}) {
  const lines = text.split(/\r?\n/);
  const fail = (n, why) => {
    throw new Error(`${file}:${n}: ${why}`);
  };
  if (lines[0] !== '---') fail(1, 'front matter must start with ---');
  const out = {};
  let section = null;
  let i = 1;
  for (; i < lines.length && lines[i] !== '---'; i++) {
    const n = i + 1;
    const line = lines[i];
    if (!line.trim() || /^\s*#/.test(line)) continue;
    let m = /^([a-z][a-z0-9-]*):\s*$/.exec(line);
    if (m) {
      if (!SECTIONS.includes(m[1])) fail(n, `unknown section "${m[1]}" (allowed: ${SECTIONS.join(', ')})`);
      if (out[m[1]]) fail(n, `section "${m[1]}" given twice`);
      section = m[1];
      out[section] = {};
      continue;
    }
    m = /^ {2}([a-z0-9][a-z0-9-]*):\s+(.+)$/.exec(line);
    if (!m) fail(n, 'expected "section:" or "  key: value"');
    if (!section) fail(n, 'key outside a section');
    const v = scalar(m[2], NUMERIC.has(section));
    if (v === null || v === '') fail(n, `empty or unterminated value for "${m[1]}"`);
    out[section][m[1]] = v;
  }
  if (i >= lines.length) fail(i, 'front matter is not closed with ---');
  if (!partial) for (const s of SECTIONS) if (!out[s]) fail(i + 1, `section "${s}" missing`);
  return out;
}

/** The colour schemes shipped in themes/, by id. */
export const themes = () => (existsSync(THEMES_DIR) ? readdirSync(THEMES_DIR).filter((f) => f.endsWith('.md')).map((f) => f.slice(0, -3)).sort() : []);

/** DESIGN.md with its scheme (theme.scheme, or `theme` when given) layered over it, then checked. */
export function loadDesign(path = DEFAULT_DESIGN, { theme } = {}) {
  const d = parseDesign(readFileSync(path, 'utf8'), path);
  const id = theme ?? d.theme.scheme;
  if (id && id !== 'none') {
    const file = `${THEMES_DIR}${id}.md`;
    if (!/^[a-z0-9-]+$/.test(id) || !existsSync(file)) throw new Error(`unknown theme "${id}" (shipped: ${themes().join(', ')})`);
    const t = parseDesign(readFileSync(file, 'utf8'), file, { partial: true });
    for (const [sec, vals] of Object.entries(t)) Object.assign(d[sec], vals);
    d.theme.scheme = id;
  }
  for (const r of ROLES) if (!(d.typography[r] in FONTS)) throw new Error(`${path}: typography ${r} "${d.typography[r]}" is not a known font (known: ${Object.keys(FONTS).join(', ')})`);
  if (!MODES.includes(d.theme.mode)) throw new Error(`${path}: theme mode "${d.theme.mode}" (allowed: ${MODES.join(', ')})`);
  return d;
}

// WCAG relative luminance and contrast, for picking text on solid fills
const lum = (hex) => {
  const h = hex.replace('#', '');
  const c = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};
export const contrast = (a, b) => {
  const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
};
const ON_DARK = '#0b0b0c';
/** Near-black or white, whichever reads better on `fill`. */
export const onColor = (fill) => (contrast(fill, ON_DARK) >= contrast(fill, '#ffffff') ? ON_DARK : '#ffffff');

/** One theme's colour declarations: every colour, plus the -on text colour of each solid fill. */
function colorDecls(colors) {
  const out = Object.entries(colors).map(([k, v]) => `--c-${k}:${v}`);
  for (const k of FILLS) if (colors[k]) out.push(`--c-${k}-on:${onColor(colors[k])}`);
  return out.join(';');
}

/** :root custom properties; theme.mode picks which palette applies when the reader has not chosen (toggle). */
export function cssVars(design) {
  const light = {};
  const dark = {};
  for (const [k, v] of Object.entries(design.colors)) (k.endsWith('-dark') ? dark : light)[k.replace(/-dark$/, '')] = v;
  const darkAll = { ...light, ...dark };
  const rest = [];
  for (const [sec, p] of Object.entries(PREFIX)) {
    if (sec === 'colors') continue;
    for (const [k, v] of Object.entries(design[sec])) {
      if (sec === 'typography' && ROLES.includes(k)) continue;
      rest.push(`--${p}-${k}:${typeof v === 'number' ? `${v}px` : v}`);
    }
  }
  for (const [role, stack] of Object.entries(stacks(design))) rest.push(`--t-${role}:${stack}`);
  const L = `${colorDecls(light)};color-scheme:light`;
  const D = `${colorDecls(darkAll)};color-scheme:dark`;
  const mode = design.theme.mode;
  const base = mode === 'dark' ? D : L;
  const auto = mode === 'auto' ? `@media (prefers-color-scheme: dark){:root:not([data-theme=light]){${D}}}` : '';
  return `:root{${rest.join(';')};${base}}${auto}:root[data-theme=light]{${L}}:root[data-theme=dark]{${D}}`;
}
