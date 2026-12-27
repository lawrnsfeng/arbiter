// Painters for @components and @deployment: classifier boxes with the component / artifact icon, 3-D nodes, parts,
// collaboration ellipses, ports on the boundary, ball-and-socket interfaces, relations and free labels. Every shape
// keeps inside the box the layout measured, so checkGeometry holds (a 3-D node's depth is part of its box).
import { esc, text, tw, lineH, sizeOf, sizeCompartments, sizeNote, paintNote, markerEnd, path, paintLabel, r1 } from './common.mjs';

export const BALL_R = 7;
export const SOCKET_R = 12;
export const NODE_DEPTH = 12;
/** Margin of a collaboration ellipse over the tightest ellipse through the corners of what it holds. */
export const ELLIPSE = 1.1;
const PORT = 12;
const ICON = 26; // header room kept free on each side for the icon in the top-right corner
const NOTE_W = 210;

/** Box kinds: default keyword, corner icon, 3-D (nodes), whether `name : Type` means an instance (underlined). */
const BOXES = {
  component: { kw: 'component', icon: 'component', instance: true },
  subsystem: { kw: 'subsystem', icon: 'component' },
  class: {},
  interface: { kw: 'interface' },
  artifact: { kw: 'artifact', icon: 'artifact', instance: true },
  spec: { kw: 'deployment spec', icon: 'artifact' },
  node: { solid: true, instance: true },
  device: { kw: 'device', solid: true, instance: true },
  env: { kw: 'executionEnvironment', solid: true, instance: true },
};
const PARTS = new Set(['part', 'ref', 'role']);

const hasKids = (e, model) => model.elements.some((c) => c.parent === e.id && c.kind !== 'port');
/** Every relation token: line style, arrowhead at the target, and the text version's verb. */
export const TOKENS = {
  '--': { end: null, say: 'is connected to' },
  '-->': { end: 'open', say: 'delegates to' },
  '..>': { dash: true, end: 'open', say: 'depends on' },
  '..|>': { dash: true, end: 'triangle', say: 'realizes' },
  '--|>': { end: 'triangle', say: 'specializes' },
  '..': { dash: true, end: null, say: 'is bound to' },
  '-o': { end: null, say: 'provides' },
  '-(': { end: null, say: 'requires' },
};

/** An interface is a ball (lollipop) or socket when only -o / -( reach it; with operations, or as the target of a realization or dependency, it is the «interface» box. */
export const isBall = (e, model) => {
  if (e.kind !== 'interface' || e.detail) return false;
  const rs = model.relations.filter((r) => r.to === e.id || r.from === e.id);
  return rs.some((r) => r.to === e.id && (r.token === '-o' || r.token === '-(')) && !rs.some((r) => (r.to === e.id && ['..|>', '..>', '--|>'].includes(r.token)) || (r.from === e.id && r.token !== '..'));
};

/** Compartments from `a; b; «heading» c; --; d`: a «heading» or `--` starts a new compartment. */
function compartments(detail) {
  if (!detail) return [];
  const comps = [];
  let cur = null;
  for (const item of detail.split(';').map((s) => s.trim()).filter(Boolean)) {
    const m = /^(«[^»]+»)\s*(.*)$/.exec(item);
    if (item === '--') comps.push((cur = []));
    else if (m) {
      comps.push((cur = [{ text: m[1], role: 'mono', heading: true }]));
      if (m[2]) cur.push({ text: m[2], role: 'body' });
    } else {
      if (!cur) comps.push((cur = []));
      cur.push({ text: item, role: item.startsWith('{') ? 'mono' : 'body' });
    }
  }
  return comps;
}

/** Header lines of a box: «keyword» (a label that starts with «x» replaces the default) and the name. */
function header(e) {
  const b = BOXES[e.kind];
  const m = /^((?:«[^»]+»\s*)+)(.*)$/.exec(e.label);
  const kw = m ? m[1].trim() : b.kw ? `«${b.kw}»` : '';
  const nm = (m ? m[2] : e.label).trim() || e.id;
  const instance = b.instance && /^:|\s:\s/.test(nm);
  // a node's properties (tagged values) sit under its name, also when it holds other nodes
  const props = b.solid && e.detail ? e.detail.split(';').map((t) => t.trim()).filter(Boolean).map((t) => ({ text: t, role: 'mono' })) : [];
  return [...(kw ? [{ text: kw, role: 'mono' }] : []), { text: nm, role: 'name', underline: instance }, ...props];
}

