// Activity node shapes (UML 2.5.1 ch. 15-16, Annex B tables B.6-B.7): sizes from the real fonts, painters, edge
// painting with the interrupting-edge zigzag, and label placement on canvas plates. Shared by @activity and @overview.
import { esc, guil, lineH, path, r1, sizeOf, svgRoot, text, tw, markerEnd } from './common.mjs';

/** Greedy word wrap at maxW px in one role. */
export function wrap(str, role, maxW, design) {
  const out = [];
  let cur = '';
  for (const w of String(str).split(/\s+/).filter(Boolean)) {
    const next = cur ? `${cur} ${w}` : w;
    if (cur && tw(next, role, design) > maxW) {
      out.push(cur);
      cur = w;
    } else cur = next;
  }
  if (cur) out.push(cur);
  return out.length ? out : [''];
}

/** "Order [paid] {ordering=FIFO}" → { name: 'Order', state: '[paid]', constraint: '{ordering=FIFO}' } */
export function splitObject(label) {
  const state = /\[[^\]]*\]/.exec(label)?.[0];
  const constraint = /\{[^}]*\}/.exec(label)?.[0];
  const name = label.replace(/\[[^\]]*\]/, '').replace(/\{[^}]*\}/, '').trim();
  return { name, state, constraint };
}

/** "[ok] {weight=5} items" → plate lines: guard in body, constraint in mono, name in body. */
export function edgeLines(label) {
  if (!label) return [];
  const { name, state, constraint } = splitObject(label);
  return [state && { text: state, role: 'body' }, name && { text: name, role: 'body' }, constraint && { text: constraint, role: 'mono' }].filter(Boolean);
}
export const linesSize = (lines, design) => ({ w: Math.ceil(Math.max(...lines.map((l) => tw(l.text, l.role, design))) + 10), h: lines.reduce((s, l) => s + lineH(l.role, design), 0) + 4 });

export const PIN = 10;
export const EXP = { w: 44, h: 12 };
const BAR = 7;
const ACTIONS = new Set(['action', 'call', 'send', 'accept']);
export const isAction = (k) => ACTIONS.has(k);

/**
 * Real size of one node and its attach body. n: { kind, label, pins?: {in, out} }. mode: 'down' | 'right'.
 * Returns { w, h, shape, body?: {x, y, w, h} (attach body inside the box), lines? }.
 */
