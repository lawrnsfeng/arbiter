// ELK layered layout behind the engine contract every painter consumes:
// { width, height, nodes:{id:{x,y,w,h,lines}}, groups:{id:{x,y,w,h}}, edges:{id:{points:[[x,y]...], label}} }
import ELK from 'elkjs/lib/elk.bundled.js';
import { textWidth, wrap } from './measure.mjs';

const elk = new ELK();
export const GROUP_TOP = 36;
const LINE = 1.3;
// extra horizontal room for kinds whose shape eats into the text box
const KIND_EXTRA = { decision: 1.6, actor: 1, test: 1, requirement: 1, store: 1 };

export const edgeId = (e, i) => `e${i}`;

/** Node box size from its wrapped label; shared by every engine adapter. */
export function sizeNodes(g, design) {
  const d = design.diagram;
  const fs = d['font-size'];
  const pad = d['node-padding'];
  const out = {};
  for (const n of g.nodes) {
    const extraX = n.kind === 'actor' || n.kind === 'test' ? 18 : n.kind === 'queue' ? 26 : 0;
    const maxText = d['node-max-width'] - 2 * pad - extraX;
    const lines = wrap(n.label ?? n.id, maxText, fs, 2);
    const textW = Math.max(...lines.map((l) => textWidth(l, fs)));
    let w = Math.min(d['node-max-width'], Math.max(d['node-min-width'], textW + 2 * pad + extraX));
    let h = lines.length * fs * LINE + 2 * pad;
    if (n.kind === 'store') h += 10;
    if (n.kind === 'ui') h += 6;
    const k = KIND_EXTRA[n.kind];
    if (n.kind === 'decision') {
      w = Math.round(w * k);
      h = Math.round(h * k);
    }
    out[n.id] = { w: Math.ceil(w), h: Math.ceil(h), lines };
  }
  return out;
}

export function labelSize(text, design) {
  const fs = design.diagram['font-size'] - 1;
  return { w: Math.ceil(textWidth(text, fs) + 12), h: Math.ceil(fs * LINE + 6) };
}

export const MAX_WIDTH = 1000;

/** Lay out in the author's direction; with no direction given, a layout wider than MAX_WIDTH is retried top-down. */
export async function layoutGraph(g, design) {
  const first = await layoutOnce(g, design, g.direction || design.diagram.direction);
  if (g.direction || first.width <= MAX_WIDTH) return first;
  const other = await layoutOnce(g, design, first.direction === 'down' ? 'right' : 'down');
  return other.width < first.width ? other : first;
}

async function layoutOnce(g, design, direction) {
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
      else out.nodes[c.id] = { x: c.x, y: c.y, w: c.width, h: c.height, lines: sizes[c.id].lines };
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
