// Paints an engine layout as SVG in the house look. Colour comes only from classes resolved by page CSS.
import { esc } from './escape.mjs';
import { edgeId } from './layout-elk.mjs';
import { PHONE_WIDTH } from './measure.mjs';

const px = (v) => Number.parseFloat(v) || 0;
const r1 = (n) => Math.round(n * 10) / 10;
const BADGE = { added: '+', modified: '~', removed: '−' };
const LEGEND = { added: 'added', modified: 'changed', removed: 'removed' };

/** Text twin: one line per edge, grouped nodes named once per group; isolated nodes listed. */
export function twin(g) {
  const label = Object.fromEntries(g.nodes.map((n) => [n.id, n.label || n.id]));
  const lines = [];
  for (const gr of g.groups || []) {
    const members = g.nodes.filter((n) => n.group === gr.id).map((n) => label[n.id]);
    if (members.length) lines.push(`In ${gr.label || gr.id}: ${members.join(', ')}`);
  }
  for (const n of g.nodes) if (n.change) lines.push(`${label[n.id]}: ${n.change}`);
  for (const e of g.edges) lines.push(`${label[e.from]} → ${label[e.to]}${e.label ? `: ${e.label}` : ''}`);
  const linked = new Set(g.edges.flatMap((e) => [e.from, e.to]));
  for (const n of g.nodes) if (!linked.has(n.id) && !n.group) lines.push(`${label[n.id]} (no links)`);
  return lines;
}

/** Drop repeated and collinear points (ELK sometimes emits sub-pixel jogs). */
function simplify(points) {
  const p = [];
  for (const [x, y] of points) {
    const last = p.at(-1);
    if (last && Math.abs(last[0] - x) < 1.5 && Math.abs(last[1] - y) < 1.5) continue;
    p.push([x, y]);
  }
  for (let i = 1; i < p.length - 1; i++) {
    const [a, b, c] = [p[i - 1], p[i], p[i + 1]];
    const sameX = Math.abs(a[0] - b[0]) < 1.5 && Math.abs(b[0] - c[0]) < 1.5;
    const sameY = Math.abs(a[1] - b[1]) < 1.5 && Math.abs(b[1] - c[1]) < 1.5;
    if (sameX || sameY) {
      p.splice(i, 1);
      i--;
    }
  }
  return p;
}

/** Polyline with each bend rounded by a quadratic arc of radius r (clamped to half the shorter leg). */
export function roundedPath(points, r) {
  const p = simplify(points);
  if (p.length < 2) return '';
  let d = `M${r1(p[0][0])} ${r1(p[0][1])}`;
  for (let i = 1; i < p.length - 1; i++) {
    const [a, b, c] = [p[i - 1], p[i], p[i + 1]];
    const l1 = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const l2 = Math.hypot(c[0] - b[0], c[1] - b[1]);
    const k = Math.min(r, l1 / 2, l2 / 2);
    const s = [b[0] - ((b[0] - a[0]) / l1) * k, b[1] - ((b[1] - a[1]) / l1) * k];
    const e = [b[0] + ((c[0] - b[0]) / l2) * k, b[1] + ((c[1] - b[1]) / l2) * k];
    d += ` L${r1(s[0])} ${r1(s[1])} Q${r1(b[0])} ${r1(b[1])} ${r1(e[0])} ${r1(e[1])}`;
  }
  const z = p.at(-1);
  return `${d} L${r1(z[0])} ${r1(z[1])}`;
}

/** Move an edge end lying on a diamond's bounding box onto the diamond, along the box side's normal. */
function toDiamond(p, b) {
  if (!b) return;
  const cx = b.x + b.w / 2;
  const cy = b.y + b.h / 2;
  const onSide = Math.abs(p[0] - b.x) < 1.5 || Math.abs(p[0] - b.x - b.w) < 1.5;
  if (onSide) p[0] = cx + Math.sign(p[0] - cx) * (b.w / 2) * Math.max(0, 1 - Math.abs(p[1] - cy) / (b.h / 2));
  else p[1] = cy + Math.sign(p[1] - cy) * (b.h / 2) * Math.max(0, 1 - Math.abs(p[0] - cx) / (b.w / 2));
}

