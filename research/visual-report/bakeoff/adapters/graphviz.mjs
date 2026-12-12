// Graphviz dot (wasm) behind the renderer's layout contract. Ortho splines; points converted to px, y flipped.
// Ortho routing cannot place edge labels (`label` is dropped, `xlabel` lands on nodes and other labels), so with
// labels: 'node' (default) each labelled edge a→b becomes a→L→b through a label-sized node L that dot reserves room for.
import { Graphviz } from '@hpcc-js/wasm-graphviz';
import { sizeNodes, labelSize, edgeId } from '../../../../skills/visual-report/renderer/src/layout-elk.mjs';
import { normalise } from './dagre.mjs';

const gv = await Graphviz.load();
const q = (s) => `"${String(s).replace(/["\\]/g, '\\$&')}"`;
const IN = 72; // points per inch; 1pt = 1px here

const LBL = (i) => `__l${i}`;

export function toDot(g, design, { labels = 'node' } = {}) {
  const d = design.diagram;
  const sizes = sizeNodes(g, design);
  const fs = d['font-size'];
  const lines = [
    `digraph G {`,
    `rankdir=${(g.direction || d.direction) === 'down' ? 'TB' : 'LR'}; splines=ortho; nodesep=${d['node-gap'] / IN}; ranksep=${d['layer-gap'] / IN}; pad=0.1;`,
    `node [shape=box, fixedsize=true, fontsize=${fs}, fontname="Arial"]; edge [fontsize=${fs - 1}, fontname="Arial"];`,
  ];
  const node = (n) => `${q(n.id)} [width=${sizes[n.id].w / IN}, height=${sizes[n.id].h / IN}, label=""];`;
  const groupOf = Object.fromEntries(g.nodes.map((n) => [n.id, n.group]));
  const lnode = (e, i) => {
    const ls = labelSize(e.label, design);
    return `${q(LBL(i))} [width=${ls.w / IN}, height=${ls.h / IN}, label="", shape=box, fixedsize=true];`;
  };
  const viaNode = (e) => labels === 'node' && e.label;
  for (const x of g.groups || []) {
    lines.push(`subgraph ${q(`cluster_${x.id}`)} { label=${q(x.label || x.id)}; labeljust=l; fontsize=${fs}; margin=${d['group-padding']};`);
    for (const n of g.nodes.filter((n) => n.group === x.id)) lines.push(`  ${node(n)}`);
    // a label node of an edge inside one group stays in that group
    g.edges.forEach((e, i) => { if (viaNode(e) && groupOf[e.from] === x.id && groupOf[e.to] === x.id) lines.push(`  ${lnode(e, i)}`); });
    lines.push('}');
  }
  for (const n of g.nodes.filter((n) => !n.group || !(g.groups || []).some((x) => x.id === n.group))) lines.push(node(n));
  g.edges.forEach((e, i) => {
    if (viaNode(e)) {
      if (!(groupOf[e.from] && groupOf[e.from] === groupOf[e.to])) lines.push(lnode(e, i));
      lines.push(`${q(e.from)} -> ${q(LBL(i))} [id=${q(`${edgeId(e, i)}a`)}, arrowhead=none];`);
      lines.push(`${q(LBL(i))} -> ${q(e.to)} [id=${q(`${edgeId(e, i)}b`)}];`);
    } else {
      lines.push(`${q(e.from)} -> ${q(e.to)} [id=${q(edgeId(e, i))}${e.label ? `, xlabel=${q(e.label)}` : ''}];`);
    }
  });
  lines.push('}');
  return lines.join('\n');
}

export async function layout(g, design, opts = {}) {
  const sizes = sizeNodes(g, design);
  const j = JSON.parse(gv.layout(toDot(g, design, opts), 'json', 'dot'));
  const H = Number(j.bb.split(',')[3]);
  const pt = (s) => { const [x, y] = s.split(',').map(Number); return [x, H - y]; };
  const out = { nodes: {}, groups: {}, edges: {} };
  const lnodes = {};
  for (const o of j.objects || []) {
    if (o.name.startsWith('cluster_')) {
      const [x1, y1, x2, y2] = o.bb.split(',').map(Number);
      out.groups[o.name.slice(8)] = { x: x1, y: H - y2, w: x2 - x1, h: y2 - y1 };
      continue;
    }
    const [cx, cy] = pt(o.pos);
    const w = o.width * IN;
    const h = o.height * IN;
    if (o.name.startsWith('__l')) lnodes[o.name] = { x: cx - w / 2, y: cy - h / 2, w, h };
    else out.nodes[o.name] = { x: cx - w / 2, y: cy - h / 2, w, h, lines: sizes[o.name].lines };
  }
  const byId = new Map((j.edges || []).map((e) => [e.id, e]));
  // cubic B-spline control points: segment ends are every 3rd point; ortho/polyline segments are straight.
  const path = (ge) => {
    let tip = null;
    const ctrl = [];
    for (const tok of ge.pos.split(' ')) {
      if (tok.startsWith('e,')) tip = pt(tok.slice(2));
      else if (!tok.startsWith('s,')) ctrl.push(pt(tok));
    }
    const pts = ctrl.filter((_, k) => k % 3 === 0);
    if (tip) pts.push(tip);
    return pts;
  };
  g.edges.forEach((e, i) => {
    const id = edgeId(e, i);
    const lb = lnodes[LBL(i)];
    if (lb) {
      // the two halves meet under the label pill, which the painter draws on top
      out.edges[id] = { points: [...path(byId.get(`${id}a`)), ...path(byId.get(`${id}b`))], label: lb };
      return;
    }
    const ge = byId.get(id);
    let label = null;
    if (e.label && (ge.xlp || ge.lp)) {
      const [lx, ly] = pt(ge.xlp || ge.lp);
      const ls = labelSize(e.label, design);
      label = { x: lx - ls.w / 2, y: ly - ls.h / 2, w: ls.w, h: ls.h };
    }
    out.edges[id] = { points: path(ge), label };
  });
  return normalise(out);
}
