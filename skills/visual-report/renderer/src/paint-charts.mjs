// Horizontal bars (at most two series), the time-series line chart, sparklines and the inline churn bar of the change map.
import { esc } from './escape.mjs';
import { textWidth, PHONE_WIDTH } from './measure.mjs';
import { useFonts } from './fonts.mjs';

const r1 = (n) => Math.round(n * 10) / 10;
const fmt = (v) => (Number.isInteger(v) ? String(v) : String(Math.round(v * 100) / 100));

/** rows: [{label, values:[n, n?], note?}]; series: names; origin: caption text. A note prints beside its row's last bar. */
export function paintBars({ id, title, rows, series, unit, origin }, design) {
  useFonts(design);
  const fs = design.diagram['font-size'];
  // a noted row's label is set heavier, so it measures wider
  const labelW = Math.min(220, Math.max(...rows.map((r) => textWidth(r.label, fs, r.note ? { weight: 600 } : undefined))) + 18);
  const barMax = 360;
  const noteW = Math.max(0, ...rows.map((r) => (r.note ? textWidth(r.note, fs - 1) + 10 : 0)));
  const valW = 64 + noteW;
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
      rows.map((r) => `${r.label}: ${r.values.map((v, i) => `${series[i] ? `${series[i]} ` : ''}${fmt(v)}${unit ? ` ${unit}` : ''}`).join(', ')}${r.note ? ` (${r.note})` : ''}`).join('; '),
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
    out.push(`<text class="blabel${r.note ? ' noted' : ''}" x="${labelW - 10}" y="${r1(y0 + (n * bh + (n - 1) * 3) / 2 + fs * 0.35)}" text-anchor="end">${esc(r.label)}</text>`);
    r.values.forEach((v, i) => {
      const w = Math.max(2, (v / max) * barMax);
      const y = y0 + i * (bh + 3);
      const note = r.note && i === r.values.length - 1 ? `<tspan class="bnote" dx="10">${esc(r.note)}</tspan>` : '';
      out.push(
        `<rect class="s${i + 1}" x="${labelW}" y="${r1(y)}" width="${r1(w)}" height="${bh}" rx="2"/><text class="bval" x="${r1(labelW + w + 6)}" y="${r1(y + bh - 2)}">${esc(fmt(v))}${unit ? ` ${esc(unit)}` : ''}${note}</text>`,
      );
    });
  });
  out.push('</svg>');
  return out.join('');
}

/** A tick step of 1, 2 or 5 times a power of ten, at least `raw`. */
const niceStep = (raw) => {
  const p = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 5, 10].map((m) => m * p).find((s) => s >= raw);
};

/** Per series: first, min, max, last; the line chart's text version and <desc>. */
export const lineSummary = (rows, series, unit) =>
  Array.from({ length: Math.max(1, ...rows.map((r) => r.values.length)) }, (_, i) => {
    const vs = rows.map((r) => r.values[i]).filter((v) => v !== undefined);
    const u = unit ? ` ${unit}` : '';
    return `${series[i] || 'Value'}: first ${fmt(vs[0])}${u}, min ${fmt(Math.min(...vs))}${u}, max ${fmt(Math.max(...vs))}${u}, last ${fmt(vs.at(-1))}${u} (${rows[0].x} to ${rows.at(-1).x})`;
  });

/**
 * A time series on one y-axis that includes zero: points evenly spaced in row order, the second series dashed so
 * series never rest on colour, the last point of each dotted, each note a numbered marker (listed under the chart).
 * rows: [{x, values:[n, n?], note?}].
 */