function shape(n, b, rad, clipId) {
  const { x, y, w, h } = b;
  const rect = (cls = 'box', rx = rad) => `<rect class="${cls}" x="${r1(x)}" y="${r1(y)}" width="${r1(w)}" height="${r1(h)}" rx="${rx}"/>`;
  switch (n.kind) {
    case 'store': {
      const ry = 6;
      return `<path class="box" d="M${r1(x)} ${r1(y + ry)} A${r1(w / 2)} ${ry} 0 0 1 ${r1(x + w)} ${r1(y + ry)} V${r1(y + h - ry)} A${r1(w / 2)} ${ry} 0 0 1 ${r1(x)} ${r1(y + h - ry)} Z"/><path class="rule" d="M${r1(x)} ${r1(y + ry)} A${r1(w / 2)} ${ry} 0 0 0 ${r1(x + w)} ${r1(y + ry)}"/>`;
    }
    case 'queue':
      return `${rect('box', 2)}${[10, 16, 22].map((o) => `<path class="rule" d="M${r1(x + w - o)} ${r1(y + 4)} V${r1(y + h - 4)}"/>`).join('')}`;
    case 'ui':
      return `${rect()}<path class="rule" d="M${r1(x)} ${r1(y + 8)} H${r1(x + w)}"/>`;
    case 'external':
      return rect('box dashed');
    case 'actor': {
      const cx = x + 13;
      const cy = y + h / 2;
      return `${rect()}<circle class="glyph-line" cx="${r1(cx)}" cy="${r1(cy - 5)}" r="3.5"/><path class="glyph-line" d="M${r1(cx - 5)} ${r1(cy + 7)} Q${r1(cx)} ${r1(cy - 2)} ${r1(cx + 5)} ${r1(cy + 7)}"/>`;
    }
    case 'decision':
      return `<path class="box" d="M${r1(x + w / 2)} ${r1(y)} L${r1(x + w)} ${r1(y + h / 2)} L${r1(x + w / 2)} ${r1(y + h)} L${r1(x)} ${r1(y + h / 2)} Z"/>`;
    case 'state':
      return rect('box', r1(h / 2));
    case 'requirement':
      // the accent rail is clipped to the box outline, so it follows the rounded corners
      return `<clipPath id="${esc(clipId)}"><rect x="${r1(x)}" y="${r1(y)}" width="${r1(w)}" height="${r1(h)}" rx="${rad}"/></clipPath>${rect()}<rect class="bar" x="${r1(x)}" y="${r1(y)}" width="5" height="${r1(h)}" clip-path="url(#${esc(clipId)})"/>`;
    case 'test':
      return `${rect()}<text class="glyph" x="${r1(x + 9)}" y="${r1(y + h / 2 + 4)}">✔</text>`;
    default:
      return rect();
  }
}

/** Tag line, wrapped name and mono sublabel, centred as one block in the shape's text area. */
function nodeText(n, b, fs) {
  const shift = n.kind === 'actor' || n.kind === 'test' ? 9 : n.kind === 'queue' ? -13 : 0;
  const cx = r1(b.x + b.w / 2 + shift);
  const lh = fs * 1.3;
  const tagH = b.tag ? (fs - 3) * 1.5 : 0;
  const subH = b.sub ? (fs - 2) * 1.5 : 0;
  let y = b.y + b.h / 2 - (tagH + b.lines.length * lh + subH) / 2 + (n.kind === 'ui' ? 4 : 0) + (n.kind === 'store' ? 3 : 0);
  const out = [];
  if (b.tag) out.push(`<text class="ktag" x="${cx}" y="${r1(y + (fs - 3) * 1.05)}" text-anchor="middle">${esc(b.tag)}</text>`);
  y += tagH;
  const cls = n.change === 'removed' ? 'label strike' : 'label';
  out.push(
    `<text class="${cls}" x="${cx}" y="${r1(y + fs * 0.95)}" text-anchor="middle">${b.lines.map((l, i) => `<tspan x="${cx}" dy="${i ? r1(lh) : 0}">${esc(l)}</tspan>`).join('')}</text>`,
  );
  y += b.lines.length * lh;
  if (b.sub) out.push(`<text class="sub" x="${cx}" y="${r1(y + (fs - 2) * 1.15)}" text-anchor="middle">${esc(b.sub)}</text>`);
  return out.join('');
}

/** Changed nodes in row order; their 1-based position is the number on the node and in the change list. */
export const changed = (g) => g.nodes.filter((n) => n.change);

/**
 * The graph's SVG; a layout carrying a `narrow` (top-down) variant paints both, `vr-wide` and `vr-narrow`, and page
 * CSS shows one by screen width. The narrow copy suffixes its element ids with `-n`, so ids stay unique.
 */
export function paintGraph(layout, g, design) {
  if (!layout.narrow) return paintOne(layout, g, design, '', '');
  return paintOne(layout, g, design, '', ' vr-wide') + paintOne(layout.narrow, g, design, '-n', ' vr-narrow');
}