export function sizeNode(n, design, mode) {
  const L = (role) => lineH(role, design);
  const k = n.kind;
  if (ACTIONS.has(k)) {
    const lines = wrap(n.label, 'name', mode === 'down' ? 190 : 120, design);
    const extra = k === 'call' ? 20 : k === 'send' || k === 'accept' ? 16 : 0;
    const pins = Math.max(n.pins?.in ?? 0, n.pins?.out ?? 0);
    const w = Math.max(100, Math.ceil(Math.max(...lines.map((l) => tw(l, 'name', design))) + 32 + extra), pins * 34 + 12);
    const h = Math.max(42, lines.length * L('name') + 22);
    return { w, h, shape: 'box', lines };
  }
  if (k === 'object' || k === 'datastore' || k === 'buffer' || k === 'param') {
    const o = splitObject(n.label);
    const lines = [
      k === 'datastore' && { text: guil('datastore'), role: 'mono' },
      k === 'buffer' && { text: guil('centralBuffer'), role: 'mono' },
      ...wrap(o.name, 'name', 180, design).map((t) => ({ text: t, role: 'name' })),
      o.state && { text: o.state, role: 'body' },
      o.constraint && { text: o.constraint, role: 'mono' },
    ].filter(Boolean);
    const w = Math.max(k === 'param' ? 72 : 96, Math.ceil(Math.max(...lines.map((l) => tw(l.text, l.role, design))) + 28));
    return { w, h: lines.reduce((s, l) => s + L(l.role), 0) + 18, shape: 'box', lines };
  }
  if (k === 'initial') return { w: 22, h: 22, shape: 'point' };
  if (k === 'final') return { w: 26, h: 26, shape: 'point' };
  if (k === 'flowfinal') return { w: 24, h: 24, shape: 'point' };
  if (k === 'decision' || k === 'merge') return { w: 34, h: 34, shape: 'diamond' };
  if (k === 'fork' || k === 'join') return mode === 'down' ? { w: 80, h: BAR, shape: 'bar' } : { w: BAR, h: 80, shape: 'bar' };
  if (k === 'connector') {
    const d = Math.max(28, Math.ceil(tw(n.label, 'name', design) + 14));
    return { w: d, h: d, shape: 'point' };
  }
  if (k === 'time') {
    const lines = n.label ? wrap(n.label, 'body', mode === 'down' ? 100 : 150, design) : [];
    const lw = lines.length ? Math.ceil(Math.max(...lines.map((l) => tw(l, 'body', design)))) : 0;
    const lh = lines.length * L('body');
    if (mode === 'down') return { w: 18 + (lw ? lw + 8 : 0), h: Math.max(26, lh), shape: 'point', body: { x: 0, y: (Math.max(26, lh) - 26) / 2, w: 18, h: 26 }, lines };
    const w = Math.max(18, lw);
    return { w, h: 26 + (lh ? lh + 4 : 0), shape: 'point', body: { x: (w - 18) / 2, y: 0, w: 18, h: 26 }, lines };
  }
  if (k === 'ref') {
    const tab = Math.ceil(tw('ref', 'tag', design) + 18);
    const lines = wrap(n.label, 'name', 200, design);
    const w = Math.max(tab + 40, Math.ceil(Math.max(...lines.map((l) => tw(l, 'name', design))) + 40));
    return { w, h: L('tag') + 6 + lines.length * L('name') + 18, shape: 'box', lines, tab };
  }
  throw new Error(`no size for ${k}`);
}

