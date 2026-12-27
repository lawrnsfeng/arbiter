// ELK layered layout behind the engine contract every painter consumes:
// { width, height, nodes:{id:{x,y,w,h,lines}}, groups:{id:{x,y,w,h}}, edges:{id:{points:[[x,y]...], label}} }
import ELK from 'elkjs/lib/elk.bundled.js';
import { textWidth, wrap, PHONE_WIDTH } from './measure.mjs';
import { useFonts } from './fonts.mjs';

const elk = new ELK();
export const GROUP_TOP = 36;
const LINE = 1.3;
// extra horizontal room for kinds whose shape eats into the text box
const KIND_EXTRA = { decision: 1.6, actor: 1, test: 1, requirement: 1, store: 1 };

export const edgeId = (e, i) => `e${i}`;

const CHANGE_WORD = { added: '+ ADDED', modified: '~ CHANGED', removed: '− REMOVED' };
const NO_KIND_TAG = new Set(['decision', 'state']);
/** The small caps line above a node's name: change word, then kind (decision and state shapes have no room for the kind). */
export const nodeTag = (n) => [CHANGE_WORD[n.change], n.kind && !NO_KIND_TAG.has(n.kind) ? n.kind.toUpperCase() : ''].filter(Boolean).join(' · ');
// the faces the painter uses (diagram.css): name in the body font at 600, tag in mono 600 spaced .1em, path and edge
// labels in mono 400; measuring the same faces keeps every label inside its box
export const LABEL = { weight: 600 };
const TAG = { mono: true, weight: 600 };
const MONO = { mono: true };
export const tagWidth = (tag, fs) => textWidth(tag, fs, TAG) + tag.length * fs * 0.1;
/** Keep the end of a path (the file name) and cut its start to fit maxPx in mono. */
function fitTail(s, maxPx, fs) {
  if (textWidth(s, fs, MONO) <= maxPx) return s;
  let t = s;
  while (t.length > 1 && textWidth(`…${t}`, fs, MONO) > maxPx) t = t.slice(1);
  return `…${t}`;
}

/** Node box size from its tag, wrapped label and mono sublabel; shared by every engine adapter. */
export function sizeNodes(g, design) {
  const d = design.diagram;
  const fs = d['font-size'];
  const pad = d['node-padding'];
  const out = {};
  for (const n of g.nodes) {
    const extraX = n.kind === 'actor' || n.kind === 'test' ? 18 : n.kind === 'queue' ? 26 : 0;
    const maxText = d['node-max-width'] - 2 * pad - extraX;
    const lines = wrap(n.label ?? n.id, maxText, fs, 2, LABEL);
    const tag = nodeTag(n);
    const sub = n.sub ? fitTail(n.sub, maxText, fs - 2) : '';
    const textW = Math.max(...lines.map((l) => textWidth(l, fs, LABEL)), tag ? tagWidth(tag, fs - 3) : 0, sub ? textWidth(sub, fs - 2, MONO) : 0);
    let w = Math.min(d['node-max-width'], Math.max(d['node-min-width'], textW + 2 * pad + extraX));
    let h = lines.length * fs * LINE + 2 * pad + (tag ? (fs - 3) * 1.5 : 0) + (sub ? (fs - 2) * 1.5 : 0);
    if (n.kind === 'store') h += 10;
    if (n.kind === 'ui') h += 6;
    const k = KIND_EXTRA[n.kind];
    if (n.kind === 'decision') {
      w = Math.round(w * k);
      h = Math.round(h * k);
    }
    out[n.id] = { w: Math.ceil(w), h: Math.ceil(h), lines, tag, sub };
  }
  return out;
}

export function labelSize(text, design) {
  const fs = design.diagram['font-size'] - 1;
  return { w: Math.ceil(textWidth(text, fs, MONO) + 12), h: Math.ceil(fs * LINE + 6) };
}

export const MAX_WIDTH = 1000;

// Option sets tried on every layout; the one with the fewest crossings, then bends, wins. Each one won on at least one
// bake-off fixture. NODE_SIZE flexibility cut bends further only by stretching boxes to uneven sizes (research §4b.5).
const VARIANTS = [
  {},
  { 'elk.layered.considerModelOrder.strategy': 'NONE' },
  { 'elk.layered.layering.strategy': 'COFFMAN_GRAHAM' },
  { 'elk.layered.nodePlacement.strategy': 'BRANDES_KOEPF' },
];

