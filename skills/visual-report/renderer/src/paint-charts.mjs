// Horizontal bars (at most two series) and the inline churn bar of the change map.
import { esc } from './escape.mjs';
import { textWidth, PHONE_WIDTH } from './measure.mjs';

const r1 = (n) => Math.round(n * 10) / 10;
const fmt = (v) => (Number.isInteger(v) ? String(v) : String(Math.round(v * 100) / 100));

/** rows: [{label, values:[n, n?]}]; series: names; origin: caption text. */
export function paintBars({ id, title, rows, series, unit, origin }, design) {
  const fs = design.diagram['font-size'];
  const labelW = Math.min(220, Math.max(...rows.map((r) => textWidth(r.label, fs))) + 12);
  const barMax = 360;
  const valW = 64;
  const n = Math.max(1, ...rows.map((r) => r.values.length));
  const max = Math.max(...rows.flatMap((r) => r.values)) || 1;
  const bh = n === 1 ? 16 : 11;
  const rowH = n * bh + (n - 1) * 3 + 12;
  const legendH = series.length > 1 ? 24 : 0;
  const W = Math.ceil(labelW + barMax + valW + 8);
  const H = Math.ceil(legendH + rows.length * rowH + 4);
  const out = [
    `<svg xmlns="http://www.w3.org/2000/svg" class="vr-bars${W > PHONE_WIDTH ? ' vr-x' : ''}" role="img" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-labelledby="${esc(id)}-t ${esc(id)}-d">`,
    `<title id="${esc(id)}-t">${esc(title || id)}</title><desc id="${esc(id)}-d">${esc(
      rows.map((r) => `${r.label}: ${r.values.map((v, i) => `${series[i] ? `${series[i]} ` : ''}${fmt(v)}${unit ? ` ${unit}` : ''}`).join(', ')}`).join('; '),
    )}. Origin: ${esc(origin)}</desc>`,
  ];
  if (legendH) {
    series.forEach((s, i) => {
      const x = labelW + i * 120;
      out.push(`<rect class="s${i + 1}" x="${x}" y="4" width="12" height="12" rx="2"/><text class="legend-t" x="${x + 18}" y="14">${esc(s)}</text>`);
    });
  }
  rows.forEach((r, ri) => {
    const y0 = legendH + ri * rowH + 6;
    out.push(`<text class="blabel" x="${labelW - 10}" y="${r1(y0 + (n * bh + (n - 1) * 3) / 2 + fs * 0.35)}" text-anchor="end">${esc(r.label)}</text>`);
    r.values.forEach((v, i) => {
      const w = Math.max(2, (v / max) * barMax);
      const y = y0 + i * (bh + 3);
      out.push(
        `<rect class="s${i + 1}" x="${labelW}" y="${r1(y)}" width="${r1(w)}" height="${bh}" rx="2"/><text class="bval" x="${r1(labelW + w + 6)}" y="${r1(y + bh - 2)}">${esc(fmt(v))}${unit ? ` ${esc(unit)}` : ''}</text>`,
      );
    });
  });
  out.push('</svg>');
  return out.join('');
}

/** 80×8 inline bar: added share then deleted share of `max` lines. */
export function paintChurn(add, del, max) {
  const W = 80;
  const scale = max > 0 ? W / max : 0;
  const a = Math.min(W, add * scale);
  const d = Math.min(W - a, del * scale);
  return `<svg class="churn" viewBox="0 0 ${W} 8" width="${W}" height="8" aria-hidden="true"><rect class="churn-bg" width="${W}" height="8" rx="2"/>${a ? `<rect class="churn-add" width="${r1(Math.max(1, a))}" height="8"/>` : ''}${d ? `<rect class="churn-del" x="${r1(a)}" width="${r1(Math.max(1, d))}" height="8"/>` : ''}</svg>`;
}
