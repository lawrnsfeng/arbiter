// dagre behind the renderer's layout contract (bake-off only; ELK is the shipped engine).
import dagre from '@dagrejs/dagre';
import { sizeNodes, labelSize, edgeId } from '../../../../skills/visual-report/renderer/src/layout-elk.mjs';

export async function layout(g, design) {
  const d = design.diagram;
  const sizes = sizeNodes(g, design);
  const gr = new dagre.graphlib.Graph({ compound: true, multigraph: true });
  gr.setGraph({
    rankdir: (g.direction || d.direction) === 'down' ? 'TB' : 'LR',
    nodesep: d['node-gap'],
    ranksep: d['layer-gap'],
    edgesep: 10,
    marginx: 8,
    marginy: 8,
  });
  gr.setDefaultEdgeLabel(() => ({}));
  for (const x of g.groups || []) gr.setNode(x.id, {});
  for (const n of g.nodes) {
    gr.setNode(n.id, { width: sizes[n.id].w, height: sizes[n.id].h });
    if (n.group) gr.setParent(n.id, n.group);
  }
  g.edges.forEach((e, i) => {
    const ls = e.label ? labelSize(e.label, design) : { w: 0, h: 0 };
    gr.setEdge(e.from, e.to, { width: ls.w, height: ls.h, labelpos: 'c' }, edgeId(e, i));
  });
  dagre.layout(gr);
  // dagre has no cluster padding option; its cluster box keeps ~24-56 px around children, which holds the label.
  const out = { nodes: {}, groups: {}, edges: {} };
  for (const x of g.groups || []) {
    const c = gr.node(x.id);
    if (!c || c.width == null) continue;
    out.groups[x.id] = { x: c.x - c.width / 2, y: c.y - c.height / 2, w: c.width, h: c.height };
  }
  for (const n of g.nodes) {
    const c = gr.node(n.id);
    out.nodes[n.id] = { x: c.x - c.width / 2, y: c.y - c.height / 2, w: c.width, h: c.height, lines: sizes[n.id].lines };
  }
  g.edges.forEach((e, i) => {
    const ed = gr.edge({ v: e.from, w: e.to, name: edgeId(e, i) });
    out.edges[edgeId(e, i)] = {
      points: ed.points.map((p) => [p.x, p.y]),
      label: e.label ? { x: ed.x - ed.width / 2, y: ed.y - ed.height / 2, w: ed.width, h: ed.height } : null,
    };
  });
  return normalise(out);
}

/** Shift everything so the top-left is (8,8) and size the canvas to fit. */
export function normalise(out) {
  const xs = [];
  const ys = [];
  const box = (b) => { xs.push(b.x, b.x + b.w); ys.push(b.y, b.y + b.h); };
  Object.values(out.nodes).forEach(box);
  Object.values(out.groups).forEach(box);
  for (const e of Object.values(out.edges)) {
    for (const [x, y] of e.points) { xs.push(x); ys.push(y); }
    if (e.label) box(e.label);
  }
  const dx = 8 - Math.min(...xs);
  const dy = 8 - Math.min(...ys);
  const mv = (b) => { b.x += dx; b.y += dy; };
  Object.values(out.nodes).forEach(mv);
  Object.values(out.groups).forEach(mv);
  for (const e of Object.values(out.edges)) {
    e.points = e.points.map(([x, y]) => [x + dx, y + dy]);
    if (e.label) mv(e.label);
  }
  out.width = Math.ceil(Math.max(...xs) + dx + 8);
  out.height = Math.ceil(Math.max(...ys) + dy + 8);
  return out;
}
