// IR → Mermaid flowchart text, rendered by beautiful-mermaid with its own look (reference column).
import { renderMermaidSVG } from 'beautiful-mermaid';

const SHAPE = {
  store: (l) => `[(${l})]`,
  decision: (l) => `{${l}}`,
  state: (l) => `([${l}])`,
  queue: (l) => `[[${l}]]`,
  external: (l) => `>${l}]`,
};
const txt = (s) => `"${String(s).replace(/"/g, '#quot;')}"`;

export function toMermaid(g) {
  const lines = [`flowchart ${g.direction === 'down' ? 'TD' : 'LR'}`];
  const node = (n) => `  ${n.id}${(SHAPE[n.kind] || ((l) => `[${l}]`))(txt(n.label || n.id))}`;
  for (const x of g.groups || []) {
    lines.push(`  subgraph ${x.id}[${txt(x.label || x.id)}]`);
    for (const n of g.nodes.filter((n) => n.group === x.id)) lines.push(`  ${node(n)}`);
    lines.push('  end');
  }
  for (const n of g.nodes.filter((n) => !n.group)) lines.push(node(n));
  for (const e of g.edges) {
    const arrow = e.style === 'dashed' ? '-.->' : e.style === 'emphasis' ? '==>' : '-->';
    lines.push(`  ${e.from} ${arrow}${e.label ? `|${txt(e.label)}|` : ''} ${e.to}`);
  }
  for (const c of ['added', 'modified', 'removed']) {
    const ids = g.nodes.filter((n) => n.change === c).map((n) => n.id);
    if (ids.length) lines.push(`  class ${ids.join(',')} ${c}`);
  }
  return lines.join('\n');
}

export const render = (g) => renderMermaidSVG(toMermaid(g));