/** One node's markup at its real box; records texts in geo owned by the node id. */
export function paintNode(geo, n, b, design) {
  const { x, y, w, h } = b;
  const id = n.id;
  const cxm = x + w / 2;
  const cym = y + h / 2;
  const L = (role) => lineH(role, design);
  const centred = (lines, role, top) => {
    let ly = top;
    return lines
      .map((l) => {
        const t = typeof l === 'string' ? { text: l, role } : l;
        ly += L(t.role);
        return text(geo, t.text, cxm, ly - L(t.role) * 0.28, t.role, design, { anchor: 'middle', owner: id });
      })
      .join('');
  };
  const k = n.kind;
  let s = '';
  if (k === 'action' || k === 'call') {
    s = `<rect class="box a-action" x="${r1(x)}" y="${r1(y)}" width="${r1(w)}" height="${r1(h)}" rx="12"/>`;
    const tx = k === 'call' ? -8 : 0;
    const ty = y + (h - n.lines.length * L('name')) / 2;
    let ly = ty;
    for (const l of n.lines) {
      ly += L('name');
      s += text(geo, l, cxm + tx, ly - L('name') * 0.28, 'name', design, { anchor: 'middle', owner: id });
    }
    // call behavior action: the rake (a small trident) bottom right, UML 2.5.1 Fig. 16.11
    if (k === 'call') {
      const rx = x + w - 18;
      const ry = y + h - 20;
      s += `<path class="a-rake" d="M${r1(rx + 5)} ${r1(ry)} V${r1(ry + 12)} M${r1(rx)} ${r1(ry + 12)} V${r1(ry + 6)} H${r1(rx + 10)} V${r1(ry + 12)}"/>`;
    }
  } else if (k === 'send') {
    const p = 16;
    s = `<path class="box a-action" d="M${r1(x)} ${r1(y)} H${r1(x + w - p)} L${r1(x + w)} ${r1(cym)} L${r1(x + w - p)} ${r1(y + h)} H${r1(x)} Z"/>`;
    s += centredAt(geo, n.lines, 'name', x + (w - p) / 2, y + (h - n.lines.length * L('name')) / 2, id, design);
  } else if (k === 'accept') {
    const p = 16;
    s = `<path class="box a-action" d="M${r1(x)} ${r1(y)} H${r1(x + w)} V${r1(y + h)} H${r1(x)} L${r1(x + p)} ${r1(cym)} Z"/>`;
    s += centredAt(geo, n.lines, 'name', x + (w + p) / 2, y + (h - n.lines.length * L('name')) / 2, id, design);
  } else if (k === 'object' || k === 'datastore' || k === 'buffer' || k === 'param') {
    s = `<rect class="box a-object" x="${r1(x)}" y="${r1(y)}" width="${r1(w)}" height="${r1(h)}" rx="2"/>`;
    s += centred(n.lines, null, y + 9);
  } else if (k === 'initial') s = `<circle class="box a-solid" cx="${r1(cxm)}" cy="${r1(cym)}" r="${r1(w / 2 - 1)}"/>`;
  else if (k === 'final') s = `<circle class="box a-ring" cx="${r1(cxm)}" cy="${r1(cym)}" r="${r1(w / 2 - 1)}"/><circle class="a-solid" cx="${r1(cxm)}" cy="${r1(cym)}" r="${r1(w / 2 - 6.5)}"/>`;
  else if (k === 'flowfinal') {
    const d = (w / 2 - 1) * Math.SQRT1_2;
    s = `<circle class="box a-ring" cx="${r1(cxm)}" cy="${r1(cym)}" r="${r1(w / 2 - 1)}"/><path class="a-x" d="M${r1(cxm - d)} ${r1(cym - d)} L${r1(cxm + d)} ${r1(cym + d)} M${r1(cxm + d)} ${r1(cym - d)} L${r1(cxm - d)} ${r1(cym + d)}"/>`;
  } else if (k === 'decision' || k === 'merge') s = `<path class="box a-diamond" d="M${r1(cxm)} ${r1(y)} L${r1(x + w)} ${r1(cym)} L${r1(cxm)} ${r1(y + h)} L${r1(x)} ${r1(cym)} Z"/>`;
  else if (k === 'fork' || k === 'join') s = `<rect class="box a-bar" x="${r1(x)}" y="${r1(y)}" width="${r1(w)}" height="${r1(h)}" rx="1.5"/>`;
  else if (k === 'connector') s = `<circle class="box a-connector" cx="${r1(cxm)}" cy="${r1(cym)}" r="${r1(w / 2)}"/>${text(geo, n.label, cxm, cym + sizeOf('name', design) * 0.35, 'name', design, { anchor: 'middle', owner: id })}`;
  else if (k === 'time') {
    const bx = x + n.body.x;
    const by = y + n.body.y;
    s = `<path class="box a-hourglass" d="M${r1(bx)} ${r1(by)} H${r1(bx + 18)} L${r1(bx)} ${r1(by + 26)} H${r1(bx + 18)} Z"/>`;
    if (n.lines.length) {
      const below = n.body.y === 0 && n.body.x >= 0 && h > 26;
      let ly = below ? y + 30 : y + (h - n.lines.length * L('body')) / 2;
      for (const l of n.lines) {
        ly += L('body');
        s += below ? text(geo, l, cxm, ly - L('body') * 0.28, 'body', design, { anchor: 'middle', owner: n.labelOwner ?? id }) : text(geo, l, bx + 26, ly - L('body') * 0.28, 'body', design, { owner: n.labelOwner ?? id });
      }
    }
  } else if (k === 'ref') {
    const th = L('tag') + 6;
    s = `<rect class="box a-frame" x="${r1(x)}" y="${r1(y)}" width="${r1(w)}" height="${r1(h)}" rx="2"/><path class="u-tab" d="M${r1(x)} ${r1(y)} H${r1(x + n.tab)} V${r1(y + th - 5)} L${r1(x + n.tab - 5)} ${r1(y + th)} H${r1(x)} Z"/>${text(geo, 'ref', x + 7, y + th - 6, 'tag', design, { owner: id })}`;
    s += centred(n.lines, 'name', y + th + (h - th - n.lines.length * L('name')) / 2 - 1);
  }
  return s;
}

