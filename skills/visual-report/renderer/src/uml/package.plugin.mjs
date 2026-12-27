// @packages: UML 2.5.1 package diagrams (ch. 12; Fowler, UML Distilled ch. 7). Packages are tab folders: with their
// contents drawn inside (name in the tab) or name-only (name in the body); classifiers sit inside packages; relation
// rows draw «import» / «access» / «merge» dependencies, the circle-plus nesting and the class-diagram relations.
import { ID, esc, guil, layoutNested, svgRoot, geometry, useFonts, tw, lineH, text, r1 } from './common.mjs';
import { KINDS, guillemets, stereotypes, relation, relationCell, joinPipe, checkCommon, v, list } from './class-model.mjs';
import { sizeBox, paintBox, sizeNoteEl, paintNoteEl, relationSpecs, paintRelations } from './class-paint.mjs';

const CLASSIFIERS = Object.keys(KINDS).filter((k) => k !== 'object');
const ELEMENT = new RegExp(`^(package|${CLASSIFIERS.join('|')})\\s+(\\S+)$`);
const TAB_PAD = 10;

const directive = {
  name: 'packages',
  describe:
    'A UML 2.5.1 package diagram. `package <id>` rows declare packages; the in cell nests a package or a classifier inside another package, which then draws its contents with its name in the tab (a package with nothing inside shows its name in the body). Classifier rows `class|abstract|interface|enum|datatype|primitive|signal|active <id>` draw name-only boxes; write the visibility in the name (`+ Order`, `- Mapper`). The stereotypes cell adds keywords like «model», «framework» or «subsystem» and property strings like `{uri=…}`. Relation rows read `a <token> b` as in @classes: `..>` with the label «import», «access», «merge» or «use» for package dependencies, `+--` for nesting drawn as the circle-plus at the owner (the alternative to drawing one package inside another), `--|>`, `..|>`, `-->` and `--` between classifiers. `note <id>` rows anchor a comment to the ids in their last cell.',
  args: { id: { required: true, ...ID }, title: { required: true }, direction: { values: ['down', 'right'] } },
  rows: [
    {
      shape: 'element',
      match: 'first cell is "package <id>" or "<kind> <id>" with kind class, abstract, interface, enum, datatype, primitive, signal or active',
      cells: [{ name: '<kind> <id>' }, { name: 'name' }, { name: 'in', optional: true }, { name: 'stereotypes', optional: true }],
    },
    { shape: 'note', match: 'first cell is "note <id>"', cells: [{ name: 'note <id>' }, { name: 'text' }, { name: 'on', optional: true }] },
    { shape: 'relation', match: 'first cell reads "a <token> b"', cells: [{ name: 'a <token> b' }, { name: 'label', optional: true }] },
  ],
  example: [
    '@packages id=layers title="Order service packages"',
    '| package app | Application |',
    '| package web | Web | app |',
    '| package domain | Domain | app |',
    '| class order | + Order | domain |',
    '| class mapper | - OrderMapper | domain |',
    '| interface repo | + OrderRepository | domain |',
    '| package data | Persistence | app |',
    '| class sqlrepo | + SqlOrderRepository | data |',
    '| package util | Utilities |',
    '| web ..> domain | «import» |',
    '| sqlrepo ..|> repo |',
    '| data ..> domain | «access» |',
    '| domain ..> util | «import» |',
  ].join('\n'),
};

function rowShape(cells) {
  joinPipe(cells);
  const c0 = cells[0] ?? '';
  if (/^note\s+\S+$/.test(c0)) return 'note';
  if (ELEMENT.test(c0)) return 'element';
  if (relationCell(c0)) return 'relation';
  return null;
}

function build(rows, args) {
  const model = { id: args.id, title: args.title, direction: args.direction || 'down', elements: [], relations: [], constraints: [], line: rows[0]?.line };
  for (const r of rows) {
    const c = r.cells;
    if (r.shape === 'element') {
      const [, kind, id] = ELEMENT.exec(c[0]);
      const st = stereotypes(c[3]);
      const kw = KINDS[kind] ? [guil(KINDS[kind])] : [];
      model.elements.push({ id, kind, name: guillemets(c[1]), in: v(c[2]), keywords: [...kw, ...st.keywords.filter((k) => !kw.includes(k))], props: st.props, attrs: [], ops: [], box: true, line: r.line });
    } else if (r.shape === 'note') model.elements.push({ id: c[0].split(/\s+/)[1], kind: 'note', name: c[1] || '', on: list(c[2]), keywords: [], props: [], line: r.line });
    else if (r.shape === 'relation') model.relations.push(relation([c[0], c[1]], r.line));
  }
  return model;
}

