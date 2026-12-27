// Shared UML core for the diagram plugins in this folder: text measuring by role, nested ELK layout, UML arrowheads,
// box primitives (compartments, notes, frames), the SVG root, and a geometry record the conformance tests check.
// Plugins import only this file and ../escape.mjs; never ../registry.mjs (the registry imports the plugins).
import ELK from 'elkjs/lib/elk.bundled.js';
import { esc } from '../escape.mjs';
import { measure, useFonts } from '../fonts.mjs';
import { cost } from '../layout-elk.mjs';
import { PHONE_WIDTH } from '../measure.mjs';

export { esc, useFonts, PHONE_WIDTH };
export const ID = { pattern: /^[a-z][a-z0-9-]*$/, hint: 'lowercase letters, digits and -, starting with a letter' };
export const MAX_WIDTH = 1000;
const elk = new ELK();
export const r1 = (n) => Math.round(n * 10) / 10;
const less = (a, b) => {
  const i = a.findIndex((x, k) => x !== b[k]);
  return i >= 0 && a[i] < b[i];
};

// ---- text: every role has one face, so measuring and painting agree (diagram.css sets the same faces per class)
// name: element names (body 600); italic: abstract names (body 600 italic); body: members, guards, notes (body 400);
// mono: multiplicities, types, keywords like «interface» (mono 400); tag: small caps kind tags (mono 600, spaced .1em)
export const ROLES = {
  name: { weight: 600 },
  italic: { weight: 600, italic: true },
  body: {},
  mono: { mono: true },
  tag: { mono: true, weight: 600, spacing: 0.1 },
};
/** Font size per role from the design (diagram font-size is the name size). */
export const sizeOf = (role, design) => {
  const fs = design.diagram['font-size'];
  return role === 'tag' ? fs - 3 : role === 'mono' ? fs - 1.5 : role === 'body' ? fs - 1 : fs;
};
/** Width in px of `text` in `role`. */
export function tw(text, role, design) {
  const s = sizeOf(role, design);
  const r = ROLES[role];
  return measure(text, s, r) + (r.spacing ? String(text).length * s * r.spacing : 0);
}
export const lineH = (role, design) => Math.ceil(sizeOf(role, design) * 1.35);

/** «keyword» guillemets, as UML writes stereotypes and keywords. */
export const guil = (k) => `«${k}»`;

// ---- geometry record: what the conformance tests check (text inside its owner, no overlaps, width budget)
export function geometry() {
  const g = { nodes: [], texts: [], width: 0, height: 0 };
  return {
    data: g,
    /**
     * An element; `parent` when it sits inside another (composite state, package, partition).
     * opts.shape: rect (default) | ellipse | diamond | circle, so line checks test the drawn outline, not the box;
     * opts.area: true for lanes, partitions, regions, frames and timing bands, which lines may cross.
     */
    node(id, x, y, w, h, parent = null, { shape = 'rect', area = false } = {}) {
      g.nodes.push({ id, x, y, w, h, parent, shape, area });
    },
    /** A text run; `owner` is the node it must stay inside, null for free text (edge labels) that must not cover nodes. */
    text(str, x, y, w, h, owner = null) {
      g.texts.push({ str, x, y, w, h, owner });
    },
  };
}

/**
 * SVG <text> at (x, baseline y) for one role, recorded in geo. anchor: start | middle | end.
 * Returns the markup; the record holds the text's box (top = baseline - size * 0.8).
 */
export function text(geo, str, x, y, role, design, { anchor = 'start', owner = null, cls = '' } = {}) {
  const w = tw(str, role, design);
  const s = sizeOf(role, design);
  const left = anchor === 'middle' ? x - w / 2 : anchor === 'end' ? x - w : x;
  geo?.text(str, left, y - s * 0.8, w, s * 1.05, owner);
  const a = anchor === 'start' ? '' : ` text-anchor="${anchor}"`;
  return `<text class="u-${role}${cls ? ` ${cls}` : ''}" x="${r1(x)}" y="${r1(y)}"${a}>${esc(str)}</text>`;
}

