// Sequence diagram with fixed geometry: actor columns, dashed lifelines, top-down messages.
import { esc } from './escape.mjs';
import { textWidth, PHONE_WIDTH } from './measure.mjs';

const r1 = (n) => Math.round(n * 10) / 10;
const STEP = 36;
const HEAD_H = 34;

export function sequenceTwin(s) {
  const label = Object.fromEntries(s.actors.map((a) => [a.id, a.label || a.id]));
  return s.items.map((it) =>
    it.type === 'phase' ? `— ${it.label} —` : `${label[it.from]} → ${label[it.to]}: ${it.label}${it.style && it.style !== 'call' ? ` (${it.style})` : ''}`,
  );
}

export function paintSequence(s, design) {
  const fs = design.diagram['font-size'];
  const sid = s.id || 'seq';
  const idx = Object.fromEntries(s.actors.map((a, i) => [a.id, i]));
  const headW = s.actors.map((a) => Math.max(80, textWidth(a.label || a.id, fs) + 24));
  // gap between neighbouring columns: wide enough for both heads and the longest message spanning them
  const gaps = s.actors.slice(1).map((_, i) => {
    let need = (headW[i] + headW[i + 1]) / 2 + 24;
    for (const it of s.items) {
      if (it.type !== 'msg') continue;
      const [a, b] = [idx[it.from], idx[it.to]].sort((x, y) => x - y);
      if (a <= i && b >= i + 1) need = Math.max(need, (textWidth(it.label, fs - 1) + 48) / (b - a));
    }
    return need;
  });
  const left = 16 + Math.max(headW[0] / 2, 60);
  const xs = [left];
  for (const g of gaps) xs.push(xs.at(-1) + g);
  // self-message labels sit right of their lifeline and may reach past the last column
  const selfRight = Math.max(0, ...s.items.filter((it) => it.type === 'msg' && it.from === it.to).map((it) => xs[idx[it.from]] + 42 + textWidth(it.label, fs - 1) + 8));
  const W = Math.ceil(Math.max(xs.at(-1) + headW.at(-1) / 2 + 16, selfRight));
  const H = Math.ceil(HEAD_H + 24 + s.items.length * STEP + 16);
  const out = [
    `<svg xmlns="http://www.w3.org/2000/svg" class="vr-seq${W > PHONE_WIDTH ? ' vr-x' : ''}" role="img" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-labelledby="${esc(sid)}-t ${esc(sid)}-d">`,
    `<title id="${esc(sid)}-t">${esc(s.title || sid)}</title><desc id="${esc(sid)}-d">${esc(sequenceTwin(s).join('; '))}</desc>`,
    `<defs><marker id="${esc(sid)}-af" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path class="arrow" d="M0 0 L10 5 L0 10 Z"/></marker>` +
      `<marker id="${esc(sid)}-ao" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path class="arrow-open" d="M1 1 L9 5 L1 9"/></marker></defs>`,
  ];
  let y = HEAD_H + 24;
  const body = [];
  const bands = [];
  for (const it of s.items) {
    y += STEP;
    if (it.type === 'phase') {
      bands.push(
        `<g class="phase"><rect x="8" y="${r1(y - STEP + 8)}" width="${W - 16}" height="${STEP - 10}" rx="4"/><text x="16" y="${r1(y - STEP / 2 + 7)}">${esc(it.label)}</text></g>`,
      );
      continue;
    }
    const x1 = xs[idx[it.from]];
    const x2 = xs[idx[it.to]];
    const style = it.style || 'call';
    const cls = `msg ${style === 'return' ? 'dashed' : ''}`.trim();
    const marker = style === 'call' ? 'af' : 'ao';
    if (it.from === it.to) {
      body.push(
        `<path class="${cls}" d="M${r1(x1)} ${r1(y - 12)} H${r1(x1 + 36)} V${r1(y + 4)} H${r1(x1 + 2)}" marker-end="url(#${esc(sid)}-${marker})"/><text class="mlabel" x="${r1(x1 + 42)}" y="${r1(y - 2)}">${esc(it.label)}</text>`,
      );
      continue;
    }
    const dir = x2 > x1 ? 1 : -1;
    body.push(
      `<path class="${cls}" d="M${r1(x1)} ${r1(y)} H${r1(x2 - dir * 2)}" marker-end="url(#${esc(sid)}-${marker})"/><text class="mlabel" x="${r1((x1 + x2) / 2)}" y="${r1(y - 6)}" text-anchor="middle">${esc(it.label)}</text>`,
    );
  }
  s.actors.forEach((a, i) => {
    const x = xs[i];
    out.push(
      `<path class="lifeline" d="M${r1(x)} ${HEAD_H + 8} V${H - 8}"/>`,
      `<g class="actor" data-node="${esc(a.id)}" id="${esc(sid)}-${esc(a.id)}"><rect x="${r1(x - headW[i] / 2)}" y="8" width="${r1(headW[i])}" height="${HEAD_H}" rx="6"/><text x="${r1(x)}" y="${r1(8 + HEAD_H / 2 + fs * 0.35)}" text-anchor="middle">${esc(a.label || a.id)}</text></g>`,
    );
  });
  out.splice(3, 0, ...bands);
  out.push(...body, '</svg>');
  return out.join('');
}
