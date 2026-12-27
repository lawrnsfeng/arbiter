// @usecases: use case diagrams in UML 2.5.1 notation (ch. 18 UseCases; Distilled ch. 9). Actors are stick figures
// (§18.1.4) or «actor» boxes, use cases are ellipses (or the classifier rectangle with the ellipse icon), each with an
// optional extension points compartment; subjects are boxes holding their use cases; relations are associations
// (optional multiplicities, navigable with -->), «include» and «extend» (dashed, open head; an extend's condition and
// extension point go in a note anchored to it) and generalization (hollow triangle). Layout: ELK in three partitions,
// primary actors | subjects | secondary actors, then lines run straight wherever nothing sits in the way.
import { MAX_WIDTH, esc, useFonts, tw, lineH, sizeOf, text, r1, guil, geometry, layoutNested, svgRoot, markerEnd, sizeCompartments, paintCompartments, sizeNote, paintNote, path } from './common.mjs';
import { wrap, stick, FIG_W, FIG_H, clip, centre, simplify, inflate, placeBeside, segments, along, length, paintFitted, actorOutline, recordActor, idOf, idIssues, budgetIssues, labelIssues } from './misc-shapes.mjs';

const REL = {
  generalization: /^(\S+)\s+--\|>\s+(\S+)$/,
  association: /^(\S+)\s+(--|-->)\s+(\S+)$/,
  include: /^(\S+)\s+include\s+(\S+)$/,
  extend: /^(\S+)\s+extend\s+(\S+)$/,
};
const KW = ['actor', 'system', 'usecase', 'note'];
const v = (x) => (x === undefined || x === '' ? undefined : x);
const list = (s) => (s ? s.split(/[;,]/).map((x) => x.trim()).filter(Boolean) : []);

const directive = {
  name: 'usecases',
  describe:
    'A use case diagram in UML 2.5.1 notation (ch. 18). Rows declare actors, subjects (the system boundary), use cases and notes, then relations. An actor is a stick figure, or an «actor» box with form=box; side=right puts a secondary actor right of the subjects. A use case names its subject and may list extension points (separated by ;); form=rect draws the classifier rectangle with the ellipse icon, form=abstract sets the name in italic. Relations: `a -- b` association (multiplicities at each end optional), `a --> b` navigable association, `a include b` (the base includes b), `a extend b` (a extends the base b; condition and extension point go in a note on the line), `a --|> b` generalization (actor to actor or use case to use case). A note attaches to the ids it lists.',
  args: { id: { required: true, pattern: /^[a-z][a-z0-9-]*$/, hint: 'lowercase letters, digits and -' }, title: { required: true } },
  rows: [
    { shape: 'actor', match: 'first cell starts with "actor "', cells: [{ name: 'actor <id>' }, { name: 'name' }, { name: 'side', optional: true, values: ['left', 'right'] }, { name: 'form', optional: true, values: ['figure', 'box'] }] },
    { shape: 'system', match: 'first cell starts with "system "', cells: [{ name: 'system <id>' }, { name: 'name' }, { name: 'keyword', optional: true }] },
    { shape: 'usecase', match: 'first cell starts with "usecase "', cells: [{ name: 'usecase <id>' }, { name: 'name' }, { name: 'system', optional: true }, { name: 'extension points', optional: true }, { name: 'form', optional: true, values: ['ellipse', 'rect', 'abstract'] }] },
    { shape: 'note', match: 'first cell starts with "note "', cells: [{ name: 'note <id>' }, { name: 'text' }, { name: 'attach to', optional: true }] },
    { shape: 'association', match: 'first cell is "a -- b" or "a --> b"', cells: [{ name: 'a -- b' }, { name: 'multiplicity at a', optional: true }, { name: 'multiplicity at b', optional: true }] },
    { shape: 'include', match: 'first cell is "base include b"', cells: [{ name: 'base include b' }] },
    { shape: 'extend', match: 'first cell is "a extend base"', cells: [{ name: 'a extend base' }, { name: 'condition', optional: true }, { name: 'extension point', optional: true }] },
    { shape: 'generalization', match: 'first cell is "child --\\|> parent" (escape the pipe)', cells: [{ name: 'child --\\|> parent' }] },
  ],
  example:
    '@usecases id=uc-lib title="Lending at the library"\n| actor member | Member |\n| actor clerk | Clerk |\n| actor staff | Staff |\n| actor bank | Payment Service | right | box |\n| system desk | Library |\n| usecase borrow | Borrow Book | desk | due-date check |\n| usecase identify | Identify Member | desk |\n| usecase reserve | Reserve Title | desk |\n| usecase fine | Pay Fine | desk |\n| member -- borrow | 1 | 0..* |\n| member -- reserve |\n| clerk -- borrow |\n| clerk --\\|> staff |\n| borrow include identify |\n| fine extend borrow | member owes fines | due-date check |\n| fine --> bank |',
};