// ---- arrowheads: every UML line end, by name (UML 2.5.1 Annex B). Markers use the edge's stroke via context-stroke.
const M = {
  open: 'M1 1 L10 5 L1 9', // navigable end, dependency, async message, transition
  filled: 'M0 0 L10 5 L0 10 Z', // synchronous message
  triangle: 'M0 0 L12 6 L0 12 Z', // generalization, realization (hollow)
  diamond: 'M0 6 L7 0 L14 6 L7 12 Z', // aggregation (hollow)
  'diamond-filled': 'M0 6 L7 0 L14 6 L7 12 Z', // composition
  cross: 'M2 2 L10 10 M10 2 L2 10', // non-navigable end
  circle: 'M6 1 A5 5 0 1 0 6.01 1 M1 6 H11 M6 1 V11', // containment (circle-plus)
};
// [width, height, refX, refY]: refX is where the line's end sits; the cross stands 12px back from the box it marks
const BOX = { open: [11, 10, 10, 5], filled: [10, 10, 10, 5], triangle: [12, 12, 12, 6], diamond: [14, 12, 14, 6], 'diamond-filled': [14, 12, 14, 6], cross: [12, 12, 18, 6], circle: [12, 12, 12, 6] };
export const ENDS = Object.keys(M);
/** <defs> with one marker per arrowhead, ids `${gid}-<name>`; reference with markerEnd(gid, name). */
export function markers(gid) {
  return `<defs>${ENDS.map((k) => {
    const [w, h, refX, refY] = BOX[k];
    const fill = k === 'filled' || k === 'diamond-filled' ? 'context-stroke' : k === 'triangle' || k === 'diamond' ? 'var(--c-canvas)' : 'none';
    return `<marker id="${esc(gid)}-${k}" viewBox="0 0 ${w} ${h}" refX="${refX}" refY="${refY}" markerWidth="${w}" markerHeight="${h}" markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path class="u-end" d="${M[k]}" fill="${fill}" stroke="context-stroke" stroke-width="1.4" stroke-linejoin="round"/></marker>`;
  }).join('')}</defs>`;
}
export const markerEnd = (gid, name) => (name ? ` marker-end="url(#${esc(gid)}-${name})"` : '');
export const markerStart = (gid, name) => (name ? ` marker-start="url(#${esc(gid)}-${name})"` : '');

/** An orthogonal polyline with rounded corners. */
export function path(points, radius = 6) {
  const p = points;
  if (p.length < 2) return '';
  let d = `M${r1(p[0][0])} ${r1(p[0][1])}`;
  for (let i = 1; i < p.length - 1; i++) {
    const [a, b, c] = [p[i - 1], p[i], p[i + 1]];
    const l1 = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const l2 = Math.hypot(c[0] - b[0], c[1] - b[1]);
    const r = Math.min(radius, l1 / 2, l2 / 2);
    const q1 = [b[0] - ((b[0] - a[0]) / l1) * r, b[1] - ((b[1] - a[1]) / l1) * r];
    const q2 = [b[0] + ((c[0] - b[0]) / l2) * r, b[1] + ((c[1] - b[1]) / l2) * r];
    d += ` L${r1(q1[0])} ${r1(q1[1])} Q${r1(b[0])} ${r1(b[1])} ${r1(q2[0])} ${r1(q2[1])}`;
  }
  return `${d} L${r1(p.at(-1)[0])} ${r1(p.at(-1)[1])}`;
}

// ---- box primitives

/**
 * A classifier box: a header (keyword lines, name, optional name role) and compartments of member lines.
 * spec: { header: [{text, role}], compartments: [[{text, role, underline?}]], min? }. Returns {w, h, headerH, rows}
 * where rows are the measured layout; paint with paintCompartments at the laid-out position.
 */
