// Text width for layout, from the design's own font files (fonts.mjs); no DOM.
import { measure } from './fonts.mjs';

/** Room a diagram gets in the 390px phone column (page, scroll box padding and border taken off). */
export const PHONE_WIDTH = 356;

/** Width in px; opts { mono, weight } pick the face the painter sets this text in. */
export const textWidth = (str, fontSize, opts) => measure(str, fontSize, opts);

/** Greedy word wrap into at most maxLines lines; the last line is ellipsised when text remains. */
export function wrap(str, maxPx, fontSize, maxLines = 2, opts) {
  const words = String(str).split(/\s+/).filter(Boolean);
  const lines = [];
  let cur = '';
  const fit = (s) => textWidth(s, fontSize, opts) <= maxPx;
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