function centredAt(geo, lines, role, cx, top, id, design) {
  let ly = top;
  return lines
    .map((l) => {
      ly += lineH(role, design);
      return text(geo, l, cx, ly - lineH(role, design) * 0.28, role, design, { anchor: 'middle', owner: id });
    })
    .join('');
}

/** A pin or expansion node box (small squares on a border). */
export function paintPin(b, expansion) {
  const { x, y, w, h } = b;
  if (!expansion) return `<rect class="a-pin" x="${r1(x)}" y="${r1(y)}" width="${r1(w)}" height="${r1(h)}"/>`;
  // an expansion node: a box split into cells, UML 2.5.1 Fig. 16.48
  const horiz = w >= h;
  const n = 4;
  let d = '';
  for (let i = 1; i < n; i++) d += horiz ? `M${r1(x + (w * i) / n)} ${r1(y)} V${r1(y + h)} ` : `M${r1(x)} ${r1(y + (h * i) / n)} H${r1(x + w)} `;
  return `<rect class="a-pin" x="${r1(x)}" y="${r1(y)}" width="${r1(w)}" height="${r1(h)}"/><path class="a-pin-cells" d="${d.trim()}"/>`;
}

/** An edge path; lightning=true draws the interrupting-edge zigzag (UML 2.5.1 Fig. 15.68) on its longest straight run. */
export function edgePath(gid, pts, { cls = 'edge', from, to, lightning = false, zigAt = null, end = 'open' } = {}) {
  const data = `${from ? ` data-from="${esc(from)}"` : ''}${to ? ` data-to="${esc(to)}"` : ''}`;
  if (!lightning || pts.length < 2) return `<path class="${cls}"${data} d="${path(pts)}"${markerEnd(gid, end)}/>`;
  const len = (i) => Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]);
  let bi = 0;
  let bl = -1;
  for (let i = 0; i + 1 < pts.length; i++) if (len(i) > bl) [bi, bl] = [i, len(i)];
  const [a, b] = [pts[bi], pts[bi + 1]];
  const d = [(b[0] - a[0]) / bl, (b[1] - a[1]) / bl];
  const nrm = [-d[1], d[0]];
  let m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
  // the zigzag sits just past the region border the edge interrupts, when that run is long enough
  if (zigAt) {
    for (let i = 0; i + 1 < pts.length; i++) {
      const [p, q] = [pts[i], pts[i + 1]];
      const onSeg = Math.abs(Math.hypot(zigAt[0] - p[0], zigAt[1] - p[1]) + Math.hypot(q[0] - zigAt[0], q[1] - zigAt[1]) - len(i)) < 0.5;
      const rest = Math.hypot(q[0] - zigAt[0], q[1] - zigAt[1]);
      if (onSeg && rest > 34) {
        const u = [(q[0] - p[0]) / len(i), (q[1] - p[1]) / len(i)];
        bi = i;
        d[0] = u[0];
        d[1] = u[1];
        nrm[0] = -u[1];
        nrm[1] = u[0];
        m = [zigAt[0] + u[0] * 16, zigAt[1] + u[1] * 16];
        break;
      }
    }
  }
  const at = (t, s) => [m[0] + d[0] * t + nrm[0] * s, m[1] + d[1] * t + nrm[1] * s];
  const zig = [at(-9, 0), at(-2, 7), at(2, -7), at(9, 0)];
  const pre = [...pts.slice(0, bi + 1), zig[0]];
  const post = [zig[3], ...pts.slice(bi + 1)];
  // the flow itself stays orthogonal with a gap; the lightning bolt is a glyph painted in the gap
  const bolt = `M${zig.map((p) => `${r1(p[0])} ${r1(p[1])}`).join(' L')}`;
  return `<path class="${cls} a-interrupt"${data} d="${path(pre)} ${path(post)}"${markerEnd(gid, end)}/><path class="a-bolt" d="${bolt}"/>`;
}