export function sizeCompartments(spec, design, { padX = 12, padY = 8, min = 0 } = {}) {
  const head = spec.header.map((l) => ({ ...l, w: tw(l.text, l.role, design), h: lineH(l.role, design) }));
  const comps = (spec.compartments || []).map((c) => c.map((l) => ({ ...l, w: tw(l.text, l.role, design), h: lineH(l.role, design) })));
  const widest = Math.max(min, ...head.map((l) => l.w), ...comps.flat().map((l) => l.w));
  const headerH = head.reduce((n, l) => n + l.h, 0) + 2 * padY;
  const compH = comps.map((c) => (c.length ? c.reduce((n, l) => n + l.h, 0) + padY * 1.5 : 8));
  return { w: Math.ceil(widest + 2 * padX), h: Math.ceil(headerH + compH.reduce((a, b) => a + b, 0)), headerH, head, comps, compH, padX, padY };
}
/** Paint a sized classifier box at (x, y); header lines centred, members left-aligned; records texts owned by `id`. */
export function paintCompartments(geo, id, s, x, y, design, { cls = 'box', w = s.w, h = s.h, rx = 4 } = {}) {
  const out = [`<rect class="${cls}" x="${r1(x)}" y="${r1(y)}" width="${r1(w)}" height="${r1(h)}" rx="${rx}"/>`];
  let cy = y + s.padY;
  for (const l of s.head) {
    cy += l.h;
    out.push(text(geo, l.text, x + w / 2, cy - l.h * 0.28, l.role, design, { anchor: 'middle', owner: id }));
  }
  cy = y + s.headerH;
  s.comps.forEach((c, i) => {
    out.push(`<path class="u-rule" d="M${r1(x)} ${r1(cy)} H${r1(x + w)}"/>`);
    let ly = cy + s.padY * 0.75;
    for (const l of c) {
      ly += l.h;
      out.push(text(geo, l.text, x + s.padX, ly - l.h * 0.28, l.role, design, { owner: id, cls: l.underline ? 'u-ul' : '' }));
    }
    cy += s.compH[i];
  });
  return out.join('');
}

/** A note (dog-eared rectangle) holding wrapped body text; sized by sizeNote. */
export function sizeNote(lines, design, pad = 10) {
  const w = Math.max(...lines.map((l) => tw(l, 'body', design))) + 2 * pad + 8;
  return { w: Math.ceil(w), h: Math.ceil(lines.length * lineH('body', design) + 2 * pad), lines, pad };
}
export function paintNote(geo, id, s, x, y, design) {
  const f = 10;
  const out = [`<path class="u-note" d="M${r1(x)} ${r1(y)} H${r1(x + s.w - f)} L${r1(x + s.w)} ${r1(y + f)} V${r1(y + s.h)} H${r1(x)} Z"/><path class="u-note-fold" d="M${r1(x + s.w - f)} ${r1(y)} V${r1(y + f)} H${r1(x + s.w)}"/>`];
  let ly = y + s.pad;
  for (const l of s.lines) {
    ly += lineH('body', design);
    out.push(text(geo, l, x + s.pad, ly - 5, 'body', design, { owner: id }));
  }
  return out.join('');
}

/**
 * A frame (UML 2.5.1 §17.6.3 combined fragments, §17.2 interaction frames, packages-as-frames): a rectangle with the
 * name in a pentagon at the top left. frameTab gives the pentagon's size (for layout padding); `role` sets the label
 * face (tag by default; `mono` or `name` read larger, e.g. `alt`, `sd Checkout`).
 */
export function frameTab(label, design, role = 'tag') {
  const w = tw(label, role, design) + 18;
  return { w: Math.ceil(w), h: lineH(role, design) + 6 };
}
export function paintFrame(geo, id, label, x, y, w, h, design, { cls = 'u-frame', role = 'tag' } = {}) {
  const t = frameTab(label, design, role);
  return `<rect class="${cls}" x="${r1(x)}" y="${r1(y)}" width="${r1(w)}" height="${r1(h)}"/><path class="u-tab" d="M${r1(x)} ${r1(y)} H${r1(x + t.w)} V${r1(y + t.h - 5)} L${r1(x + t.w - 5)} ${r1(y + t.h)} H${r1(x)} Z"/>${text(geo, label, x + 7, y + t.h - 6, role, design, { owner: id })}`;
}