function wrap(str, max, role, design) {
  const lines = [];
  let cur = '';
  for (const w of str.split(/\s+/)) {
    const t = cur ? `${cur} ${w}` : w;
    if (cur && tw(t, role, design) > max) {
      lines.push(cur);
      cur = w;
    } else cur = t;
  }
  return [...lines, cur];
}

const multText = (e) => (e.detail ? `[${e.detail.replace(/^\[|\]$/g, '')}]` : '');

/** The size the layout needs for one element (ports are sized by the layout itself). */
export function measureEl(e, model, design) {
  const d = design.diagram;
  if (e.kind === 'note') {
    const s = sizeNote(wrap(e.label, NOTE_W, 'body', design), design);
    return { w: s.w, h: s.h, note: s };
  }
  if (isBall(e, model)) {
    const R = model.relations.some((r) => r.to === e.id && r.token === '-(') ? SOCKET_R : BALL_R;
    const lw = Math.ceil(tw(e.label || e.id, 'name', design));
    const lh = lineH('name', design);
    const core = 2 * R + 2;
    return { R, lw, lh, ball: { right: { w: Math.max(core, lw + 4), h: core + 2 * (lh + 4) }, down: { w: core + 2 * (lw + 8), h: core } } };
  }
  if (PARTS.has(e.kind)) {
    const w = tw(e.label || e.id, 'name', design) + (e.detail ? 8 + tw(multText(e), 'mono', design) : 0) + 32;
    return { w: Math.ceil(Math.max(w, d['node-min-width'])), h: lineH('name', design) + 24 };
  }
  if (e.kind === 'collaboration' || e.kind === 'use') {
    const nameW = Math.ceil(tw(e.label || e.id, 'name', design));
    const nameH = lineH('name', design);
    if (e.kind === 'collaboration' && hasKids(e, model)) return { ellipse: true, nameW, nameH, w: nameW * ELLIPSE, h: nameH * 3, padding: { top: nameH + 24, left: 24, right: 24, bottom: 24 } };
    return { ellipse: true, nameW, nameH, w: Math.ceil((nameW + 20) * 1.45), h: Math.ceil((nameH + 12) * 1.45) };
  }
  const b = BOXES[e.kind];
  const D = b.solid ? NODE_DEPTH : 0;
  const kids = hasKids(e, model);
  const s = sizeCompartments({ header: header(e), compartments: kids || b.solid ? [] : compartments(e.detail) }, design, { padX: 14, padY: 8 });
  const reserve = b.icon ? 2 * ICON : 0;
  const w = Math.ceil(Math.max(s.w + reserve, d['node-min-width'] + 24) + D);
  if (!kids) return { box: s, w, h: s.h + D };
  const top = s.headerH + D + (e.kind === 'class' ? 14 : 8);
  return { box: s, w: w + 16, h: top + 40, padding: { top, left: 22, right: 22 + D, bottom: 22 } };
}

// ---- shapes

function icon(kind, x, y) {
  if (kind === 'component') return `<path class="us-icon" d="M${r1(x + 4)} ${r1(y)} h12 v16 h-12 Z"/><rect class="us-icon" x="${r1(x)}" y="${r1(y + 3)}" width="8" height="3.5"/><rect class="us-icon" x="${r1(x)}" y="${r1(y + 9.5)}" width="8" height="3.5"/>`;
  return `<path class="us-icon" d="M${r1(x)} ${r1(y)} h9 l4 4 v12 h-13 Z"/><path class="us-icon-fold" d="M${r1(x + 9)} ${r1(y)} v4 h4"/>`;
}