function check(model, { design }) {
  const { out, seen, err } = checkCommon(model, design, { declare: (id) => `| package ${id} | Name |` });
  for (const e of model.elements) {
    if (e.kind === 'note') for (const id of e.on) if (!seen.has(id)) err(e.line, `note anchored to unknown element "${id}"`, `declare "${id}" or fix the id`);
    if (!e.in) continue;
    const p = seen.get(e.in);
    if (!p) err(e.line, `"${e.id}" is inside unknown package "${e.in}"`, `add "| package ${e.in} | Name |" or fix the in cell`);
    else if (p.kind !== 'package') err(e.line, `"${e.id}" is inside "${e.in}", which is a ${p.kind}, not a package`, 'point the in cell at a package');
    // a package inside itself, directly or through its parents
    for (let q = p, n = 0; q && n <= model.elements.length; q = seen.get(q.in), n++) if (q.id === e.id) {
      err(e.line, `package "${e.id}" ends up inside itself`, 'break the cycle in the in cells');
      break;
    }
  }
  for (const r of model.relations) {
    if (r.error) continue;
    if (r.kind === 'provided' || r.kind === 'required') err(r.line, 'interface balls and sockets belong in @classes', 'draw the interface as a box and use ..|>');
    if (r.kind === 'nesting' && seen.get(r.to)?.in) err(r.line, `"${r.to}" is drawn inside "${seen.get(r.to).in}" and nested with +-- as well`, 'show the nesting one way: the in cell or the circle-plus');
    if (r.kind === 'nesting' && seen.get(r.from) && seen.get(r.from).kind !== 'package') err(r.line, `only a package owns with the circle-plus here; "${r.from}" is a ${seen.get(r.from).kind}`, 'put the package first: | owner +-- part |');
  }
  return out;
}

const ids = (model) => model.elements.filter((e) => e.kind !== 'note').map((e) => e.id);

/** A package: header lines (keywords, name); name in the tab when it holds elements, else in the body. */
function sizePackage(el, design, full, inbound = 0) {
  const head = [...el.keywords.map((t) => ({ t, role: 'mono' })), { t: el.name, role: 'name' }, ...el.props.map((t) => ({ t, role: 'mono' }))];
  const hw = Math.max(...head.map((l) => tw(l.t, l.role, design)));
  const hh = head.reduce((n, l) => n + lineH(l.role, design), 0);
  if (full) {
    const tabW = Math.ceil(hw + 2 * TAB_PAD);
    const tabH = hh + 8;
    return { w: tabW + 24, h: tabH + 40, outerW: tabW + 24, outerH: tabH + 40, head, tabW, tabH, full, inset: { top: tabH, right: 0 }, padding: { top: tabH + 16, left: 16, right: 16, bottom: 16 } };
  }
  const tabH = 12;
  const tabW = 32;
  // room right of the tab for every line arriving on top, 22px apart
  const w = Math.max(design.diagram['node-min-width'], Math.ceil(hw + 32), tabW + 20 + 22 * Math.max(0, inbound - 1));
  const h = tabH + hh + 20;
  return { w, h, outerW: w, outerH: h, head, tabW, tabH, full, inset: { top: tabH, right: 0 } };
}

/** The body (under every line) and the tab with the header (over them: a line entering the package passes behind its name). */
function paintPackage(geo, id, s, n, parent, design) {
  // the body is the package lines connect to; the tab is its own outline, which lines must not cross
  geo.node(id, n.x, n.y + s.tabH, n.w, n.h - s.tabH, parent);
  geo.node(`${id}~tab`, n.x, n.y, s.tabW, s.tabH, id);
  const owner = s.full ? `${id}~tab` : id;
  const body = `<rect class="box p-body${s.full ? ' p-full' : ''}" x="${r1(n.x)}" y="${r1(n.y + s.tabH)}" width="${r1(n.w)}" height="${r1(n.h - s.tabH)}"/>`;
  const out = [`<rect class="box p-tab" x="${r1(n.x)}" y="${r1(n.y)}" width="${s.tabW}" height="${s.tabH + 1}"/>`];
  // header lines: centred in the tab when the package shows its contents, centred in the body when it shows its name only
  const cx = s.full ? n.x + s.tabW / 2 : n.x + n.w / 2;
  let y = s.full ? n.y + 4 : n.y + s.tabH + (n.h - s.tabH - s.head.reduce((k, l) => k + lineH(l.role, design), 0)) / 2;
  for (const l of s.head) {
    const lh = lineH(l.role, design);
    y += lh;
    out.push(text(geo, l.t, cx, y - lh * 0.28, l.role, design, { anchor: 'middle', owner }));
  }
  // a name-only package's name sits in its body, which then also goes over the lines
  return s.full ? { body, tab: out.join('') } : { body: '', tab: body + out.join('') };
}