// ---- layout: nested ELK graphs

/**
 * Lay out a nested graph and return absolute geometry.
 * spec.nodes: [{ id, w, h, parent?, padding?: {top,left,bottom,right}, ports?: [{id, side: N|E|S|W}], options? }]
 *   a node with children gets its size from ELK (w/h are minimums); padding.top leaves room for its header.
 * spec.edges: [{ id, from, to, labels?: [{ text, role, at: 'head'|'center'|'tail' }] }]; from/to may be port ids.
 * opts: { direction: 'down'|'right'|'both', options: {elk overrides} }. Tries each direction in `both` and keeps the
 * one that fits MAX_WIDTH, then fewest crossings, then bends.
 * Returns { width, height, direction, nodes: {id: {x,y,w,h}}, ports: {id: {x,y,w,h}}, edges: {id: {points, labels: [{x,y,w,h,text,role,at}]}} }.
 */
export async function layoutNested(spec, design, { direction = 'down', options = {} } = {}) {
  useFonts(design);
  const dirs = direction === 'both' ? ['down', 'right'] : [direction];
  let best = null;
  for (const dir of dirs) {
    const l = await layoutRetrying(spec, design, dir, options);
    const { crossings, bends } = cost({ edges: Object.fromEntries(Object.entries(l.edges).filter(([, e]) => e.points.length > 1)) });
    l.key = [l.width <= MAX_WIDTH ? 0 : 1, crossings, bends, l.width * l.height];
    if (!best || less(l.key, best.key)) best = l;
  }
  delete best.key;
  return best;
}

/**
 * ELK's network-simplex node placement throws "NEdge must have a source and target" on some nested graphs with
 * fixed-side ports; Brandes-Köpf placement lays the same graph out, so retry with it before giving up.
 */
async function layoutRetrying(spec, design, dir, options) {
  try {
    return await layoutOnce(spec, design, dir, options);
  } catch (e) {
    if (!/NEdge/.test(String(e?.message ?? e)) || options['elk.layered.nodePlacement.strategy'] === 'BRANDES_KOEPF') throw e;
    return layoutOnce(spec, design, dir, { ...options, 'elk.layered.nodePlacement.strategy': 'BRANDES_KOEPF' });
  }
}