function paintBox(ctx, e, b) {
  const { geo, design, sizes } = ctx;
  const s = sizes.get(e.id).box;
  const k = BOXES[e.kind];
  const D = k.solid ? NODE_DEPTH : 0;
  const f = { x: b.x, y: b.y + D, w: b.w - D, h: b.h - D };
  const out = [];
  if (D)
    out.push(
      `<path class="us-top" d="M${r1(b.x)} ${r1(f.y)} L${r1(b.x + D)} ${r1(b.y)} H${r1(b.x + b.w)} L${r1(f.x + f.w)} ${r1(f.y)} Z"/><path class="us-side" d="M${r1(f.x + f.w)} ${r1(f.y)} L${r1(b.x + b.w)} ${r1(b.y)} V${r1(b.y + b.h - D)} L${r1(f.x + f.w)} ${r1(b.y + b.h)} Z"/>`,
    );
  out.push(`<rect class="box" x="${r1(f.x)}" y="${r1(f.y)}" width="${r1(f.w)}" height="${r1(f.h)}" rx="${D ? 0 : 3}"/>`);
  // a box that holds others sets its header top-left, painted after the lines on a plate, so a line entering it
  // passes behind (the layout centres lines, so a left header is rarely crossed at all)
  const kids = hasKids(e, ctx.model);
  const left = kids && e.kind !== 'class';
  const hx = left ? f.x + s.padX : f.x + f.w / 2;
  const head = [];
  if (kids) {
    const hw = Math.max(...s.head.map((l) => l.w)) + 12;
    head.push(`<rect class="us-hplate" x="${r1(left ? hx - 6 : hx - hw / 2)}" y="${r1(f.y + s.padY - 2)}" width="${r1(hw)}" height="${r1(s.headerH - 2 * s.padY + 4)}" rx="2"/>`);
  }
  let cy = f.y + s.padY;
  for (const l of s.head) {
    cy += l.h;
    head.push(text(geo, l.text, hx, cy - l.h * 0.28, l.role, design, { anchor: left ? 'start' : 'middle', owner: e.id, cls: l.underline ? 'u-ul' : '' }));
  }
  if (kids) ctx.overlays.push(`<g class="n us-head" data-node="${esc(e.id)}">${head.join('')}</g>`);
  else out.push(...head);
  if (k.icon) out.push(icon(k.icon, f.x + f.w - 24, f.y + 9));
  cy = f.y + s.headerH;
  if (e.kind === 'class' && hasKids(e, ctx.model)) out.push(`<path class="u-rule" d="M${r1(f.x)} ${r1(cy)} H${r1(f.x + f.w)}"/>`);
  s.comps.forEach((c, i) => {
    out.push(`<path class="u-rule" d="M${r1(f.x)} ${r1(cy)} H${r1(f.x + f.w)}"/>`);
    let ly = cy + s.padY * 0.75;
    for (const l of c) {
      ly += l.h;
      out.push(text(geo, l.text, l.heading ? f.x + f.w / 2 : f.x + s.padX, ly - l.h * 0.28, l.role, design, { owner: e.id, anchor: l.heading ? 'middle' : 'start' }));
    }
    cy += s.compH[i];
  });
  return out.join('');
}

function paintPart(ctx, e, b) {
  const { geo, design } = ctx;
  const nm = e.label || e.id;
  const m = multText(e);
  const w1 = tw(nm, 'name', design);
  const total = w1 + (m ? 8 + tw(m, 'mono', design) : 0);
  const x0 = b.x + b.w / 2 - total / 2;
  const base = b.y + b.h / 2 + sizeOf('name', design) * 0.35;
  return `<rect class="box${e.kind === 'ref' ? ' us-dash' : ''}" x="${r1(b.x)}" y="${r1(b.y)}" width="${r1(b.w)}" height="${r1(b.h)}" rx="2"/>${text(geo, nm, x0, base, 'name', design, { owner: e.id })}${m ? text(geo, m, x0 + w1 + 8, base, 'mono', design, { owner: e.id }) : ''}`;
}

