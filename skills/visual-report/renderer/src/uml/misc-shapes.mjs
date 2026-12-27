// Helpers shared by the use case, communication and timing plugins: word wrap by measured width, the stick-figure
// actor, line clipping against node outlines, polyline simplification around obstacles, a label placer that keeps
// labels off nodes, texts and lines, and the size budget check.
import { tw, r1, ID } from './common.mjs';

/** Greedy word wrap of `str` in `role` to at most `max` px per line (a single long word keeps its own line). */
export function wrap(str, role, design, max) {
  const out = [];
  for (const word of String(str).split(/\s+/).filter(Boolean)) {
    const last = out.at(-1);
    if (last !== undefined && tw(`${last} ${word}`, role, design) <= max) out[out.length - 1] = `${last} ${word}`;
    else out.push(word);
  }
  return out.length ? out : [''];
}

// ---- the stick figure (UML 2.5.1 §18.1.4, Fig. 18.2): head, body, arms, legs; FIG_W x FIG_H
export const FIG_W = 30;
export const FIG_H = 46;
/** A stick figure with its top-left corner at (x, y). */
export function stick(x, y) {
  const c = x + FIG_W / 2;
  return `<g class="u-stick"><circle cx="${r1(c)}" cy="${r1(y + 8)}" r="7.5"/><path d="M${r1(c)} ${r1(y + 15.5)} V${r1(y + 31)} M${r1(x + 2)} ${r1(y + 21)} H${r1(x + FIG_W - 2)} M${r1(x + 3)} ${r1(y + FIG_H)} L${r1(c)} ${r1(y + 31)} L${r1(x + FIG_W - 3)} ${r1(y + FIG_H)}"/></g>`;
}

// ---- outlines: every node is a rect or an ellipse; ends of lines stop on the outline

/** Where the ray from the outline's centre toward `p` leaves the outline. o: {x, y, w, h, ellipse?} */
export function clip(o, p) {
  const cx = o.x + o.w / 2;
  const cy = o.y + o.h / 2;
  const dx = p[0] - cx;
  const dy = p[1] - cy;
  if (!dx && !dy) return [cx, cy];
  let k;
  if (o.ellipse) k = 1 / Math.hypot(dx / (o.w / 2), dy / (o.h / 2));
  else k = Math.min(dx ? o.w / 2 / Math.abs(dx) : Infinity, dy ? o.h / 2 / Math.abs(dy) : Infinity);
  return [cx + dx * k, cy + dy * k];
}
export const centre = (o) => [o.x + o.w / 2, o.y + o.h / 2];

/** Whether segment a-b crosses rect r (Liang-Barsky). */
export function segHitsRect(a, b, r) {
  let t0 = 0;
  let t1 = 1;
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  for (const [p, q] of [
    [-dx, a[0] - r.x],
    [dx, r.x + r.w - a[0]],
    [-dy, a[1] - r.y],
    [dy, r.y + r.h - a[1]],
  ]) {
    if (p === 0) {
      if (q < 0) return false;
    } else {
      const t = q / p;
      if (p < 0) t0 = Math.max(t0, t);
      else t1 = Math.min(t1, t);
      if (t0 > t1) return false;
    }
  }
  return true;
}
export const inflate = (r, d) => ({ x: r.x - d, y: r.y - d, w: r.w + 2 * d, h: r.h + 2 * d });
export const rectsHit = (a, b, gap = 0) => a.x < b.x + b.w + gap && b.x < a.x + a.w + gap && a.y < b.y + b.h + gap && b.y < a.y + a.h + gap;

/** Drop bends whose shortcut crosses none of `blocks` (rects): the line runs as straight as the layout allows. */
export function simplify(points, blocks) {
  const p = [...points];
  for (let i = 1; i < p.length - 1; ) {
    if (!blocks.some((b) => segHitsRect(p[i - 1], p[i + 1], b))) p.splice(i, 1);
    else i++;
  }
  return p;
}

