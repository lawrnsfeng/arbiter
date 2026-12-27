// Painting for @classes and @packages: classifier boxes with mixed-face member lines, interface balls and sockets,
// qualifiers, template boxes, notes, and relation lines with UML ends and labels on canvas plates.
import { esc, r1, tw, sizeOf, lineH, text, path, markerEnd, markerStart, sizeNote, paintNote } from './common.mjs';
import { reading } from './class-model.mjs';

const PAD_X = 12;
const PAD_Y = 8;
const BAR = 6; // active class: the double side bars sit this far inside the box
export const BALL = 14;
const fsize = (runs, design) => Math.max(...runs.map((r) => sizeOf(r.role, design)));

// ---- one line of mixed faces: [{ t, role, measure?, cls? }]; `measure` names a wider role to measure with (italic body)
export const lineW = (runs, design) => runs.reduce((n, r) => n + tw(r.t, r.measure || r.role, design), 0);
export const lineHt = (runs, design) => Math.max(...runs.map((r) => lineH(r.role, design)));
/** Paint runs from x (left) on baseline y as one <text> of <tspan>s, recorded as one text owned by `owner`. */
export function paintRuns(geo, runs, x, y, design, { owner = null, cls = '' } = {}) {
  const w = lineW(runs, design);
  const s = fsize(runs, design);
  geo.text(runs.map((r) => r.t).join(''), x, y - s * 0.8, w, s * 1.05, owner);
  // runs flow on from each other; an italic run is measured wide (600 italic), so the record over-covers it
  const spans = runs.map((r) => `<tspan class="u-${r.role}${r.cls ? ` ${r.cls}` : ''}">${esc(r.t)}</tspan>`);
  return `<text${cls ? ` class="${cls}"` : ''} x="${r1(x)}" y="${r1(y)}" xml:space="preserve">${spans.join('')}</text>`;
}

/** Wrap words to lines no wider than `max` px in `role`. */
export function wrap(str, max, role, design) {
  const out = [];
  for (const para of String(str).split(/\s*\\n\s*|\n/)) {
    let cur = '';
    for (const w of para.split(/\s+/).filter(Boolean)) {
      const next = cur ? `${cur} ${w}` : w;
      if (cur && tw(next, role, design) > max) {
        out.push(cur);
        cur = w;
      } else cur = next;
    }
    out.push(cur);
  }
  return out;
}

// ---- classifier boxes

/** Runs for one member line: name in body (italic when abstract), the technical rest in mono; static underlines. */
export function memberRuns(m) {
  const cls = [m.static ? 'u-ul' : '', m.abstract ? 'c-it' : ''].filter(Boolean).join(' ');
  return [
    { t: m.name, role: 'body', measure: m.abstract ? 'italic' : 'body', cls },
    ...(m.rest ? [{ t: m.rest, role: 'mono', cls: m.static ? 'u-ul' : '' }] : []),
  ].filter((r) => r.t);
}

/**
 * Size a classifier box. el: { kind, name, keywords[], props[], attrs[], ops[], params? }.
 * Returns { w, h, head: [runs], comps: [[runs]], headH, compH[], padX, tpl?: {w, h, text}, inset }: the ELK node is the
 * box plus the template box overhang; `inset` says how far the drawn box sits inside it.
 */
export function sizeBox(el, design) {
  const head = [
    ...el.keywords.map((k) => [{ t: k, role: 'mono' }]),
    [{ t: el.name, role: el.kind === 'abstract' ? 'italic' : 'name', cls: el.kind === 'object' ? 'u-ul' : '' }],
    ...el.props.map((p) => [{ t: p, role: 'mono' }]),
  ];
  const comps = [];
  if (el.kind === 'object') {
    if (el.attrs.length) comps.push(el.attrs.map(memberRuns));
  } else if (el.attrs.length || el.ops.length || el.resps?.length) {
    comps.push(el.attrs.map(memberRuns));
    if (el.ops.length || el.resps?.length) comps.push(el.ops.map(memberRuns));
    // Fowler's responsibilities: a free-text compartment under the operations (UML 2.5.1 §9.2.4 allows extra compartments)
    if (el.resps?.length) comps.push([[{ t: 'responsibilities', role: 'mono' }], ...el.resps.flatMap((r) => wrap(r.text, 240, 'body', design).map((t, i) => [{ t: i ? `  ${t}` : `– ${t}`, role: 'body' }]))]);
  }
  const padX = PAD_X + (el.kind === 'active' ? BAR : 0);
  const widest = Math.max(design.diagram['node-min-width'], ...head.map((l) => lineW(l, design)), ...comps.flat().map((l) => lineW(l, design)));
  const headH = head.reduce((n, l) => n + lineHt(l, design), 0) + 2 * PAD_Y;
  const compH = comps.map((c) => (c.length ? c.reduce((n, l) => n + lineHt(l, design), 0) + PAD_Y * 1.5 : 10));
  let w = Math.ceil(widest + 2 * padX);
  const h = Math.ceil(headH + compH.reduce((a, b) => a + b, 0));
  let tpl = null;
  const inset = { top: 0, right: 0 };
  // the dashed parameter box straddles the top right corner; the centred header lines stay clear of its inside part
  if (el.params) {
    tpl = { w: Math.ceil(tw(el.params, 'mono', design) + 14), h: lineH('mono', design) + 8, text: el.params };
    inset.top = Math.ceil(tpl.h / 2) + 2;
    inset.right = Math.ceil(Math.min(tpl.w / 2, 24));
    const within = tpl.w - inset.right;
    w = Math.max(w, Math.ceil(Math.max(...head.map((l) => lineW(l, design))) + 2 * within + 2 * padX));
  }
  return { w, h, outerW: w + inset.right, outerH: h + inset.top, head, comps, headH, compH, padX, tpl, inset };
}