function paintEllipse(ctx, e, b) {
  const { geo, design, sizes } = ctx;
  const s = sizes.get(e.id);
  const nm = e.label || e.id;
  const [cx, cy] = [b.x + b.w / 2, b.y + b.h / 2];
  const shape = `<ellipse class="box us-dash" cx="${r1(cx)}" cy="${r1(cy)}" rx="${r1(b.w / 2)}" ry="${r1(b.h / 2)}"/>`;
  if (!hasKids(e, ctx.model)) return shape + text(geo, nm, cx, cy + sizeOf('name', design) * 0.35, 'name', design, { anchor: 'middle', owner: e.id });
  // the name heads the box the ellipse circumscribes, above a dashed rule like the spec's name compartment
  const rule = b.y + ctx.l.spec.nodes.find((n) => n.id === e.id).padding.top - 6;
  const half = (b.w / 2) * Math.sqrt(Math.max(0, 1 - ((cy - rule) / (b.h / 2)) ** 2));
  return `${shape}${text(geo, nm, cx, rule - 7, 'name', design, { anchor: 'middle', owner: e.id })}<path class="u-rule us-dash" d="M${r1(cx - half)} ${r1(rule)} H${r1(cx + half)}"/>`;
}

/** Where the edge at end `atEnd` of `pts` (from or to the ball) meets the ball: which side, and the edge axis. */
function approach(pts, atEnd, c) {
  if (pts.length < 2) return null;
  const q = atEnd ? pts[pts.length - 2] : pts[1];
  const p = atEnd ? pts.at(-1) : pts[0];
  const horiz = Math.abs(p[1] - q[1]) < 0.5;
  return horiz ? { horiz, sign: Math.sign(q[0] - c[0]) || 1 } : { horiz, sign: Math.sign(q[1] - c[1]) || 1 };
}

function paintBall(ctx, e, b) {
  const { geo, design, sizes, l, model } = ctx;
  const s = sizes.get(e.id);
  const c = [b.x + b.w / 2, b.y + b.h / 2];
  const out = [];
  const prov = model.relations.some((r) => r.to === e.id && r.token === '-o');
  if (prov) out.push(`<circle class="us-ball" cx="${r1(c[0])}" cy="${r1(c[1])}" r="${BALL_R}"/>`);
  const req = l.spec.edges.find((x) => x.rel.to === e.id && x.rel.token === '-(');
  const a = req && approach(l.edges[req.id].points, !req.reversed, c);
  if (a) {
    // the socket is the half circle facing its client: from one side of the ball, round the client side, to the other
    const R = SOCKET_R;
    const ax = a.horiz ? [1, 0] : [0, 1];
    const pp = a.horiz ? [0, 1] : [1, 0];
    const m = [c[0] + ax[0] * a.sign * R, c[1] + ax[1] * a.sign * R];
    const s1 = [c[0] + pp[0] * R, c[1] + pp[1] * R];
    const s2 = [c[0] - pp[0] * R, c[1] - pp[1] * R];
    const z = (m[0] - s1[0]) * (s2[1] - m[1]) - (m[1] - s1[1]) * (s2[0] - m[0]);
    const f = z > 0 ? 1 : 0;
    out.push(`<path class="us-socket" d="M${r1(s1[0])} ${r1(s1[1])} A${R} ${R} 0 0 ${f} ${r1(m[0])} ${r1(m[1])} A${R} ${R} 0 0 ${f} ${r1(s2[0])} ${r1(s2[1])}"/>`);
  }
  const nm = e.label || e.id;
  if (ctx.dir === 'right') out.push(text(geo, nm, c[0], c[1] + s.R + 4 + sizeOf('name', design) * 0.8, 'name', design, { anchor: 'middle' }));
  else out.push(text(geo, nm, c[0] + s.R + 7, c[1] + sizeOf('name', design) * 0.35, 'name', design));
  return out.join('');
}

/** The painted square of a port: centred on its owner's border (the layout puts ports just outside it). */
export function portRect(ctx, id) {
  const q = ctx.l.ports[id];
  const o = ctx.l.nodes[ctx.by.get(id).parent];
  const h = PORT / 2;
  const [mx, my] = [q.x + q.w / 2, q.y + q.h / 2];
  if (q.x + q.w <= o.x + 1) return { x: o.x - h, y: my - h, w: PORT, h: PORT, side: 'W' };
  if (q.x >= o.x + o.w - 1) return { x: o.x + o.w - h, y: my - h, w: PORT, h: PORT, side: 'E' };
  if (q.y + q.h <= o.y + 1) return { x: mx - h, y: o.y - h, w: PORT, h: PORT, side: 'N' };
  return { x: mx - h, y: o.y + o.h - h, w: PORT, h: PORT, side: 'S' };
}