// ---- labels on plates, placed beside the first runs of their edge where nothing else sits

const hit = (a, b, gap = 2) => a.x < b.x + b.w + gap && b.x < a.x + a.w + gap && a.y < b.y + b.h + gap && b.y < a.y + a.h + gap;
const crossesSeg = (r, p, q) => {
  const [x0, x1] = [Math.min(p[0], q[0]), Math.max(p[0], q[0])];
  const [y0, y1] = [Math.min(p[1], q[1]), Math.max(p[1], q[1])];
  return x0 < r.x + r.w && x1 > r.x && y0 < r.y + r.h && y1 > r.y;
};

/** Candidate top-left corners for a w×h label beside the first runs of pts (real coordinates). */
export function edgeCandidates(pts, w, h) {
  const out = [];
  for (let i = 0; i + 1 < pts.length && i < 4; i++) {
    const [p, q] = [pts[i], pts[i + 1]];
    const len = Math.hypot(q[0] - p[0], q[1] - p[1]);
    if (len < 8) continue;
    if (Math.abs(p[0] - q[0]) < 0.5) {
      const dir = Math.sign(q[1] - p[1]);
      const ys = [dir > 0 ? p[1] + 6 : p[1] - 6 - h, (p[1] + q[1]) / 2 - h / 2, dir > 0 ? q[1] - 6 - h : q[1] + 6];
      for (const y of ys) {
        if (Math.min(y, y + h) < Math.min(p[1], q[1]) - 1 || y + h > Math.max(p[1], q[1]) + 1) continue;
        out.push([p[0] + 6, y], [p[0] - 6 - w, y]);
      }
    } else {
      const dir = Math.sign(q[0] - p[0]);
      const xs = [dir > 0 ? p[0] + 8 : p[0] - 8 - w, (p[0] + q[0]) / 2 - w / 2, dir > 0 ? q[0] - 8 - w : q[0] + 8];
      for (const x of xs) {
        if (x < Math.min(p[0], q[0]) - 1 || x + w > Math.max(p[0], q[0]) + 1) continue;
        out.push([x, p[1] - 4 - h], [x, p[1] + 4]);
      }
    }
  }
  // last resort: beside the very start, even when the first run is shorter than the label (a loop leaving a decision)
  if (pts.length > 1) {
    const [p, q] = pts;
    if (Math.abs(p[0] - q[0]) < 0.5) {
      const y = q[1] > p[1] ? p[1] + 4 : p[1] - 4 - h;
      out.push([p[0] + 6, y], [p[0] - 6 - w, y]);
    } else {
      const x = q[0] > p[0] ? p[0] + 6 : p[0] - 6 - w;
      out.push([x, p[1] - 4 - h], [x, p[1] + 4]);
    }
  }
  return out;
}

/**
 * Place label rects: each request { w, h, cands: [[x,y]], own: segments to ignore } goes to the first candidate that
 * covers no obstacle and no placed label, preferring ones that cross no foreign edge segment; bounds.penalty is the
 * cost of leaving the bounds (low when a frame grows around its labels anyway).
 */
