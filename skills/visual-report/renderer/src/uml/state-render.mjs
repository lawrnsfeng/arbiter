// @states rendering: sizes every state and pseudostate, lays the machine out with layoutNested (composites and
// regions as nested ELK nodes, entry/exit points as ports on the composite border), then paints UML 2.5.1 ch. 14
// notation: rounded states with compartments, pseudostate glyphs, region separators, an optional stm frame.
import { useFonts, layoutNested, geometry, checkGeometry, checkEdges, sizeCompartments, paintCompartments, sizeNote, paintNote, frameTab, paintFrame, paintLabel, svgRoot, path, markerEnd, text, tw, lineH, sizeOf, esc, r1, MAX_WIDTH } from './common.mjs';
import { POINTS, submachineOf } from './state-model.mjs';

const FRAME = '_machine';
const PT = 14; // entry / exit point diameter
// pseudostate glyph boxes [w, h]
const GLYPH = { initial: [18, 18], final: [24, 24], terminate: [18, 18], choice: [28, 28], junction: [12, 12], history: [28, 28], 'deep-history': [28, 28] };
// what an edge end attaches to: circle radius or diamond half-size, for clipping the line onto the glyph
// drawn radii: the geometry records these outlines and lines end on them
const ROUND = { initial: 8, final: 11, junction: 6, history: 13, 'deep-history': 13, 'entry-point': PT / 2, 'exit-point': PT / 2 };
const less = (a, b) => {
  const i = a.findIndex((x, k) => x !== b[k]);
  return i >= 0 && a[i] < b[i];
};

const frameLabel = (m) => `stm ${m.machine}${m.protocol ? ' {protocol}' : ''}`;

/** Greedy word wrap to `max` px in the body role. */
function wrap(str, design, max = 220) {
  const lines = [];
  let cur = '';
  for (const w of str.split(/\s+/).filter(Boolean)) {
    const next = cur ? `${cur} ${w}` : w;
    if (cur && tw(next, 'body', design) > max) {
      lines.push(cur);
      cur = w;
    } else cur = next;
  }
  if (cur) lines.push(cur);
  return lines.length ? lines : [''];
}