/** Paint a sized box with its ELK node at (x, y). */
export function paintBox(geo, id, el, s, x0, y0, design) {
  const x = x0;
  const y = y0 + s.inset.top;
  const { w, h } = s;
  geo.node(id, x, y, w, h);
  const out = [`<rect class="box c-box${el.kind === 'object' ? ' c-obj' : ''}" x="${r1(x)}" y="${r1(y)}" width="${w}" height="${h}"/>`];
  if (el.kind !== 'object') out.push(`<rect class="c-head" x="${r1(x + 0.75)}" y="${r1(y + 0.75)}" width="${r1(w - 1.5)}" height="${r1(s.headH - 0.75)}"/>`);
  if (el.kind === 'active') out.push(`<path class="u-rule c-bar" d="M${r1(x + BAR)} ${r1(y)} V${r1(y + h)} M${r1(x + w - BAR)} ${r1(y)} V${r1(y + h)}"/>`);
  let cy = y + PAD_Y;
  for (const l of s.head) {
    const lh = lineHt(l, design);
    cy += lh;
    out.push(paintRuns(geo, l, x + (w - lineW(l, design)) / 2, cy - lh * 0.28, design, { owner: id }));
  }
  cy = y + s.headH;
  s.comps.forEach((c, i) => {
    out.push(`<path class="u-rule" d="M${r1(x + (el.kind === 'active' ? BAR : 0))} ${r1(cy)} H${r1(x + w - (el.kind === 'active' ? BAR : 0))}"/>`);
    let ly = cy + PAD_Y * 0.75;
    for (const l of c) {
      const lh = lineHt(l, design);
      ly += lh;
      out.push(paintRuns(geo, l, x + s.padX, ly - lh * 0.28, design, { owner: id }));
    }
    cy += s.compH[i];
  });
  if (s.tpl) {
    const tx = x + w - s.tpl.w + s.inset.right;
    const ty = y0;
    geo.node(`${id}~tpl`, tx, ty, s.tpl.w, s.tpl.h, id);
    out.push(`<rect class="c-tpl" x="${r1(tx)}" y="${r1(ty)}" width="${s.tpl.w}" height="${s.tpl.h}"/>`);
    out.push(text(geo, s.tpl.text, tx + 7, ty + s.tpl.h - 6 - (lineH('mono', design) - sizeOf('mono', design)) / 2, 'mono', design, { owner: `${id}~tpl` }));
  }
  return out.join('');
}

// ---- interface ball (provided) and socket (required): a 14px mark with the interface name to its right. The node is
// symmetric about the mark, so ELK, which ends a lone line mid-side, ends it on the mark.
export const markCentre = (n) => [n.x + n.w / 2, n.y + n.h / 2];
export function sizeMark(el, design) {
  const lw = Math.ceil(tw(el.name, 'name', design));
  const w = 2 * (BALL / 2 + 8 + lw);
  const h = Math.max(BALL + 8, lineH('name', design));
  return { w, h, outerW: w, outerH: h, inset: { top: 0, right: 0 }, lw };
}
/** The ball and the name; a socket's cup is drawn with its line (it opens away from the class that requires it). */
export function paintMark(geo, id, el, s, x, y, design) {
  const [cx, cy] = markCentre({ x, y, w: s.w, h: s.h });
  // the outline lines meet: the ball, or the circle a socket's cup lies on; the name is its own box beside it
  const r = el.kind === 'ball' ? BALL / 2 : BALL / 2 + 4;
  geo.node(id, cx - r, cy - r, 2 * r, 2 * r, null, { shape: 'circle' });
  geo.node(`${id}~name`, cx + BALL / 2 + 6, y, s.lw + 4, s.h, id);
  const ball = el.kind === 'ball' ? `<circle class="c-ball" cx="${r1(cx)}" cy="${r1(cy)}" r="${BALL / 2}"/>` : '';
  return ball + text(geo, el.name, cx + BALL / 2 + 8, cy + sizeOf('name', design) * 0.35, 'name', design, { owner: `${id}~name` });
}