export function placeLabels(requests, obstacles, segments, bounds = null) {
  const placed = [];
  const out = (r) => bounds && (r.x < bounds.x + 1 || r.y < bounds.y + 1 || r.x + r.w > bounds.x + bounds.w - 1 || r.y + r.h > bounds.y + bounds.h - 1);
  for (const q of requests) {
    let best = null;
    let bestScore = Infinity;
    q.cands.forEach(([x, y], i) => {
      const r = { x, y, w: q.w, h: q.h };
      if (obstacles.some((o) => hit(r, o)) || placed.some((o) => hit(r, o, 3))) return;
      // crossing a flow hides part of it; crossing a lane border only touches it; leaving the canvas is worst
      const cross = segments.filter((s) => s.owner !== q.owner && crossesSeg(r, s.p, s.q)).reduce((n, s) => n + (s.owner === 'border' ? 30 : 100), 0);
      const score = cross + (out(r) ? bounds.penalty ?? 150 : 0) + i;
      if (score < bestScore) [best, bestScore] = [r, score];
    });
    if (!best) best = { x: q.cands[0]?.[0] ?? 0, y: q.cands[0]?.[1] ?? 0, w: q.w, h: q.h };
    placed.push(best);
    q.at = best;
  }
  return placed;
}

/** Paint a multi-line label on a plate at its placed rect, texts free (owner null). */
export function paintPlate(geo, lines, r, design, cls = 'u-elabel') {
  let y = r.y + 2;
  let s = `<g class="${cls}"><rect class="u-plate" x="${r1(r.x)}" y="${r1(r.y)}" width="${r1(r.w)}" height="${r1(r.h)}" rx="2"/>`;
  for (const l of lines) {
    y += lineH(l.role, design);
    s += text(geo, l.text, r.x + r.w / 2, y - lineH(l.role, design) * 0.28, l.role, design, { anchor: 'middle' });
  }
  return `${s}</g>`;
}

/** Grow the canvas to everything painted (labels may sit outside the layout box) and wrap the svg. */
export function finish(geo, body, W, H, segments, root) {
  const g = geo.data;
  const all = [...g.nodes, ...g.texts, ...segments.map((s) => ({ x: Math.min(s.p[0], s.q[0]), y: Math.min(s.p[1], s.q[1]), w: Math.abs(s.p[0] - s.q[0]), h: Math.abs(s.p[1] - s.q[1]) }))];
  const minX = Math.min(0, ...all.map((b) => b.x - 2));
  const minY = Math.min(0, ...all.map((b) => b.y - 2));
  const maxX = Math.max(W, ...all.map((b) => b.x + b.w + 2));
  const maxY = Math.max(H, ...all.map((b) => b.y + b.h + 2));
  const [dx, dy] = [-minX, -minY];
  if (dx || dy) for (const b of [...g.nodes, ...g.texts]) [b.x, b.y] = [b.x + dx, b.y + dy];
  g.width = Math.ceil(maxX + dx);
  g.height = Math.ceil(maxY + dy);
  const inner = dx || dy ? shiftSvg(body, dx, dy) : body;
  return { svg: svgRoot({ ...root, width: g.width, height: g.height, body: inner }), geometry: g };
}

/**
 * Move every painted coordinate by (dx, dy): x/y/cx/cy attributes and absolute path data (M L Q H V). The geometry
 * record and the svg then share one coordinate space, which the line checks read straight from the path data.
 */
export function shiftSvg(body, dx, dy) {
  const n = (v, d) => r1(Number(v) + d);
  const pathD = (d) =>
    d.replace(/([MLQHV])([^MLQHVZ]*)/g, (_, c, args) => {
      const v = args.trim().split(/[\s,]+/).filter(Boolean);
      const out = c === 'H' ? v.map((x) => n(x, dx)) : c === 'V' ? v.map((y) => n(y, dy)) : v.map((x, i) => n(x, i % 2 ? dy : dx));
      return `${c}${out.join(' ')} `;
    }).trim();
  return body
    .replace(/ (x|cx)="([-\d.]+)"/g, (_, a, v) => ` ${a}="${n(v, dx)}"`)
    .replace(/ (y|cy)="([-\d.]+)"/g, (_, a, v) => ` ${a}="${n(v, dy)}"`)
    .replace(/ d="([^"]*)"/g, (_, d) => ` d="${pathD(d)}"`);
}