/** The ELK spec for one direction, plus what painting needs back (sizes, paddings, port sides). */
function plan(m, design, dir) {
  const by = new Map(m.elements.map((e) => [e.id, e]));
  const kids = new Map();
  for (const e of m.elements) if (e.parent && by.has(e.parent)) kids.set(e.parent, [...(kids.get(e.parent) || []), e]);
  const top = (e) => (e.parent && by.has(e.parent) ? e.parent : m.machine ? FRAME : undefined);
  const count = (id, side) => m.transitions.filter((t) => t[side] === id).length;
  const sideOf = (owner, kind) => (dir === 'right' ? (kind === 'entry-point' ? 'W' : 'E') : kind === 'entry-point' ? 'N' : 'S');
  const portsOf = (owner) =>
    m.elements.filter((p) => POINTS.has(p.kind) && (p.parent && by.has(p.parent) ? p.parent : m.machine ? FRAME : null) === owner).map((p) => ({ id: p.id, side: sideOf(owner, p.kind), w: PT, h: PT }));
  const nodes = [];
  const info = new Map();
  const pads = new Map();
  if (m.machine) {
    const t = frameTab(frameLabel(m), design);
    const pad = { top: t.h + 20, left: 24, right: 24, bottom: 24 };
    pads.set(FRAME, pad);
    nodes.push({ id: FRAME, w: t.w + 48, h: t.h + 48, padding: pad, ports: portsOf(FRAME) });
  }
  for (const e of m.elements) {
    if (POINTS.has(e.kind)) continue;
    const parent = top(e);
    if (e.kind === 'state') {
      const sub = submachineOf(e.label);
      const lines = m.behaviors.filter((b) => b.state === e.id).map((b) => ({ text: b.text, role: 'body' }));
      const s = sizeCompartments({ header: [{ text: sub ? `${sub.name} : ${sub.machine}` : e.label || e.id, role: 'name' }], compartments: lines.length ? [lines] : [] }, design, { padX: 14, padY: 8, min: 56 });
      const inner = (kids.get(e.id) || []).filter((k) => !POINTS.has(k.kind));
      const ports = portsOf(e.id);
      if (inner.length && !sub) {
        const regions = inner.filter((k) => k.kind === 'region');
        const pad = { top: s.h + (regions.length ? 6 : 18), left: regions.length ? 6 : 18, right: regions.length ? 6 : 18, bottom: regions.length ? 6 : 18 };
        pads.set(e.id, pad);
        info.set(e.id, { kind: 'composite', s, regions: regions.map((r) => r.id) });
        nodes.push({ id: e.id, w: s.w, h: s.h + 40, parent, padding: pad, ports });
      } else {
        info.set(e.id, { kind: sub ? 'sub' : 'state', s });
        nodes.push({ id: e.id, w: s.w + (sub ? 24 : 0), h: Math.max(s.h + (sub ? 14 : 0), 40), parent, ports });
      }
    } else if (e.kind === 'region') {
      const pad = { top: e.label ? lineH('mono', design) + 16 : 14, left: 14, right: 14, bottom: 14 };
      pads.set(e.id, pad);
      info.set(e.id, { kind: 'region' });
      nodes.push({ id: e.id, w: e.label ? Math.ceil(tw(e.label, 'mono', design)) + 28 : 28, h: 28, parent: e.parent, padding: pad });
    } else if (e.kind === 'fork' || e.kind === 'join') {
      const len = Math.max(56, 36 * count(e.id, e.kind === 'fork' ? 'from' : 'to') + 8);
      nodes.push({ id: e.id, w: dir === 'down' ? len : 6, h: dir === 'down' ? 6 : len, parent });
    } else {
      const [w, h] = GLYPH[e.kind];
      nodes.push({ id: e.id, w, h, parent });
    }
  }
  const notes = new Map();
  for (const n of m.notes) {
    const s = sizeNote(wrap(n.text, design), design);
    const t = by.get(n.on);
    const parent = t ? (POINTS.has(t.kind) ? top(by.get(t.parent) || {}) : top(t)) : m.machine ? FRAME : undefined;
    notes.set(n.id, { s, parent });
    nodes.push({ id: n.id, w: s.w, h: s.h, parent });
  }
  const known = new Set([...nodes.map((n) => n.id), ...nodes.flatMap((n) => (n.ports || []).map((p) => p.id))]);
  const edges = [];
  m.transitions.forEach((t, i) => {
    if (known.has(t.from) && known.has(t.to)) edges.push({ id: `t${i}`, from: t.from, to: t.to, labels: t.label ? [{ text: t.label, role: 'body', at: 'center' }] : [] });
  });
  m.notes.forEach((n, i) => {
    if (n.on && known.has(n.on)) edges.push({ id: `a${i}`, from: n.id, to: n.on });
  });
  // regions carry no edges between them, so ELK puts them in one layer: side by side across the flow, each entered
  // from the same side; paint() then splits them with dashed lines (UML draws regions either way)
  return { spec: { nodes, edges }, info, pads, notes, sides: Object.fromEntries(nodes.flatMap((n) => (n.ports || []).map((p) => [p.id, { side: p.side, owner: n.id }]))) };
}

/**
 * Move a line end onto a round, square or diamond glyph (ELK ends lines on the bounding box), keeping every segment
 * horizontal or vertical. A line into a choice ends on the diamond's vertex: its last segment moves onto the
 * diamond's axis. A line that would miss a circle moves onto the circle's axis the same way.
 */
function clip(pts, atEnd, shape) {
  if (pts.length < 2) return;
  if (!atEnd) pts.reverse();
  const e = pts.at(-1);
  const q = pts.at(-2);
  const along = Math.abs(q[0] - e[0]) <= Math.abs(q[1] - e[1]) ? 1 : 0;
  const across = 1 - along;
  const c = shape.c;
  const r = shape.r;
  const sign = Math.sign(q[along] - c[along]) || 1;
  const d = e[across] - c[across];
  if (Math.abs(d) > 0.5 && (shape.diamond || Math.abs(d) > r * 0.7)) {
    if (pts.length === 2) {
      // a straight line off the axis: jog halfway onto it
      const mid = (q[along] + c[along] + sign * r) / 2;
      const a = [...q];
      a[along] = mid;
      const b = [...a];
      b[across] = c[across];
      pts.splice(1, 0, a, b);
    } else q[across] = c[across];
    e[across] = c[across];
  }
  const dd = e[across] - c[across];
  e[along] = c[along] + sign * (shape.diamond || shape.square ? r - (shape.diamond ? Math.abs(dd) : 0) : Math.sqrt(Math.max(0, r * r - dd * dd)));
  if (!atEnd) pts.reverse();
}

