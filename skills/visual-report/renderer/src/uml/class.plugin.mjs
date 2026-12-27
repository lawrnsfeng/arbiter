// @classes: UML 2.5.1 class and object diagrams (ch. 9-11; Fowler, UML Distilled ch. 3, 5, 6).
// Element rows declare classifiers, objects, notes and n-ary diamonds; attr / op rows below an element fill its
// compartments; relation rows `a <token> b` draw associations, generalizations, dependencies and the rest.
import { ID, esc, guil, layoutNested, svgRoot, geometry, useFonts } from './common.mjs';
import { KINDS, guillemets, member, stereotypes, relation, relationCell, joinPipe, checkCommon, token, v, list } from './class-model.mjs';
import { reserveLoops, sizeBox, paintBox, sizeMark, paintMark, sizeNoteEl, paintNoteEl, sizeDiamond, paintDiamond, relationSpecs, paintRelations, paintConstraints } from './class-paint.mjs';

const ELEMENT = new RegExp(`^(${Object.keys(KINDS).join('|')}|note|assoc)\\s+(\\S+)$`);

const directive = {
  name: 'classes',
  describe:
    'A UML 2.5.1 class or object diagram. Element rows: `class|abstract|interface|enum|datatype|primitive|signal|active|object <id>` (an abstract name sets in italic, an active class gets double side bars, an object prints `name : Type` underlined), `note <id>` (a comment, anchored to the ids in its last cell), `assoc <id>` (the diamond of an n-ary association). Rows `attr`, `op` and `resp` under an element fill its attribute, operation and responsibilities compartments in draft order; under an enumeration, attr rows are literals, under an object, slots (`status = paid`). Members are written as UML writes them, `+ / name(in p: T): R [0..1] = x {readOnly}`; `{static}` underlines, `{abstract}` italicises, an attr row `…` marks members left out. A class with no members shows its name only; one with operations only keeps an empty attribute compartment. The stereotypes cell adds keywords (`entity` prints «entity») and property strings (`{leaf}`); the template cell holds the parameters of a template class (`T`), drawn in the dashed box on its corner. Relation rows read `a <token> b`: `--` association, `-->` navigable to b, `<-->` both, `x-->` not navigable at a, `--|>` generalization (b is general; drawn above), `..|>` realization, `..>` dependency (label «use», «create», «call», «instantiate», «bind» <T -> X>), `..` dashed link, `o--` aggregation and `*--` composition (diamond at a, the whole), `+--` nesting (circle-plus at the owner), `-()` provided interface ball with that new id, `-(` required socket (onto an existing ball id: an assembly). Label: association name (`places >` adds the reading triangle), keyword (`<<use>>` prints «use»), or generalization set `{complete, disjoint}`. End cells: `role 0..* {ordered} [qualifier]` at a and at b (a derived end writes `/role`; the qualifier box sits on the class at that end). Class cell of an association: the id of its association class. `constraint <id>` rows draw `{xor}` across the associations from that element to the listed ids. Generalizations into one class share one arrowhead.',
  args: { id: { required: true, ...ID }, title: { required: true }, direction: { values: ['down', 'right'] } },
  rows: [
    {
      shape: 'element',
      match: 'first cell is "<kind> <id>" with kind class, abstract, interface, enum, datatype, primitive, signal, active or object',
      cells: [{ name: '<kind> <id>' }, { name: 'name' }, { name: 'stereotypes', optional: true }, { name: 'template', optional: true }],
    },
    { shape: 'attr', match: 'first cell is "attr" (an attribute, enumeration literal or object slot)', cells: [{ name: 'attr', values: ['attr'] }, { name: 'member' }] },
    { shape: 'op', match: 'first cell is "op"', cells: [{ name: 'op', values: ['op'] }, { name: 'member' }] },
    { shape: 'resp', match: 'first cell is "resp" (a responsibility, in its own compartment)', cells: [{ name: 'resp', values: ['resp'] }, { name: 'text' }] },
    { shape: 'note', match: 'first cell is "note <id>"', cells: [{ name: 'note <id>' }, { name: 'text' }, { name: 'on', optional: true }] },
    { shape: 'assoc', match: 'first cell is "assoc <id>" (n-ary association diamond)', cells: [{ name: 'assoc <id>' }, { name: 'name', optional: true }] },
    { shape: 'constraint', match: 'first cell is "constraint <id>"', cells: [{ name: 'constraint <id>' }, { name: 'text' }, { name: 'between' }] },
    {
      shape: 'relation',
      match: 'first cell reads "a <token> b"',
      cells: [{ name: 'a <token> b' }, { name: 'label', optional: true }, { name: 'a-end', optional: true }, { name: 'b-end', optional: true }, { name: 'class', optional: true }],
    },
  ],
  example: [
    '@classes id=orders title="Orders and their customers"',
    '| abstract customer | Customer |',
    '| attr | + name: String |',
    '| attr | - creditRating: Rating [0..1] |',
    '| op | + {abstract} creditLimit(): Money |',
    '| class corporate | Corporate Customer |',
    '| attr | + contactName: String |',
    '| class personal | Personal Customer |',
    '| attr | + creditCard: String {readOnly} |',
    '| class order | Order |',
    '| attr | + dateReceived: Date [0..1] |',
    '| attr | + isPrepaid: Boolean = false |',
    '| op | + dispatch() |',
    '| op | + close() |',
    '| class line | Order Line |',
    '| attr | + quantity: Integer |',
    '| attr | + price: Money |',
    '| class product | Product |',
    '| corporate --|> customer | {complete, disjoint} |',
    '| personal --|> customer |',
    '| customer -- order | places > | 1 | * |',
    '| order *-- line | | 1 | lineItems * {ordered} |',
    '| line --> product | | * | 1 |',
    '| note n1 | Credit limit depends on the rating. | customer |',
  ].join('\n'),
};