function rowShape(cells) {
  const c0 = cells[0] ?? '';
  for (const k of KW) if (c0.startsWith(`${k} `)) return k;
  for (const [k, re] of Object.entries(REL)) if (re.test(c0)) return k;
  return null;
}

function build(rows, args) {
  const m = { id: args.id, title: args.title, actors: [], systems: [], usecases: [], notes: [], rels: [] };
  for (const { shape, cells: c, line } of rows) {
    if (shape === 'actor') m.actors.push({ id: idOf(c[0], 'actor'), name: c[1] ?? '', side: v(c[2]) ?? 'left', form: v(c[3]) ?? 'figure', line });
    else if (shape === 'system') m.systems.push({ id: idOf(c[0], 'system'), name: c[1] ?? '', keyword: v(c[2])?.replace(/^«(.*)»$/, '$1'), line });
    else if (shape === 'usecase') m.usecases.push({ id: idOf(c[0], 'usecase'), name: c[1] ?? '', system: v(c[2]), points: list(c[3]), form: v(c[4]) ?? 'ellipse', line });
    else if (shape === 'note') m.notes.push({ id: idOf(c[0], 'note'), text: c[1] ?? '', attach: list(c[2]), line });
    else if (shape === 'association') {
      const [, from, op, to] = REL.association.exec(c[0]);
      m.rels.push({ type: 'association', from, to, nav: op === '-->', multFrom: v(c[1]), multTo: v(c[2]), line });
    } else if (shape) {
      const [, from, to] = REL[shape].exec(c[0]);
      m.rels.push({ type: shape, from, to, cond: v(c[1]), point: v(c[2]), line });
    }
  }
  return m;
}