// ---- notes: UML 2.5.1 §7.2.4 Comment, a dog-eared box anchored to elements by dashed lines
export const sizeNoteEl = (el, design) => {
  const s = sizeNote(wrap(el.name, 220, 'body', design), design);
  return { ...s, outerW: s.w, outerH: s.h, inset: { top: 0, right: 0 } };
};
export function paintNoteEl(geo, id, s, x, y, design) {
  geo.node(id, x, y, s.w, s.h);
  return paintNote(geo, id, s, x, y, design);
}

// ---- n-ary association diamond (§11.5.4), its name to the right; symmetric like the interface marks
export function sizeDiamond(el, design) {
  const nw = el.name ? Math.ceil(tw(el.name, 'name', design)) : 0;
  const w = 32 + (nw ? 2 * (nw + 8) : 0);
  return { w, h: 24, outerW: w, outerH: 24, inset: { top: 0, right: 0 }, nw };
}
export function paintDiamond(geo, id, el, s, x, y, design) {
  const cx = x + s.w / 2;
  geo.node(id, cx - 16, y, 32, 24, null, { shape: 'diamond' });
  if (el.name) geo.node(`${id}~name`, cx + 22, y, s.nw + 4, s.h, id);
  const name = el.name ? text(geo, el.name, cx + 24, y + 12 + sizeOf('name', design) * 0.35, 'name', design, { owner: `${id}~name` }) : '';
  return `<path class="box c-nary" d="M${r1(cx - 16)} ${r1(y + 12)} L${r1(cx)} ${r1(y)} L${r1(cx + 16)} ${r1(y + 12)} L${r1(cx)} ${r1(y + 24)} Z"/>${name}`;
}

// ---- relations

/**
 * ELK edge specs for the relations. The general end of a generalization goes on top, so its line is fed to ELK from
 * the general classifier; every generalization (or realization) into one classifier leaves a shared port, which draws
 * the UML shared-target tree. Qualifiers are ports sized as the qualifier box, on the side facing the other end.
 * Association classes hang off a 1px junction node on the association line.
 * Returns { edges, ports: {nodeId: [port]}, junctions: [node specs] } and annotates each relation with its ELK ids.
 */
