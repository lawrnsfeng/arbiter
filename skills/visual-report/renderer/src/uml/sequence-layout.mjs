// Sequence diagram layout and paint (UML 2.5.1 ch. 17 Interactions). Fixed geometry, no ELK: lifelines are columns,
// rows run top-down in draft order. Vertical bands first (every row owns a band, so labels on different rows never
// meet), then activation bars (execution specifications, §17.2.4.4) from the messages, then column positions from
// width constraints (every label, bar, self-call loop, note and frame edge gets room before the next lifeline).
import { tw, text, sizeOf, lineH, geometry, paintFrame, frameTab, sizeNote, paintNote, svgRoot, markerEnd, markerStart, path, esc, r1, useFonts, MAX_WIDTH, PHONE_WIDTH } from './common.mjs';

/** Operators whose operands are split by `else` rows; operators whose body may not run. */
export const MULTI = new Set(['alt', 'par', 'strict', 'seq']);
const MAYBE = new Set(['opt', 'loop', 'break', 'neg']);
export const OPS = ['alt', 'opt', 'loop', 'par', 'break', 'critical', 'neg', 'assert', 'strict', 'seq', 'ignore', 'consider'];
export const LOOP_BOUNDS = /^loop\s*\(\s*\d+\s*(?:,\s*(?:\d+|\*)\s*)?\)$/;
export const opBase = (op) => op.replace(/\s*\(.*$/, '');
/** Message ends that are not lifelines: a found or lost message's dot, a gate on the left or right frame edge. */
export const PSEUDO = { '*': 'a found/lost end', '[': 'the left frame edge', ']': 'the right frame edge' };
/** ignore/consider carry their message list in the pentagon; loop keeps its bounds there. */
export const opLabel = (f) => (f.base === 'ignore' || f.base === 'consider' ? `${f.op} {${(f.guard || '').replace(/^\{|\}$/g, '').trim()}}` : f.op);
/** The [guard] of an operand: alt's guardless else reads [else]; ignore/consider hold names, not guards. */
export function guardOf(base, it) {
  if (base === 'ignore' || base === 'consider') return '';
  if (it.type === 'else' && base === 'alt') return `[${it.guard || 'else'}]`;
  return it.guard ? `[${it.guard}]` : '';
}

const BAR = 12; // activation bar width
const NEST = 6; // a nested bar sits this far right of the one it runs in
const SELF_W = 30; // how far a self-message loops out
const SELF_H = 20; // and down
const UNREPLIED = 18; // a bar with nothing after it reaches this far below its call
const SELF_BAR = 24; // an unanswered self call's nested bar, long enough to read as a bar, not a stray square
const LM = 12; // room each side of a message label
const GAP = 20; // between whatever hangs off two neighbouring lifelines
const M = 4; // outer margin
const FIG = 42; // stick figure height

const wrap = (s, max, design) => {
  const out = [];
  for (const w of String(s).split(/\s+/)) {
    if (out.length && tw(`${out.at(-1)} ${w}`, 'body', design) <= max) out[out.length - 1] += ` ${w}`;
    else out.push(w);
  }
  return out;
};

/** Fragments and interaction uses from the flat rows: operands, nesting, covered columns, the frame around each row. */
export function structure(model) {
  const col = Object.fromEntries(model.lifelines.map((l, i) => [l.id, i]));
  const frames = [];
  const open = [];
  const encl = []; // innermost frame open at each row
  const ctx = new Map(); // message → "loop [each] › alt [ok]"
  const touch = (...ids) => {
    for (const f of open) for (const id of ids) if (id in col) f.cols.add(col[id]);
  };
  model.items.forEach((it, i) => {
    encl[i] = open.at(-1) ?? null;
    if (it.type === 'frag') {
      const f = { i, op: it.op, base: opBase(it.op), guard: it.guard, operands: [{ i, it }], cols: new Set(), parent: open.at(-1) ?? null, depth: open.length, kids: [] };
      f.parent?.kids.push(f);
      frames.push(f);
      open.push(f);
    } else if (it.type === 'else') open.at(-1)?.operands.push({ i, it });
    else if (it.type === 'end') {
      const f = open.pop();
      if (f) f.end = i;
    } else if (it.type === 'ref') {
      const r = { i, ref: true, label: it.label, cols: new Set((it.covers.length ? it.covers : model.lifelines.map((l) => l.id)).filter((id) => id in col).map((id) => col[id])), parent: open.at(-1) ?? null, depth: open.length, kids: [] };
      r.parent?.kids.push(r);
      frames.push(r);
      touch(...it.covers);
      if (!it.covers.length) for (const f of open) for (const c of r.cols) f.cols.add(c);
    } else if (it.type === 'msg') {
      touch(it.from, it.to);
      if (open.length) ctx.set(it, open.map((f) => `${opLabel(f)} ${guardOf(f.base, f.operands.at(-1).it)}`.trim()).join(' › '));
    } else if (it.on) touch(it.on);
  });
  for (const f of open) f.end = model.items.length;
  // an empty frame covers every lifeline
  for (const f of frames) if (!f.cols.size) for (let c = 0; c < model.lifelines.length; c++) f.cols.add(c);
  return { frames, encl, ctx, col };
}

/** Lay out and paint; returns { svg, geometry }. */
export function paint(model, design, desc) {
  useFonts(design);
  const gid = model.id || 'seq';
  const n = model.lifelines.length;
  const { frames, encl, ctx, col } = structure(model);
  const items = model.items;
  const s = sizeOf('body', design);
  const B = lineH('body', design);
  const ms = sizeOf('mono', design);
  const tabH = frameTab('x', design).h;
  const msgs = items.filter((it) => it.type === 'msg');
  const byName = new Map(msgs.filter((m) => m.name).map((m) => [m.name, m]));
  const created = new Map(msgs.filter((m) => m.style === 'create').map((m) => [m.to, m]));
  const destroyed = new Map();
  for (const it of items) if (it.type === 'destroy') destroyed.set(it.on, it);
  for (const m of msgs) if (m.style === 'delete') destroyed.set(m.to, m);

  // ---- heads
  const head = model.lifelines.map((l) => {
    const w = tw(l.label, 'name', design);
    return l.kind === 'actor' ? { w: Math.ceil(Math.max(w + 12, 48)), h: FIG + 6 + lineH('name', design), fig: true } : { w: Math.ceil(Math.max(w + 26, 96)), h: lineH('name', design) + 20 };
  });
  const sdTab = frameTab(`sd ${model.title || gid}`, design);
  const headTop = M + sdTab.h + 14;
  const bandH = Math.max(40, ...head.filter((_, i) => !created.has(model.lifelines[i].id)).map((h) => h.h));
  const headsBottom = headTop + bandH;

  // ---- vertical bands
  const Y = [];
  let top = headsBottom + 16;
  let lastMsg = null;
  const timeOf = new Map(); // message → its time label
  items.forEach((it, i) => {
    const p = {};
    Y[i] = p;
    if (it.type === 'msg') {
      const lead = it.style === 'create' ? head[col[it.to]].h / 2 + 4 : B + 8;
      p.y = top + Math.max(B + 8, lead);
      p.yIn = it.from === it.to ? p.y + SELF_H : p.y;
      // a self call leaves room under its loop for the nested bar it opens
      top = Math.max(p.yIn + (it.from === it.to ? SELF_BAR + 8 : 20), it.style === 'create' ? p.y + head[col[it.to]].h / 2 + 10 : 0);
      lastMsg = { it, p };
    } else if (it.type === 'frag') {
      p.top = top + 6;
      p.guardTop = p.top + tabH + 5;
      top = it.guard && !['ignore', 'consider'].includes(opBase(it.op)) ? p.guardTop + s * 1.05 + 6 : p.top + tabH + 8;
    } else if (it.type === 'else') {
      p.sep = top + 6;
      p.guardTop = p.sep + 6;
      const g = guardOf(encl[i]?.base ?? 'alt', it);
      top = g ? p.guardTop + s * 1.05 + 6 : p.sep + 10;
    } else if (it.type === 'end') {
      // room under the last row for a bar that runs to the end of its operand
      p.bottom = top + 12;
      top = p.bottom + 6;
    } else if (it.type === 'phase') {
      p.top = top + 4;
      p.h = B + 12;
      top = p.top + p.h + 8;
    } else if (it.type === 'ref') {
      p.top = top + 6;
      p.h = tabH + B + 14;
      top = p.top + p.h + 10;
    } else if (it.type === 'note') {
      const lines = wrap(it.text, 220, design);
      p.note = sizeNote(lines, design);
      p.top = top + 4;
      p.anchor = it.on ? null : lastMsg;
      top = p.top + p.note.h + 10;
    } else if (it.type === 'state') {
      p.braced = /^\{.*\}$/.test(it.text);
      p.w = Math.ceil(tw(it.text, p.braced ? 'mono' : 'body', design) + (p.braced ? 10 : 24));
      p.h = B + (p.braced ? 2 : 10);
      p.top = top + 4;
      top = p.top + p.h + 8;
    } else if (it.type === 'destroy') {
      p.y = top + 10;
      top = p.y + 14;
    } else if (it.type === 'time' && lastMsg) {
      const m = lastMsg;
      const line = it.end === 'receive' ? m.p.yIn : m.p.y;
      p.msg = m.it;
      p.base = line + 6 + ms * 0.8;
      timeOf.set(m.it, { it, p });
      top = Math.max(top, line + 6 + ms * 1.05 + 10);
    }
  });
  const bottom = top + 8;

  // ---- activation bars
  const { bars, levels } = activations(items, Y, msgs);
  for (const b of bars) {
    const d = destroyed.get(b.actor);
    if (d) b.end = Math.min(b.end, Y[items.indexOf(d)].y);
  }
  const level = new Map(msgs.map((m, k) => [m, levels[k]]));
  const lifeEnd = model.lifelines.map((l) => (destroyed.has(l.id) ? Y[items.indexOf(destroyed.get(l.id))].y : bottom));
  const headY = model.lifelines.map((l, i) => (created.has(l.id) ? Y[items.indexOf(created.get(l.id))].y - head[i].h / 2 : headsBottom - head[i].h));
  const off = (lvl, dir) => (lvl < 0 ? 0 : lvl * NEST + (dir * BAR) / 2);
  const barExt = (c, side, y0, y1) => Math.max(0, ...bars.filter((b) => col[b.actor] === c && b.start <= y1 && b.end >= y0).map((b) => (side > 0 ? b.level * NEST + BAR / 2 : BAR / 2 - b.level * NEST)));

  // ---- horizontal: what hangs off each lifeline, and what each message needs between its ends
  const hang = []; // {c, side: 1 right | -1 left, ext, y0, y1}
  for (const b of bars) {
    hang.push({ c: col[b.actor], side: 1, ext: b.level * NEST + BAR / 2, y0: b.start, y1: b.end });
    hang.push({ c: col[b.actor], side: -1, ext: BAR / 2 - b.level * NEST, y0: b.start, y1: b.end });
  }
  model.lifelines.forEach((l, i) => {
    if (created.has(l.id)) for (const side of [1, -1]) hang.push({ c: i, side, ext: head[i].w / 2, y0: headY[i], y1: headY[i] + head[i].h });
    if (destroyed.has(l.id)) for (const side of [1, -1]) hang.push({ c: i, side, ext: 10, y0: lifeEnd[i] - 10, y1: lifeEnd[i] + 10 });
  });
  const cons = []; // X[b] - X[a] >= d, columns -1 (left frame edge) .. n (right frame edge)
  const C = (id) => (id === '[' ? -1 : id === ']' ? n : col[id]);
  const mg = msgs.map((m) => {
    const [lf, lt] = level.get(m);
    const p = Y[items.indexOf(m)];
    const lw = m.label ? tw(m.label, 'body', design) : 0;
    const t = timeOf.get(m);
    const tw2 = t ? tw(t.it.label, 'mono', design) + 10 : 0;
    const g = { m, p, lf, lt, lw, t, tw: tw2 };
    if (m.from === m.to) {
      g.kind = 'self';
      g.c = col[m.from];
      g.o1 = off(lf, 1);
      g.o2 = off(lt, 1);
      const ext = Math.max(g.o1 + 6 + Math.max(lw, tw2), Math.max(g.o1, g.o2) + SELF_W + 4);
      hang.push({ c: g.c, side: 1, ext: ext + 2, y0: p.y - B - 4, y1: p.yIn + 4 });
    } else if (m.from === '*') {
      g.kind = 'found';
      g.c = col[m.to];
      g.o2 = off(lt, -1);
      g.len = Math.max(Math.max(lw, tw2) + 2 * LM, 56);
      hang.push({ c: g.c, side: -1, ext: g.len - g.o2 + 6, y0: p.y - B - 4, y1: p.y + 6 });
    } else if (m.to === '*') {
      g.kind = 'lost';
      g.c = col[m.from];
      g.o1 = off(lf, 1);
      g.len = Math.max(Math.max(lw, tw2) + 2 * LM, 56);
      hang.push({ c: g.c, side: 1, ext: g.o1 + g.len + 6, y0: p.y - B - 4, y1: p.y + 6 });
    } else {
      g.kind = 'line';
      g.a = C(m.from);
      g.b = C(m.to);
      g.dir = g.b > g.a ? 1 : -1;
      g.o1 = g.a < 0 || g.a >= n ? 0 : off(lf, g.dir);
      g.o2 = g.b < 0 || g.b >= n ? 0 : m.style === 'create' ? (-g.dir * head[g.b].w) / 2 : off(lt, -g.dir);
      const need = Math.max(Math.max(lw, tw2) + 2 * LM, 48);
      if (g.dir > 0) cons.push({ a: g.a, b: g.b, d: need + g.o1 - g.o2 });
      else cons.push({ a: g.b, b: g.a, d: need + g.o2 - g.o1 });
    }
    return g;
  });
  const gOf = new Map(mg.map((g) => [g.m, g]));
  // notes beside a lifeline, or beside the right end of the message above them; state invariants centred on their lifeline
  items.forEach((it, i) => {
    const p = Y[i];
    if (it.type === 'note') {
      const g = p.anchor && gOf.get(p.anchor.it);
      p.c = it.on ? col[it.on] : g.kind === 'self' || g.kind === 'found' || g.kind === 'lost' ? g.c : Math.max(...[g.a, g.b].filter((c) => c >= 0 && c < n));
      p.lead = g?.kind === 'self' ? Math.max(g.o1, g.o2) + SELF_W + 14 : barExt(p.c, 1, p.top, p.top + p.note.h) + 16;
      hang.push({ c: p.c, side: 1, ext: p.lead + p.note.w, y0: p.top, y1: p.top + p.note.h });
    } else if (it.type === 'state') for (const side of [1, -1]) hang.push({ c: col[it.on], side, ext: p.w / 2, y0: p.top, y1: p.top + p.h });
  });
  const hangAt = (c, side, y0 = -Infinity, y1 = Infinity) => Math.max(0, ...hang.filter((h) => h.c === c && h.side === side && h.y0 <= y1 && h.y1 >= y0).map((h) => h.ext));
  // frames, innermost first: each edge clears what hangs inside it, an outer frame clears the inner one by 10px
  for (const f of frames) {
    f.l = Math.min(...f.cols);
    f.r = Math.max(...f.cols);
    if (f.ref) {
      f.top = Y[f.i].top;
      f.bottom = f.top + Y[f.i].h;
    } else {
      f.top = Y[f.i].top;
      f.bottom = f.end < items.length ? Y[f.end].bottom : bottom - 4;
    }
  }
  for (const f of [...frames].sort((a, b) => b.depth - a.depth)) {
    f.padL = Math.max(f.ref ? 22 : 18, hangAt(f.l, -1, f.top, f.bottom) + 12, ...f.kids.filter((k) => k.l === f.l).map((k) => k.padL + 10));
    f.padR = Math.max(f.ref ? 22 : 18, hangAt(f.r, 1, f.top, f.bottom) + 12, ...f.kids.filter((k) => k.r === f.r).map((k) => k.padR + 10));
    const tab = frameTab(f.ref ? 'ref' : opLabel(f), design).w;
    const need = f.ref ? 2 * (tab + 10) + tw(f.label, 'name', design) : Math.max(tab + 12, ...f.operands.map((o) => tw(guardOf(f.base, o.it), 'body', design) + 20));
    if (f.l < f.r) cons.push({ a: f.l, b: f.r, d: need - f.padL - f.padR });
    else f.padR = Math.max(f.padR, need - f.padL);
  }
  // everything hanging off a lifeline at some height: bars, loops, notes, heads, and the frame edges beside it
  const side = (c, s) => [...hang.filter((h) => h.c === c && h.side === s), ...frames.filter((f) => (s > 0 ? f.r : f.l) === c).map((f) => ({ ext: s > 0 ? f.padR : f.padL, y0: f.top, y1: f.bottom }))];
  const L = (c) => Math.max(0, ...side(c, -1).map((h) => h.ext));
  const R = (c) => Math.max(0, ...side(c, 1).map((h) => h.ext));
  /** Room between lifelines c and c + 1: each side clears the other lifeline, and two things at the same height clear each other. */
  const between = (c) => {
    const [rs, ls] = [side(c, 1), side(c + 1, -1)];
    let need = Math.max(0, ...rs.map((h) => h.ext + 16), ...ls.map((h) => h.ext + 16));
    for (const a of rs) for (const b of ls) if (a.y0 <= b.y1 && b.y0 <= a.y1) need = Math.max(need, a.ext + b.ext + GAP);
    return need;
  };
  // durations sit in a gutter left of the first lifeline, one lane each
  const durs = items.filter((it) => it.type === 'duration' && byName.has(it.from) && byName.has(it.to));
  const lanes = durs.map((d) => Math.ceil(tw(d.label, 'mono', design)) + 26);
  const gutter = lanes.reduce((a, b) => a + b, 0);
  for (let c = 0; c < n - 1; c++) cons.push({ a: c, b: c + 1, d: Math.max(between(c), (head[c].w + head[c + 1].w) / 2 + 28, 120) });
  if (n) {
    cons.push({ a: -1, b: 0, d: Math.max(L(0) + 16, head[0].w / 2 + 16) + gutter });
    cons.push({ a: n - 1, b: n, d: Math.max(R(n - 1) + 16, head[n - 1].w / 2 + 16) });
  }
  const phaseW = Math.max(0, ...items.filter((it) => it.type === 'phase').map((it) => tw(it.label, 'name', design) + 40));
  cons.push({ a: -1, b: n, d: Math.max(sdTab.w + 24, phaseW, 160) });
  const X = new Array(n + 2).fill(0); // X[c + 1]
  X[0] = M;
  for (let c = 0; c <= n; c++) X[c + 1] = Math.max(X[c], ...cons.filter((k) => k.b === c).map((k) => X[k.a + 1] + k.d));
  // spread a narrow diagram so it uses the column (two lifelines still fit a phone): extra room goes into the gaps
  const target = n <= 2 ? PHONE_WIDTH : Math.min(MAX_WIDTH - 40, 180 * n + 60);
  const extra = target - (X[n + 1] + M);
  if (extra > 0) {
    if (n > 1) for (let c = 1; c < n; c++) for (let k = c + 1; k <= n + 1; k++) X[k] += extra / (n - 1);
    else {
      X[1] += extra / 2;
      X[2] += extra;
    }
  }
  const x = (c) => X[c + 1];
  const W = Math.ceil(x(n) + M);
  const H = Math.ceil(bottom + 14 + M);
  for (const f of frames) {
    f.left = x(f.l) - f.padL;
    f.right = x(f.r) + f.padR;
  }
  // message ends: bar edges, a head's side for create, a frame edge for gates, a dot for found and lost
  for (const g of mg) {
    if (g.kind === 'self') {
      g.x1 = x(g.c) + g.o1;
      g.x2 = x(g.c) + g.o2;
      g.out = Math.max(g.x1, g.x2) + SELF_W;
      g.dir = 1;
    } else if (g.kind === 'found') {
      g.x2 = x(g.c) + g.o2;
      g.x1 = g.x2 - g.len;
      g.dir = 1;
    } else if (g.kind === 'lost') {
      g.x1 = x(g.c) + g.o1;
      g.x2 = g.x1 + g.len;
      g.dir = 1;
    } else {
      g.x1 = x(g.a) + g.o1;
      g.x2 = x(g.b) + g.o2;
    }
  }

  // ---- paint
  const geo = geometry();
  geo.data.width = W;
  geo.data.height = H;
  const sd = { left: x(-1), right: x(n), top: M, bottom: bottom + 14 };
  geo.node('sd', sd.left, sd.top, sd.right - sd.left, sd.bottom - sd.top, null, { area: true });
  const fid = new Map(frames.map((f, k) => [f, `${f.ref ? 'ref' : 'frag'}-${k + 1}`]));
  const box = (f) => ({ x: f.left, y: f.top, w: f.right - f.left, h: f.bottom - f.top });
  for (const f of frames) {
    const b = box(f);
    // a combined fragment is an area messages run through; an interaction use is opaque, nothing may cross it
    geo.node(fid.get(f), b.x, b.y, b.w, b.h, f.parent ? fid.get(f.parent) : 'sd', { area: !f.ref });
  }
  const within = (t, b) => t.x >= b.x && t.y >= b.y && t.x + t.w <= b.x + b.w && t.y + t.h <= b.y + b.h;
  /** The innermost fragment frame around a box, else the sd frame: the owner a label must stay inside. */
  const ownerOf = (t) => {
    let best = null;
    for (const f of frames) if (!f.ref && within(t, box(f)) && (!best || f.depth > best.depth)) best = f;
    return best ? fid.get(best) : 'sd';
  };
  const label = (str, X0, y, role, opts = {}) => {
    const w = tw(str, role, design);
    const left = opts.anchor === 'middle' ? X0 - w / 2 : opts.anchor === 'end' ? X0 - w : X0;
    const sz = sizeOf(role, design);
    const t = { x: left, y: y - sz * 0.8, w, h: sz * 1.05 };
    const plate = opts.plate ? `<rect class="u-plate" x="${r1(left - 3)}" y="${r1(t.y - 1)}" width="${r1(w + 6)}" height="${r1(t.h + 2)}" rx="2"/>` : '';
    return plate + text(geo, str, X0, y, role, design, { ...opts, owner: opts.owner ?? ownerOf(t) });
  };
  const out = [paintFrame(geo, 'sd', `sd ${model.title || gid}`, sd.left, sd.top, sd.right - sd.left, sd.bottom - sd.top, design, { cls: 'u-frame sq-sd' })];
  // phases: a band across the frame
  items.forEach((it, i) => {
    if (it.type !== 'phase') return;
    const p = Y[i];
    out.push(`<g class="sq-phase"><rect x="${r1(sd.left + 6)}" y="${r1(p.top)}" width="${r1(sd.right - sd.left - 12)}" height="${r1(p.h)}" rx="3"/>${label(it.label, sd.left + 16, p.top + p.h / 2 + s * 0.35, 'name', { owner: 'sd' })}</g>`);
  });
  // lifelines, their bars and heads: one selectable group each
  model.lifelines.forEach((l, i) => {
    const cx = x(i);
    const h = head[i];
    const hy = headY[i];
    const own = bars
      .filter((b) => b.actor === l.id)
      .sort((p, q) => p.level - q.level)
      .map((b) => `<rect class="sq-act" x="${r1(cx - BAR / 2 + b.level * NEST)}" y="${r1(b.start)}" width="${BAR}" height="${r1(Math.max(4, b.end - b.start))}"/>`);
    const parent = created.has(l.id) ? ownerOf({ x: cx - h.w / 2, y: hy, w: h.w, h: h.h }) : 'sd';
    geo.node(l.id, cx - h.w / 2, hy, h.w, h.h, parent);
    let shape;
    if (h.fig) {
      const t = hy + 2;
      shape = `<g class="sq-fig"><circle cx="${r1(cx)}" cy="${r1(t + 7)}" r="7"/><path d="M${r1(cx)} ${r1(t + 14)} V${r1(t + 28)} M${r1(cx - 12)} ${r1(t + 19)} H${r1(cx + 12)} M${r1(cx - 10)} ${r1(t + 40)} L${r1(cx)} ${r1(t + 28)} L${r1(cx + 10)} ${r1(t + 40)}"/></g>${text(geo, l.label, cx, hy + FIG + 6 + sizeOf('name', design) * 0.95, 'name', design, { anchor: 'middle', owner: l.id })}`;
    } else
      shape = `<rect class="box sq-head" x="${r1(cx - h.w / 2)}" y="${r1(hy)}" width="${r1(h.w)}" height="${r1(h.h)}" rx="3"/>${text(geo, l.label, cx, hy + h.h / 2 + sizeOf('name', design) * 0.35, 'name', design, { anchor: 'middle', owner: l.id })}`;
    const end = lifeEnd[i];
    const x0 = destroyed.has(l.id) ? `<path class="sq-x" d="M${r1(cx - 9)} ${r1(end - 9)} L${r1(cx + 9)} ${r1(end + 9)} M${r1(cx + 9)} ${r1(end - 9)} L${r1(cx - 9)} ${r1(end + 9)}"/>` : '';
    // the name is the group's first text child: page.js reads it for the status line
    out.push(`<g class="n actor" data-node="${esc(l.id)}" id="${esc(gid)}-${esc(l.id)}">${shape}<path class="sq-life" d="M${r1(cx)} ${r1(hy + h.h)} V${r1(end)}"/>${own.join('')}${x0}</g>`);
  });
  // notes and state invariants sit over the lifelines
  items.forEach((it, i) => {
    const p = Y[i];
    if (it.type === 'note') {
      const nx = x(p.c) + p.lead;
      const id = `note-${i}`;
      geo.node(id, nx, p.top, p.note.w, p.note.h, ownerOf({ x: nx, y: p.top, w: p.note.w, h: p.note.h }));
      let anchor;
      if (it.on) anchor = [x(p.c) + barExt(p.c, 1, p.top, p.top + 20), p.top + 14];
      else {
        const g = gOf.get(p.anchor.it);
        // the end of the message at the note's lifeline, so the anchor crosses nothing
        anchor = g.kind === 'self' ? [g.out, (g.p.y + g.p.yIn) / 2] : g.kind === 'line' && g.a === p.c ? [g.x1 + g.dir * 10, g.p.y] : [g.x2 - g.dir * 10, g.p.y];
      }
      out.push(`<g class="sq-note"><path class="u-anchor" d="M${r1(nx)} ${r1(p.top + 12)} L${r1(anchor[0])} ${r1(anchor[1])}"/>${paintNote(geo, id, p.note, nx, p.top, design)}</g>`);
    } else if (it.type === 'state') {
      const cx = x(col[it.on]);
      const id = `state-${i}`;
      geo.node(id, cx - p.w / 2, p.top, p.w, p.h, ownerOf({ x: cx - p.w / 2, y: p.top, w: p.w, h: p.h }));
      out.push(
        `<g class="sq-state${p.braced ? ' braced' : ''}"><rect x="${r1(cx - p.w / 2)}" y="${r1(p.top)}" width="${r1(p.w)}" height="${r1(p.h)}" rx="${p.braced ? 2 : 9}"/>${text(geo, it.text, cx, p.top + p.h / 2 + sizeOf(p.braced ? 'mono' : 'body', design) * 0.35, p.braced ? 'mono' : 'body', design, { anchor: 'middle', owner: id })}</g>`,
      );
    }
  });
  // fragment frames and interaction uses, over the lifelines; their labels on plates
  for (const f of frames) {
    const id = fid.get(f);
    const b = box(f);
    if (f.ref) {
      out.push(`<g class="sq-ref"><rect class="sq-ref-box" x="${r1(b.x)}" y="${r1(b.y)}" width="${r1(b.w)}" height="${r1(b.h)}"/>${paintFrame(geo, id, 'ref', b.x, b.y, b.w, b.h, design)}${text(geo, f.label, b.x + b.w / 2, b.y + (b.h + tabH) / 2 + sizeOf('name', design) * 0.3, 'name', design, { anchor: 'middle', owner: id })}</g>`);
      continue;
    }
    const parts = [paintFrame(geo, id, opLabel(f), b.x, b.y, b.w, b.h, design)];
    f.operands.forEach((o, k) => {
      const p = Y[o.i];
      if (k) parts.push(`<path class="sq-sep" d="M${r1(b.x)} ${r1(p.sep)} H${r1(b.x + b.w)}"/>`);
      const g = guardOf(f.base, o.it);
      if (g) parts.push(label(g, b.x + 10, p.guardTop + s * 0.8, 'body', { plate: true, owner: id, cls: 'sq-guard' }));
    });
    out.push(`<g class="sq-frag" data-op="${esc(f.base)}">${parts.join('')}</g>`);
  }
  // general orderings under the messages, so a message label's plate covers the dotted line where they meet
  for (const it of items) {
    if (it.type !== 'order' || !byName.has(it.from) || !byName.has(it.to)) continue;
    const [a, b] = [gOf.get(byName.get(it.from)), gOf.get(byName.get(it.to))];
    const p1 = [a.x2, a.p.yIn];
    const p2 = [b.x1, b.p.y];
    const mid = [(p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2];
    out.push(`<g class="sq-order"><path class="sq-ord" d="M${r1(p1[0])} ${r1(p1[1])} L${r1(mid[0])} ${r1(mid[1])}"${markerEnd(gid, 'filled')}/><path class="sq-ord" d="M${r1(mid[0])} ${r1(mid[1])} L${r1(p2[0])} ${r1(p2[1])}"/></g>`);
  }
  // messages
  mg.forEach((g, k) => {
    const { m, p } = g;
    const y = p.y;
    const style = m.style || 'call';
    // UML 2.5.1 §17.4.4: call filled head; async, reply and create open; reply and create dashed
    const head2 = style === 'call' ? 'filled' : 'open';
    const dashed = style === 'return' || style === 'create';
    let d;
    let lab = '';
    let extra = '';
    if (g.kind === 'self') {
      d = path([[g.x1, y], [g.out, y], [g.out, p.yIn], [g.x2, p.yIn]], 5);
      if (m.label) lab = label(m.label, g.x1 + 6, y - 6, 'body', { plate: true, cls: 'mlabel' });
    } else {
      if (g.kind === 'found') extra = `<circle class="sq-dot" cx="${r1(g.x1)}" cy="${r1(y)}" r="4.5"/>`;
      else if (g.kind === 'lost') extra = `<circle class="sq-dot" cx="${r1(g.x2 + 4.5)}" cy="${r1(y)}" r="4.5"/>`;
      d = `M${r1(g.x1)} ${r1(y)} H${r1(g.x2)}`;
      if (m.label) lab = label(m.label, (g.x1 + g.x2) / 2, y - 6, 'body', { anchor: 'middle', plate: true, cls: 'mlabel' });
      if (style === 'delete') extra += `<path class="sq-x" d="M${r1(x(g.b) - 9)} ${r1(y - 9)} L${r1(x(g.b) + 9)} ${r1(y + 9)} M${r1(x(g.b) + 9)} ${r1(y - 9)} L${r1(x(g.b) - 9)} ${r1(y + 9)}"/>`;
    }
    if (g.t) {
      const { it, p: tp } = g.t;
      const recv = it.end === 'receive';
      const ex = g.kind === 'self' ? g.x1 + 6 : recv ? g.x2 : g.x1;
      const dir = g.kind === 'self' ? 1 : recv ? -g.dir : g.dir;
      lab += label(it.label, ex + dir * 8, tp.base, 'mono', { anchor: dir > 0 ? 'start' : 'end', cls: 'sq-time' });
    }
    const inside = ctx.get(m);
    const cls = `edge sq-msg${dashed ? ' sq-dashed' : ''}${style === 'return' ? ' sq-reply' : ''}`;
    out.push(
      `<g class="m" data-from="${esc(m.from)}" data-to="${esc(m.to)}" data-kind="${esc(style)}" data-n="${k + 1}"${inside ? ` data-in="${esc(inside)}"` : ''}><path class="hit" d="${d}"/><path class="${cls}" data-from="${esc(m.from)}" data-to="${esc(m.to)}" d="${d}"${markerEnd(gid, head2)}/>${extra}${lab}</g>`,
    );
  });
  // duration constraints in the gutter
  let lane = x(-1) + 10;
  durs.forEach((dd, j) => {
    const [a, b] = [gOf.get(byName.get(dd.from)), gOf.get(byName.get(dd.to))];
    const lw = lanes[j] - 26;
    const bx = lane + lw + 10;
    const [y1, y2] = [a.p.y, b.p.y];
    out.push(
      `<g class="sq-dur"><path class="sq-lead" d="M${r1(bx + 7)} ${r1(y1)} H${r1(Math.min(a.x1, a.x2) - 3)} M${r1(bx + 7)} ${r1(y2)} H${r1(Math.min(b.x1, b.x2) - 3)}"/><path class="sq-tick" d="M${r1(bx - 5)} ${r1(y1)} H${r1(bx + 7)} M${r1(bx - 5)} ${r1(y2)} H${r1(bx + 7)}"/><path class="sq-dim" d="M${r1(bx)} ${r1(y1 + 1)} V${r1(y2 - 1)}"${markerStart(gid, 'open')}${markerEnd(gid, 'open')}/>${label(dd.label, bx - 6, (y1 + y2) / 2 + ms * 0.35, 'mono', { anchor: 'end', plate: true, cls: 'sq-time' })}</g>`,
    );
    lane += lanes[j];
  });
  const svg = svgRoot({ gid, type: 'sequence', width: W, height: H, title: model.title || gid, desc, body: out.join('') });
  return { svg, geometry: geo.data };
}

/**
 * Activation bars from calls and returns. A call starts a bar on the receiver; the return that answers it (the next
 * return from the receiver to the caller, innermost first) ends it. A bar opened while the lifeline is already active
 * nests one step right. A call with no return ends when the caller sends again (or the diagram ends), at the last
 * message the receiver sent or received meanwhile, else at the next message after the call. A self-call with no return
 * is a short nested bar. Async, create and delete messages start no bar. Each operand of a multi-operand fragment
 * (alt, par, strict, seq) starts from the activations open when the fragment began, so a bar answered in every operand
 * ends at the last answer. An opt, loop, break or neg body may not run, so after its end the activations open when it
 * began are open again; a bar the body opened and left unanswered ends at the operand's last touch, else at the
 * separator or bottom edge. Returns the bars and, per message, the bar level at each end (-1 = the bare lifeline).
 */
function activations(items, Y, msgs) {
  const clone = (o) => Object.fromEntries(Object.entries(o).map(([a, st]) => [a, [...st]]));
  const walk = (state, onMsg) => {
    const snaps = [];
    let k = 0;
    items.forEach((it, i) => {
      if (it.type === 'frag') snaps.push({ op: opBase(it.op), s: clone(state.s) });
      else if (it.type === 'else' && snaps.length) state.restore(snaps.at(-1).s, Y[i].sep);
      else if (it.type === 'end' && snaps.length) {
        const snap = snaps.pop();
        if (MAYBE.has(snap.op)) state.restore(snap.s, Y[i].bottom);
        else state.settle?.(snap.s, Y[i].bottom);
      } else if (it.type === 'msg') onMsg(it, Y[i], k++);
    });
  };
  const real = (id) => !(id in PSEUDO);
  const answer = new Map(); // return index → index of the call it answers
  const answered = new Set();
  const p = { s: {}, restore: (snap) => (p.s = clone(snap)) };
  walk(p, (m, _y, k) => {
    if (m.style === 'call' && real(m.to)) (p.s[m.to] ??= []).push({ k, caller: m.from });
    else if (m.style === 'return') {
      const st = p.s[m.from] ?? [];
      const j = st.findLastIndex((e) => e.caller === m.to);
      if (j >= 0) {
        answer.set(k, st[j].k);
        answered.add(st[j].k);
        st.length = j;
      }
    }
  });
  const msgYs = msgs.map((m) => Y[items.indexOf(m)].y);
  const bars = [];
  const levels = [];
  const lapse = (b) => close(b, b.touch ?? msgYs[b.k + 1] ?? b.start + UNREPLIED);
  // a bar left open at a separator or a bottom edge stops just short of it, so it never crosses the frame line
  const short = (b, y) => close(b, b.touch ?? Math.max(b.start + UNREPLIED, y - 6));
  const st = {
    s: {},
    restore: (snap, y) => {
      // bars opened in the operand and still open end inside it; bars open when the fragment began reopen
      const keep = new Set(Object.values(snap).flat());
      for (const b of bars) if (b.end === undefined && !keep.has(b)) short(b, y);
      for (const b of keep) if (b.end !== undefined) [b.prev, b.end] = [Math.max(b.prev ?? -Infinity, b.end), undefined];
      st.s = clone(snap);
    },
    // a fragment that always runs: bars its body opened and nobody answers end inside it
    settle: (snap, y) => {
      const keep = new Set(Object.values(snap).flat());
      for (const b of bars) if (b.end === undefined && !keep.has(b) && !answered.has(b.k)) short(b, y);
    },
  };
  const stack = (a) => (st.s[a] ??= []);
  const top = (a) => (real(a) ? (stack(a).at(-1)?.level ?? -1) : -1);
  function close(b, y) {
    b.end = Math.max(y, b.prev ?? -Infinity);
    const s = stack(b.actor);
    if (s.includes(b)) s.splice(s.indexOf(b), 1);
  }
  walk(st, (m, p, k) => {
    for (const b of bars) if (b.end === undefined && !answered.has(b.k) && b.caller === m.from && b.actor !== m.from) lapse(b);
    for (const b of stack(m.from)) b.touch = p.y;
    for (const b of stack(m.to)) b.touch = p.yIn;
    const from = top(m.from);
    const call = answer.has(k) ? bars.find((b) => b.k === answer.get(k) && b.end === undefined) : null;
    if (m.style === 'call' && real(m.to)) {
      const b = { actor: m.to, caller: m.from, k, start: p.yIn, level: stack(m.to).length };
      bars.push(b);
      if (m.from === m.to && !answered.has(k)) {
        b.end = p.yIn + SELF_BAR;
        // the bar it runs on reaches past it
        for (const x of stack(m.to)) x.touch = b.end;
      } else stack(m.to).push(b);
      levels.push([from, b.level]);
    } else if (call) {
      const s = stack(call.actor);
      for (const x of s.slice(s.indexOf(call) + 1).reverse()) lapse(x);
      close(call, p.y);
      levels.push([call.level, top(m.to)]);
    } else levels.push([from, top(m.to)]);
  });
  for (const b of bars) if (b.end === undefined) lapse(b);
  return { bars, levels };
}