const less = (a, b) => {
  const i = a.findIndex((x, k) => x !== b[k]);
  return i >= 0 && a[i] < b[i];
};

/**
 * Lay out every option set in both directions and keep, per direction, the best: fits MAX_WIDTH, then fewest
 * crossings, then inside the aspect budget, then fewest bends, then smallest area. An author's direction= wins unless
 * its layout is over MAX_WIDTH and the other direction fits; without one, the better of the two wins.
 * A left-to-right result wider than the phone column carries the top-down layout as `narrow` for small screens.
 * `warnings` holds [{message, fix}] for a lost direction= and for a result still over MAX_WIDTH.
 */
export async function layoutGraph(g, design) {
  useFonts(design);
  const pref = g.direction || design.diagram.direction;
  const other = pref === 'down' ? 'right' : 'down';
  const maxAspect = design.diagram['aspect-max'];
  const best = {};
  for (const dir of [pref, other])
    for (const v of VARIANTS) {
      const l = await layoutOnce(g, design, dir, v);
      const { crossings, bends } = cost(l);
      const aspect = Math.max(l.width / l.height, l.height / l.width);
      l.key = [l.width <= MAX_WIDTH ? 0 : 1, crossings, aspect > maxAspect ? 1 : 0, bends, l.width * l.height];
      if (!best[dir] || less(l.key, best[dir].key)) best[dir] = l;
    }
  const [a, b] = [best[pref], best[other]];
  const pick = g.direction ? (a.key[0] && !b.key[0] ? b : a) : less(b.key, a.key) ? b : a;
  const warnings = [];
  if (g.direction && pick !== a)
    warnings.push({
      message: `direction=${g.direction} lays out ${a.width}px wide, over ${MAX_WIDTH}px; drawn ${other} (${b.width}px) instead`,
      fix: `drop direction=${g.direction}, or split the diagram`,
    });
  if (pick.width > MAX_WIDTH) warnings.push({ message: `${pick.width}px wide in either direction, over ${MAX_WIDTH}px; readers must scroll`, fix: 'split the diagram or shorten the labels' });
  for (const l of [a, b]) delete l.key;
  bands(pick, g);
  pick.warnings = warnings;
  const narrow = best.down;
  if (pick.direction === 'right' && pick.width > PHONE_WIDTH && narrow.width < pick.width) {
    bands(narrow, g);
    pick.narrow = narrow;
  }
  return pick;
}

/** Drop repeated and collinear points, so bends count real turns. */
function turns(points) {
  const p = [];
  for (const pt of points) if (!p.length || Math.hypot(pt[0] - p.at(-1)[0], pt[1] - p.at(-1)[1]) >= 1.5) p.push(pt);
  for (let i = 1; i < p.length - 1; i++) {
    const [a, b, c] = [p[i - 1], p[i], p[i + 1]];
    if (Math.abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) / Math.hypot(c[0] - a[0], c[1] - a[1]) < 1.5) p.splice(i--, 1);
  }
  return p;
}
const orient = (a, b, c) => Math.sign((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]));
const crosses = ([a, b], [c, d]) => orient(a, b, c) * orient(a, b, d) < 0 && orient(c, d, a) * orient(c, d, b) < 0;

/** Proper edge crossings, and bends where a diagonal segment counts as one more bend (same rule as the bake-off). */
export function cost(layout) {
  const polys = Object.values(layout.edges).map((e) => turns(e.points));
  const segs = polys.map((p) => p.slice(1).map((q, i) => [p[i], q]));
  let crossings = 0;
  for (let i = 0; i < segs.length; i++) for (let j = i + 1; j < segs.length; j++) for (const s of segs[i]) for (const t of segs[j]) if (crosses(s, t)) crossings++;
  const diagonals = segs.flat().filter(([a, b]) => Math.abs(a[0] - b[0]) > 1.5 && Math.abs(a[1] - b[1]) > 1.5).length;
  return { crossings, bends: polys.reduce((n, p) => n + Math.max(0, p.length - 2), 0) + diagonals };
}