function rowShape(cells) {
  joinPipe(cells);
  const c0 = cells[0] ?? '';
  if (c0 === 'attr' || c0 === 'op' || c0 === 'resp') return c0;
  const m = /^(note|assoc|constraint)\s+\S+$/.exec(c0);
  if (m) return m[1];
  if (ELEMENT.test(c0)) return 'element';
  if (relationCell(c0)) return 'relation';
  return null;
}

function build(rows, args) {
  const model = { id: args.id, title: args.title, direction: args.direction || 'down', elements: [], relations: [], constraints: [], orphans: [], line: rows[0]?.line };
  let last = null;
  for (const r of rows) {
    const c = r.cells;
    if (r.shape === 'element') {
      const [, kind, id] = ELEMENT.exec(c[0]);
      const st = stereotypes(c[2]);
      last = { id, kind, name: guillemets(c[1]), keywords: [...(KINDS[kind] ? [guil(KINDS[kind])] : []), ...st.keywords.filter((k) => k !== guil(KINDS[kind]))], props: st.props, params: v(c[3]), attrs: [], ops: [], resps: [], box: true, line: r.line };
      model.elements.push(last);
    } else if (r.shape === 'attr' || r.shape === 'op' || r.shape === 'resp') {
      if (!last || last.kind === 'note' || last.kind === 'assoc') model.orphans.push({ line: r.line, shape: r.shape, under: last?.kind });
      else if (r.shape === 'resp') last.resps.push({ text: c[1] || '', line: r.line });
      else last[`${r.shape}s`].push({ ...member(c[1] || '', last.kind === 'object'), line: r.line });
    } else if (r.shape === 'note') {
      last = { id: c[0].split(/\s+/)[1], kind: 'note', name: c[1] || '', on: list(c[2]), keywords: [], props: [], attrs: [], ops: [], line: r.line };
      model.elements.push(last);
    } else if (r.shape === 'assoc') {
      last = { id: c[0].split(/\s+/)[1], kind: 'assoc', name: v(guillemets(c[1])), keywords: [], props: [], attrs: [], ops: [], box: true, line: r.line };
      model.elements.push(last);
    } else if (r.shape === 'constraint') model.constraints.push({ at: c[0].split(/\s+/)[1], text: guillemets(c[1] || '{xor}'), others: list(c[2]), line: r.line });
    else if (r.shape === 'relation') model.relations.push(relation(c, r.line));
  }
  // interface balls and sockets are elements named by their relation; a socket onto a ball id is an assembly
  const balls = new Set(model.relations.filter((r) => r.kind === 'provided').map((r) => r.to));
  // each mark follows its owner in model order, so the layout keeps it beside the owner
  const add = (owner, el) => {
    const i = model.elements.findIndex((e) => e.id === owner);
    model.elements.splice(i < 0 ? model.elements.length : i + 1, 0, el);
  };
  for (const r of model.relations) {
    if (r.kind === 'provided') add(r.from, { id: r.to, kind: 'ball', name: r.label || r.to, line: r.line, mark: true });
    if (r.kind === 'required') {
      if (balls.has(r.to)) r.assembly = true;
      else add(r.from, { id: r.to, kind: 'socket', name: r.label || r.to, line: r.line, mark: true });
    }
  }
  return model;
}