function check(m, { design }) {
  const out = idIssues([...m.actors, ...m.systems, ...m.usecases, ...m.notes]);
  const actors = new Map(m.actors.map((a) => [a.id, a]));
  const ucs = new Map(m.usecases.map((u) => [u.id, u]));
  const systems = new Set(m.systems.map((s) => s.id));
  const all = new Set([...actors.keys(), ...ucs.keys(), ...systems, ...m.notes.map((n) => n.id)]);
  const e = (line, message, fix) => out.push({ line, severity: 'error', message, fix });
  for (const u of m.usecases) if (u.system && !systems.has(u.system)) e(u.line, `use case "${u.id}" names unknown system "${u.system}"`, `add "| system ${u.system} | Name |" or fix the id`);
  for (const n of m.notes) for (const a of n.attach) if (!all.has(a)) e(n.line, `note "${n.id}" attaches to unknown "${a}"`, 'list ids of actors, use cases or systems');
  for (const r of m.rels) {
    const unknown = [r.from, r.to].filter((x) => !actors.has(x) && !ucs.has(x));
    if (unknown.length) {
      e(r.line, `${r.type} refers to unknown "${unknown[0]}"`, `declare it with "| actor ${unknown[0]} | Name |" or "| usecase ${unknown[0]} | Name |"`);
      continue;
    }
    const kinds = [r.from, r.to].map((x) => (actors.has(x) ? 'actor' : 'use case'));
    if (r.type === 'association' && kinds[0] === kinds[1]) e(r.line, `an association links an actor and a use case, not two ${kinds[0]}s`, kinds[0] === 'actor' ? 'link each actor to the use cases it takes part in' : 'relate use cases with include, extend or --|>');
    if ((r.type === 'include' || r.type === 'extend') && kinds.includes('actor')) e(r.line, `${r.type} relates two use cases`, 'use -- between an actor and a use case');
    if (r.type === 'generalization' && kinds[0] !== kinds[1]) e(r.line, 'generalization relates two actors or two use cases', 'make both ends actors or both use cases');
    if (r.from === r.to) e(r.line, `${r.type} from "${r.from}" to itself`, 'relate two different elements');
    if (r.type === 'extend' && r.point && ucs.has(r.to) && !ucs.get(r.to).points.includes(r.point))
      e(r.line, `extension point "${r.point}" is not declared on "${r.to}"`, `add it to the extension points of "| usecase ${r.to} | … | … | ${[...ucs.get(r.to).points, r.point].join('; ')} |"`);
  }
  out.push(...budgetIssues(m.actors.length + m.usecases.length + m.notes.length, m.rels.length, design));
  out.push(...labelIssues([...m.actors, ...m.usecases, ...m.systems].map((x) => ({ text: x.name, line: x.line, what: 'name' })), design));
  return out;
}

const ids = (m) => [...m.actors, ...m.systems, ...m.usecases].map((x) => x.id);

function twin(m) {
  const name = new Map([...m.actors, ...m.usecases, ...m.systems].map((x) => [x.id, x.name]));
  const out = [];
  for (const s of m.systems) out.push(`Subject ${s.keyword ? `${guil(s.keyword)} ` : ''}${s.name}: ${m.usecases.filter((u) => u.system === s.id).map((u) => u.name).join(', ') || 'no use cases'}.`);
  for (const a of m.actors) out.push(`Actor ${a.name}${a.side === 'right' ? ' (secondary, right)' : ''}.`);
  for (const u of m.usecases) if (u.points.length || u.form === 'abstract') out.push(`Use case ${u.name}${u.form === 'abstract' ? ' (abstract)' : ''}${u.points.length ? `, extension points: ${u.points.join(', ')}` : ''}.`);
  for (const r of m.rels) {
    const [a, b] = [name.get(r.from) ?? r.from, name.get(r.to) ?? r.to];
    if (r.type === 'association') out.push(`${a} ${r.nav ? 'navigates to' : 'takes part in'} ${b}${r.multFrom || r.multTo ? ` (${r.multFrom ?? '*'} to ${r.multTo ?? '*'})` : ''}.`);
    else if (r.type === 'include') out.push(`${a} includes ${b}.`);
    else if (r.type === 'extend') out.push(`${a} extends ${b}${r.point ? ` at ${r.point}` : ''}${r.cond ? ` when ${r.cond}` : ''}.`);
    else out.push(`${a} is a kind of ${b}.`);
  }
  for (const n of m.notes) out.push(`Note${n.attach.length ? ` on ${n.attach.map((x) => name.get(x) ?? x).join(', ')}` : ''}: ${n.text}`);
  return out;
}

// ---- sizes