/**
 * ELK joins the sections of an edge that crosses a composite border with a slanted piece now and then. Straighten it
 * by sliding its far end along the next segment when that one runs across it; else put in a corner that continues the
 * previous segment's direction. Every transition stays rectilinear, without a hook.
 */
function orthogonal(pts) {
  const out = [pts[0]];
  for (let i = 1; i < pts.length; i++) {
    const a = out.at(-1);
    const b = pts[i];
    const c = pts[i + 1];
    const z = out.at(-2);
    if (Math.abs(a[0] - b[0]) > 0.5 && Math.abs(a[1] - b[1]) > 0.5) {
      const k = Math.abs(b[1] - a[1]) > Math.abs(b[0] - a[0]) ? 0 : 1; // the axis the slant drifts on
      // ELK's later section is the one placed against its target: keep its end, shorten or lengthen the leg before
      if (z && Math.abs(z[1 - k] - a[1 - k]) < 0.5) a[k] = b[k];
      else if (c && Math.abs(c[1 - k] - b[1 - k]) < 0.5) b[k] = a[k];
    }
    if (Math.abs(a[0] - b[0]) > 0.5 && Math.abs(a[1] - b[1]) > 0.5) {
      const prev = out.at(-2);
      const vertical = prev ? Math.abs(prev[0] - a[0]) < Math.abs(prev[1] - a[1]) : Math.abs(b[1] - a[1]) > Math.abs(b[0] - a[0]);
      out.push(vertical ? [a[0], b[1]] : [b[0], a[1]]);
    }
    out.push(b);
  }
  return out;
}

const circle = (cls, cx, cy, r) => `<circle class="${cls}" cx="${r1(cx)}" cy="${r1(cy)}" r="${r1(r)}"/>`;
const cross = (cls, cx, cy, k) => `<path class="${cls}" d="M${r1(cx - k)} ${r1(cy - k)} L${r1(cx + k)} ${r1(cy + k)} M${r1(cx + k)} ${r1(cy - k)} L${r1(cx - k)} ${r1(cy + k)}"/>`;

/** Proper crossings between the segments of different routes, and the total bends and length. */
function routeCost(routes) {
  const segs = routes.flatMap((r, k) => r.slice(1).map((b, i) => [r[i], b, k]));
  const cut = ([a, b], [c, d]) => {
    const o = (p, q, r) => Math.sign((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]));
    return o(a, b, c) * o(a, b, d) < 0 && o(c, d, a) * o(c, d, b) < 0;
  };
  let crossings = 0;
  for (let i = 0; i < segs.length; i++) for (let j = i + 1; j < segs.length; j++) if (segs[i][2] !== segs[j][2] && cut(segs[i], segs[j])) crossings++;
  const bends = routes.reduce((n, r) => n + Math.max(0, r.length - 2), 0);
  const length = routes.reduce((n, r) => n + r.slice(1).reduce((s, b, i) => s + Math.abs(b[0] - r[i][0]) + Math.abs(b[1] - r[i][1]), 0), 0);
  return { crossings, bends, length };
}

// ELK option sets tried per direction: model-order cycle breaking keeps the draft's row order along the flow; ELK's
// greedy cycle breaking is the fallback when that order cannot be drawn cleanly. Network-simplex or Brandes-Köpf
// placement, whichever crosses and bends less.
const VARIANTS = [
  ['MODEL_ORDER', 'NETWORK_SIMPLEX'],
  ['MODEL_ORDER', 'BRANDES_KOEPF'],
  ['GREEDY', 'NETWORK_SIMPLEX'],
  ['GREEDY', 'BRANDES_KOEPF'],
];