function check(model, { design }) {
  const { out, seen, err, warn } = checkCommon(model, design);
  const B = design.budgets;
  for (const o of model.orphans) err(o.line, `${o.shape} row ${o.under ? `under a ${o.under}` : 'before any element'}`, 'put attr and op rows right under the class or object they belong to');
  for (const e of model.elements) {
    if (e.kind === 'note') for (const id of e.on) if (!seen.has(id)) err(e.line, `note anchored to unknown element "${id}"`, `declare "${id}" or fix the id`);
    if (e.kind === 'object' && (e.ops.length || e.resps.length)) err((e.ops[0] ?? e.resps[0]).line, 'an object has no operations or responsibilities', 'write its slots as attr rows (`status = paid`), or make it a class');
    if (e.kind === 'enum' && e.ops.some((o) => /^[^(]*$/.test(o.text))) warn(e.line, 'an op row without parentheses under an enumeration', 'write enumeration literals as attr rows');
    for (const m of [...(e.attrs || []), ...(e.ops || [])]) if (m.text.length > 2 * B['label-chars']) warn(m.line, `member over ${2 * B['label-chars']} characters`, 'shorten the parameter list or drop types the text does not need');
    if (e.params && !['class', 'abstract', 'interface', 'datatype'].includes(e.kind)) err(e.line, `a ${e.kind} cannot be a template`, 'drop the template cell, or make it a class');
  }
  for (const r of model.relations) {
    if (r.error) continue;
    if (r.assocClass) {
      if (!seen.has(r.assocClass)) err(r.line, `association class "${r.assocClass}" is not declared`, `add "| class ${r.assocClass} | Name |"`);
      if (!['association', 'aggregation', 'composition'].includes(r.kind)) err(r.line, `a ${r.kind} cannot have an association class`, 'drop the class cell; only associations have association classes');
    }
    if (r.kind === 'provided' || r.kind === 'required') {
      if (seen.get(r.to)?.box) err(r.line, `"${r.to}" is a declared element; ${token(r.token).kind === 'provided' ? 'a ball' : 'a socket'} names a new interface mark`, `give the mark its own id (for a box, draw "${r.from} ..|> ${r.to}" or "${r.from} ..> ${r.to} | «use»")`);
      if (r.kind === 'provided' && !r.label) err(r.line, 'the ball has no interface name', `write | ${r.from} -() ${r.to} | InterfaceName |`);
      if (r.kind === 'required' && !r.assembly && !r.label) err(r.line, 'the socket has no interface name', `write | ${r.from} -( ${r.to} | InterfaceName |, or point it at a ball id`);
    }
    for (const e of [r.aEnd, r.bEnd]) if (e?.qualifier && !['association', 'aggregation', 'composition'].includes(r.kind)) err(r.line, 'a qualifier sits on an association end', 'move [qualifier] to an association');
  }
  const ids = new Set(model.elements.map((e) => e.id));
  const pairs = new Set(model.relations.flatMap((r) => [`${r.from} ${r.to}`, `${r.to} ${r.from}`]));
  for (const c of model.constraints) {
    if (!ids.has(c.at)) err(c.line, `constraint at unknown element "${c.at}"`, 'name the element the constrained associations share');
    if (c.others.length < 2) err(c.line, 'a constraint between associations names at least two', `write | constraint ${c.at} | {xor} | a, b |`);
    for (const o of c.others) if (!pairs.has(`${c.at} ${o}`)) err(c.line, `no relation between "${c.at}" and "${o}"`, `add | ${c.at} -- ${o} | or fix the id`);
  }
  return out;
}

const ids = (model) => model.elements.filter((e) => e.kind !== 'note').map((e) => e.id);

const SIZE = { note: sizeNoteEl, assoc: sizeDiamond, ball: sizeMark, socket: sizeMark };

async function render(model, design) {
  useFonts(design);
  const geo = geometry();
  const sizes = {};
  for (const e of model.elements) sizes[e.id] = (SIZE[e.kind] || sizeBox)(e, design);
  for (const e of model.elements) if (e.mark) sizes[e.id].ball = true;
  const rels = model.relations.filter((r) => !r.error && sizes[r.from] && sizes[r.to] && (!r.assocClass || sizes[r.assocClass]));
  reserveLoops(rels, sizes, design);
  const { edges, ports, junctions } = relationSpecs(rels, design, model.direction);
  const anchors = model.elements.filter((e) => e.kind === 'note').flatMap((e) => e.on.filter((id) => sizes[id]).map((id, i) => ({ id: `${e.id}~a${i}`, from: e.id, to: id, note: true })));
  const layout = await layoutNested(
    {
      nodes: [...model.elements.map((e) => ({ id: e.id, w: sizes[e.id].outerW, h: sizes[e.id].outerH, ports: ports[e.id] })), ...junctions],
      edges: [...edges, ...anchors],
    },
    design,
    // separate clusters share the layers instead of standing in a row (a row runs far past the width budget)
    { direction: model.direction, options: { 'elk.separateConnectedComponents': 'false' } },
  );
  const body = [];
  for (const e of model.elements) {
    const n = layout.nodes[e.id];
    const s = sizes[e.id];
    const inner =
      e.kind === 'note' ? paintNoteEl(geo, e.id, s, n.x, n.y, design)
      : e.kind === 'assoc' ? paintDiamond(geo, e.id, e, s, n.x, n.y, design)
      : e.mark ? paintMark(geo, e.id, e, s, n.x, n.y, design)
      : paintBox(geo, e.id, e, s, n.x, n.y, design);
    body.push(e.kind === 'note' ? `<g class="c-note">${inner}</g>` : `<g class="n k-${e.kind}" data-node="${esc(e.id)}"><title>${esc(e.name ?? 'association')}</title>${inner}</g>`);
  }
  const anchorsSvg = anchors.map((a) => layout.edges[a.id]).filter((e) => e?.points.length > 1).map((e) => `<path class="u-anchor" d="M${e.points.map((p) => `${p[0]} ${p[1]}`).join(' L')}"/>`);
  const rel = paintRelations(geo, layout, rels, sizes, design, `uml-${model.id}`);
  const cons = paintConstraints(geo, layout, { ...model, relations: rels }, design);
  geo.data.width = layout.width;
  geo.data.height = layout.height;
  const svg = svgRoot({
    gid: `uml-${model.id}`,
    type: 'classes',
    width: layout.width,
    height: layout.height,
    title: model.title,
    desc: twin(model).join(' '),
    body: `${anchorsSvg.join('')}${rel.lines}${body.join('')}${cons}${rel.labels}`,
  });
  return { svg, geometry: geo.data };
}

const KIND_WORD = { class: 'class', abstract: 'abstract class', interface: 'interface', enum: 'enumeration', datatype: 'data type', primitive: 'primitive type', signal: 'signal', active: 'active class', object: 'object' };
const REL_WORD = {
  association: 'association',
  aggregation: 'aggregation (whole to part)',
  composition: 'composition (whole to part)',
  generalization: 'specializes',
  realization: 'realizes',
  dependency: 'depends on',
  link: 'is linked to',
  nesting: 'nests',
  provided: 'provides interface',
  required: 'requires interface',
};

function twin(model) {
  const name = new Map(model.elements.map((e) => [e.id, e.name]));
  const out = [];
  for (const e of model.elements) {
    if (e.kind === 'note') {
      out.push(`Note${e.on.length ? ` on ${e.on.map((id) => name.get(id) ?? id).join(', ')}` : ''}: ${e.name}`);
      continue;
    }
    if (e.mark) continue;
    if (e.kind === 'assoc') {
      out.push(`N-ary association${e.name ? ` ${e.name}` : ''}`);
      continue;
    }
    const kw = e.keywords.filter((k) => k !== guil(KINDS[e.kind] ?? '')).join(' ');
    const head = `${e.name}: ${KIND_WORD[e.kind]}${kw ? ` ${kw}` : ''}${e.props.length ? ` ${e.props.join(' ')}` : ''}${e.params ? `, template <${e.params}>` : ''}`;
    const slots = e.kind === 'object' ? 'slots' : e.kind === 'enum' ? 'literals' : 'attributes';
    out.push(`${head}${e.attrs.length ? `; ${slots} ${e.attrs.map((m) => m.text + (m.static ? ' (static)' : '')).join(', ')}` : ''}${e.ops.length ? `; operations ${e.ops.map((m) => m.text + (m.abstract ? ' (abstract)' : '') + (m.static ? ' (static)' : '')).join(', ')}` : ''}${e.resps.length ? `; responsibilities: ${e.resps.map((r) => r.text).join('; ')}` : ''}`);
  }
  const endText = (id, e) => `${name.get(id) ?? id}${e ? ` (${[e.role, e.mult, e.qualifier && `qualified by ${e.qualifier}`].filter(Boolean).join(' ')})` : ''}`;
  for (const r of model.relations) {
    if (r.error) continue;
    const word = REL_WORD[r.kind];
    const nav = r.kind === 'association' && (r.a === 'open' || r.b === 'open') ? `, navigable to ${[r.a === 'open' && name.get(r.from), r.b === 'open' && name.get(r.to)].filter(Boolean).join(' and ')}` : '';
    if (r.kind === 'association' || r.kind === 'aggregation' || r.kind === 'composition')
      out.push(`${endText(r.from, r.aEnd)} – ${endText(r.to, r.bEnd)}: ${word}${r.label ? ` "${r.label}"` : ''}${nav}${r.assocClass ? `, association class ${name.get(r.assocClass) ?? r.assocClass}` : ''}`);
    else out.push(`${name.get(r.from) ?? r.from} ${word} ${name.get(r.to) ?? r.to}${r.label ? ` ${r.label}` : ''}`);
  }
  for (const c of model.constraints) out.push(`${c.text} between the associations of ${name.get(c.at) ?? c.at} with ${c.others.map((o) => name.get(o) ?? o).join(', ')}`);
  return out;
}

export default { directive, rowShape, build, check, ids, render, twin, orthogonal: true };