async function layoutOnce(spec, design, dir, options) {
  const d = design.diagram;
  const byId = new Map(spec.nodes.map((n) => [n.id, { n, el: null }]));
  const portSide = { N: 'NORTH', E: 'EAST', S: 'SOUTH', W: 'WEST' };
  // ELK transposes a compound node's nodeSize.minimum in DOWN layouts (260x100 comes back 104x260), so pass it swapped
  const parents = new Set(spec.nodes.map((n) => n.parent).filter(Boolean));
  const minimum = (n) => (dir === 'down' && parents.has(n.id) ? `(${n.h},${n.w})` : `(${n.w},${n.h})`);
  const make = (n) => {
    const p = n.padding;
    const el = {
      id: n.id,
      width: n.w,
      height: n.h,
      layoutOptions: {
        ...(p ? { 'elk.padding': `[top=${p.top ?? 12},left=${p.left ?? 12},bottom=${p.bottom ?? 12},right=${p.right ?? 12}]` } : {}),
        ...(n.ports?.length ? { 'elk.portConstraints': 'FIXED_SIDE' } : {}),
        'elk.nodeSize.constraints': 'MINIMUM_SIZE',
        'elk.nodeSize.minimum': minimum(n),
        ...n.options,
      },
      children: [],
      ports: (n.ports || []).map((q) => ({ id: q.id, width: q.w ?? 10, height: q.h ?? 10, layoutOptions: { 'elk.port.side': portSide[q.side] ?? 'EAST' } })),
    };
    byId.get(n.id).el = el;
    return el;
  };
  const root = {
    id: '__root',
    layoutOptions: {
      'elk.algorithm': 'layered',
      'elk.direction': dir === 'down' ? 'DOWN' : 'RIGHT',
      'elk.edgeRouting': 'ORTHOGONAL',
      'elk.hierarchyHandling': 'INCLUDE_CHILDREN',
      'elk.spacing.nodeNode': String(d['node-gap']),
      'elk.layered.spacing.nodeNodeBetweenLayers': String(d['layer-gap']),
      'elk.spacing.edgeNode': String(Math.round(d['node-gap'] / 2)),
      'elk.spacing.edgeEdge': '12',
      'elk.spacing.edgeLabel': '4',
      'elk.layered.spacing.edgeNodeBetweenLayers': String(Math.round(d['node-gap'] / 2)),
      'elk.layered.considerModelOrder.strategy': 'NODES_AND_EDGES',
      'elk.layered.nodePlacement.strategy': 'NETWORK_SIMPLEX',
      'elk.padding': '[top=12,left=12,bottom=12,right=12]',
      'elk.json.shapeCoords': 'ROOT',
      'elk.json.edgeCoords': 'ROOT',
      ...options,
    },
    children: [],
    edges: [],
  };
  for (const n of spec.nodes) make(n);
  for (const n of spec.nodes) (n.parent && byId.get(n.parent) ? byId.get(n.parent).el.children : root.children).push(byId.get(n.id).el);
  const placement = { head: 'HEAD', tail: 'TAIL', center: 'CENTER' };
  for (const e of spec.edges)
    root.edges.push({
      id: e.id,
      sources: [e.from],
      targets: [e.to],
      labels: (e.labels || []).map((l, i) => ({
        id: `${e.id}-l${i}`,
        text: l.text,
        width: Math.ceil(tw(l.text, l.role || 'mono', design) + 8),
        height: lineH(l.role || 'mono', design) + 2,
        layoutOptions: { 'elk.edgeLabels.placement': placement[l.at || 'center'] },
      })),
    });
  const out = await elk.layout(root);
  const res = { width: Math.ceil(out.width), height: Math.ceil(out.height), direction: dir, nodes: {}, ports: {}, edges: {} };
  const walk = (el) => {
    for (const c of el.children || []) {
      res.nodes[c.id] = { x: c.x, y: c.y, w: c.width, h: c.height };
      for (const p of c.ports || []) res.ports[p.id] = { x: p.x, y: p.y, w: p.width, h: p.height };
      walk(c);
    }
  };
  walk(out);
  const all = [];
  const collect = (el) => {
    all.push(...(el.edges || []));
    for (const c of el.children || []) collect(c);
  };
  collect(out);
  const src = new Map(spec.edges.map((e) => [e.id, e]));
  for (const e of all) {
    const points = (e.sections || []).flatMap((s) => [[s.startPoint.x, s.startPoint.y], ...(s.bendPoints || []).map((b) => [b.x, b.y]), [s.endPoint.x, s.endPoint.y]]);
    const labels = (e.labels || []).map((l, i) => ({ x: l.x, y: l.y, w: l.width, h: l.height, text: l.text, role: src.get(e.id)?.labels?.[i]?.role || 'mono', at: src.get(e.id)?.labels?.[i]?.at || 'center' }));
    res.edges[e.id] = { points, labels };
  }
  return res;
}

/** Paint an edge label on a canvas plate (lines never show through), recorded as free text. */
export function paintLabel(geo, l, design) {
  const s = sizeOf(l.role, design);
  return `<g class="u-elabel"><rect class="u-plate" x="${r1(l.x)}" y="${r1(l.y)}" width="${r1(l.w)}" height="${r1(l.h)}" rx="2"/>${text(geo, l.text, l.x + l.w / 2, l.y + l.h / 2 + s * 0.35, l.role, design, { anchor: 'middle' })}</g>`;
}