const NAME_MAX = 150;
function sizeActor(a, design, max = 120) {
  if (a.form === 'box') {
    const s = sizeCompartments({ header: [{ text: guil('actor'), role: 'mono' }, { text: a.name, role: 'name' }] }, design, { padX: 16, padY: 10, min: 72 });
    return { w: s.w, h: s.headerH, box: s };
  }
  const lines = wrap(a.name, 'name', design, max);
  const w = Math.ceil(Math.max(FIG_W + 8, ...lines.map((l) => tw(l, 'name', design) + 4)));
  return { w, h: FIG_H + 8 + lines.length * lineH('name', design), lines };
}
function sizeUseCase(u, design, max = NAME_MAX) {
  const role = u.form === 'abstract' ? 'italic' : 'name';
  const lines = wrap(u.name, role, design, max);
  if (u.form === 'rect') {
    const s = sizeCompartments({ header: lines.map((l) => ({ text: l, role })), compartments: u.points.length ? [[{ text: 'extension points', role: 'tag' }, ...u.points.map((p) => ({ text: p, role: 'body' }))]] : [] }, design, { padX: 14, padY: 10, min: Math.max(...lines.map((l) => tw(l, role, design))) + 52 });
    return { w: s.w, h: s.h, box: s, role };
  }
  const nameH = lines.length * lineH(role, design);
  const pts = u.points.length ? [{ text: 'extension points', role: 'tag' }, ...u.points.map((p) => ({ text: p, role: 'body' }))] : [];
  const ptsH = pts.reduce((n, l) => n + lineH(l.role, design), 0) + (pts.length ? 8 : 0);
  const W = Math.max(...lines.map((l) => tw(l, role, design)), ...pts.map((l) => tw(l.text, l.role, design)));
  const H = nameH + ptsH;
  // the ellipse circumscribes the text block with a margin: semi-axes = half-size * √2
  const rx = Math.max(62, (W / 2 + 8) * Math.SQRT2);
  const ry = Math.max(25, (H / 2 + (pts.length ? 4 : 6)) * Math.SQRT2);
  return { w: Math.ceil(2 * rx), h: Math.ceil(2 * ry), lines, role, pts, nameH, H, ellipse: true };
}
const noteLines = (str, design) => wrap(str, 'body', design, 200);

// ---- render

