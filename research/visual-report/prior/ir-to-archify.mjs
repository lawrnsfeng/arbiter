// Convert a bake-off graph IR fixture to an archify architecture candidate (layout auto).
import { readFileSync, writeFileSync } from 'node:fs';
const [, , inPath, outPath] = process.argv;
const g = JSON.parse(readFileSync(inPath, 'utf8'));
// Our node kinds -> archify componentType (7 fixed types, common.schema.json $defs.componentType).
const TYPE = { actor: 'external', external: 'external', store: 'database', queue: 'messagebus', ui: 'frontend', service: 'backend', module: 'backend', file: 'backend' };
const VARIANT = { emphasis: 'emphasis', dashed: 'dashed' };
const ir = {
  schema_version: 1,
  diagram_type: 'architecture',
  meta: { title: g.title, output: `archify-${g.id}.html`, quality_profile: 'showcase' },
  layout: { mode: 'auto' },
  components: g.nodes.map((n) => ({ id: n.id, type: TYPE[n.kind] ?? 'backend', label: n.label, ...(n.change && { change: n.change }) })),
  connections: g.edges.map((e, i) => ({ id: `e${i}`, from: e.from, to: e.to, ...(e.label && { label: e.label }), ...(VARIANT[e.style] && { variant: VARIANT[e.style] }) })),
};
const boundaries = g.groups.map((grp) => ({ kind: 'region', label: grp.label, wraps: g.nodes.filter((n) => n.group === grp.id).map((n) => n.id) })).filter((b) => b.wraps.length);
if (boundaries.length) ir.boundaries = boundaries;
writeFileSync(outPath, JSON.stringify(ir, null, 2) + '\n');