export function paintEl(ctx, e) {
  const g = (body) => `<g class="n us-${e.kind}${hasKids(e, ctx.model) ? ' us-wb' : ''}" data-node="${esc(e.id)}">${body}</g>`;
  if (e.kind === 'port') {
    const p = portRect(ctx, e.id);
    ctx.geo.node(e.id, p.x, p.y, p.w, p.h, e.parent);
    return g(`<rect class="box us-port" x="${r1(p.x)}" y="${r1(p.y)}" width="${PORT}" height="${PORT}"/>`);
  }
  const b = ctx.l.nodes[e.id];
  const sz = ctx.sizes.get(e.id);
  // the outline lines test against: a ball or socket is its circle (its name is free text beside it), an ellipse its ellipse
  if (sz.ball) {
    const R = sz.R;
    ctx.geo.node(e.id, b.x + b.w / 2 - R, b.y + b.h / 2 - R, 2 * R, 2 * R, e.parent ?? null, { shape: 'circle' });
  } else ctx.geo.node(e.id, b.x, b.y, b.w, b.h, e.parent ?? null, { shape: sz.ellipse ? 'ellipse' : 'rect' });
  if (e.kind === 'note') return g(paintNote(ctx.geo, e.id, ctx.sizes.get(e.id).note, b.x, b.y, ctx.design));
  if (ctx.sizes.get(e.id).ball) return g(paintBall(ctx, e, b));
  if (PARTS.has(e.kind)) return g(paintPart(ctx, e, b));
  if (e.kind === 'collaboration' || e.kind === 'use') return g(paintEllipse(ctx, e, b));
  return g(paintBox(ctx, e, b));
}

// ---- relations

/** Move the end of `pts` onto rect R's border along its last segment. */
function clipRect(pts, atEnd, R) {
  const [i, j] = atEnd ? [pts.length - 1, pts.length - 2] : [0, 1];
  const [p, q] = [pts[i], pts[j]];
  if (Math.abs(p[1] - q[1]) < 0.5) p[0] = q[0] > R.x + R.w / 2 ? R.x + R.w : R.x;
  else p[1] = q[1] > R.y + R.h / 2 ? R.y + R.h : R.y;
}
/** Move the end of `pts` onto the circle (c, r), straightening the last segment onto the centre line. */
function clipCircle(pts, atEnd, c, r) {
  const [i, j] = atEnd ? [pts.length - 1, pts.length - 2] : [0, 1];
  const [p, q] = [pts[i], pts[j]];
  if (Math.abs(p[1] - q[1]) < 0.5) {
    p[1] = q[1] = c[1];
    p[0] = c[0] + (q[0] < c[0] ? -r : r);
  } else {
    p[0] = q[0] = c[0];
    p[1] = c[1] + (q[1] < c[1] ? -r : r);
  }
}

/** Move the end of `pts` from the box's border onto the ellipse inscribed in box n, along its last segment. */
function clipEllipse(pts, atEnd, n) {
  const [i, j] = atEnd ? [pts.length - 1, pts.length - 2] : [0, 1];
  const [p, q] = [pts[i], pts[j]];
  const [cx, cy, a, b] = [n.x + n.w / 2, n.y + n.h / 2, n.w / 2, n.h / 2];
  if (Math.abs(p[1] - q[1]) < 0.5) p[0] = cx + Math.sign(q[0] - cx) * a * Math.sqrt(Math.max(0, 1 - ((p[1] - cy) / b) ** 2));
  else p[1] = cy + Math.sign(q[1] - cy) * b * Math.sqrt(Math.max(0, 1 - ((p[0] - cx) / a) ** 2));
}

/**
 * The layout engine sometimes joins the sections of an edge that crosses a nesting boundary with a slanted segment:
 * bend it square, entering the end box straight through the side it touches.
 */