// ---- the SVG root, same conventions as @graph (page.js selection, phone scroll marks, accessible name)

/**
 * The diagram's <svg>. Nodes the reader can select are `<g class="n" data-node="id">`, edges `class="edge"` with
 * data-from / data-to: page.js then gives UML diagrams the same selection as @graph.
 */
export function svgRoot({ gid, type, width, height, title, desc, body }) {
  const W = Math.ceil(width);
  const H = Math.ceil(height);
  return `<svg xmlns="http://www.w3.org/2000/svg" class="vr-graph vr-uml vr-uml-${esc(type)}${W > PHONE_WIDTH ? ' vr-x' : ''}" role="group" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-labelledby="${esc(gid)}-t ${esc(gid)}-d"><title id="${esc(gid)}-t">${esc(title)}</title><desc id="${esc(gid)}-d">${esc(desc)}</desc>${markers(gid)}${body}</svg>`;
}

// ---- geometry checks, shared by every plugin's tests and the corpus test

const inside = (t, b, tol = 0.5) => t.x >= b.x - tol && t.y >= b.y - tol && t.x + t.w <= b.x + b.w + tol && t.y + t.h <= b.y + b.h + tol;
const overlap = (a, b, gap = 0) => a.x < b.x + b.w - gap && b.x < a.x + a.w - gap && a.y < b.y + b.h - gap && b.y < a.y + a.h - gap;
const ancestors = (nodes, id) => {
  const by = new Map(nodes.map((n) => [n.id, n]));
  const out = new Set();
  for (let p = by.get(id)?.parent; p && !out.has(p); p = by.get(p)?.parent) out.add(p);
  return out;
};
/** The corner points of an SVG path: M/L/H/V ends, and a Q's control point (the corner a rounded bend replaces). */
function pathPoints(d) {
  const pts = [];
  const re = /([MLHVQ])([^MLHVQZ]*)/gi;
  let cur = [0, 0];
  for (const [, c, args] of d.matchAll(re)) {
    const n = args.trim().split(/[\s,]+/).filter(Boolean).map(Number);
    const C = c.toUpperCase();
    if (C === 'M' || C === 'L') for (let i = 0; i + 1 < n.length; i += 2) pts.push((cur = [n[i], n[i + 1]]));
    else if (C === 'H') pts.push((cur = [n[0], cur[1]]));
    else if (C === 'V') pts.push((cur = [cur[0], n[0]]));
    else if (C === 'Q') {
      pts.push([n[0], n[1]]);
      pts.push((cur = [n[2], n[3]]));
    }
  }
  // a rounded bend's two tangent points sit on the same lines as the control point: drop them so only true corners stay
  return pts.filter((p, i) => i === 0 || i === pts.length - 1 || Math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) > 0.6);
}

/** Whether point (x, y) lies inside node n's drawn outline, shrunk by k px. */
function insideShape(n, x, y, k) {
  const cx = n.x + n.w / 2;
  const cy = n.y + n.h / 2;
  const rx = n.w / 2 - k;
  const ry = n.h / 2 - k;
  if (rx <= 0 || ry <= 0) return false;
  const u = (x - cx) / rx;
  const v = (y - cy) / ry;
  if (n.shape === 'ellipse' || n.shape === 'circle') return u * u + v * v < 1;
  if (n.shape === 'diamond') return Math.abs(u) + Math.abs(v) < 1;
  return Math.abs(u) < 1 && Math.abs(v) < 1;
}
/** Length of segment a-b inside node n's outline shrunk by k, sampled every px. */
function insideLength([ax, ay], [bx, by], n, k) {
  const len = Math.hypot(bx - ax, by - ay);
  const steps = Math.max(1, Math.ceil(len));
  let hit = 0;
  for (let i = 0; i <= steps; i++) if (insideShape(n, ax + ((bx - ax) * i) / steps, ay + ((by - ay) * i) / steps, k)) hit++;
  return (hit / (steps + 1)) * len;
}