export function paintLine({ id, title, rows, series, unit, origin }, design) {
  useFonts(design);
  const fs = design.diagram['font-size'];
  const all = rows.flatMap((r) => r.values);
  const step = niceStep((Math.max(0, ...all) - Math.min(0, ...all)) / 4 || 1);
  const lo = Math.floor(Math.min(0, ...all) / step) * step;
  const hi = Math.max(lo + step, Math.ceil(Math.max(0, ...all) / step) * step);
  const ticks = [];
  for (let t = lo; t <= hi + step / 2; t += step) ticks.push(Math.round(t * 1e6) / 1e6);
  const tick = (t, top) => `${fmt(t)}${top && unit ? ` ${unit}` : ''}`;
  const X0 = Math.ceil(Math.max(...ticks.map((t, i) => textWidth(tick(t, i === ticks.length - 1), fs - 2, { mono: true }))) + 10);
  const plotW = 460;
  const plotH = 150;
  const legendH = series.length > 1 ? 24 : 0;
  const Y0 = legendH + 24;
  const W = X0 + plotW + 24;
  const H = Y0 + plotH + fs + 14;
  const x = (i) => r1(X0 + (rows.length === 1 ? plotW / 2 : (i * plotW) / (rows.length - 1)));
  const y = (v) => r1(Y0 + plotH - ((v - lo) / (hi - lo)) * plotH);
  const n = Math.max(1, ...rows.map((r) => r.values.length));
  const noted = rows.map((r, i) => [r, i]).filter(([r]) => r.note);
  const out = [
    `<svg xmlns="http://www.w3.org/2000/svg" class="vr-line${W > PHONE_WIDTH ? ' vr-x' : ''}" role="img" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-labelledby="${esc(id)}-t ${esc(id)}-d">`,
    `<title id="${esc(id)}-t">${esc(title || id)}</title><desc id="${esc(id)}-d">${esc([...lineSummary(rows, series, unit), ...noted.map(([r], k) => `Note ${k + 1} at ${r.x}: ${r.note}`)].join('; '))}. Origin: ${esc(origin)}</desc>`,
  ];
  series.slice(0, n).forEach((s, i) => {
    if (series.length < 2) return;
    const lx = X0 + i * 140;
    out.push(`<line class="ln s${i + 1}" x1="${lx}" y1="10" x2="${lx + 22}" y2="10"/><text class="legend-t" x="${lx + 28}" y="14">${esc(s)}</text>`);
  });
  ticks.forEach((t, i) => {
    out.push(`<line class="grid${t === 0 ? ' zero' : ''}" x1="${X0}" y1="${y(t)}" x2="${X0 + plotW}" y2="${y(t)}"/><text class="tick" x="${X0 - 6}" y="${r1(y(t) + fs * 0.35)}" text-anchor="end">${esc(tick(t, i === ticks.length - 1))}</text>`);
  });
  // at most 6 x labels, first and last always
  const k = Math.min(rows.length, 6);
  const xs = [...new Set(Array.from({ length: k }, (_, j) => (k === 1 ? 0 : Math.round((j * (rows.length - 1)) / (k - 1)))))];
  for (const i of xs) {
    const anchor = rows.length > 1 && i === 0 ? 'start' : rows.length > 1 && i === rows.length - 1 ? 'end' : 'middle';
    out.push(`<text class="tick" x="${x(i)}" y="${Y0 + plotH + fs + 6}" text-anchor="${anchor}">${esc(rows[i].x)}</text>`);
  }
  for (let s = 0; s < n; s++) {
    const pts = rows.map((r, i) => (r.values[s] === undefined ? null : `${x(i)},${y(r.values[s])}`)).filter(Boolean);
    const last = rows.findLastIndex((r) => r.values[s] !== undefined);
    out.push(`<polyline class="ln s${s + 1}" points="${pts.join(' ')}"/><circle class="pt s${s + 1}" cx="${x(last)}" cy="${y(rows[last].values[s])}" r="3"/>`);
  }
  noted.forEach(([r, i], j) => {
    const cy = Math.max(9, y(Math.max(...r.values)) - 14);
    out.push(`<g class="lnote"><line x1="${x(i)}" y1="${r1(cy + 8)}" x2="${x(i)}" y2="${y(Math.max(...r.values))}"/><circle cx="${x(i)}" cy="${r1(cy)}" r="8"/><text x="${x(i)}" y="${r1(cy + 4)}" text-anchor="middle">${j + 1}</text></g>`);
  });
  out.push('</svg>');
  return out.join('');
}

/** Numbers from a sparkline's comma list. */
export const sparkValues = (s) => String(s).split(',').map((v) => v.trim()).filter(Boolean).map(Number);

/** A word-sized trend line, no axes, last point dotted; the label carries first, min, max and last. */
export function paintSpark(vals) {
  const W = 64;
  const H = 16;
  const min = Math.min(...vals);
  const max = Math.max(...vals);
  const x = (i) => r1(2 + (i * (W - 4)) / (vals.length - 1));
  const y = (v) => r1(max === min ? H / 2 : H - 2 - ((v - min) / (max - min)) * (H - 4));
  const last = vals.length - 1;
  const label = `trend of ${vals.length}: first ${fmt(vals[0])}, min ${fmt(min)}, max ${fmt(max)}, last ${fmt(vals[last])}`;
  return `<svg class="spark" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${label}"><polyline points="${vals.map((v, i) => `${x(i)},${y(v)}`).join(' ')}"/><circle cx="${x(last)}" cy="${y(vals[last])}" r="2"/></svg>`;
}
export const sparkText = (vals) => `trend ${fmt(vals[0])} → ${fmt(vals.at(-1))} (min ${fmt(Math.min(...vals))}, max ${fmt(Math.max(...vals))})`;

/** 80×8 inline bar: added share then deleted share of `max` lines. */
export function paintChurn(add, del, max) {
  const W = 80;
  const scale = max > 0 ? W / max : 0;
  const a = Math.min(W, add * scale);
  const d = Math.min(W - a, del * scale);
  return `<svg class="churn" viewBox="0 0 ${W} 8" width="${W}" height="8" aria-hidden="true"><rect class="churn-bg" width="${W}" height="8" rx="2"/>${a ? `<rect class="churn-add" width="${r1(Math.max(1, a))}" height="8"/>` : ''}${d ? `<rect class="churn-del" x="${r1(a)}" width="${r1(Math.max(1, d))}" height="8"/>` : ''}</svg>`;
}