/** A point at `d` px along a polyline (negative d counts from the end), with the unit direction there. */
export function along(points, d) {
  const pts = d < 0 ? [...points].reverse() : points;
  let left = Math.abs(d);
  for (let i = 1; i < pts.length; i++) {
    const [a, b] = [pts[i - 1], pts[i]];
    const L = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (left <= L || i === pts.length - 1) {
      const t = L ? Math.min(1, left / L) : 0;
      const u = L ? [(b[0] - a[0]) / L, (b[1] - a[1]) / L] : [1, 0];
      return { p: [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t], u: d < 0 ? [-u[0], -u[1]] : u };
    }
    left -= L;
  }
  return { p: pts[0], u: [1, 0] };
}
/** Distance along a polyline to the point on it nearest `q`. */
export function closest(points, q) {
  let best = Infinity;
  let at = 0;
  let run = 0;
  for (const [a, b] of segments(points)) {
    const d = [b[0] - a[0], b[1] - a[1]];
    const L = Math.hypot(...d);
    const t = L ? Math.max(0, Math.min(1, ((q[0] - a[0]) * d[0] + (q[1] - a[1]) * d[1]) / (L * L))) : 0;
    const dist = Math.hypot(a[0] + d[0] * t - q[0], a[1] + d[1] * t - q[1]);
    if (dist < best) [best, at] = [dist, run + t * L];
    run += L;
  }
  return at;
}
export const length = (points) => points.slice(1).reduce((n, b, i) => n + Math.hypot(b[0] - points[i][0], b[1] - points[i][1]), 0);

/**
 * A w x h label beside a polyline: tries positions along it (`at`: fractions of its length, or px from the start when
 * >= 1 and from the end when <= -1) on both sides, and keeps the first that touches no rect in `rects`, no segment in `segs` and no point of its own line.
 * Returns {x, y, w, h, p, u, n} (p: the point on the line it sits beside, u: the line's direction, n: unit normal
 * toward the label) or null. `bounds` ({x, y, w, h}) keeps it on the canvas; `ok(candidate)` can veto a spot.
 */
export function placeBeside(points, w, h, { rects = [], segs = [], at = [0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8], gap = 4, sides = [1, -1], bounds = null, ok = null } = {}) {
  const L = length(points);
  for (const f of at) {
    const { p, u } = along(points, f >= 1 || f <= -1 ? f : f * L);
    const n = [-u[1], u[0]];
    for (const s of sides) {
      // distance from the line to the rect centre so the rect just clears the line
      const off = (Math.abs(n[0]) * w) / 2 + (Math.abs(n[1]) * h) / 2 + gap;
      const c = [p[0] + n[0] * off * s, p[1] + n[1] * off * s];
      const r = { x: c[0] - w / 2, y: c[1] - h / 2, w, h };
      if (bounds && (r.x < bounds.x || r.y < bounds.y || r.x + r.w > bounds.x + bounds.w || r.y + r.h > bounds.y + bounds.h)) continue;
      if (rects.some((q) => rectsHit(r, q, 2))) continue;
      if (segs.some(([a, b]) => segHitsRect(a, b, inflate(r, 2)))) continue;
      if (points.slice(1).some((b, i) => segHitsRect(points[i], b, inflate(r, 1)))) continue;
      const out = { ...r, p, u, n: [n[0] * s, n[1] * s] };
      if (ok && !ok(out)) continue;
      return out;
    }
  }
  return null;
}
/** Shortest distance between rect r and segment a-b (0 when they touch), sampled along the segment. */
export function rectSegDist(r, a, b) {
  const L = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const n = Math.max(1, Math.ceil(L / 4));
  let best = Infinity;
  for (let i = 0; i <= n; i++) {
    const x = a[0] + ((b[0] - a[0]) * i) / n;
    const y = a[1] + ((b[1] - a[1]) * i) / n;
    best = Math.min(best, Math.hypot(Math.max(r.x - x, 0, x - r.x - r.w), Math.max(r.y - y, 0, y - r.y - r.h)));
  }
  return best;
}
export const segments = (points) => points.slice(1).map((b, i) => [points[i], b]);

// ---- checks shared by the three plugins

/** A `<keyword> <id>` cell's id. */
export const idOf = (cell, kw) => cell.slice(kw.length).trim();

/** Id problems: invalid or duplicate. items: [{id, line}] */
export function idIssues(items, what = 'element') {
  const out = [];
  const seen = new Set();
  for (const x of items) {
    if (!ID.pattern.test(x.id)) out.push({ line: x.line, severity: 'error', message: `${what} id "${x.id}" is not valid`, fix: `write ${ID.hint}` });
    else if (seen.has(x.id)) out.push({ line: x.line, severity: 'error', message: `duplicate id "${x.id}"`, fix: 'give each element its own id' });
    seen.add(x.id);
  }
  return out;
}

/** Size budget: nodes and relations against design.budgets (soft = warning, hard = error). */
export function budgetIssues(nodes, edges, design) {
  const B = design.budgets;
  if (nodes > B['hard-nodes'] || edges > B['hard-edges'])
    return [{ severity: 'error', message: `${nodes} elements / ${edges} relations is over the hard budget (${B['hard-nodes']} / ${B['hard-edges']})`, fix: 'split the diagram into two views' }];
  if (nodes > B['soft-nodes'] || edges > B['soft-edges'])
    return [{ severity: 'warning', message: `${nodes} elements / ${edges} relations is over the soft budget (${B['soft-nodes']} / ${B['soft-edges']})`, fix: 'consider splitting the diagram' }];
  return [];
}