export async function render(m, design) {
  useFonts(design);
  let best = null;
  let failure = null;
  // Every direction and option set is painted and judged like the corpus test judges a figure: within the width
  // budget, no faults (text, overlaps, lines through elements), then direction= (a preference, DESIGN.md), then row order, then the
  // fewest crossings, then the fewest bends and the shortest lines. ELK's network-simplex placement throws on some
  // layouts with border ports ("NEdge must have a source and target"); those variants are skipped.
  for (const dir of ['right', 'down']) {
    const p = plan(m, design, dir);
    for (const [cycles, placement] of VARIANTS) {
      let l;
      try {
        l = await layoutNested(p.spec, design, { direction: dir, options: { 'elk.layered.cycleBreaking.strategy': cycles, 'elk.layered.nodePlacement.strategy': placement, 'elk.layered.spacing.nodeNodeBetweenLayers': '36', 'elk.layered.spacing.edgeNodeBetweenLayers': '12' } });
      } catch (e) {
        failure = e;
        continue;
      }
      const out = paint(m, design, p, l);
      const faults = checkGeometry(out.geometry).length + checkEdges(out.svg, out.geometry, { orthogonal: true }).length;
      const c = routeCost(out.routes);
      // the draft's row order beats fewer crossings: a reader expects the initial state first and the flow in row order
      const key = [l.width > MAX_WIDTH ? 1 : 0, faults, m.direction && dir !== m.direction ? 1 : 0, cycles === 'MODEL_ORDER' ? 0 : 1, c.crossings, c.bends + c.length / 150];
      if (!best || less(key, best.key)) best = { key, out };
    }
  }
  if (!best) throw failure;
  return { svg: best.out.svg, geometry: best.out.geometry };
}

