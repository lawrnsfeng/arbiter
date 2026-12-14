// IR → D2 text, rendered by D2's wasm build with its own look (reference column).
import { D2 } from '@terrastruct/d2';

const SHAPE = { store: 'cylinder', decision: 'diamond', state: 'oval', queue: 'queue', actor: 'person', external: 'cloud' };
const q = (s) => `"${String(s).replace(/["\\]/g, '\\$&')}"`;

export function toD2(g) {
  const lines = [`direction: ${g.direction === 'down' ? 'down' : 'right'}`];
  const path = Object.fromEntries(g.nodes.map((n) => [n.id, n.group ? `${n.group}.${n.id}` : n.id]));
  for (const x of g.groups || []) lines.push(`${x.id}: ${q(x.label || x.id)}`);
  for (const n of g.nodes) {
    const attrs = [];
    if (SHAPE[n.kind]) attrs.push(`shape: ${SHAPE[n.kind]}`);
    if (n.change === 'removed') attrs.push('style.stroke-dash: 3', 'style.opacity: 0.55');
    if (n.change === 'added') attrs.push('style.stroke: "#009e73"', 'style.stroke-width: 3');
    if (n.change === 'modified') attrs.push('style.stroke: "#e69f00"', 'style.stroke-width: 3');
    lines.push(`${path[n.id]}: ${q(n.label || n.id)}${attrs.length ? ` {\n  ${attrs.join('\n  ')}\n}` : ''}`);
  }
  for (const e of g.edges) {
    const attrs = e.style === 'dashed' ? ' {style.stroke-dash: 3}' : e.style === 'emphasis' ? ' {style.stroke-width: 3}' : '';
    lines.push(`${path[e.from]} -> ${path[e.to]}${e.label ? `: ${q(e.label)}` : ''}${attrs}`);
  }
  return lines.join('\n');
}

let d2;
export async function render(g) {
  d2 ??= new D2();
  return d2.renderSVG(toD2(g));
}
export async function dispose() {
  await d2?.dispose();
}