function paintOne(layout, g, design, suffix, variant) {
  const d = design.diagram;
  const fs = d['font-size'];
  const rad = px(design.radius.md);
  const nid = g.id || 'g';
  const gid = nid + suffix;
  const marked = changed(g);
  const changing = marked.length > 0;
  const number = new Map(marked.map((n, i) => [n.id, i + 1]));
  // with change marks, everything more than one link away from a change fades
  const near = new Set(marked.map((n) => n.id));
  for (const e of g.edges) if (number.has(e.from) || number.has(e.to)) near.add(e.from).add(e.to);
  const counts = Object.fromEntries(['added', 'modified', 'removed'].map((c) => [c, marked.filter((n) => n.change === c).length]));
  const legendH = changing ? 30 : 0;
  // the legend's 110px slots may be wider than a narrow layout
  const W = Math.ceil(Math.max(layout.width, Object.values(counts).filter(Boolean).length * 110));
  const H = Math.ceil(layout.height) + legendH;
  const parts = [];
  parts.push(
    // role=group, not img: page.js makes the nodes buttons, and an img hides its children from screen readers
    `<svg xmlns="http://www.w3.org/2000/svg" class="vr-graph${changing ? ' changing' : ''}${variant}${W > PHONE_WIDTH ? ' vr-x' : ''}" role="group" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-labelledby="${esc(gid)}-t ${esc(gid)}-d">`,
    `<title id="${esc(gid)}-t">${esc(g.title || nid)}</title><desc id="${esc(gid)}-d">${esc(twin(g).join('; '))}</desc>`,
    `<defs><marker id="${esc(gid)}-ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path class="arrow" d="M0 0 L10 5 L0 10 Z"/></marker>` +
      `<marker id="${esc(gid)}-ahe" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path class="arrow em" d="M0 0 L10 5 L0 10 Z"/></marker></defs>`,
  );
  for (const gr of g.groups || []) {
    const b = layout.groups[gr.id];
    if (!b) continue;
    parts.push(
      `<g class="grp" data-group="${esc(gr.id)}"><rect class="grp-box" x="${r1(b.x)}" y="${r1(b.y)}" width="${r1(b.w)}" height="${r1(b.h)}" rx="${rad}"/><text class="grp-label" x="${r1(b.x + 10)}" y="${r1(b.y + 20)}">${esc(gr.label || gr.id)}</text></g>`,
    );
  }
  const kindOf = Object.fromEntries(g.nodes.map((n) => [n.id, n.kind]));
  const labels = [];
  g.edges.forEach((e, i) => {
    const le = layout.edges[edgeId(e, i)];
    if (!le) return;
    const pts = le.points.map((p) => [...p]);
    if (kindOf[e.from] === 'decision') toDiamond(pts[0], layout.nodes[e.from]);
    if (kindOf[e.to] === 'decision') toDiamond(pts.at(-1), layout.nodes[e.to]);
    const emph = e.style === 'emphasis';
    const faded = changing && !emph && !number.has(e.from) && !number.has(e.to);
    const ends = `data-from="${esc(e.from)}" data-to="${esc(e.to)}"`;
    const cls = ['edge', e.style === 'dashed' ? 'dashed' : '', emph ? 'em' : '', faded ? 'faded' : ''].filter(Boolean).join(' ');
    parts.push(`<path class="${cls}" ${ends} d="${roundedPath(pts, d['edge-radius'])}" marker-end="url(#${esc(gid)}-${emph ? 'ahe' : 'ah'})"/>`);
    if (e.label && le.label) {
      const l = le.label;
      labels.push(
        `<g class="elabel${faded ? ' faded' : ''}" ${ends}><rect x="${r1(l.x)}" y="${r1(l.y)}" width="${r1(l.w)}" height="${r1(l.h)}" rx="2"/><text x="${r1(l.x + l.w / 2)}" y="${r1(l.y + l.h / 2 + (fs - 1) * 0.35)}" text-anchor="middle">${esc(e.label)}</text></g>`,
      );
    }
  });
  for (const n of g.nodes) {
    const b = layout.nodes[n.id];
    if (!b) continue;
    const cls = ['n', `n-${n.kind || 'service'}`, n.change ? `ch-${n.change}` : changing && !near.has(n.id) ? 'faded' : '', n.emph ? 'emph' : ''].filter(Boolean).join(' ');
    let badge = '';
    if (n.change) {
      const bx = b.x + b.w - 2;
      const by = b.y + 2;
      badge = `<circle class="badge" cx="${r1(bx)}" cy="${r1(by)}" r="8"/><text class="badge-t" x="${r1(bx)}" y="${r1(by + 4)}" text-anchor="middle">${number.get(n.id)}</text>`;
    }
    parts.push(`<g id="${esc(nid)}${suffix}-${esc(n.id)}" data-node="${esc(n.id)}" class="${cls}">${shape(n, b, rad, `${gid}-clip-${n.id}`)}${nodeText(n, b, fs)}${badge}</g>`);
  }
  parts.push(...labels); // after nodes, so a label overlapping a node shows instead of hiding
  if (changing) {
    let x = 8;
    const y = layout.height + 18;
    for (const c of ['added', 'modified', 'removed'].filter((c) => counts[c])) {
      parts.push(
        `<g class="legend ch-${c}"><circle class="badge" cx="${x + 8}" cy="${y - 4}" r="7"/><text class="badge-t" x="${x + 8}" y="${y}" text-anchor="middle">${BADGE[c]}</text><text class="legend-t" x="${x + 20}" y="${y}">${counts[c]} ${LEGEND[c]}</text></g>`,
      );
      x += 110;
    }
  }
  parts.push('</svg>');
  return parts.join('');
}