async function render(m, design) {
  useFonts(design);
  const gid = `uml-${m.id}`;
  // names wrap at NAME_MAX px; narrower when the diagram is too wide
  let size;
  const sizeAll = (max) => {
    size = new Map();
    for (const a of m.actors) size.set(a.id, sizeActor(a, design, Math.min(120, max)));
    for (const u of m.usecases) size.set(u.id, sizeUseCase(u, design, max));
  };
  const notes = m.notes.map((n) => ({ ...n, s: sizeNote(noteLines(n.text, design), design) }));
  const actorBy = new Map(m.actors.map((a) => [a.id, a]));
  const ucBy = new Map(m.usecases.map((u) => [u.id, u]));
  // the condition note of each extend (UML 2.5.1 Fig. 18.3)
  m.rels.forEach((r, i) => {
    if (r.type !== 'extend' || (!r.cond && !r.point)) return;
    const lines = [...(r.cond ? noteLines(`Condition: {${r.cond}}`, design) : []), ...(r.point ? noteLines(`extension point: ${r.point}`, design) : [])];
    notes.push({ id: `${m.id}-x${i}`, text: lines.join(' '), attach: [r.from], s: sizeNote(lines, design), onRel: i });
  });
  const sysHead = new Map(m.systems.map((s) => [s.id, (s.keyword ? lineH('mono', design) : 0) + lineH('name', design)]));
  const part = (p) => ({ 'elk.partitioning.partition': String(p) });
  const parentOf = (id) => ucBy.get(id)?.system;
  // stacked, the actors go to ELK in hierarchy order (each parent followed by its children, depth first, roots in
  // draft order), so each column reads top-down with every child just under its parent
  const parentsOf = (id) => m.rels.filter((r) => r.type === 'generalization' && r.from === id && actorBy.has(r.to)).map((r) => r.to);
  const byDepth = [];
  const visit = (a) => {
    if (byDepth.includes(a)) return;
    byDepth.push(a);
    for (const c of m.actors) if (parentsOf(c.id).includes(a.id)) visit(c);
  };
  for (const a of m.actors) if (!parentsOf(a.id).length) visit(a);
  for (const a of m.actors) visit(a);
  const noteNode = (n) => {
    const host = n.attach.find((x) => actorBy.has(x) || ucBy.has(x));
    const parent = host && parentOf(host);
    const p = actorBy.has(host) ? (actorBy.get(host).side === 'right' ? 2 : 0) : 1;
    return { id: n.id, w: n.s.w, h: n.s.h, parent, options: parent ? {} : part(p) };
  };
  // a note on an actor follows it in model order, so it lands next to its actor in the column
  const actorNote = (n) => actorBy.has(n.attach.find((x) => actorBy.has(x) || ucBy.has(x)));
  const nodesFor = (stack = false) => [
    ...(stack ? byDepth : m.actors).flatMap((a) => [
      { id: a.id, w: size.get(a.id).w, h: size.get(a.id).h, options: part(a.side === 'right' ? 2 : 0) },
      ...notes.filter((n) => actorNote(n) && n.attach.find((x) => actorBy.has(x) || ucBy.has(x)) === a.id).map(noteNode),
    ]),
    ...m.systems.map((s) => ({ id: s.id, w: Math.ceil(tw(s.name, 'name', design) + 40), h: 60, padding: { top: sysHead.get(s.id) + 30, left: 28, right: 28, bottom: 24 }, options: { ...part(1), 'elk.edgeRouting': 'POLYLINE' } })),
    ...m.usecases.map((u) => ({ id: u.id, w: size.get(u.id).w, h: size.get(u.id).h, parent: u.system, options: u.system ? {} : part(1) })),
    ...notes.filter((n) => !actorNote(n)).map(noteNode),
  ];
  // layout direction: primary actors left of the use cases, secondary actors right; included and extending use cases
  // right of their base, child use cases right of their parent; a parent actor sits outside its children on either side
  const flip = (r) =>
    r.type === 'extend' ||
    (r.type === 'association' && (actorBy.get(r.from)?.side === 'right' || (actorBy.get(r.to)?.side === 'left' && ucBy.has(r.from)))) ||
    (r.type === 'generalization' && (ucBy.has(r.to) || actorBy.get(r.to)?.side === 'left'));
  const edges = m.rels.map((r, i) => {
    // labels are placed after the lines are straightened; an end label makes ELK widen the gap it crosses, where a
    // centre label would cost a whole layer
    const labels = r.type === 'include' || r.type === 'extend' ? [{ text: guil(r.type), role: 'mono', at: 'tail' }] : [];
    return flip(r) ? { id: `e${i}`, from: r.to, to: r.from, labels } : { id: `e${i}`, from: r.from, to: r.to, labels };
  });
  // a note leads into the use case it annotates, so it shares a layer with something already there instead of adding
  // one; a note on an actor joins the actor column with no edge at all
  for (const n of notes) for (const a of n.attach) if (ucBy.has(a)) edges.push({ id: `${n.id}-a-${a}`, from: n.id, to: a });
  // the widest layer gap that fits leaves room for «include» beside its line; too wide even at the narrowest gap,
  // actor hierarchies give up their columns and stack with the other actors, then names wrap narrower
  const actorGen = m.rels.filter((r) => r.type === 'generalization' && actorBy.has(r.from));
  const flat = edges.filter((e, i) => !(m.rels[i]?.type === 'generalization' && actorBy.has(m.rels[i].from)));
  const lay = (es, gap, pad = 16, stack = false) =>
    layoutNested({ nodes: nodesFor(stack), edges: es }, design, {
      direction: 'right',
      options: { 'elk.partitioning.activate': 'true', 'elk.edgeRouting': 'POLYLINE', 'elk.layered.spacing.nodeNodeBetweenLayers': String(gap), 'elk.spacing.nodeNode': stack ? '44' : '30', 'elk.padding': `[top=16,left=${pad},bottom=16,right=${pad}]`, ...(stack ? { 'elk.layered.crossingMinimization.forceNodeModelOrder': 'true' } : {}) },
    });
  let L;
  let stacked = false;
  search: for (const max of [NAME_MAX, 104]) {
    sizeAll(max);
    for (const gap of [96, 72, 56, 40, 28]) {
      L = await lay(edges, gap);
      if (L.width <= MAX_WIDTH) break search;
    }
    if (!actorGen.length) continue;
    for (const gap of [72, 56, 40]) {
      L = await lay(flat, gap, 16 + 10 * (actorGen.length + 1), true);
      stacked = true;
      if (L.width <= MAX_WIDTH) break search;
    }
    stacked = false;
  }
  // still too wide (a long chain of includes, say): keep the last try, stacked if it was; check() warns on budgets
  if (L.width > MAX_WIDTH && actorGen.length) stacked = true;
  // a stacked column reads as the hierarchy when ELK keeps the parents-first order: neighbours in it get a short
  // straight arrow, other generalizations run round the outside of the column
  const adjacent = new Set();
  if (stacked)
    for (const side of ['left', 'right']) {
      const col = m.actors.filter((a) => a.side === side && L.nodes[a.id]).sort((a, b) => L.nodes[a.id].y - L.nodes[b.id].y);
      col.forEach((a, k) => {
        const r = actorGen.find((g) => g.from === col[k + 1]?.id && g.to === a.id);
        if (r && Math.abs(centre(L.nodes[a.id])[0] - centre(L.nodes[r.from])[0]) < 40) adjacent.add(r);
      });
    }
  const paint = (L) => {
    const geo = geometry();
    const box = (id) => L.nodes[id];
    // outline each line ends on: the figure (not its name) for a stick actor, the ellipse for a use case
    const outline = (id, from) => {
      const b = box(id);
      const a = actorBy.get(id);
      if (a && a.form !== 'box') return actorOutline(b, from);
      const s = size.get(id);
      return s?.ellipse ? { ...inflate(b, 1), ellipse: true } : inflate(b, 1);
    };
    const leafRects = [...m.actors, ...m.usecases, ...notes].map((x) => ({ id: x.id, r: box(x.id) }));

    const body = [];
    // subjects
    for (const s of m.systems) {
      const b = box(s.id);
      geo.node(s.id, b.x, b.y, b.w, b.h);
      let y = b.y + 12;
      const parts = [`<rect class="u-subject" x="${r1(b.x)}" y="${r1(b.y)}" width="${r1(b.w)}" height="${r1(b.h)}" rx="3"/>`];
      if (s.keyword) {
        y += lineH('mono', design);
        parts.push(text(geo, guil(s.keyword), b.x + b.w / 2, y - 4, 'mono', design, { anchor: 'middle', owner: s.id }));
      }
      y += lineH('name', design);
      parts.push(text(geo, s.name, b.x + b.w / 2, y - 4, 'name', design, { anchor: 'middle', owner: s.id }));
      body.push(`<g class="n u-sys" data-node="${esc(s.id)}">${parts.join('')}</g>`);
    }

    // relations: straight where nothing is in the way, ends on the outlines
    // stacked actors: a generalization runs round the outside of the actor column, one track per relation
    const columnEdge = (side) => {
      const xs = m.actors.filter((a) => a.side === side).map((a) => box(a.id));
      return side === 'left' ? Math.min(...xs.map((b) => b.x)) : Math.max(...xs.map((b) => b.x + b.w));
    };
    const paths = m.rels.map((r, i) => {
      if (stacked && r.type === 'generalization' && actorBy.has(r.from) && !adjacent.has(r)) {
        const side = actorBy.get(r.from).side;
        const k = actorGen.filter((g) => !adjacent.has(g)).indexOf(r) + 1;
        const out = side === 'left' ? columnEdge('left') - 10 * k : columnEdge('right') + 10 * k;
        const [a, b] = [box(r.from), box(r.to)];
        const fig = (q) => (side === 'left' ? q.x + q.w / 2 - FIG_W / 2 - 4 : q.x + q.w / 2 + FIG_W / 2 + 4);
        return [[fig(a), a.y + 21], [out, a.y + 21], [out, b.y + 21], [fig(b), b.y + 21]];
      }
      const e = L.edges[`e${i}`];
      let pts = e?.points.length > 1 ? e.points.map((p) => [...p]) : [];
      if (flip(r)) pts.reverse();
      // from centre to centre through ELK's route: its end points stay as bends unless the shortcut past them is clear
      pts = [centre(box(r.from)), ...pts, centre(box(r.to))];
      pts = simplify(pts, leafRects.filter((x) => x.id !== r.from && x.id !== r.to).map((x) => inflate(x.r, 6)));
      pts[0] = clip(outline(r.from, pts[1]), pts[1]);
      pts[pts.length - 1] = clip(outline(r.to, pts.at(-2)), pts.at(-2));
      return pts;
    });
    const placed = [];
    const blockers = () => [...leafRects.map((x) => x.r), ...placed, ...geo.data.texts];
    const labels = [];
    const label = (str, pts, i, opts) => {
      const w = Math.ceil(tw(str, 'mono', design) + 8);
      const h = lineH('mono', design) + 2;
      const segs = paths.flatMap((p, k) => (k === i ? [] : segments(p)));
      const bounds = { x: 4, y: 4, w: L.width - 8, h: L.height - 8 };
      const r = placeBeside(pts, w, h, { rects: blockers(), segs, bounds, ...opts }) ?? placeBeside(pts, w, h, { rects: blockers(), segs, ...opts }) ?? placeBeside(pts, w, h, { rects: blockers(), ...opts }) ?? (() => {
        const { p } = along(pts, length(pts) / 2);
        return { x: p[0] - w / 2, y: p[1] - h / 2, w, h };
      })();
      placed.push(r);
      labels.push({ ...r, text: str, role: 'mono' });
    };
    m.rels.forEach((r, i) => {
      const pts = paths[i];
      const cls = r.type === 'include' || r.type === 'extend' ? 'edge dashed' : 'edge';
      const head = r.type === 'generalization' ? 'triangle' : r.type === 'association' ? (r.nav ? 'open' : null) : 'open';
      body.push(`<path class="${cls}" data-from="${esc(r.from)}" data-to="${esc(r.to)}" d="${path(pts, stacked && r.type === 'generalization' && actorBy.has(r.from) && !adjacent.has(r) ? 6 : 0)}"${markerEnd(gid, head)}/>`);
    });
    // keyword labels first (the middle of the line), then multiplicities near the ends
    m.rels.forEach((r, i) => {
      if (r.type === 'include' || r.type === 'extend') label(guil(r.type), paths[i], i);
    });
    m.rels.forEach((r, i) => {
      if (r.type !== 'association') return;
      if (r.multFrom) label(r.multFrom, paths[i], i, { at: [16, 26, 38, 52], gap: 3 });
      if (r.multTo) label(r.multTo, paths[i], i, { at: [-(r.nav ? 22 : 16), -30, -42, -56], gap: 3 });
    });

    // elements
    for (const a of m.actors) {
      const b = box(a.id);
      const s = size.get(a.id);
      if (s.box) {
        geo.node(a.id, b.x, b.y, b.w, b.h);
        body.push(`<g class="n u-actor" data-node="${esc(a.id)}">${paintCompartments(geo, a.id, s.box, b.x, b.y, design, { h: b.h })}</g>`);
        continue;
      }
      const fx = b.x + b.w / 2 - FIG_W / 2;
      const nameId = recordActor(geo, a.id, b);
      let y = b.y + FIG_H + 6;
      const names = s.lines.map((l) => {
        y += lineH('name', design);
        return text(geo, l, b.x + b.w / 2, y - 5, 'name', design, { anchor: 'middle', owner: nameId });
      });
      body.push(`<g class="n u-actor" data-node="${esc(a.id)}"><rect class="u-hit" x="${r1(b.x)}" y="${r1(b.y)}" width="${r1(b.w)}" height="${r1(b.h)}"/>${stick(fx, b.y)}${names.join('')}</g>`);
    }
    for (const u of m.usecases) {
      const b = box(u.id);
      const s = size.get(u.id);
      geo.node(u.id, b.x, b.y, b.w, b.h, u.system ?? null, { shape: s.box ? 'rect' : 'ellipse' });
      if (s.box) {
        const icon = `<ellipse class="u-uc-icon" cx="${r1(b.x + b.w - 20)}" cy="${r1(b.y + 14)}" rx="10" ry="5.5"/>`;
        body.push(`<g class="n u-uc" data-node="${esc(u.id)}">${paintCompartments(geo, u.id, s.box, b.x, b.y, design, { h: b.h })}${icon}</g>`);
        continue;
      }
      const [cx, cy] = centre(b);
      const parts = [`<ellipse class="box" cx="${r1(cx)}" cy="${r1(cy)}" rx="${r1(b.w / 2)}" ry="${r1(b.h / 2)}"/>`];
      let y = cy - s.H / 2;
      for (const l of s.lines) {
        y += lineH(s.role, design);
        parts.push(text(geo, l, cx, y - lineH(s.role, design) * 0.28, s.role, design, { anchor: 'middle', owner: u.id }));
      }
      if (s.pts.length) {
        y += 4;
        const dy = (y - cy) / (b.h / 2);
        const half = (b.w / 2) * Math.sqrt(Math.max(0, 1 - dy * dy));
        parts.push(`<path class="u-rule" d="M${r1(cx - half)} ${r1(y)} H${r1(cx + half)}"/>`);
        y += 4;
        for (const l of s.pts) {
          y += lineH(l.role, design);
          parts.push(text(geo, l.text, cx, y - lineH(l.role, design) * 0.28, l.role, design, { anchor: 'middle', owner: u.id }));
        }
      }
      body.push(`<g class="n u-uc" data-node="${esc(u.id)}">${parts.join('')}</g>`);
    }
    // notes and their anchors: to the element, or to the middle of the extend line they qualify
    for (const n of notes) {
      const b = box(n.id);
      geo.node(n.id, b.x, b.y, b.w, b.h, parentOf(n.attach.find((x) => ucBy.has(x))) ?? null);
      const targets = n.onRel !== undefined ? [along(paths[n.onRel], length(paths[n.onRel]) / 2).p] : n.attach.filter((x) => box(x)).map((x) => centre(box(x)));
      const anchors = targets.map((t, k) => {
        const to = n.onRel !== undefined ? t : clip(outline(n.attach.filter((x) => box(x))[k], centre(b)), centre(b));
        return `<path class="u-anchor" d="M${r1(clip(b, to)[0])} ${r1(clip(b, to)[1])} L${r1(to[0])} ${r1(to[1])}"/>`;
      });
      body.push(`${anchors.join('')}<g class="u-notebox">${paintNote(geo, n.id, n.s, b.x, b.y, design)}</g>`);
    }
    for (const l of labels) {
      const s = sizeOf(l.role, design);
      body.push(`<g class="u-elabel"><rect class="u-plate" x="${r1(l.x)}" y="${r1(l.y)}" width="${r1(l.w)}" height="${r1(l.h)}" rx="2"/>${text(geo, l.text, l.x + l.w / 2, l.y + l.h / 2 + s * 0.35, l.role, design, { anchor: 'middle' })}</g>`);
    }
    return { body: body.join(''), geo };
  };
  const out = paintFitted(L, paint);
  const desc = `Use case diagram: ${m.actors.length} actors, ${m.usecases.length} use cases, ${m.rels.length} relations.`;
  return { svg: svgRoot({ gid, type: 'usecases', width: out.width, height: out.height, title: m.title, desc, body: out.body }), geometry: out.geo.data };
}

export default { directive, rowShape, build, check, ids, render, twin };