export function relationSpecs(rels, design, dir, { tree = ['generalization', 'realization'] } = {}) {
  const edges = [];
  const ports = {};
  const junctions = [];
  const addPort = (node, p) => (ports[node] ||= []).find((q) => q.id === p.id) || (ports[node].push(p), p);
  const out = dir === 'down' ? 'S' : 'E';
  const inn = dir === 'down' ? 'N' : 'W';
  // a labelled generalization opens a new generalization set into its general class; unlabelled ones join the last
  const sets = {};
  rels.forEach((r, i) => {
    if (r.error) return;
    const id = `r${i}`;
    const gen = r.kind === 'generalization' || r.kind === 'realization';
    const flip = tree.includes(r.kind) || (r.kind === 'required' && r.assembly);
    const src = flip ? r.to : r.from;
    const dst = flip ? r.from : r.to;
    const srcEnd = flip ? r.bEnd : r.aEnd;
    const dstEnd = flip ? r.aEnd : r.bEnd;
    let from = src;
    let to = dst;
    if (tree.includes(r.kind)) {
      const key = `${src}~${r.kind[0]}`;
      if (r.label) sets[key] = (sets[key] ?? -1) + 1;
      from = addPort(src, { id: `${key}${sets[key] ?? 0}`, side: out, w: 0, h: 0 }).id;
    }
    // everything one owner nests hangs off a single circle-plus
    if (r.kind === 'nesting') from = addPort(src, { id: `${src}~n`, side: out, w: 0, h: 0 }).id;
    const qual = (node, e, side, key) => {
      if (!e?.qualifier) return node;
      const w = Math.ceil(tw(e.qualifier, 'mono', design) + 14);
      const p = addPort(node, { id: `${id}~${key}`, side, w, h: lineH('mono', design) + 6, qualifier: e.qualifier });
      return p.id;
    };
    from = qual(from, srcEnd, out, 'qs');
    to = qual(to, dstEnd, inn, 'qd');
    const endLabels = (e, at) => [
      ...(e?.role ? [{ text: e.role, role: 'body', at }] : []),
      ...(e?.mult ? [{ text: e.mult, role: 'mono', at }] : []),
    ];
    const rd = r.kind === 'association' || r.kind === 'aggregation' || r.kind === 'composition' ? reading(r.label) : { text: r.label, dir: 0 };
    // a generalization-set label sits at the specific end: a centre label would push that class a layer down
    const name = rd.text && r.kind !== 'provided' && r.kind !== 'required' ? [{ text: rd.dir ? `${rd.text}\u2003` : rd.text, role: !gen && (r.kind === 'dependency' || /^[«{]/.test(rd.text)) ? 'mono' : 'body', at: gen ? 'head' : 'center' }] : [];
    r.elk = { id, flip, src, dst, readDir: rd.dir, nameText: rd.text };
    if (r.loop) {
      r.elk.parts = [];
      return;
    }
    if (r.assocClass) {
      const j = `${id}~j`;
      junctions.push({ id: j, w: 1, h: 1 });
      edges.push({ id, from, to: j, labels: [...endLabels(srcEnd, 'tail'), ...name] });
      edges.push({ id: `${id}~2`, from: j, to, labels: endLabels(dstEnd, 'head') });
      edges.push({ id: `${id}~c`, from: j, to: r.assocClass });
      r.elk.parts = [id, `${id}~2`];
      r.elk.classEdge = `${id}~c`;
    } else {
      edges.push({ id, from, to, labels: [...endLabels(srcEnd, 'tail'), ...name, ...endLabels(dstEnd, 'head')] });
      r.elk.parts = [id];
    }
  });
  return { edges, ports, junctions };
}

// ---- reflexive associations: ELK draws a self-loop as a tiny hook with its labels piled on one side. A loop off the
// box's top-right corner reads like a textbook figure: out of the right side, over the corner, down into the top.
const LOOP = { out: 26, up: 26, inA: 18, inB: 30 };
const endLines = (e) => [e?.role && { t: e.role, role: 'body' }, e?.mult && { t: e.mult, role: 'mono' }].filter(Boolean);

/** Mark each drawable self-relation as a loop and reserve its room (above the box and right of it) in the box size. */
export function reserveLoops(rels, sizes, design) {
  for (const r of rels) {
    const s = sizes[r.from];
    if (r.from !== r.to || r.assocClass || !s || s.ball || s.nw !== undefined || s.tabW || !['association', 'aggregation', 'composition', 'dependency', 'link'].includes(r.kind)) continue;
    if (s.loop) continue; // one loop per box; a second goes through ELK
    r.loop = true;
    s.loop = r;
    const aw = Math.max(0, ...endLines(r.aEnd).map((l) => tw(l.t, l.role, design) + 8));
    const nw = r.label ? tw(reading(r.label).text, 'body', design) + (reading(r.label).dir ? 20 : 8) : 0;
    const bh = endLines(r.bEnd).reduce((n, l) => n + lineH(l.role, design) + 2, 0);
    const top = Math.max(LOOP.up + 8, bh + 6);
    s.inset = { ...s.inset, top: s.inset.top + top };
    s.outerH += top;
    s.loopRight = Math.ceil(Math.max(LOOP.out + 4 + nw, aw + 4));
    s.outerW += s.loopRight;
  }
}

/** Paint a reserved loop: the line with its UML ends and its labels on plates. */
function paintLoop(geo, r, n, s, design, gid, data) {
  const x = n.x;
  const y = n.y + s.inset.top;
  const R = x + s.w;
  const A = [R, y + LOOP.inA];
  const X = R + LOOP.out;
  const Y = y - LOOP.up;
  const B = [R - LOOP.inB, y];
  const pts = [A, [X, A[1]], [X, Y], [B[0], Y], B];
  const out = [`<path class="edge${r.dashed ? ' dashed' : ''} c-${r.kind}"${data} d="${path(pts, design.diagram['edge-radius'])}"${markerStart(gid, r.a === 'cross' ? null : r.a)}${markerEnd(gid, r.b === 'cross' ? null : r.b)}/>`];
  const plate = (t, role, lx, ly, anchor) => {
    const w = tw(t, role, design) + 8;
    const h = lineH(role, design) + 2;
    const left = anchor === 'end' ? lx - w : lx;
    return paintPlate(geo, { x: left, y: ly, w, h, text: t, role }, design, data);
  };
  // a-end: under the outgoing line, right of the box; b-end: left of the line coming down, above the box
  let ly = A[1] + 3;
  for (const l of endLines(r.aEnd)) {
    out.push(plate(l.t, l.role, R + 2, ly, 'start'));
    ly += lineH(l.role, design) + 2;
  }
  const bl = endLines(r.bEnd);
  let by = y - 2 - bl.reduce((k, l) => k + lineH(l.role, design) + 2, 0);
  for (const l of bl) {
    out.push(plate(l.t, l.role, B[0] - 3, by, 'end'));
    by += lineH(l.role, design) + 2;
  }
  if (r.label) {
    const rd = reading(r.label);
    const h = lineH('body', design) + 2;
    const lab = { x: X + 4, y: (Y + A[1]) / 2 - h / 2, w: tw(rd.text, 'body', design) + (rd.dir ? 20 : 8), h, text: rd.dir ? `${rd.text}\u2003` : rd.text, role: 'body' };
    out.push(paintPlate(geo, lab, design, data, rd.dir ? 1 : 0, rd.dir > 0 ? 'down' : 'up'));
  }
  return out.join('');
}

/** Move an end point from the ELK node border onto the drawn shape (template overhang, ball circle). */
function snap(points, node, s, atStart, tops = []) {
  if (!node || !s) return;
  const n = points.length;
  const [k, k2] = atStart ? [0, 1] : [n - 1, n - 2];
  const p = points[k];
  const q = points[k2];
  const vertical = Math.abs(p[0] - q[0]) < 0.5;
  // balls and diamonds: the line meets the mark at its vertex, wherever on the node's border ELK ended it
  const mark = s.ball ? [...markCentre(node), BALL / 2, BALL / 2] : s.nw !== undefined ? [...markCentre(node), 16, 12] : null;
  if (mark) {
    const [cx, cy, rx, ry] = mark;
    if (vertical) {
      const shift = cx - p[0];
      p[0] = cx;
      if (n > 2) q[0] += shift; // a straight line keeps its other end on the box it leaves; it bends instead
      p[1] = p[1] < cy ? cy - ry : cy + ry;
    } else {
      // the line meets the side vertex; a straight line gets an elbow from orthogonal() instead of a slant
      p[0] = p[0] < cx ? cx - rx : cx + rx;
      if (n > 2) q[1] = cy;
      p[1] = cy;
    }
    return;
  }
  // a box with a reflexive loop on its top-right corner: a line arriving on top keeps clear of the loop's leg
  if (s.loop && Math.abs(p[1] - node.y) < 0.5) {
    const leg = node.x + s.w - LOOP.inB;
    if (p[0] > leg - 16) {
      p[0] = Math.max(node.x + 10, leg - 22);
      if (vertical && n > 2) q[0] = p[0];
    }
  }
  // a package: a line meeting the top ends on the body, right of the tab; the ends keep ELK's order along the side
  if (s.tabW && Math.abs(p[1] - node.y) < 0.5) {
    // every end on this top, in ELK's order, spread evenly over the body right of the tab
    const lo = node.x + s.tabW + 10;
    const hi = node.x + node.w - 10;
    const k = Math.max(0, tops.findIndex((t) => Math.abs(t - p[0]) < 0.5));
    const x = tops.every((t) => t >= lo && t <= hi) ? p[0] : tops.length > 1 ? lo + (k * (hi - lo)) / (tops.length - 1) : (lo + hi) / 2;
    if (vertical && n > 2) q[0] = x;
    p[0] = x;
    p[1] = node.y + s.tabH;
    return;
  }
  // the template overhang: the drawn box starts below the ELK node's top
  if (s.inset.top && Math.abs(p[1] - node.y) < 0.5) p[1] += s.inset.top;
  const right = s.inset.right + (s.loopRight ?? 0);
  if (right && Math.abs(p[0] - (node.x + node.w)) < 0.5) p[0] -= right;
}

/**
 * Parts joined at an association-class junction meet a pixel or two apart: a run that is off by under 3px takes the
 * coordinate of the run before it (and passes it on to the next point on the same run), so no hairline jog shows.
 */
function mend(points) {
  for (let i = 0; i + 1 < points.length; i++) {
    const [a, b] = [points[i], points[i + 1]];
    for (const k of [0, 1]) {
      const d = b[k] - a[k];
      if (d === 0 || Math.abs(d) >= 3 || Math.abs(b[1 - k] - a[1 - k]) < 3) continue;
      const old = b[k];
      b[k] = a[k];
      for (let j = i + 2; j < points.length && Math.abs(points[j][k] - old) < 0.5; j++) points[j][k] = a[k];
    }
  }
  return points;
}

/** A straight line that bent from snapping gets the orthogonal elbow it needs. */
function orthogonal(points) {
  const out = [points[0]];
  for (let i = 1; i < points.length; i++) {
    const a = out.at(-1);
    const b = points[i];
    if (Math.abs(a[0] - b[0]) > 0.5 && Math.abs(a[1] - b[1]) > 0.5) out.push([a[0], (a[1] + b[1]) / 2], [b[0], (a[1] + b[1]) / 2]);
    out.push(b);
  }
  return out;
}

/**
 * A vertical run through a package tab (ELK sees tab and body as one node and enters it anywhere on top) steps
 * around the tab's right side: above the tab across, down past it into the body's top padding, and back.
 */
function avoidTabs(points, tabs) {
  // an inner horizontal run inside a tab moves up above it first; the vertical runs on both sides stretch
  for (let i = 1; i + 2 < points.length; i++) {
    const [a, b] = [points[i], points[i + 1]];
    if (Math.abs(a[1] - b[1]) > 0.5) continue;
    const t = tabs.find((r) => a[1] > r.y - 2 && a[1] < r.y + r.h + 2 && Math.max(a[0], b[0]) > r.x && Math.min(a[0], b[0]) < r.x + r.w);
    if (t) a[1] = b[1] = t.y - 8;
  }
  const out = [points[0]];
  for (let i = 1; i < points.length; i++) {
    const a = out.at(-1);
    const b = points[i];
    const t = Math.abs(a[0] - b[0]) < 0.5 && tabs.find((r) => a[0] > r.x - 2 && a[0] < r.x + r.w + 2 && Math.min(a[1], b[1]) < r.y && Math.max(a[1], b[1]) > r.y + r.h);
    if (t) {
      const x = a[0];
      const R = t.x + t.w + 10;
      const [y1, y2] = b[1] > a[1] ? [t.y - 8, t.y + t.h + 8] : [t.y + t.h + 8, t.y - 8];
      out.push([x, y1], [R, y1], [R, y2], [x, y2]);
    }
    out.push(b);
  }
  // a detour can repeat a corner or line up three points; path() needs real corners
  const pts = out.filter((p, i) => i === 0 || Math.hypot(p[0] - out[i - 1][0], p[1] - out[i - 1][1]) > 0.5);
  return pts.filter((p, i) => i === 0 || i === pts.length - 1 || !((Math.abs(pts[i - 1][0] - p[0]) < 0.5 && Math.abs(pts[i + 1][0] - p[0]) < 0.5) || (Math.abs(pts[i - 1][1] - p[1]) < 0.5 && Math.abs(pts[i + 1][1] - p[1]) < 0.5)));
}

/** A label on a canvas plate, grouped with its relation so selection dims and lights it with the line. */
function paintPlate(geo, l, design, data, tri = 0, triDir = null) {
  const s = sizeOf(l.role, design);
  const tx = tri ? l.x + 4 : l.x + l.w / 2;
  const label = tri ? l.text.replace(/\u2003$/, '') : l.text;
  let mark = '';
  if (tri) {
    const tw0 = tw(label, l.role, design);
    const cx = l.x + 4 + tw0 + 7;
    const cy = l.y + l.h / 2;
    const d = { right: `M${cx - 3.5} ${cy - 4.5} L${cx + 4} ${cy} L${cx - 3.5} ${cy + 4.5} Z`, left: `M${cx + 3.5} ${cy - 4.5} L${cx - 4} ${cy} L${cx + 3.5} ${cy + 4.5} Z`, down: `M${cx - 4.5} ${cy - 3.5} L${cx} ${cy + 4} L${cx + 4.5} ${cy - 3.5} Z`, up: `M${cx - 4.5} ${cy + 3.5} L${cx} ${cy - 4} L${cx + 4.5} ${cy + 3.5} Z` }[triDir];
    mark = `<path class="c-read" d="${d}"/>`;
  }
  return `<g class="elabel"${data}><rect class="u-plate" x="${r1(l.x)}" y="${r1(l.y)}" width="${r1(l.w)}" height="${r1(l.h)}" rx="2"/>${text(geo, label, tx, l.y + l.h / 2 + s * 0.35, l.role, design, { anchor: tri ? 'start' : 'middle' })}${mark}</g>`;
}

/**
 * Paint every relation: lines with UML ends, labels on plates, qualifier boxes, sockets on assembly balls, and the
 * dashed association-class link. sizes: {id: box size}, so ends land on the drawn shape.
 */
export function paintRelations(geo, layout, rels, sizes, design, gid) {
  const out = [];
  const tabs = Object.entries(sizes).filter(([id, s]) => s.tabW && layout.nodes[id]).map(([id, s]) => ({ x: layout.nodes[id].x, y: layout.nodes[id].y, w: s.tabW, h: s.tabH }));
  const plates = [];
  // the ELK x of every line end on a package's top, per package, so snap can spread them right of the tab
  const tops = new Map();
  const ptsOf = (r) => r.elk.parts.map((p) => layout.edges[p]).filter((e) => e?.points.length > 1).flatMap((e, i) => (i ? e.points.slice(1) : e.points));
  for (const r of rels) {
    if (!r.elk) continue;
    const p = ptsOf(r);
    if (!p.length) continue;
    for (const [id, q] of [[r.elk.src, p[0]], [r.elk.dst, p.at(-1)]]) {
      const n = layout.nodes[id];
      if (sizes[id]?.tabW && n && Math.abs(q[1] - n.y) < 0.5) tops.set(id, [...(tops.get(id) || []), q[0]]);
    }
  }
  for (const [id, xs] of tops) tops.set(id, [...new Set(xs.map((x) => Math.round(x * 10) / 10))].sort((a, b) => a - b));
  for (const r of rels) {
    if (!r.elk) continue;
    if (r.loop) {
      const lp = paintLoop(geo, r, layout.nodes[r.from], sizes[r.from], design, gid, ` data-from="${esc(r.from)}" data-to="${esc(r.to)}"`);
      // the line goes with the lines, its plates with the labels
      const cut = lp.indexOf('<g class="elabel"');
      out.push(cut < 0 ? lp : lp.slice(0, cut));
      if (cut >= 0) plates.push(lp.slice(cut));
      continue;
    }
    const parts = r.elk.parts.map((p) => layout.edges[p]).filter((e) => e?.points.length > 1);
    if (!parts.length) continue;
    let pts = mend(parts.flatMap((e, i) => (i ? e.points.slice(1) : e.points)).map((p) => [...p]));
    snap(pts, layout.nodes[r.elk.src], sizes[r.elk.src], true, tops.get(r.elk.src));
    snap(pts, layout.nodes[r.elk.dst], sizes[r.elk.dst], false, tops.get(r.elk.dst));
    // a straight line whose one end moved: slide the other end along its box rather than add a tiny jog
    if (pts.length === 2) {
      const [a, b] = pts;
      const along = (p, id, k) => {
        const n = layout.nodes[id];
        const s = sizes[id];
        if (!n || !s || s.ball || s.nw !== undefined) return false;
        const lo = n.x + (s.tabW && Math.abs(p[1] - n.y - (s.tabH ?? 0)) < 1 ? s.tabW + 10 : 8);
        return k >= lo && k <= n.x + n.w - 8 - (s.inset?.right ?? 0);
      };
      if (Math.abs(a[0] - b[0]) > 0.5 && Math.abs(a[0] - b[0]) < 40 && Math.abs(a[1] - b[1]) > 20) {
        if (along(a, r.elk.src, b[0])) a[0] = b[0];
        else if (along(b, r.elk.dst, a[0])) b[0] = a[0];
      } else if (Math.abs(a[1] - b[1]) > 0.5 && Math.abs(a[1] - b[1]) < 40 && Math.abs(a[0] - b[0]) > 20) {
        const fits = (p, id, k) => layout.nodes[id] && !sizes[id]?.ball && sizes[id]?.nw === undefined && k >= layout.nodes[id].y + (sizes[id].inset?.top ?? 0) + 8 && k <= layout.nodes[id].y + layout.nodes[id].h - 8;
        if (fits(a, r.elk.src, b[1])) a[1] = b[1];
        else if (fits(b, r.elk.dst, a[1])) b[1] = a[1];
      }
    }
    pts = avoidTabs(orthogonal(pts), tabs);
    const startEnd = r.elk.flip ? r.b : r.a;
    const endEnd = r.elk.flip ? r.a : r.b;
    const data = ` data-from="${esc(r.from)}" data-to="${esc(r.to)}"`;
    // a socket: a cup at the mark, open away from the class that requires it; around the ball in an assembly
    if (r.kind === 'required') {
      if (!r.assembly) pts.reverse();
      const c = markCentre(layout.nodes[r.to]);
      const [p, q] = pts;
      // u: from the mark toward the requiring class; the cup runs from u turned 90° through u to u turned -90°
      const ux = Math.sign(Math.round(q[0] - p[0]));
      const uy = Math.sign(Math.round(q[1] - p[1]));
      const R = BALL / 2 + 4;
      pts[0] = [c[0] + ux * R, c[1] + uy * R];
      if (pts.length === 2) pts[1] = ux ? [pts[1][0], pts[0][1]] : [pts[0][0], pts[1][1]];
      out.push(`<path class="c-socket" d="M${r1(c[0] - uy * R)} ${r1(c[1] + ux * R)} A${R} ${R} 0 0 0 ${r1(c[0] + uy * R)} ${r1(c[1] - ux * R)}"/>`);
    }
    const ends = r.kind === 'provided' || r.kind === 'required' ? '' : (startEnd === 'cross' ? '' : markerStart(gid, startEnd)) + (endEnd === 'cross' ? '' : markerEnd(gid, endEnd));
    out.push(`<path class="edge${r.dashed ? ' dashed' : ''} c-${r.kind}"${data} d="${path(pts, design.diagram['edge-radius'])}"${ends}/>`);
    // a non-navigable end's cross stands on the line just off the box (a marker centred on the end hides half in it)
    for (const [k, on] of [[0, startEnd], [pts.length - 1, endEnd]]) {
      if (on !== 'cross') continue;
      const e = pts[k];
      const f = pts[k ? k - 1 : 1];
      const len = Math.hypot(f[0] - e[0], f[1] - e[1]) || 1;
      const [ux, uy] = [(f[0] - e[0]) / len, (f[1] - e[1]) / len];
      const [cx, cy] = [e[0] + ux * 11, e[1] + uy * 11];
      const a = 4.5;
      out.push(`<path class="c-cross"${data} d="M${r1(cx - a * (ux - uy))} ${r1(cy - a * (uy + ux))} L${r1(cx + a * (ux - uy))} ${r1(cy + a * (uy + ux))} M${r1(cx - a * (ux + uy))} ${r1(cy - a * (uy - ux))} L${r1(cx + a * (ux + uy))} ${r1(cy + a * (uy - ux))}"/>`);
    }
    if (r.elk.classEdge) {
      const e = layout.edges[r.elk.classEdge];
      if (e?.points.length > 1) out.push(`<path class="edge dashed c-link" data-from="${esc(r.assocClass)}" data-to="${esc(r.from)}" d="${path(e.points, design.diagram['edge-radius'])}"/>`);
    }
    // qualifier boxes sit on the class border at the port ELK placed
    for (const key of ['qs', 'qd']) {
      const p = layout.ports[`${r.elk.id}~${key}`];
      if (!p) continue;
      const q = (key === 'qs' ? (r.elk.flip ? r.bEnd : r.aEnd) : r.elk.flip ? r.aEnd : r.bEnd).qualifier;
      const qid = `${r.elk.id}~${key}`;
      geo.node(qid, p.x, p.y, p.w, p.h);
      out.push(`<rect class="box c-qual" x="${r1(p.x)}" y="${r1(p.y)}" width="${r1(p.w)}" height="${r1(p.h)}"/>`);
      out.push(text(geo, q, p.x + p.w / 2, p.y + p.h / 2 + sizeOf('mono', design) * 0.35, 'mono', design, { anchor: 'middle', owner: qid }));
    }
    // labels: the name (with its reading triangle) and the end labels
    const ls = r.elk.parts.flatMap((p) => layout.edges[p]?.labels || []);
    for (const l of ls) {
      let tri = 0;
      let triDir = null;
      if (l.at === 'center' && r.elk.readDir) {
        tri = 1;
        const A = layout.nodes[r.from];
        const B = layout.nodes[r.to];
        const dx = B.x + B.w / 2 - (A.x + A.w / 2);
        const dy = B.y + B.h / 2 - (A.y + A.h / 2);
        const s = r.elk.readDir;
        triDir = Math.abs(dx) >= Math.abs(dy) ? (dx * s >= 0 ? 'right' : 'left') : dy * s >= 0 ? 'down' : 'up';
      }
      plates.push(paintPlate(geo, l, design, data, tri, triDir));
    }
  }
  return { lines: out.join(''), labels: plates.join('') };
}

/** Dashed constraint line between two associations that share an end ({xor}, UML 2.5.1 §7.6.4). */
export function paintConstraints(geo, layout, model, design) {
  const out = [];
  for (const c of model.constraints) {
    const pick = (other) => model.relations.find((r) => r.elk && ((r.from === c.at && r.to === other) || (r.to === c.at && r.from === other)));
    const rs = c.others.map(pick).filter(Boolean);
    if (rs.length < 2) continue;
    const lines = rs.map((r) => {
      const p = r.elk.parts.flatMap((id, i) => (i ? layout.edges[id].points.slice(1) : layout.edges[id].points));
      return r.elk.src === c.at ? p : [...p].reverse();
    });
    // a point on each line, a share of the way out from the shared end
    const at = (line, share) => {
      let left = share * line.slice(1).reduce((n, q, i) => n + Math.hypot(q[0] - line[i][0], q[1] - line[i][1]), 0);
      for (let i = 1; i < line.length; i++) {
        const [a, b] = [line[i - 1], line[i]];
        const seg = Math.hypot(b[0] - a[0], b[1] - a[1]);
        if (left <= seg) return [a[0] + ((b[0] - a[0]) * left) / seg, a[1] + ((b[1] - a[1]) * left) / seg];
        left -= seg;
      }
      return line.at(-1);
    };
    const w = tw(c.text, 'mono', design) + 8;
    const h = lineH('mono', design) + 2;
    const hit = (b) => [...geo.data.texts, ...geo.data.nodes].some((t) => b.x < t.x + t.w && t.x < b.x + b.w && b.y < t.y + t.h && t.y < b.y + b.h);
    // the first share whose label plate is clear of every text and box, else the last one tried
    let pts;
    let plate;
    for (const share of [0.4, 0.55, 0.3, 0.7, 0.2, 0.45]) {
      pts = lines.map((l) => at(l, share));
      const mid = [(pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2];
      plate = { x: mid[0] - w / 2, y: mid[1] - h / 2, w, h, text: c.text, role: 'mono' };
      if (!hit(plate)) break;
    }
    for (let i = 1; i < pts.length; i++) out.push(`<path class="c-constraint" d="M${r1(pts[i - 1][0])} ${r1(pts[i - 1][1])} L${r1(pts[i][0])} ${r1(pts[i][1])}"/>`);
    out.push(paintPlate(geo, plate, design, ''));
  }
  return out.join('');
}