async function render(model, design) {
  useFonts(design);
  const geo = geometry();
  const parents = new Set(model.elements.map((e) => e.in).filter(Boolean));
  const byId = new Map(model.elements.map((e) => [e.id, e]));
  // the package an element is drawn inside; none on a nesting cycle (check reports it), so the layout stays a tree
  const cyclic = (e) => {
    const seen = new Set();
    for (let q = e; q?.in; q = byId.get(q.in)) {
      if (seen.has(q.id)) return true;
      seen.add(q.id);
    }
    return false;
  };
  const inside = (e) => (e.in && byId.get(e.in)?.kind === 'package' && !cyclic(e) ? e.in : undefined);
  const sizes = {};
  const inbound = (id) => model.relations.filter((r) => !r.error && ((r.to === id && r.kind !== 'generalization') || (r.from === id && r.kind === 'generalization'))).length;
  for (const e of model.elements) sizes[e.id] = e.kind === 'package' ? sizePackage(e, design, parents.has(e.id), inbound(e.id)) : e.kind === 'note' ? sizeNoteEl(e, design) : sizeBox(e, design);
  const rels = model.relations.filter((r) => !r.error && sizes[r.from] && sizes[r.to] && r.kind !== 'provided' && r.kind !== 'required');
  // dependencies set the reading order of a package diagram, so a realization runs with them; inheritance stays a tree
  const { edges, ports } = relationSpecs(rels, design, model.direction, { tree: ['generalization'] });
  const anchors = model.elements.filter((e) => e.kind === 'note').flatMap((e) => e.on.filter((id) => sizes[id]).map((id, i) => ({ id: `${e.id}~a${i}`, from: e.id, to: id })));
  const layout = await layoutNested(
    {
      nodes: model.elements.map((e) => ({ id: e.id, w: sizes[e.id].outerW, h: sizes[e.id].outerH, parent: inside(e), padding: sizes[e.id].padding, ports: ports[e.id] })),
      edges: [...edges, ...anchors],
    },
    design,
    { direction: model.direction, options: { 'elk.separateConnectedComponents': 'false' } },
  );
  // containers first, so what they hold paints over them
  const depth = (e) => (inside(e) ? 1 + depth(byId.get(e.in)) : 0);
  const body = [];
  const tabs = [];
  for (const e of [...model.elements].sort((a, b) => depth(a) - depth(b))) {
    const n = layout.nodes[e.id];
    const s = sizes[e.id];
    if (e.kind === 'note') {
      body.push(`<g class="c-note">${paintNoteEl(geo, e.id, s, n.x, n.y, design)}</g>`);
      continue;
    }
    if (e.kind === 'package') {
      const p = paintPackage(geo, e.id, s, n, inside(e) ?? null, design);
      const g = (x) => `<g class="n k-package" data-node="${esc(e.id)}"><title>${esc(e.name)}</title>${x}</g>`;
      if (p.body) body.push(g(p.body));
      tabs.push(g(p.tab));
      continue;
    }
    const inner = paintBox({ node: (id, x, y, w, h) => geo.node(id, x, y, w, h, inside(e) ?? null), text: geo.text }, e.id, e, s, n.x, n.y, design);
    tabs.push(`<g class="n k-${e.kind}" data-node="${esc(e.id)}"><title>${esc(e.name)}</title>${inner}</g>`);
  }
  const anchorsSvg = anchors.map((a) => layout.edges[a.id]).filter((e) => e?.points.length > 1).map((e) => `<path class="u-anchor" d="M${e.points.map((p) => `${r1(p[0])} ${r1(p[1])}`).join(' L')}"/>`);
  const rel = paintRelations(geo, layout, rels, sizes, design, `uml-${model.id}`);
  geo.data.width = layout.width;
  geo.data.height = layout.height;
  const svg = svgRoot({ gid: `uml-${model.id}`, type: 'packages', width: layout.width, height: layout.height, title: model.title, desc: twin(model).join(' '), body: `${body.join('')}${anchorsSvg.join('')}${rel.lines}${tabs.join('')}${rel.labels}` });
  return { svg, geometry: geo.data };
}

const KIND_WORD = { package: 'package', class: 'class', abstract: 'abstract class', interface: 'interface', enum: 'enumeration', datatype: 'data type', primitive: 'primitive type', signal: 'signal', active: 'active class' };

function twin(model) {
  const name = new Map(model.elements.map((e) => [e.id, e.name]));
  const out = [];
  for (const e of model.elements) {
    if (e.kind === 'note') out.push(`Note${e.on.length ? ` on ${e.on.map((id) => name.get(id) ?? id).join(', ')}` : ''}: ${e.name}`);
    else out.push(`${e.name}: ${KIND_WORD[e.kind]}${e.keywords.filter((k) => k !== guil(KINDS[e.kind] ?? '')).map((k) => ` ${k}`).join('')}${e.in ? `, in ${name.get(e.in) ?? e.in}` : ''}`);
  }
  for (const r of model.relations) {
    if (r.error) continue;
    const [a, b] = [name.get(r.from) ?? r.from, name.get(r.to) ?? r.to];
    const verb = { dependency: 'depends on', nesting: 'owns', generalization: 'specializes', realization: 'realizes', association: 'is associated with', aggregation: 'aggregates', composition: 'is composed of', link: 'is linked to' }[r.kind];
    out.push(`${a} ${verb} ${b}${r.label ? ` ${r.label}` : ''}`);
  }
  return out;
}

export default { directive, rowShape, build, check, ids, render, twin, orthogonal: true };