function paint(m, design, p, l) {
  const gid = `st-${m.id}`;
  const geo = geometry();
  geo.data.width = l.width;
  geo.data.height = l.height;
  const by = new Map([...m.elements, ...m.notes].map((e) => [e.id, e]));
  const parentOf = (e) => (e.parent && by.has(e.parent) ? e.parent : m.machine ? FRAME : null);
  const depth = (id) => {
    let n = 0;
    for (let x = by.get(id); x?.parent && by.has(x.parent) && n < 50; x = by.get(x.parent)) n++;
    return n;
  };
  const back = [];
  const front = [];
  const labels = [];
  const heads = [];

  // entry / exit points: circles centred on their owner's border
  const centre = {};
  for (const [id, { side, owner }] of Object.entries(p.sides)) {
    const q = l.ports[id];
    const o = l.nodes[owner];
    if (!q || !o) continue;
    const c = [q.x + q.w / 2, q.y + q.h / 2];
    if (side === 'N') c[1] = o.y;
    if (side === 'S') c[1] = o.y + o.h;
    if (side === 'W') c[0] = o.x;
    if (side === 'E') c[0] = o.x + o.w;
    centre[id] = c;
  }

  // regions: stretched to their composite's inner width (stacked) or height (side by side), split by dashed lines
  const seps = new Map();
  for (const [id, x] of p.info) {
    if (x.kind !== 'composite' || !x.regions.length) continue;
    const c = l.nodes[id];
    const pad = p.pads.get(id);
    const rs = x.regions.map((r) => l.nodes[r]).filter(Boolean);
    const stacked = [...rs].sort((a, b) => a.y - b.y).every((b, i, s) => !i || s[i - 1].y + s[i - 1].h <= b.y + 1);
    const top = c.y + x.s.h;
    const out = [];
    if (stacked) {
      rs.sort((a, b) => a.y - b.y);
      for (const b of rs) {
        b.x = c.x + pad.left;
        b.w = c.w - pad.left - pad.right;
      }
      rs.forEach((b, i) => {
        if (!i) return;
        const a = rs[i - 1];
        const y = (a.y + a.h + b.y) / 2;
        a.h = y - a.y;
        b.h += b.y - y;
        b.y = y;
        out.push(`M${r1(c.x)} ${r1(y)} H${r1(c.x + c.w)}`);
      });
    } else {
      rs.sort((a, b) => a.x - b.x);
      for (const b of rs) {
        b.y = c.y + pad.top;
        b.h = c.h - pad.top - pad.bottom;
      }
      rs.forEach((b, i) => {
        if (!i) return;
        const a = rs[i - 1];
        const xx = (a.x + a.w + b.x) / 2;
        a.w = xx - a.x;
        b.w += b.x - xx;
        b.x = xx;
        out.push(`M${r1(xx)} ${r1(top)} V${r1(c.y + c.h)}`);
      });
    }
    seps.set(id, out);
  }

  // containers, outermost first: the stm frame, composite states with their regions
  if (m.machine && l.nodes[FRAME]) {
    const f = l.nodes[FRAME];
    geo.node(FRAME, f.x, f.y, f.w, f.h, null, { area: true });
    back.push(`<g class="st-machine">${paintFrame(geo, FRAME, frameLabel(m), f.x, f.y, f.w, f.h, design, { cls: 'u-frame st-frame' })}</g>`);
  }
  const composites = [...p.info].filter(([, x]) => x.kind === 'composite').sort(([a], [b]) => depth(a) - depth(b));
  for (const [id, x] of composites) {
    const b = l.nodes[id];
    if (!b) continue;
    geo.node(id, b.x, b.y, b.w, b.h, parentOf(by.get(id)));
    // the box and rules sit behind the transitions; the name, behaviours and region names go above them on plates,
    // so a transition entering a substate never runs through the text
    const s = x.s;
    const parts = [`<rect class="box st-comp" x="${r1(b.x)}" y="${r1(b.y)}" width="${r1(b.w)}" height="${r1(b.h)}" rx="12"/>`];
    for (const y of s.comps.length ? [s.headerH, s.h] : [s.h]) parts.push(`<path class="u-rule" d="M${r1(b.x)} ${r1(b.y + y)} H${r1(b.x + b.w)}"/>`);
    for (const d of seps.get(id) || []) parts.push(`<path class="st-sep" d="${d}"/>`);
    back.push(`<g class="n st-composite" data-node="${esc(id)}">${parts.join('')}</g>`);
    const plate = (str, x0, base, role, anchor, cls = '', owner = id) => {
      const w = tw(str, role, design);
      const sz = sizeOf(role, design);
      const left = anchor === 'middle' ? x0 - w / 2 : x0;
      return `<rect class="st-cplate" x="${r1(left - 3)}" y="${r1(base - sz * 0.85)}" width="${r1(w + 6)}" height="${r1(sz * 1.15)}" rx="2"/>${text(geo, str, x0, base, role, design, { anchor, owner, cls })}`;
    };
    const t = [];
    let cy = b.y + s.padY;
    for (const h of s.head) {
      cy += h.h;
      t.push(plate(h.text, b.x + b.w / 2, cy - h.h * 0.28, h.role, 'middle'));
    }
    let ly = b.y + s.headerH + s.padY * 0.75;
    for (const h of s.comps[0] || []) {
      ly += h.h;
      t.push(plate(h.text, b.x + s.padX, ly - h.h * 0.28, h.role, 'start'));
    }
    for (const rid of x.regions) {
      const r = l.nodes[rid];
      if (!r) continue;
      geo.node(rid, r.x, r.y, r.w, r.h, id, { area: true });
      const label = by.get(rid).label;
      if (label) t.push(plate(label, r.x + 10, r.y + 10 + sizeOf('mono', design) * 0.8, 'mono', 'start', 'st-rname', rid));
    }
    heads.push(`<g class="st-ctext">${t.join('')}</g>`);
  }

  // leaf states, pseudostates, notes
  const shapes = {};
  for (const e of m.elements) {
    const b = l.nodes[e.id];
    if (!b || e.kind === 'region' || POINTS.has(e.kind) || p.info.get(e.id)?.kind === 'composite') continue;
    const cx = b.x + b.w / 2;
    const cy = b.y + b.h / 2;
    // the true outline: circles for the round pseudostates, the diamond for a choice, the cross's square
    if (e.kind in ROUND) {
      const r = ROUND[e.kind];
      shapes[e.id] = { c: [cx, cy], r };
      geo.node(e.id, cx - r, cy - r, 2 * r, 2 * r, parentOf(e), { shape: 'circle' });
    } else if (e.kind === 'terminate') {
      shapes[e.id] = { c: [cx, cy], r: 8, square: true };
      geo.node(e.id, cx - 8, cy - 8, 16, 16, parentOf(e));
    } else geo.node(e.id, b.x, b.y, b.w, b.h, parentOf(e), { shape: e.kind === 'choice' ? 'diamond' : 'rect' });
    let g = '';
    if (e.kind === 'state') {
      const x = p.info.get(e.id);
      const s = x.s.comps.length ? x.s : { ...x.s, padY: (b.h - (x.kind === 'sub' ? 14 : 0) - x.s.head[0].h) / 2 };
      g = paintCompartments(geo, e.id, s, b.x, b.y, design, { cls: 'box st-state', w: b.w, h: b.h, rx: 10 });
      if (x.kind === 'sub') {
        // the submachine icon (UML 2.5.1 §14.2.4.4): two small states joined by a line, bottom right
        const ix = b.x + b.w - 30;
        const iy = b.y + b.h - 12;
        g += `<g class="st-icon"><rect x="${r1(ix)}" y="${r1(iy - 3)}" width="8" height="6" rx="2.5"/><rect x="${r1(ix + 14)}" y="${r1(iy - 3)}" width="8" height="6" rx="2.5"/><path d="M${r1(ix + 8)} ${r1(iy)} H${r1(ix + 14)}"/></g>`;
      }
    } else if (e.kind === 'initial') g = circle('u-dot st-initial', cx, cy, 8);
    else if (e.kind === 'final') g = circle('box st-final', cx, cy, 11) + circle('u-dot', cx, cy, 6.5);
    else if (e.kind === 'terminate') g = cross('st-x', cx, cy, 8);
    else if (e.kind === 'junction') g = circle('u-dot st-junction', cx, cy, 6);
    else if (e.kind === 'choice') {
      shapes[e.id] = { c: [cx, cy], r: b.w / 2, diamond: true };
      g = `<path class="box st-choice" d="M${r1(cx)} ${r1(b.y)} L${r1(b.x + b.w)} ${r1(cy)} L${r1(cx)} ${r1(b.y + b.h)} L${r1(b.x)} ${r1(cy)} Z"/>`;
    } else if (e.kind === 'history' || e.kind === 'deep-history') g = circle('box st-history', cx, cy, 13) + text(geo, e.kind === 'history' ? 'H' : 'H*', cx, cy + sizeOf('name', design) * 0.36, 'name', design, { anchor: 'middle', owner: e.id });
    else if (e.kind === 'fork' || e.kind === 'join') g = `<rect class="st-bar" x="${r1(b.x)}" y="${r1(b.y)}" width="${r1(b.w)}" height="${r1(b.h)}" rx="1.5"/>`;
    front.push(`<g class="n st-${e.kind}" data-node="${esc(e.id)}">${g}</g>`);
  }
  for (const n of m.notes) {
    const b = l.nodes[n.id];
    if (!b) continue;
    const { s, parent } = p.notes.get(n.id);
    geo.node(n.id, b.x, b.y, b.w, b.h, parent ?? null);
    front.push(`<g class="st-note">${paintNote(geo, n.id, s, b.x, b.y, design)}</g>`);
  }
  for (const [id, c] of Object.entries(centre)) {
    const e = by.get(id);
    shapes[id] = { c, r: PT / 2 };
    geo.node(id, c[0] - PT / 2, c[1] - PT / 2, PT, PT, p.sides[id].owner, { shape: 'circle' });
    front.push(`<g class="n st-${e.kind}" data-node="${esc(id)}">${circle('box st-point', c[0], c[1], PT / 2)}${e.kind === 'exit-point' ? cross('st-px', c[0], c[1], 3.4) : ''}</g>`);
  }

  // transitions and note anchors
  const edges = [];
  const routes = [];
  const ends = (pts, from, to) => {
    if (shapes[from]) clip(pts, false, shapes[from]);
    if (shapes[to]) clip(pts, true, shapes[to]);
  };
  m.transitions.forEach((t, i) => {
    const le = l.edges[`t${i}`];
    if (!le?.points.length) return;
    const pts = orthogonal(le.points.map((q) => [...q]));
    ends(pts, t.from, t.to);
    const data = `data-from="${esc(t.from)}" data-to="${esc(t.to)}"`;
    routes.push(pts);
    edges.push(`<path class="edge" ${data} d="${path(pts, design.diagram['edge-radius'])}"${markerEnd(gid, 'open')}/>`);
    for (const lab of le.labels) labels.push(paintLabel(geo, lab, design).replace('<g class="u-elabel">', `<g class="u-elabel" ${data}>`));
  });
  // note anchors: ELK placed the note beside its element; the anchor is a straight dashed line between their rims
  for (const n of m.notes) {
    const a = l.nodes[n.id];
    const tb = l.nodes[n.on] ?? (centre[n.on] && { x: centre[n.on][0] - PT / 2, y: centre[n.on][1] - PT / 2, w: PT, h: PT });
    if (!a || !tb) continue;
    const ca = [a.x + a.w / 2, a.y + a.h / 2];
    const cb = [tb.x + tb.w / 2, tb.y + tb.h / 2];
    const rim = (c, bx, toward) => {
      const d = [toward[0] - c[0], toward[1] - c[1]];
      const k = Math.min(Math.abs(d[0]) > 0.01 ? bx.w / 2 / Math.abs(d[0]) : Infinity, Math.abs(d[1]) > 0.01 ? bx.h / 2 / Math.abs(d[1]) : Infinity);
      return [c[0] + d[0] * k, c[1] + d[1] * k];
    };
    const [p, q] = [rim(ca, a, cb), rim(cb, tb, ca)];
    edges.push(`<path class="u-anchor" d="M${r1(p[0])} ${r1(p[1])} L${r1(q[0])} ${r1(q[1])}"/>`);
  }

  // entry / exit point names: outside the border, on a plate, on the first side free of text and glyphs
  for (const [id, c] of Object.entries(centre)) {
    const label = by.get(id).label;
    if (!label) continue;
    const w = tw(label, 'body', design);
    const s = sizeOf('body', design);
    const h = s * 1.05;
    const side = p.sides[id].side;
    const gap = PT / 2 + 4;
    const spots = (side === 'N' || side === 'S' ? [[c[0] + gap, side === 'N' ? c[1] - gap - h : c[1] + gap], [c[0] - gap - w, side === 'N' ? c[1] - gap - h : c[1] + gap]] : [[side === 'W' ? c[0] - gap - w : c[0] + gap, c[1] - gap - h], [side === 'W' ? c[0] - gap - w : c[0] + gap, c[1] + gap]]).concat([[c[0] - w / 2, c[1] - gap - h], [c[0] - w / 2, c[1] + gap]]);
    const leaves = geo.data.nodes.filter((n) => !geo.data.nodes.some((k) => k.parent === n.id));
    const hit = (x, y) => [...geo.data.texts, ...leaves].some((t) => x < t.x + t.w + 2 && t.x < x + w + 2 && y < t.y + t.h + 2 && t.y < y + h + 2);
    const [x, y] = spots.find(([x, y]) => !hit(x, y)) ?? spots[0];
    labels.push(`<g class="u-elabel st-plabel" data-from="${esc(id)}" data-to="${esc(id)}"><rect class="u-plate" x="${r1(x - 2)}" y="${r1(y - 1)}" width="${r1(w + 4)}" height="${r1(h + 2)}" rx="2"/>${text(geo, label, x, y + s * 0.8, 'body', design)}</g>`);
  }

  const states = m.elements.filter((e) => e.kind === 'state').length;
  const svg = svgRoot({
    gid,
    type: 'states',
    width: l.width,
    height: l.height,
    title: m.title,
    desc: `UML state machine diagram${m.machine ? ` of ${m.machine}` : ''}: ${states} state${states === 1 ? '' : 's'} and ${m.transitions.length} transition${m.transitions.length === 1 ? '' : 's'}.`,
    body: `${back.join('')}${edges.join('')}${heads.join('')}${front.join('')}${labels.join('')}`,
  });
  return { svg, geometry: geo.data, routes };
}
