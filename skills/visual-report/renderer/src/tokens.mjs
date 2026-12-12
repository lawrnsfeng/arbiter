// Loads the house DESIGN.md front matter (a small YAML subset) and turns it into CSS custom properties.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export const DEFAULT_DESIGN = fileURLToPath(new URL('../../DESIGN.md', import.meta.url));

const SECTIONS = ['colors', 'typography', 'spacing', 'radius', 'diagram', 'budgets'];
const NUMERIC = new Set(['diagram', 'budgets']);
const PREFIX = { colors: 'c', typography: 't', spacing: 's', radius: 'r', diagram: 'd' };

function scalar(raw, numeric) {
  let v = raw.trim();
  if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) {
    return v.length >= 2 ? v.slice(1, -1) : null;
  }
  v = v.replace(/\s+#.*$/, '');
  if (numeric && /^-?\d+(\.\d+)?$/.test(v)) return Number(v);
  return v;
}

export function parseDesign(text, file = 'DESIGN.md') {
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
  for (const s of SECTIONS) if (!out[s]) fail(i + 1, `section "${s}" missing`);
  return out;
}

export function loadDesign(path = DEFAULT_DESIGN) {
  return parseDesign(readFileSync(path, 'utf8'), path);
}

/** :root custom properties, plus the -dark colour values for the dark theme (system or toggle). */
export function cssVars(design) {
  const light = [];
  const dark = [];
  for (const [sec, p] of Object.entries(PREFIX)) {
    for (const [k, v] of Object.entries(design[sec])) {
      if (sec === 'colors' && k.endsWith('-dark')) dark.push(`--c-${k.slice(0, -5)}:${v}`);
      else light.push(`--${p}-${k}:${typeof v === 'number' ? `${v}px` : v}`);
    }
  }
  const d = dark.join(';');
  return (
    `:root{${light.join(';')}}` +
    `@media (prefers-color-scheme: dark){:root:not([data-theme=light]){${d};color-scheme:dark}}` +
    `:root[data-theme=dark]{${d};color-scheme:dark}`
  );
}