function orthogonal(pts, endBox) {
  const out = [pts[0]];
  for (let k = 1; k < pts.length; k++) {
    const [p, q] = [out.at(-1), [...pts[k]]];
    // a segment off its axis by under 2px is that axis: align the next point with this one
    if (Math.abs(p[0] - q[0]) <= 2 && Math.abs(p[1] - q[1]) > 2) q[0] = p[0];
    else if (Math.abs(p[1] - q[1]) <= 2 && Math.abs(p[0] - q[0]) > 2) q[1] = p[1];
    if (Math.abs(p[0] - q[0]) > 0.5 && Math.abs(p[1] - q[1]) > 0.5) {
      const last = k === pts.length - 1;
      const vertical = last && endBox && (Math.abs(q[1] - endBox.y) < 1 || Math.abs(q[1] - endBox.y - endBox.h) < 1);
      out.push(vertical ? [q[0], p[1]] : [p[0], q[1]]);
    }
    out.push(q);
  }
  // sections joined at a nesting boundary leave repeated and in-line points: keep only true corners
  const flat = (a, b, c) => (Math.abs(a[0] - b[0]) < 0.5 && Math.abs(b[0] - c[0]) < 0.5) || (Math.abs(a[1] - b[1]) < 0.5 && Math.abs(b[1] - c[1]) < 0.5);
  const kept = out.filter((p, i) => i === 0 || Math.hypot(p[0] - out[i - 1][0], p[1] - out[i - 1][1]) > 0.5);
  return kept.filter((p, i) => i === 0 || i === kept.length - 1 || !flat(kept[i - 1], p, kept[i + 1]));
}

/**
 * A line between two boxes that jogs sideways by a few px on its way (down, aside, down) reads as a glitch: when both
 * boxes overlap enough on the other axis, run it straight at one of its two end coordinates.
 */
function straighten(pts, A, B) {
  if (pts.length !== 4) return pts;
  const [p0, p1, p2, p3] = pts;
  const vert = Math.abs(p0[0] - p1[0]) < 0.5 && Math.abs(p2[0] - p3[0]) < 0.5 && Math.abs(p1[1] - p2[1]) < 0.5;
  const horiz = Math.abs(p0[1] - p1[1]) < 0.5 && Math.abs(p2[1] - p3[1]) < 0.5 && Math.abs(p1[0] - p2[0]) < 0.5;
  const k = vert ? 0 : horiz ? 1 : -1;
  if (k < 0 || Math.abs(p0[k] - p3[k]) > 24) return pts;
  const lo = (n) => (k ? n.y : n.x) + 10;
  const hi = (n) => (k ? n.y + n.h : n.x + n.w) - 10;
  const v = [p3[k], p0[k]].find((c) => c >= lo(A) && c <= hi(A) && c >= lo(B) && c <= hi(B));
  if (v === undefined) return pts;
  return [k ? [p0[0], v] : [v, p0[1]], k ? [p3[0], v] : [v, p3[1]]];
}

