// Text width estimate for layout: no DOM, no font files. Widths in em per character class.
/** Room a diagram gets in the 390px phone column (page, scroll box padding and border taken off). */
export const PHONE_WIDTH = 356;

const NARROW = new Set("ilj.,:;'|!".split(''));
const WIDE = new Set('mwMW@'.split(''));

function charEm(ch) {
  if (NARROW.has(ch)) return 0.3;
  if (WIDE.has(ch)) return 0.85;
  const cp = ch.codePointAt(0);
  if ((cp >= 0x2e80 && cp <= 0x9fff) || (cp >= 0xac00 && cp <= 0xd7af) || (cp >= 0xff00 && cp <= 0xffef)) return 1;
  if (/[A-Z0-9]/.test(ch)) return 0.62;
  return 0.55;
}

export function textWidth(str, fontSize) {
  let em = 0;
  for (const ch of String(str)) em += charEm(ch);
  return em * fontSize;
}

/** Greedy word wrap into at most maxLines lines; the last line is ellipsised when text remains. */
export function wrap(str, maxPx, fontSize, maxLines = 2) {
  const words = String(str).split(/\s+/).filter(Boolean);
  const lines = [];
  let cur = '';
  const fit = (s) => textWidth(s, fontSize) <= maxPx;
  const clip = (s) => {
    let t = s;
    while (t && !fit(`${t}…`)) t = t.slice(0, -1);
    return `${t}…`;
  };
  for (let i = 0; i < words.length; i++) {
    const w = words[i];
    const next = cur ? `${cur} ${w}` : w;
    if (fit(next)) {
      cur = next;
      continue;
    }
    if (cur) lines.push(cur);
    cur = w;
    if (lines.length === maxLines - 1) {
      const rest = words.slice(i).join(' ');
      lines.push(fit(rest) ? rest : clip(rest));
      return lines;
    }
    if (!fit(cur)) {
      lines.push(clip(cur));
      cur = '';
      if (lines.length === maxLines) return lines;
    }
  }
  if (cur) lines.push(cur);
  return lines.length ? lines : [''];
}