/** A group alone on its stretch of the main axis widens across the whole cross axis, so groups read as stacked bands. */
export function bands(l, g) {
  const down = l.direction === 'down';
  const [a, as, c, cs] = down ? ['y', 'h', 'x', 'w'] : ['x', 'w', 'y', 'h'];
  const ids = Object.keys(l.groups);
  for (const id of ids) {
    const b = l.groups[id];
    const overlaps = (o) => o[a] < b[a] + b[as] && b[a] < o[a] + o[as];
    if (ids.some((o) => o !== id && overlaps(l.groups[o]))) continue;
    if (g.nodes.some((n) => n.group !== id && l.nodes[n.id] && overlaps(l.nodes[n.id]))) continue;
    b[c] = 8;
    b[cs] = (down ? l.width : l.height) - 16;
  }
}

async function layoutOnce(g, design, direction, variant = {}) {
  const d = design.diagram;
  const dir = direction === 'down' ? 'DOWN' : 'RIGHT';
  const sizes = sizeNodes(g, design);
  const gp = d['group-padding'];
  const groups = new Map((g.groups || []).map((x) => [x.id, { id: x.id, children: [], layoutOptions: { 'elk.padding': `[top=${GROUP_TOP},left=${gp},bottom=${gp},right=${gp}]` } }]));
  const root = {
    id: '__root',
    layoutOptions: {
      'elk.algorithm': 'layered',
      'elk.direction': dir,
      'elk.edgeRouting': 'ORTHOGONAL',
      'elk.hierarchyHandling': 'INCLUDE_CHILDREN',
      'elk.spacing.nodeNode': String(d['node-gap']),
      'elk.layered.spacing.nodeNodeBetweenLayers': String(d['layer-gap']),
      'elk.spacing.edgeNode': String(Math.round(d['node-gap'] / 2)),
      'elk.spacing.edgeEdge': '10',
      'elk.layered.spacing.edgeNodeBetweenLayers': String(Math.round(d['node-gap'] / 2)),
      'elk.edgeLabels.placement': 'CENTER',
      'elk.layered.crossingMinimization.strategy': 'LAYER_SWEEP',
      'elk.layered.nodePlacement.strategy': 'NETWORK_SIMPLEX',
      // keep the author's row order where crossings allow: measured fewer crossings + bends on the bake-off fixtures
      'elk.layered.considerModelOrder.strategy': 'NODES_AND_EDGES',
      'elk.padding': '[top=8,left=8,bottom=8,right=8]',
      'elk.json.shapeCoords': 'ROOT',
      'elk.json.edgeCoords': 'ROOT',
      ...variant,
    },
    children: [...groups.values()],
    edges: [],
  };
  for (const n of g.nodes) {
    const s = sizes[n.id];
    const child = { id: n.id, width: s.w, height: s.h };
    (n.group && groups.get(n.group) ? groups.get(n.group).children : root.children).push(child);
  }
  g.edges.forEach((e, i) => {
    const edge = { id: edgeId(e, i), sources: [e.from], targets: [e.to] };
    if (e.label) {
      const ls = labelSize(e.label, design);
      edge.labels = [{ text: e.label, width: ls.w, height: ls.h }];
    }
    root.edges.push(edge);
  });
  const res = await elk.layout(root);
  const out = { direction, width: Math.ceil(res.width), height: Math.ceil(res.height), nodes: {}, groups: {}, edges: {} };
  const walk = (node) => {
    for (const c of node.children || []) {
      if (groups.has(c.id) && !sizes[c.id]) out.groups[c.id] = { x: c.x, y: c.y, w: c.width, h: c.height };
      else out.nodes[c.id] = { x: c.x, y: c.y, w: c.width, h: c.height, lines: sizes[c.id].lines, tag: sizes[c.id].tag, sub: sizes[c.id].sub };
      walk(c);
    }
  };
  walk(res);
  const allEdges = [];
  const collect = (node) => {
    for (const e of node.edges || []) allEdges.push(e);
    for (const c of node.children || []) collect(c);
  };
  collect(res);
  for (const e of allEdges) {
    const pts = [];
    for (const s of e.sections || []) {
      pts.push([s.startPoint.x, s.startPoint.y]);
      for (const b of s.bendPoints || []) pts.push([b.x, b.y]);
      pts.push([s.endPoint.x, s.endPoint.y]);
    }
    const l = e.labels?.[0];
    out.edges[e.id] = { points: pts, label: l ? { x: l.x, y: l.y, w: l.width, h: l.height } : null };
  }
  return out;
}