/**
 * Problems with the connecting lines (`<path class="… edge …" data-from data-to d="…">`) of a rendered diagram:
 * a line through an element it does not connect, a line running through the inside of its own end element (it must
 * stop at the outline), and, when `orthogonal`, a slanted segment. Outlines follow each node's shape and are shrunk
 * by 3px, so a line along a border is no fault; area nodes (lanes, regions, bands) never count.
 */
export function checkEdges(svg, g, { orthogonal = false } = {}) {
  const issues = [];
  for (const [, attrs] of svg.matchAll(/<path ([^>]*?)\/?>/g)) {
    if (!/class="[^"]*\bedge\b/.test(attrs) || !/data-from=/.test(attrs)) continue;
    const from = /data-from="([^"]*)"/.exec(attrs)[1];
    const to = /data-to="([^"]*)"/.exec(attrs)[1];
    const d = /\sd="([^"]*)"/.exec(attrs)?.[1];
    if (!d) continue;
    const pts = pathPoints(d);
    const allowed = new Set([...ancestors(g.nodes, from), ...ancestors(g.nodes, to)]);
    const segs = pts.slice(1).map((p, i) => [pts[i], p]);
    for (const n of g.nodes) {
      if (n.area || allowed.has(n.id) || n.w < 8 || n.h < 8) continue;
      const own = n.id === from || n.id === to;
      const len = segs.reduce((s, [a, b]) => s + insideLength(a, b, n, own ? 4 : 3), 0);
      if (len > (own ? 6 : 2)) issues.push(own ? `${from} → ${to} runs ${Math.round(len)}px inside ${n.id}` : `${from} → ${to} crosses ${n.id}`);
    }
    if (orthogonal)
      for (const [a, b] of segs) if (Math.abs(a[0] - b[0]) > 1.5 && Math.abs(a[1] - b[1]) > 1.5 && Math.hypot(b[0] - a[0], b[1] - a[1]) > 3) issues.push(`${from} → ${to} has a slanted segment`);
  }
  return [...new Set(issues)];
}

/** Problems in a geometry record: text outside its owner, overlapping texts, free text over a node, overlapping sibling nodes, too wide. */
export function checkGeometry(g) {
  const issues = [];
  const by = new Map(g.nodes.map((n) => [n.id, n]));
  for (const t of g.texts) {
    if (t.owner && by.has(t.owner) && !inside(t, by.get(t.owner))) issues.push(`text "${t.str}" overflows ${t.owner}`);
    if (!t.owner) for (const n of g.nodes) if (!g.nodes.some((m) => m.parent === n.id) && overlap(t, n, 1)) issues.push(`label "${t.str}" covers ${n.id}`);
  }
  for (let i = 0; i < g.texts.length; i++)
    for (let j = i + 1; j < g.texts.length; j++) if (overlap(g.texts[i], g.texts[j], 1)) issues.push(`text "${g.texts[i].str}" overlaps "${g.texts[j].str}"`);
  for (let i = 0; i < g.nodes.length; i++)
    for (let j = i + 1; j < g.nodes.length; j++) {
      const [a, b] = [g.nodes[i], g.nodes[j]];
      if (ancestors(g.nodes, a.id).has(b.id) || ancestors(g.nodes, b.id).has(a.id)) continue;
      if (overlap(a, b, 1)) issues.push(`${a.id} overlaps ${b.id}`);
    }
  if (g.width > MAX_WIDTH) issues.push(`${Math.ceil(g.width)}px wide, over ${MAX_WIDTH}px`);
  // nothing may sit off the canvas: the SVG clips it
  if (g.width && g.height)
    for (const b of [...g.texts, ...g.nodes]) if (b.x < -0.5 || b.y < -0.5 || b.x + b.w > g.width + 0.5 || b.y + b.h > g.height + 0.5) issues.push(`"${b.str ?? b.id}" lies off the ${Math.ceil(g.width)}×${Math.ceil(g.height)} canvas`);
  return issues;
}