export function paintEdges(ctx) {
  const { l, by, gid, design, geo } = ctx;
  const lines = [];
  const labels = [];
  ctx.segs = [];
  for (const x of l.spec.edges) {
    const r = x.rel;
    const raw = l.edges[x.id]?.points ?? [];
    if (raw.length < 2) continue;
    let pts = raw.map((p) => [...p]);
    if (x.reversed) pts.reverse();
    const [a, b] = [by.get(r.from), by.get(r.to)];
    pts = orthogonal(pts, b.kind === 'port' ? null : l.nodes[b.id]);
    const plain = (e) => e.kind !== 'port' && !ctx.sizes.get(e.id)?.ball && !ctx.sizes.get(e.id)?.ellipse;
    if (plain(a) && plain(b) && !String(x.to).endsWith('::gen')) pts = straighten(pts, l.nodes[a.id], l.nodes[b.id]);
    if (a.kind === 'port') clipRect(pts, false, portRect(ctx, a.id));
    if (b.kind === 'port') clipRect(pts, true, portRect(ctx, b.id));
    if (ctx.sizes.get(a.id)?.ellipse) clipEllipse(pts, false, l.nodes[a.id]);
    if (ctx.sizes.get(b.id)?.ellipse) clipEllipse(pts, true, l.nodes[b.id]);
    let { dash = false, end } = TOKENS[r.token];
    const ball = ctx.sizes.get(b.id)?.ball;
    if (ball) {
      const n = l.nodes[b.id];
      clipCircle(pts, true, [n.x + n.w / 2, n.y + n.h / 2], r.token === '-o' ? BALL_R : SOCKET_R);
    } else if (r.token === '-o') ({ dash, end } = { dash: true, end: 'triangle' });
    else if (r.token === '-(') ({ dash, end } = { dash: true, end: 'open' });
    const note = a.kind === 'note' || b.kind === 'note';
    const cls = note ? 'u-anchor' : `edge${dash ? ' dashed' : ''}`;
    lines.push(`<path class="${cls}" d="${path(pts, design.diagram['edge-radius'])}" data-from="${esc(r.from)}" data-to="${esc(r.to)}"${note ? '' : markerEnd(gid, end)}/>`);
    for (let k = 1; k < pts.length; k++) {
      const [p, q] = [pts[k - 1], pts[k]];
      ctx.segs.push({ x: Math.min(p[0], q[0]) - 2, y: Math.min(p[1], q[1]) - 2, w: Math.abs(p[0] - q[0]) + 4, h: Math.abs(p[1] - q[1]) + 4 });
    }
    for (const lb of l.edges[x.id].labels) labels.push(paintLabel(geo, lb, design));
  }
  return { lines: lines.join(''), ends: '', labels: labels.join('') };
}

// ---- free labels (port names): the first candidate spot that covers no box, text, line or the canvas edge

const overlap = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

export function placer(ctx) {
  const { geo, design, l } = ctx;
  const g = geo.data;
  const leaves = () => g.nodes.filter((n) => !g.nodes.some((m) => m.parent === n.id));
  const ports = ctx.model.elements.filter((e) => e.kind === 'port').map((e) => portRect(ctx, e.id));
  return {
    port(e) {
      const P = portRect(ctx, e.id);
      const role = 'mono';
      const w = tw(e.label, role, design);
      const h = sizeOf(role, design) * 1.05;
      const up = P.y - h - 2;
      const down = P.y + P.h + 2;
      const right = P.x + P.w + 3;
      const left = P.x - 3 - w;
      const outside = {
        E: [[right, up], [right, down]],
        W: [[left, up], [left, down]],
        N: [[right, up], [left, up]],
        S: [[right, down], [left, down]],
      }[P.side];
      const inside = {
        E: [[P.x - 3 - w, down], [P.x - 3 - w, up]],
        W: [[P.x + P.w + 3, down], [P.x + P.w + 3, up]],
        N: [[right, down], [left, down]],
        S: [[right, up], [left, up]],
      }[P.side];
      const cands = [...outside.map(([x, y]) => ({ x, y, owner: null })), ...inside.map(([x, y]) => ({ x, y, owner: e.parent }))];
      const nodes = leaves();
      const free = (c) => {
        const bx = { x: c.x, y: c.y, w, h };
        if (bx.x < 0 || bx.y < 0 || bx.x + w > l.width || bx.y + h > l.height) return false;
        if (c.owner && !overlapIn(bx, l.nodes[c.owner])) return false;
        // keep a few px of air round other names, so two labels never read as one
        const air = { x: bx.x - 6, y: bx.y - 3, w: w + 12, h: h + 6 };
        return !nodes.some((n) => n.id !== c.owner && overlap(bx, n)) && !g.texts.some((t) => overlap(air, t)) && !ctx.segs.some((s) => overlap(bx, s)) && !ports.some((p) => overlap(bx, p));
      };
      const c = cands.find(free) ?? cands.at(-1);
      return `<g class="us-plabel">${text(geo, e.label, c.x, c.y + sizeOf(role, design) * 0.8, role, design, { owner: c.owner })}</g>`;
    },
  };
}
const overlapIn = (t, b) => t.x >= b.x && t.y >= b.y && t.x + t.w <= b.x + b.w && t.y + t.h <= b.y + b.h;
