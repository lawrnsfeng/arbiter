// Layout readability metrics shared by run.mjs.
/** Drop duplicate and collinear points (any direction), so bends count real turns only. */
export function simplify(points) {
  const p = [];
  for (const pt of points) {
    const last = p.at(-1);
    if (!last || Math.hypot(pt[0] - last[0], pt[1] - last[1]) >= 1.5) p.push(pt);
  }
  for (let i = 1; i < p.length - 1; i++) {
    const [a, b, c] = [p[i - 1], p[i], p[i + 1]];
    const cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]);
    if (Math.abs(cross) / Math.hypot(c[0] - a[0], c[1] - a[1]) < 1.5) p.splice(i--, 1);
  }
  return p;
}

const orient = (a, b, c) => Math.sign((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]));
// Proper crossing only: touching at an endpoint or collinear overlap does not count.
const crosses = ([a, b], [c, d]) => orient(a, b, c) * orient(a, b, d) < 0 && orient(c, d, a) * orient(c, d, b) < 0;

export function metrics(layout, g) {
  const polys = Object.values(layout.edges).map((e) => simplify(e.points));
  const segs = polys.map((p) => p.slice(1).map((q, i) => [p[i], q]));
  let crossings = 0;
  for (let i = 0; i < segs.length; i++)
    for (let j = i + 1; j < segs.length; j++)
      for (const s of segs[i]) for (const t of segs[j]) if (crosses(s, t)) crossings++;
  const bends = polys.reduce((n, p) => n + Math.max(0, p.length - 2), 0);
  // A segment that is neither horizontal nor vertical needs ≥1 more bend to become orthogonal (house style).
  const diagonals = segs.flat().filter(([a, b]) => Math.abs(a[0] - b[0]) > 1.5 && Math.abs(a[1] - b[1]) > 1.5).length;
  // Not in the decision rule: label boxes that hit a node or another label, and edges drawn through a third node.
  const hit = (a, b, m = 1) => a.x + m < b.x + b.w && b.x + m < a.x + a.w && a.y + m < b.y + b.h && b.y + m < a.y + a.h;
  const nodes = Object.entries(layout.nodes);
  const labels = Object.values(layout.edges).map((e) => e.label).filter(Boolean);
  let labelOverlaps = 0;
  labels.forEach((l, i) => {
    labelOverlaps += nodes.filter(([, b]) => hit(l, b)).length + labels.slice(i + 1).filter((o) => hit(l, o)).length;
  });
  let edgeThroughNode = 0;
  (g?.edges || []).forEach((e, i) => {
    const pts = simplify(layout.edges[`e${i}`].points);
    for (const [id, b] of nodes) {
      if (id === e.from || id === e.to) continue;
      const inner = { x: b.x + 2, y: b.y + 2, w: b.w - 4, h: b.h - 4 };
      if (pts.slice(1).some((q, k) => segHitsBox(pts[k], q, inner))) edgeThroughNode++;
    }
  });
  // Edges with no node in common that run on the same track for a stretch read as one edge.
  let sharedTrackPx = 0;
  const es = (g?.edges || []).map((e, i) => ({ e, segs: segs[Object.keys(layout.edges).indexOf(`e${i}`)] }));
  for (let i = 0; i < es.length; i++)
    for (let j = i + 1; j < es.length; j++) {
      const [a, b] = [es[i].e, es[j].e];
      if ([a.from, a.to].some((n) => n === b.from || n === b.to)) continue;
      for (const s of es[i].segs) for (const t of es[j].segs) sharedTrackPx += overlapLen(s, t);
    }
  const { width, height } = layout;
  return { crossings, bends, diagonals, orthoBends: bends + diagonals, score: crossings + bends, orthoScore: crossings + bends + diagonals, labelOverlaps, edgeThroughNode, sharedTrackPx: Math.round(sharedTrackPx), width, height, area: width * height, aspect: +(width / height).toFixed(2), fits1000: width <= 1000 };
}

/** Length over which two segments lie on one line (within 1.5 px). */
function overlapLen([a, b], [c, d]) {
  const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
  if (len < 1) return 0;
  const dist = (p) => Math.abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / len;
  if (dist(c) > 1.5 || dist(d) > 1.5) return 0;
  const t = (p) => ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / len;
  const lo = Math.max(0, Math.min(t(c), t(d)));
  const hi = Math.min(len, Math.max(t(c), t(d)));
  return Math.max(0, hi - lo);
}

/** Segment–rectangle intersection by sampling (segments here are short; 2 px steps are exact enough). */
function segHitsBox(a, b, r) {
  const n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 2));
  for (let k = 0; k <= n; k++) {
    const x = a[0] + ((b[0] - a[0]) * k) / n;
    const y = a[1] + ((b[1] - a[1]) * k) / n;
    if (x > r.x && x < r.x + r.w && y > r.y && y < r.y + r.h) return true;
  }
  return false;
}

// Self-check: an X of two edges is one crossing; an L-shaped edge with a collinear midpoint is one bend.
{
  const m = metrics({ width: 1, height: 1, nodes: {}, edges: { a: { points: [[0, 0], [10, 10]] }, b: { points: [[0, 10], [10, 0]] }, c: { points: [[20, 0], [20, 5], [20, 10], [30, 10]] } } });
  if (m.crossings !== 1 || m.bends !== 1) throw new Error(`metrics self-check failed: ${JSON.stringify(m)}`);
}