/** Long labels: a warning per text over design.budgets['label-chars']. items: [{text, line, what}] */
export function labelIssues(items, design) {
  const max = design.budgets['label-chars'];
  return items.filter((x) => x.text && x.text.length > max).map((x) => ({ line: x.line, severity: 'warning', message: `${x.what} "${x.text.slice(0, 20)}…" is over ${max} characters`, fix: 'shorten it; put detail in the prose' }));
}

/**
 * How far a painted record reaches past the canvas (with `pad` px to spare): {dx, dy} to shift the layout right and
 * down, and the canvas size that then holds everything. Plugins repaint the shifted layout rather than wrapping the
 * body in a transform, so the SVG coordinates and the geometry record stay the same numbers.
 */
export function overhang(geo, width, height, pad = 12) {
  const all = [...geo.data.nodes, ...geo.data.texts];
  const dx = Math.max(0, pad - Math.min(pad, ...all.map((r) => r.x)));
  const dy = Math.max(0, pad - Math.min(pad, ...all.map((r) => r.y)));
  const W = Math.max(width + dx, ...all.map((r) => r.x + dx + r.w + pad));
  const H = Math.max(height + dy, ...all.map((r) => r.y + dy + r.h + pad));
  return { dx, dy, width: Math.ceil(W), height: Math.ceil(H) };
}
/** A layoutNested result moved by (dx, dy), its canvas grown to `width` x `height`. */
export function shiftLayout(L, dx, dy, width = L.width + dx, height = L.height + dy) {
  const mv = (r) => ({ ...r, x: r.x + dx, y: r.y + dy });
  return {
    ...L,
    width,
    height,
    nodes: Object.fromEntries(Object.entries(L.nodes).map(([k, r]) => [k, mv(r)])),
    ports: Object.fromEntries(Object.entries(L.ports || {}).map(([k, r]) => [k, mv(r)])),
    edges: Object.fromEntries(Object.entries(L.edges).map(([k, e]) => [k, { ...e, points: e.points.map(([x, y]) => [x + dx, y + dy]), labels: e.labels.map(mv) }])),
  };
}
/** Paint a layout, and once more shifted when something reached past the canvas; sets the record's size. */
export function paintFitted(L, paint) {
  let out = paint(L);
  for (let k = 0; k < 3; k++) {
    const f = overhang(out.geo, L.width, L.height);
    if (!f.dx && !f.dy) {
      out.geo.data.width = f.width;
      out.geo.data.height = f.height;
      return { ...out, width: f.width, height: f.height };
    }
    L = shiftLayout(L, f.dx, f.dy, f.width, f.height);
    out = paint(L);
  }
  const f = overhang(out.geo, L.width, L.height);
  out.geo.data.width = f.width;
  out.geo.data.height = f.height;
  return { ...out, width: f.width, height: f.height };
}

// ---- the stick-figure actor as the geometry record sees it: the whole box (figure and name) holds two parts, the
// figure (what lines end on, recorded under the actor's own id) and the name below it

/** The figure and name rects of a stick actor laid out in box b (figure centred at the top). */
export function actorParts(b) {
  return { fig: { x: b.x + b.w / 2 - FIG_W / 2, y: b.y, w: FIG_W, h: FIG_H }, name: { x: b.x, y: b.y + FIG_H + 4, w: b.w, h: b.h - FIG_H - 4 } };
}
/** Record a stick actor: `${id}:actor` (whole box) holding `id` (the figure) and `${id}:name`; returns the name's id. */
export function recordActor(geo, id, b, parent = null) {
  const { fig, name } = actorParts(b);
  geo.node(`${id}:actor`, b.x, b.y, b.w, b.h, parent);
  geo.node(id, fig.x, fig.y, fig.w, fig.h, `${id}:actor`);
  geo.node(`${id}:name`, name.x, name.y, name.w, name.h, `${id}:actor`);
  return `${id}:name`;
}
/**
 * The outline a line toward point `p` ends on: the figure, unless the line would then cross the name (it comes from
 * below or steeply from the side), when it ends on the whole box instead.
 */
export function actorOutline(b, p) {
  const { fig, name } = actorParts(b);
  const f = inflate(fig, 4);
  const end = clip(f, p);
  return segHitsRect(end, p, inflate(name, 1)) ? inflate(b, 3) : f;
}
