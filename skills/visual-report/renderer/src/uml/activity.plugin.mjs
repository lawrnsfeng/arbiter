// @activity: UML 2.5.1 activity diagrams (ch. 15 Activities, ch. 16 Actions; UML Distilled ch. 11). Actions, control
// nodes, object nodes and pins, signals and time events, swimlanes (nested, 2-D with bands), interruptible and expansion
// regions, exception handlers, connectors, notes and the activity frame with its parameter nodes. Layout is the flow
// engine in activity-layout.mjs; shapes and labels come from activity-shapes.mjs.
import { ID, geometry, guil, lineH, paintNote, r1, sizeNote, text, tw, useFonts } from './common.mjs';
import { layoutFlow, tidy } from './activity-layout.mjs';
import { EXP, PIN, finish, edgeCandidates, edgeLines, edgePath, isAction, linesSize, paintNode, paintPin, paintPlate, placeLabels, sizeNode, wrap } from './activity-shapes.mjs';

export const NODE_KINDS = ['action', 'call', 'send', 'accept', 'time', 'initial', 'final', 'flowfinal', 'decision', 'merge', 'fork', 'join', 'object', 'datastore', 'buffer', 'connector'];
const CONTROL = new Set(['initial', 'final', 'flowfinal', 'decision', 'merge', 'fork', 'join']);
const OTHER = ['pin', 'param', 'lane', 'band', 'region', 'expansion', 'note'];
const EDGE = { flow: ' --> ', interrupt: ' ~~> ', handler: ' !~> ' };
const MODES = ['iterative', 'parallel', 'stream'];
const KIND_NAME = {
  action: 'Action',
  call: 'Call behavior action',
  send: 'Send signal action',
  accept: 'Accept event action',
  time: 'Accept time event action',
  initial: 'Initial node',
  final: 'Activity final',
  flowfinal: 'Flow final',
  decision: 'Decision',
  merge: 'Merge',
  fork: 'Fork',
  join: 'Join',
  object: 'Object node',
  datastore: 'Data store',
  buffer: 'Central buffer',
  connector: 'Connector',
};

const inCell = { name: 'in', optional: true };
const nodeRow = (k, label, match) => ({ shape: k, match: match ?? `first cell is "${k} <id>"`, cells: [{ name: `${k} <id>` }, { name: label, optional: CONTROL.has(k) }, inCell] });

const directive = {
  name: 'activity',
  describe:
    'A UML 2.5.1 activity diagram (Distilled ch. 11): the flow runs top-down (flow=right for left-to-right). Node rows are `<kind> <id>`: action, call (call behavior action, rake icon), send (send signal), accept (accept event), time (accept time event, hourglass), initial, final (activity final), flowfinal, decision, merge, fork, join (label = join specification), object (label "Order [state] {constraint}"), datastore, buffer (central buffer), connector (two connectors with the same label are one flow). in= lists the containers a node sits in, comma separated: one lane, one band, one region or expansion region. lane rows make swimlanes (parent= nests them), band rows cut every lane into rows (2-D partitions). pin rows put input/output pins on an action, or expansion nodes on an expansion region. param rows put activity parameter nodes on the frame drawn when name= is set. region = interruptible region; expansion = expansion region (iterative, parallel or stream). Flows: `a --> b` (label: [guard], {weight=n} or an object flow name), `a ~~> b` interrupting edge out of an interruptible region, `a !~> b` exception handler (label = exception type). note rows attach a note to a node, region or lane.',
  args: { id: { required: true, ...ID }, title: { required: true }, name: {}, flow: { values: ['down', 'right'] } },
  rows: [
    { shape: 'flow', match: 'first cell is "a --> b"', cells: [{ name: 'a --> b' }, { name: 'label', optional: true }] },
    { shape: 'interrupt', match: 'first cell is "a ~~> b"', cells: [{ name: 'a ~~> b' }, { name: 'label', optional: true }] },
    { shape: 'handler', match: 'first cell is "a !~> b"', cells: [{ name: 'a !~> b' }, { name: 'exception type' }] },
    ...NODE_KINDS.map((k) => nodeRow(k, k === 'join' ? 'join spec' : k === 'decision' ? 'decision input' : k === 'time' ? 'time expression' : 'label')),
    { shape: 'pin', match: 'first cell is "pin <id>"', cells: [{ name: 'pin <id>' }, { name: 'owner' }, { name: 'direction', values: ['in', 'out'] }, { name: 'name', optional: true }] },
    { shape: 'param', match: 'first cell is "param <id>"', cells: [{ name: 'param <id>' }, { name: 'label' }, { name: 'direction', values: ['in', 'out'] }] },
    { shape: 'lane', match: 'first cell is "lane <id>"', cells: [{ name: 'lane <id>' }, { name: 'label' }, { name: 'parent', optional: true }] },
    { shape: 'band', match: 'first cell is "band <id>"', cells: [{ name: 'band <id>' }, { name: 'label' }] },
    { shape: 'region', match: 'first cell is "region <id>"', cells: [{ name: 'region <id>' }, { name: 'label', optional: true }, inCell] },
    { shape: 'expansion', match: 'first cell is "expansion <id>"', cells: [{ name: 'expansion <id>' }, { name: 'mode', values: MODES }, inCell] },
    { shape: 'note', match: 'first cell is "note <id>"', cells: [{ name: 'note <id>' }, { name: 'text' }, { name: 'target', optional: true }] },
  ],
  example:
    '@activity id=fulfil-example title="How an order is fulfilled"\n| lane cust | Customer |\n| lane sales | Sales |\n| lane stock | Warehouse |\n| initial start | | cust |\n| action place | Place order | cust |\n| action receive | Receive order | sales |\n| decision ok | | sales |\n| fork split | | sales |\n| action bill | Send invoice | sales |\n| action pick | Pick items | stock |\n| action ship | Ship order | stock |\n| join both | | sales |\n| action close | Close order | sales |\n| final end | | sales |\n| flowfinal drop | | sales |\n| start --> place |\n| place --> receive |\n| receive --> ok |\n| ok --> split | [in stock] |\n| ok --> drop | [else] |\n| split --> bill |\n| split --> pick |\n| pick --> ship |\n| bill --> both |\n| ship --> both |\n| both --> close |\n| close --> end |\n| note n1 | Payment terms are in the contract. | bill |',
};

function rowShape(cells) {
  const c0 = cells[0] ?? '';
  for (const [shape, tok] of Object.entries(EDGE)) if (c0.includes(tok)) return shape;
  const m = /^([a-z]+)\s+\S+$/.exec(c0);
  return m && (NODE_KINDS.includes(m[1]) || OTHER.includes(m[1])) ? m[1] : null;
}

const v = (x) => (x === undefined || x === '' ? undefined : x);
const list = (s) => (s ? s.split(',').map((x) => x.trim()).filter(Boolean) : []);

function build(rows, args) {
  const m = { id: args.id, title: args.title, name: v(args.name), flow: args.flow === 'right' ? 'right' : 'down', els: [], edges: [] };
  for (const r of rows) {
    const c = r.cells;
    if (EDGE[r.shape]) {
      const [from, to] = c[0].split(EDGE[r.shape]).map((x) => x.trim());
      m.edges.push({ id: `e${m.edges.length}`, kind: r.shape, from, to, label: v(c[1]), line: r.line });
      continue;
    }
    if (!r.shape) continue;
    const id = c[0].replace(/^[a-z]+\s+/, '').trim();
    const el = { id, kind: r.shape, line: r.line };
    if (NODE_KINDS.includes(r.shape)) Object.assign(el, { label: v(c[1]) ?? '', in: list(c[2]) });
    else if (r.shape === 'pin') Object.assign(el, { owner: c[1], dir: c[2], label: v(c[3]) });
    else if (r.shape === 'param') Object.assign(el, { label: c[1], dir: c[2] });
    else if (r.shape === 'lane') Object.assign(el, { label: c[1], parent: v(c[2]) });
    else if (r.shape === 'band') el.label = c[1];
    else if (r.shape === 'region') Object.assign(el, { label: v(c[1]), in: list(c[2]) });
    else if (r.shape === 'expansion') Object.assign(el, { mode: c[1], in: list(c[2]) });
    else if (r.shape === 'note') Object.assign(el, { label: c[1], target: v(c[2]) });
    m.els.push(el);
  }
  // an exception handler's exception input pin, typed by the flow's label (UML 2.5.1 §15.5.4)
  for (const e of m.edges)
    if (e.kind === 'handler') {
      const pin = { id: `${e.to}~${e.id}`, kind: 'pin', owner: e.to, dir: 'in', label: e.label, line: e.line, auto: true };
      m.els.push(pin);
      e.pin = pin.id;
    }
  return m;
}

// ---- structure shared by check and render: containers, lanes, bands

function structure(m) {
  const by = new Map();
  for (const el of m.els) if (!by.has(el.id)) by.set(el.id, el);
  const lanes = m.els.filter((e) => e.kind === 'lane');
  const kids = (id) => lanes.filter((l) => l.parent === id);
  const leaves = [];
  const depth = new Map();
  const walk = (l, d, seen) => {
    if (seen.has(l.id)) return;
    seen.add(l.id);
    depth.set(l.id, d);
    const k = kids(l.id);
    if (!k.length) leaves.push(l.id);
    for (const c of k) walk(c, d + 1, seen);
  };
  const seen = new Set();
  for (const l of lanes.filter((x) => !x.parent || !by.has(x.parent))) walk(l, 0, seen);
  const bands = m.els.filter((e) => e.kind === 'band').map((b) => b.id);
  const isRegion = (id) => ['region', 'expansion'].includes(by.get(id)?.kind);
  const pick = (el, test) => (el.in || []).filter((id) => test(by.get(id)));
  const container = new Map();
  const laneOf = new Map();
  const bandOf = new Map();
  const resolve = (id, trail = new Set()) => {
    if (container.has(id)) return;
    const el = by.get(id);
    if (!el || trail.has(id)) return;
    trail.add(id);
    const region = pick(el, (x) => x && isRegion(x.id))[0] ?? null;
    container.set(id, region);
    if (region) {
      resolve(region, trail);
      laneOf.set(id, laneOf.get(region));
      bandOf.set(id, bandOf.get(region));
    } else {
      laneOf.set(id, pick(el, (x) => x?.kind === 'lane')[0] ?? null);
      bandOf.set(id, pick(el, (x) => x?.kind === 'band')[0] ?? null);
    }
  };
  for (const el of m.els) if (NODE_KINDS.includes(el.kind) || isRegion(el.id)) resolve(el.id);
  for (const el of m.els)
    if (el.kind === 'pin' && by.has(el.owner)) {
      container.set(el.id, container.get(el.owner) ?? null);
      laneOf.set(el.id, laneOf.get(el.owner));
      bandOf.set(el.id, bandOf.get(el.owner));
    }
  const ancestors = (id) => {
    const out = [];
    for (let c = container.get(id); c && !out.includes(c); c = container.get(c)) out.push(c);
    return out;
  };
  return { by, lanes, leaves, depth, kids, bands, container, laneOf, bandOf, ancestors, isRegion };
}

// ---- check

function check(m, { design }) {
  const out = [];
  const err = (line, message, fix) => out.push({ line, severity: 'error', message, fix });
  const warn = (line, message, fix) => out.push({ line, severity: 'warning', message, fix });
  const S = structure(m);
  const { by } = S;
  const seen = new Set();
  for (const el of m.els) {
    if (el.auto) continue;
    if (!ID.pattern.test(el.id)) err(el.line, `id "${el.id}" is not valid`, `write ${ID.hint}`);
    if (seen.has(el.id)) err(el.line, `id "${el.id}" is used twice`, 'give every element its own id');
    seen.add(el.id);
  }
  const nodes = m.els.filter((e) => NODE_KINDS.includes(e.kind));
  for (const el of m.els) {
    for (const id of el.in || []) {
      const t = by.get(id);
      if (!t) err(el.line, `in= names "${id}", which is not declared`, 'declare it as a lane, band, region or expansion row, or fix the id');
      else if (!['lane', 'band', 'region', 'expansion'].includes(t.kind)) err(el.line, `in= names ${t.kind} "${id}"`, 'a node sits in a lane, a band, a region or an expansion region');
      else if (t.kind === 'lane' && S.kids(id).length) err(el.line, `lane "${id}" holds other lanes`, `put the ${el.kind} in one of its inner lanes: ${S.kids(id).map((l) => l.id).join(', ')}`);
      else if (id === el.id) err(el.line, `"${id}" sits in itself`, 'remove it from in=');
    }
    for (const k of ['lane', 'band']) if ((el.in || []).filter((id) => by.get(id)?.kind === k).length > 1) err(el.line, `in= names two ${k}s`, `a node sits in one ${k}`);
    const regions = (el.in || []).filter((id) => S.isRegion(id));
    if (regions.length > 1) err(el.line, 'in= names two regions', 'name the innermost region only; a region sits in its own region with in=');
    if (regions.length && (el.in || []).some((id) => ['lane', 'band'].includes(by.get(id)?.kind))) err(el.line, 'in= names a region and a lane or band', 'put the lane or band on the region row; its nodes inherit it');
    if (S.isRegion(el.id) && S.ancestors(el.id).includes(el.id)) err(el.line, `region "${el.id}" sits inside itself`, 'break the in= cycle');
  }
  for (const l of S.lanes) if (l.parent && by.get(l.parent)?.kind !== 'lane') err(l.line, `parent "${l.parent}" is not a lane`, 'name a declared lane, or leave the cell empty');
  // a node inside a region takes the region's lane and band, so only outermost elements name them
  const outer = m.els.filter((e) => (NODE_KINDS.includes(e.kind) || S.isRegion(e.id)) && !S.container.get(e.id));
  if (S.lanes.length) for (const n of outer.filter((x) => !S.laneOf.get(x.id))) err(n.line, `${n.kind} "${n.id}" is in no lane`, `add the lane to in=: ${S.leaves.join(', ')}`);
  if (S.bands.length) for (const n of outer.filter((x) => !S.bandOf.get(x.id))) err(n.line, `${n.kind} "${n.id}" is in no band`, `add a band to in=: ${S.bands.join(', ')}`);
  const params = m.els.filter((e) => e.kind === 'param');
  if (params.length && !m.name) err(params[0].line, 'parameter nodes need the activity frame', 'add name="<activity name>" to @activity');
  for (const p of m.els.filter((e) => e.kind === 'pin' && !e.auto)) {
    const o = by.get(p.owner);
    if (!o) err(p.line, `pin owner "${p.owner}" is not declared`, 'name an action or an expansion region');
    else if (!isAction(o.kind) && o.kind !== 'expansion') err(p.line, `a pin sits on an action or an expansion region, not on ${o.kind} "${o.id}"`, 'draw an object node instead, or move the pin to an action');
  }
  for (const n of m.els.filter((e) => e.kind === 'note')) if (n.target && !by.has(n.target)) err(n.line, `note target "${n.target}" is not declared`, 'name a node, region or lane, or leave the cell empty');
  for (const n of m.els.filter((e) => e.kind === 'note')) if (n.target && ['pin', 'param', 'band', 'note'].includes(by.get(n.target)?.kind)) err(n.line, `a note attaches to a node, region or lane, not to ${by.get(n.target).kind} "${n.target}"`, 'attach it to the owner');

  // flows
  const ends = new Set([...NODE_KINDS, 'pin', 'param']);
  const inc = new Map();
  const outg = new Map();
  for (const e of m.edges) {
    for (const id of [e.from, e.to]) {
      const t = by.get(id);
      if (!t) err(e.line, `"${id}" is not declared`, 'declare the node first, or fix the id');
      else if (!ends.has(t.kind)) err(e.line, `a flow cannot end on ${t.kind} "${id}"`, t.kind === 'expansion' ? 'flow into one of its expansion nodes (pin rows)' : 'connect nodes, pins or parameter nodes');
    }
    if (e.from === e.to) err(e.line, `"${e.from}" flows to itself`, 'loop back through a merge node');
    const to = e.pin ?? e.to;
    (outg.get(e.from) ?? outg.set(e.from, []).get(e.from)).push(e);
    (inc.get(to) ?? inc.set(to, []).get(to)).push(e);
    if (e.kind === 'handler' && by.get(e.to) && !isAction(by.get(e.to).kind)) err(e.line, `exception handler body "${e.to}" is not an action`, 'point !~> at the action that handles the exception');
    if (e.kind === 'interrupt' && by.get(e.from) && by.get(e.to)) {
      const base = (id) => (by.get(id).kind === 'pin' ? by.get(id).owner : id);
      const src = S.ancestors(base(e.from)).filter((id) => by.get(id)?.kind === 'region');
      const dst = new Set(S.ancestors(base(e.to)));
      if (!src.length) err(e.line, `interrupting edge from "${e.from}" does not start in an interruptible region`, `put "${e.from}" in a region row with in=, or use -->`);
      else if (src.every((r) => dst.has(r))) err(e.line, 'interrupting edge ends inside the region it interrupts', 'point ~~> at a node outside the region');
    }
    if (e.label && e.label.length > design.budgets['label-chars']) warn(e.line, `label of ${e.label.length} characters (limit ${design.budgets['label-chars']})`, 'shorten the guard; move detail into a note');
  }
  const n = (map, id) => (map.get(id) || []).length;
  for (const x of nodes) {
    const i = n(inc, x.id);
    const o = n(outg, x.id);
    if (x.kind === 'initial' && i) err(x.line, `initial node "${x.id}" has an incoming flow`, 'flows leave an initial node; never enter it');
    if ((x.kind === 'final' || x.kind === 'flowfinal') && o) err(x.line, `${x.kind === 'final' ? 'activity final' : 'flow final'} "${x.id}" has an outgoing flow`, 'a final node ends the flow; remove the flow out of it');
    if (x.kind === 'fork' && (i !== 1 || o < 2)) err(x.line, `fork "${x.id}" has ${i} incoming and ${o} outgoing flows`, 'a fork takes one flow in and splits it into two or more');
    if (x.kind === 'join' && (o < 1 || i < 2)) err(x.line, `join "${x.id}" has ${i} incoming and ${o} outgoing flows`, 'a join gathers two or more flows into one (two or more out make it a combined join and fork)');
    if (x.kind === 'decision' && (i < 1 || o < 2)) err(x.line, `decision "${x.id}" has ${i} incoming and ${o} outgoing flows`, 'a decision takes one flow in and offers two or more guarded branches');
    if (x.kind === 'merge' && (o !== 1 || i < 2)) err(x.line, `merge "${x.id}" has ${i} incoming and ${o} outgoing flows`, 'a merge brings two or more alternative flows into one');
    if (x.kind === 'decision') {
      const outs = outg.get(x.id) || [];
      if (outs.filter((e) => /\[\s*else\s*\]/.test(e.label || '')).length > 1) err(x.line, `decision "${x.id}" has two [else] branches`, 'only one branch may be [else]');
      for (const e of outs) if (!/\[[^\]]*\]/.test(e.label || '')) warn(e.line, `branch ${e.from} --> ${e.to} has no guard`, 'write the condition as [guard] in the label cell, or [else]');
    }
    if (isAction(x.kind) && x.label.length > design.budgets['label-chars']) warn(x.line, `label of ${x.label.length} characters (limit ${design.budgets['label-chars']})`, 'name the action with a short verb phrase');
  }
  for (const p of m.els.filter((e) => e.kind === 'pin' && by.get(e.owner) && isAction(by.get(e.owner).kind))) {
    if (p.dir === 'in' && n(outg, p.id)) err(p.line, `input pin "${p.id}" has an outgoing flow`, 'flows enter an input pin; make it an out pin');
    if (p.dir === 'out' && n(inc, p.id)) err(p.line, `output pin "${p.id}" has an incoming flow`, 'flows leave an output pin; make it an in pin');
  }
  for (const p of params) {
    if (p.dir === 'in' && n(inc, p.id)) err(p.line, `input parameter "${p.id}" has an incoming flow`, 'an input parameter only feeds the activity');
    if (p.dir === 'out' && n(outg, p.id)) err(p.line, `output parameter "${p.id}" has an outgoing flow`, 'an output parameter only collects results');
  }
  const conns = new Map();
  for (const c of nodes.filter((x) => x.kind === 'connector')) (conns.get(c.label) ?? conns.set(c.label, []).get(c.label)).push(c);
  for (const [label, cs] of conns) if (cs.length !== 2 || !cs.some((c) => n(inc, c.id)) || !cs.some((c) => n(outg, c.id))) warn(cs[0].line, `connector "${label}" is not a pair`, 'draw two connectors with the same label: one the flow enters, one it leaves');
  // size budgets
  const B = design.budgets;
  const count = nodes.length + m.els.filter((e) => e.kind === 'param').length;
  if (count > B['hard-nodes']) err(null, `${count} nodes (limit ${B['hard-nodes']})`, 'split the activity: move a part into its own diagram behind a call behavior action');
  else if (count > B['soft-nodes']) warn(null, `${count} nodes (soft limit ${B['soft-nodes']})`, 'consider a call behavior action for a sub-activity');
  if (m.edges.length > B['hard-edges']) err(null, `${m.edges.length} flows (limit ${B['hard-edges']})`, 'split the activity into smaller diagrams');
  else if (m.edges.length > B['soft-edges']) warn(null, `${m.edges.length} flows (soft limit ${B['soft-edges']})`, 'consider splitting the activity');
  return out;
}

/** The outline a node is drawn with, for the line checks. */
const outline = (k) => (['initial', 'final', 'flowfinal', 'connector'].includes(k) ? 'circle' : k === 'decision' || k === 'merge' ? 'diamond' : 'rect');

const ids = (m) => m.els.filter((e) => NODE_KINDS.includes(e.kind) || e.kind === 'param').map((e) => e.id);

// ---- render

const PAD = 16;

async function render(m, design) {
  useFonts(design);
  const mode = m.flow;
  const down = mode === 'down';
  const S = structure(m);
  const { by } = S;
  const A = (w, h) => (down ? { w, h } : { w: h, h: w }); // real size → abstract (across, along)
  const geo = geometry();
  const L = (role) => lineH(role, design);

  // real sizes
  const pinsOf = new Map();
  for (const p of m.els.filter((e) => e.kind === 'pin')) (pinsOf.get(p.owner) ?? pinsOf.set(p.owner, []).get(p.owner)).push(p);
  const real = new Map();
  for (const el of m.els)
    if (NODE_KINDS.includes(el.kind) || el.kind === 'param') {
      const ps = pinsOf.get(el.id) || [];
      real.set(el.id, { ...sizeNode({ ...el, pins: { in: ps.filter((p) => p.dir === 'in').length, out: ps.filter((p) => p.dir === 'out').length } }, design, mode), el });
    }
  const noteLines = (t) => wrap(t, 'body', 210, design);
  const notes = m.els.filter((e) => e.kind === 'note').map((n) => ({ id: n.id, lines: noteLines(n.label), target: n.target, el: n }));
  for (const d of m.els.filter((e) => e.kind === 'decision' && e.label)) notes.push({ id: `${d.id}~input`, lines: [guil('decisionInput'), ...noteLines(d.label)], target: d.id, auto: true });
  for (const n of notes) n.size = sizeNote(n.lines, design);

  // which level (region or root) every flow segment lives in
  const parent = (id) => S.container.get(id) ?? null;
  const inside = (id, R) => {
    const el = by.get(id);
    const base = el?.kind === 'pin' ? (by.get(el.owner)?.kind === 'expansion' ? by.get(el.owner).id : el.owner) : id;
    if (el?.kind === 'pin' && by.get(el.owner)?.kind === 'expansion') return base === R ? false : S.ancestors(base).includes(R);
    return S.ancestors(base).includes(R);
  };
  const endpoint = (id, other) => {
    const el = by.get(id);
    if (el.kind === 'pin') {
      const o = by.get(el.owner);
      if (o.kind === 'expansion') return inside(other, o.id) ? { level: o.id, item: id, port: null } : { level: parent(o.id), item: o.id, port: id };
      return { level: parent(o.id), item: o.id, port: id };
    }
    if (el.kind === 'param') return { level: null, item: id, port: null };
    return { level: parent(id), item: id, port: null };
  };
  const chainUp = (lvl) => {
    const out = [lvl];
    for (let c = lvl; c; c = parent(c)) out.push(parent(c));
    return out;
  };
  const levels = new Map([[null, { nodes: [], edges: [], boundary: [] }]]);
  for (const r of m.els.filter((e) => S.isRegion(e.id))) levels.set(r.id, { nodes: [], edges: [], boundary: [] });
  const lv = (id) => levels.get(id ?? null);
  const segsOf = new Map();
  for (const e of m.edges) {
    const to = e.pin ?? e.to;
    const a = endpoint(e.from, to);
    const b = endpoint(to, e.from);
    const ca = chainUp(a.level);
    const cb = chainUp(b.level);
    const lca = ca.find((x) => cb.includes(x)) ?? null;
    const segs = [];
    let cur = { item: a.item, port: a.port };
    for (let lvl = a.level; lvl !== lca; lvl = parent(lvl)) {
      const bid = `${e.id}^${lvl}`;
      lv(lvl).boundary.push({ id: bid, side: 'bottom', w: 2, h: 0 });
      segs.push({ level: lvl, from: cur.item, fromPort: cur.port, to: bid });
      cur = { item: lvl, port: bid };
    }
    const tail = [];
    let curB = { item: b.item, port: b.port };
    for (let lvl = b.level; lvl !== lca; lvl = parent(lvl)) {
      const bid = `${e.id}v${lvl}`;
      lv(lvl).boundary.push({ id: bid, side: 'top', w: 2, h: 0 });
      tail.unshift({ level: lvl, from: bid, to: curB.item, toPort: curB.port });
      curB = { item: lvl, port: bid };
    }
    segs.push({ level: lca, from: cur.item, fromPort: cur.port, to: curB.item, toPort: curB.port }, ...tail);
    segs.forEach((s, i) => {
      s.id = `${e.id}#${i}`;
      lv(s.level).edges.push(s);
    });
    segsOf.set(e.id, segs);
  }
  // expansion nodes are boundary nodes of their region
  for (const p of m.els.filter((e) => e.kind === 'pin' && by.get(e.owner)?.kind === 'expansion')) lv(p.owner).boundary.push({ id: p.id, side: p.dir === 'in' ? 'top' : 'bottom', w: EXP.w, h: EXP.h, exp: true });
  for (const p of m.els.filter((e) => e.kind === 'param')) lv(null).boundary.push({ id: p.id, side: p.dir === 'in' ? 'top' : 'bottom', ...A(real.get(p.id).w, real.get(p.id).h), param: true });

  // pin label room and fixed pin ports on actions
  const pinLab = (p) => (p.label ? { w: Math.ceil(tw(p.label, 'mono', design) + 8), h: L('mono') + 2 } : null);
  const pinRoom = (ps) => Math.max(0, ...ps.map((p) => pinLab(p)).filter(Boolean).map((s) => (down ? s.h : s.w) + 4));
  const leafIndex = new Map(S.leaves.map((id, i) => [id, i]));
  const bandIndex = new Map(S.bands.map((id, i) => [id, i]));
  const item = (id) => {
    const rs = real.get(id);
    const a = A(rs.w, rs.h);
    const n = { id, ...a, shape: rs.shape };
    if (rs.body) n.body = down ? { c: rs.body.x + rs.body.w / 2, half: rs.body.w / 2, r: rs.body.h / 2 } : { c: rs.body.y + rs.body.h / 2, half: rs.body.h / 2, r: rs.body.w / 2 };
    const ps = pinsOf.get(id) || [];
    if (ps.length) {
      n.ports = {};
      for (const dir of ['in', 'out']) {
        const side = ps.filter((p) => p.dir === dir);
        side.forEach((p, i) => (n.ports[p.id] = { side: dir, c: (a.w * (i + 1)) / (side.length + 1), ext: PIN / 2 }));
      }
      n.padBefore = a.h / 2 + pinRoom(ps.filter((p) => p.dir === 'in'));
      n.padAfter = a.h / 2 + pinRoom(ps.filter((p) => p.dir === 'out'));
    }
    return n;
  };
  for (const id of real.keys()) if (by.get(id).kind !== 'param') lv(parent(id)).nodes.push(id);
  for (const r of m.els.filter((e) => S.isRegion(e.id))) lv(parent(r.id)).nodes.push(r.id);
  const levelOfTarget = (t) => (by.get(t)?.kind === 'lane' || !t ? null : parent(t));
  for (const n of notes) lv(levelOfTarget(n.target)).nodes.push(n.id);

  // lay out regions innermost first, then the root
  const depthOf = (id) => S.ancestors(id).length;
  const regionOrder = m.els.filter((e) => S.isRegion(e.id)).sort((a, b) => depthOf(b.id) - depthOf(a.id));
  const sub = new Map();
  const noteBy = new Map(notes.map((n) => [n.id, n]));
  const graphFor = (lvl, rootOpts) => {
    const L2 = lv(lvl);
    const gnodes = [];
    for (const id of L2.nodes) {
      let n;
      if (noteBy.has(id)) {
        const nt = noteBy.get(id);
        n = { id, ...A(nt.size.w, nt.size.h) };
        if (nt.target && by.get(nt.target)?.kind !== 'lane') n.anchor = by.get(nt.target)?.kind === 'pin' ? by.get(nt.target).owner : nt.target;
        else if (nt.target) n.lane = leafIndex.get(nt.target) ?? 0;
        else n.lane = S.leaves.length - 1;
      } else if (sub.has(id)) {
        const s = sub.get(id);
        n = { id, w: s.w, h: s.h, ports: s.ports };
      } else n = item(id);
      if (lvl === null && !n.anchor && !noteBy.has(id)) {
        n.lane = leafIndex.get(S.laneOf.get(id)) ?? 0;
        n.band = bandIndex.get(S.bandOf.get(id)) ?? 0;
      }
      gnodes.push(n);
    }
    for (const b of L2.boundary) gnodes.push({ id: b.id, w: b.w, h: b.h, boundary: b.side, shape: 'point' });
    const gedges = L2.edges.map((s) => {
      const e = m.edges[Number(s.id.slice(1).split('#')[0])];
      const lines = s.id.endsWith('#0') ? edgeLines(e.kind === 'handler' ? '' : e.label) : [];
      const ls = lines.length ? linesSize(lines, design) : null;
      return { id: s.id, from: s.from, to: s.to, fromPort: s.fromPort, toPort: s.toPort, label: ls ? A(ls.w, ls.h) : null };
    });
    return layoutFlow({ nodes: gnodes, edges: gedges, lanes: rootOpts?.lanes }, { lanePad: rootOpts ? 18 : 0, gap: 28, base: 40, header: rootOpts?.header });
  };
  // a region's label (or expansion keyword) sits top left inside it; content shifts across when a border port is in its way
  const regionLabel = (r) => (r.kind === 'expansion' ? { text: guil(r.mode), role: 'mono' } : r.label ? { text: r.label, role: 'body' } : null);
  const clearLabel = (lay, lab, top) => {
    if (!lab) return 0;
    const sz = A(tw(lab.text, lab.role, design), L(lab.role));
    let minC = Infinity;
    for (const n of Object.values(lay.nodes)) if (n.r < top + sz.h + 10) minC = Math.min(minC, n.c);
    for (const e of Object.values(lay.edges)) for (const p of e.points) if (p[1] < top + sz.h + 10) minC = Math.min(minC, p[0]);
    return Math.max(0, 10 + sz.w + 10 - PAD - minC);
  };
  for (const r of regionOrder) {
    const lay = graphFor(r.id);
    const lab = regionLabel(r);
    const labA = lab ? A(tw(lab.text, lab.role, design), L(lab.role)) : null;
    const top = lay.hasTop ? lay.ranks[0].r + lay.ranks[0].h / 2 : -(PAD + (labA ? labA.h + 6 : 0));
    const lastK = lay.ranks.length - 1;
    const bottom = lay.hasBottom ? lay.ranks[lastK].r + lay.ranks[lastK].h / 2 : lay.height + PAD;
    const shift = lay.hasTop ? clearLabel(lay, lab, top) : 0;
    const ports = {};
    for (const b of lv(r.id).boundary) {
      const n = lay.nodes[b.id];
      ports[b.id] = { side: b.side === 'top' ? 'in' : 'out', c: PAD + shift + n.c + n.w / 2, ext: n.h / 2 };
    }
    sub.set(r.id, { lay, w: lay.width + 2 * PAD + shift, h: bottom - top, ports, off: { c: PAD + shift, r: -top }, lab, labA });
  }

  // root: lanes, bands, headers, the frame
  const hh = L('name') + 16;
  const laneLab = (l) => tw(l.label, 'name', design) + 28;
  const depthMax = Math.max(0, ...S.lanes.map((l) => S.depth.get(l.id) ?? 0)) + (S.lanes.length ? 1 : 0);
  const headAlong = down ? Array(depthMax).fill(hh) : Array.from({ length: depthMax }, (_, d) => Math.ceil(Math.max(...S.lanes.filter((l) => S.depth.get(l.id) === d).map(laneLab), 40)));
  const laneMin = new Map();
  const needAcross = (l) => (down ? laneLab(l) : hh);
  const minOf = (l) => {
    const k = S.kids(l.id);
    if (!k.length) return laneMin.set(l.id, Math.max(needAcross(l), down ? 150 : 96)).get(l.id);
    const sum = k.reduce((s, c) => s + minOf(c), 0);
    if (sum < needAcross(l)) laneMin.set(k.at(-1).id, laneMin.get(k.at(-1).id) + needAcross(l) - sum);
    return Math.max(sum, needAcross(l));
  };
  for (const l of S.lanes.filter((x) => !x.parent || !by.has(x.parent))) minOf(l);
  const frame = m.name ? { text: m.name, w: tw(m.name, 'name', design), h: L('name') + 12 } : null;
  const topParams = lv(null).boundary.some((b) => b.side === 'top');
  const nameAlong = frame && down && !topParams ? frame.h : 0;
  const headSize = headAlong.reduce((a, b) => a + b, 0) + nameAlong;
  const rootLay0 = { lanes: S.leaves.map((id) => ({ min: laneMin.get(id) })), header: headSize ? { before: lv(null).boundary.some((b) => b.side === 'top') ? 1 : 0, size: headSize + (S.lanes.length ? 20 : 6) } : null };
  const lay = graphFor(null, rootLay0);
  if (lay.headerR === null && rootLay0.header) lay.headerR = 0;
  const bandAcross = S.bands.length ? Math.ceil(down ? Math.max(...S.bands.map((b) => tw(by.get(b).label, 'name', design))) + 28 : hh) : 0;
  const nameAcross = frame && !down ? frame.h : 0;
  const fPad = frame ? PAD : 0;
  let shiftC = 0;
  if (frame && down) {
    // the frame name sits top left; a parameter node on the top border must not cover it
    for (const b of lv(null).boundary) if (b.side === 'top') shiftC = Math.max(shiftC, 10 + frame.w + 14 - (fPad + bandAcross + lay.nodes[b.id].c));
  }
  const c0 = fPad + nameAcross + bandAcross + shiftC;
  const lastK = lay.ranks.length - 1;
  const fTop = lay.hasTop ? lay.ranks[0].r + lay.ranks[0].h / 2 : -(frame ? 10 : 0);
  const fBottom = lay.hasBottom ? lay.ranks[lastK].r + lay.ranks[lastK].h / 2 : lay.height + (frame ? 10 : 0);
  const r0 = -fTop + 1;
  const totalC = c0 + lay.width + fPad;
  const totalR = fBottom - fTop + 2;

  // absolute abstract boxes and edge points
  const abs = new Map();
  const segPts = new Map();
  const place = (layout, oc, or) => {
    for (const [id, n] of Object.entries(layout.nodes)) {
      abs.set(id, { c: oc + n.c, r: or + n.r, w: n.w, h: n.h });
      if (sub.has(id)) {
        const s = sub.get(id);
        place(s.lay, oc + n.c + s.off.c, or + n.r + s.off.r);
      }
    }
    for (const [id, e] of Object.entries(layout.edges)) segPts.set(id, e.points.map(([c, r]) => [oc + c, or + r]));
  };
  place(lay, c0, r0);
  const X = (c, r) => (down ? [c, r] : [r, c]);
  const box = (a) => (down ? { x: a.c, y: a.r, w: a.w, h: a.h } : { x: a.r, y: a.c, w: a.h, h: a.w });
  const [W, Hh] = down ? [totalC, totalR] : [totalR, totalC];
  const gid = `uml-${m.id}`;
  const parts = { lanes: [], regions: [], edges: [], nodes: [], labels: [] };
  const frameId = `${m.id}~frame`;
  if (frame) geo.node(frameId, ...Object.values(box({ c: fPad / 2, r: r0 + fTop, w: totalC - fPad, h: fBottom - fTop })), null, { area: true });

  // lanes and bands
  const headTop = r0 + (lay.headerR ?? 0) + nameAlong;
  const lanesEnd = lay.hasBottom ? r0 + fBottom - 0.01 : r0 + lay.height;
  const leafSpan = new Map(S.leaves.map((id, i) => [id, [c0 + lay.lanes[i].c, c0 + lay.lanes[i].c + lay.lanes[i].w]]));
  const spanOf = (id) => {
    const k = S.kids(id);
    if (!k.length) return leafSpan.get(id);
    const s = k.map((c) => spanOf(c.id));
    return [Math.min(...s.map((x) => x[0])), Math.max(...s.map((x) => x[1]))];
  };
  const laneParent = (l) => (l.parent && by.has(l.parent) ? l.parent : frame ? frameId : null);
  const alongAt = (d) => headAlong.slice(0, d).reduce((a, b) => a + b, 0);
  S.lanes.forEach((l) => {
    const d = S.depth.get(l.id);
    if (d === undefined) return;
    const [ca, cb] = spanOf(l.id);
    const leaf = !S.kids(l.id).length;
    const rTop = headTop + alongAt(d);
    const full = box({ c: ca, r: rTop, w: cb - ca, h: lanesEnd - rTop });
    const hb = box({ c: ca, r: rTop, w: cb - ca, h: leaf ? alongAt(depthMax) - alongAt(d) : headAlong[d] });
    geo.node(l.id, full.x, full.y, full.w, full.h, laneParent(l), { area: true });
    const tint = leaf && leafIndex.get(l.id) % 2 === 1 ? ' a-lane-alt' : '';
    parts.lanes.push(`<rect class="a-lane${tint}" x="${r1(full.x)}" y="${r1(full.y)}" width="${r1(full.w)}" height="${r1(full.h)}"/><rect class="a-lane-head" x="${r1(hb.x)}" y="${r1(hb.y)}" width="${r1(hb.w)}" height="${r1(hb.h)}"/>`);
    parts.labels.push(text(geo, l.label, hb.x + hb.w / 2, hb.y + hb.h / 2 + 5, 'name', design, { anchor: 'middle', owner: l.id }));
  });
  if (S.bands.length) {
    const bodyTop = S.lanes.length ? headTop + alongAt(depthMax) : r0 + (lay.headerR ?? 0) + nameAlong;
    const cuts = [bodyTop, ...lay.breaks.map((b) => r0 + b.r), lanesEnd];
    const laneC0 = c0;
    const laneC1 = c0 + lay.width;
    if (S.lanes.length) {
      const corner = box({ c: laneC0 - bandAcross, r: headTop, w: bandAcross, h: bodyTop - headTop });
      parts.lanes.push(`<rect class="a-lane-head a-corner" x="${r1(corner.x)}" y="${r1(corner.y)}" width="${r1(corner.w)}" height="${r1(corner.h)}"/>`);
    }
    S.bands.forEach((b, i) => {
      if (i >= cuts.length - 1) return;
      const cell = box({ c: laneC0 - bandAcross, r: cuts[i], w: bandAcross, h: cuts[i + 1] - cuts[i] });
      geo.node(`${b}~band`, cell.x, cell.y, cell.w, cell.h, frame ? frameId : null, { area: true });
      parts.lanes.push(`<rect class="a-lane-head" x="${r1(cell.x)}" y="${r1(cell.y)}" width="${r1(cell.w)}" height="${r1(cell.h)}"/>`);
      parts.labels.push(text(geo, by.get(b).label, cell.x + cell.w / 2, cell.y + cell.h / 2 + 5, 'name', design, { anchor: 'middle', owner: `${b}~band` }));
      if (i) {
        const [p, q] = [X(laneC0 - bandAcross, cuts[i]), X(laneC1, cuts[i])];
        parts.lanes.push(`<path class="a-band-rule" d="M${r1(p[0])} ${r1(p[1])} L${r1(q[0])} ${r1(q[1])}"/>`);
      }
    });
  }

  // regions
  const geoParent = (id) => {
    const c = parent(id);
    if (c) return c;
    const l = S.laneOf.get(id);
    return l ?? (frame ? frameId : null);
  };
  for (const r of regionOrder.slice().reverse()) {
    const b = box(abs.get(r.id));
    const s = sub.get(r.id);
    geo.node(r.id, b.x, b.y, b.w, b.h, geoParent(r.id), { area: true });
    parts.regions.push(`<rect class="a-region${r.kind === 'expansion' ? ' a-expansion' : ''}" x="${r1(b.x)}" y="${r1(b.y)}" width="${r1(b.w)}" height="${r1(b.h)}" rx="12"/>`);
    if (s.lab) {
      const ty = s.lay.hasTop && down ? b.y + 10 + L(s.lab.role) : b.y + 8 + L(s.lab.role) * 0.8;
      const tx = s.lay.hasTop && !down ? b.x + 14 : b.x + 10;
      parts.regions.push(text(geo, s.lab.text, tx, down ? ty : b.y + 8 + L(s.lab.role) * 0.8 + (s.lay.hasTop ? 8 : 0), s.lab.role, design, { owner: r.id }));
    }
  }

  // nodes, pins, parameters, notes
  const obstacles = [];
  const nodeHref = (id, inner) => `<g class="n" data-node="${id}">${inner}</g>`;
  for (const [id, rs] of real) {
    const el = by.get(id);
    const b = box(abs.get(id));
    const gp = el.kind === 'param' ? (frame ? frameId : null) : geoParent(id);
    let labelOwner;
    if (rs.body && rs.lines.length) {
      // a time event: the hourglass is what flows attach to; its time expression is a separate box beside or below it
      const hb = { x: b.x + rs.body.x, y: b.y + rs.body.y, w: rs.body.w, h: rs.body.h };
      const lb = down ? { x: hb.x + hb.w + 4, y: b.y, w: b.x + b.w - hb.x - hb.w - 4, h: b.h } : { x: b.x, y: hb.y + hb.h + 2, w: b.w, h: b.y + b.h - hb.y - hb.h - 2 };
      geo.node(id, hb.x, hb.y, hb.w, hb.h, gp);
      geo.node((labelOwner = `${id}~label`), lb.x, lb.y, lb.w, lb.h, gp);
    } else geo.node(id, b.x, b.y, b.w, b.h, gp, { shape: outline(el.kind) });
    obstacles.push(b);
    parts.nodes.push(nodeHref(id, paintNode(geo, { ...el, ...rs, id, labelOwner }, b, design)));
  }
  const pinBox = new Map();
  for (const p of m.els.filter((e) => e.kind === 'pin')) {
    const owner = by.get(p.owner);
    if (!owner) continue;
    let b;
    if (owner.kind === 'expansion') b = box(abs.get(p.id));
    else {
      const o = abs.get(owner.id);
      const n = item(owner.id).ports[p.id];
      b = box({ c: o.c + n.c - PIN / 2, r: n.side === 'in' ? o.r - PIN / 2 : o.r + o.h - PIN / 2, w: PIN, h: PIN });
    }
    pinBox.set(p.id, b);
    geo.node(`${p.id}~pin`, b.x, b.y, b.w, b.h, owner.id);
    obstacles.push(b);
    parts.nodes.push(paintPin(b, owner.kind === 'expansion'));
  }
  for (const n of notes) {
    const a = abs.get(n.id);
    if (!a) continue;
    const b = box(a);
    const t = n.target ? by.get(n.target) : null;
    const gp = t && t.kind !== 'lane' ? geoParent(t.kind === 'pin' ? t.owner : t.id) : t ? t.id : S.leaves.length ? S.leaves.at(-1) : frame ? frameId : null;
    geo.node(n.id, b.x, b.y, b.w, b.h, gp);
    obstacles.push(b);
    let anchor = '';
    if (t && t.kind !== 'lane') {
      const tb = box(abs.get(t.kind === 'pin' ? t.owner : t.id));
      // the anchor runs from the note's near side to the target's near side, across the flow
      const [p, q] = down ? [[b.x, b.y + b.h / 2], [tb.x + tb.w, b.y + b.h / 2]] : [[b.x + b.w / 2, b.y], [b.x + b.w / 2, tb.y + tb.h]];
      anchor = `<path class="u-anchor" d="M${r1(p[0])} ${r1(p[1])} L${r1(q[0])} ${r1(q[1])}"/>`;
    }
    parts.nodes.push(`${anchor}${paintNote(geo, n.id, n.size, b.x, b.y, design)}`);
  }

  // edges
  const segments = [];
  const paths = [];
  for (const e of m.edges) {
    const segs = segsOf.get(e.id);
    let pts = [];
    for (const s of segs) pts.push(...(segPts.get(s.id) || []));
    pts = tidy(pts).map(([c, r]) => X(c, r));
    paths.push({ e, pts });
    for (let i = 0; i + 1 < pts.length; i++) segments.push({ owner: e.id, p: pts[i], q: pts[i + 1] });
    const owner = (id) => (by.get(id)?.kind === 'pin' ? by.get(id).owner : id);
    const border = segs.length > 1 ? segPts.get(segs[0].id)?.at(-1) : null;
    parts.edges.push(edgePath(gid, pts, { from: owner(e.from), to: owner(e.to), lightning: e.kind !== 'flow', zigAt: e.kind === 'interrupt' && border ? X(...border) : null }));
  }

  // frame and parameter nodes
  let frameSvg = '';
  const fb = frame ? box({ c: fPad / 2, r: r0 + fTop, w: totalC - fPad, h: fBottom - fTop }) : null;
  if (frame) {
    const nameY = nameAlong ? r0 + (lay.headerR ?? 0) + 6 + L('name') * 0.8 : fb.y + 8 + L('name') * 0.8;
    frameSvg = text(geo, frame.text, fb.x + 10, nameY, 'name', design, { owner: frameId });
  }
  // labels: pin names first (fixed beside their pin), then the join specs, then flow labels near their source
  const reqs = [];
  for (const p of m.els.filter((e) => e.kind === 'pin' && e.label)) {
    const b = pinBox.get(p.id);
    if (!b) continue;
    const lines = [{ text: p.label, role: 'mono' }];
    const s = linesSize(lines, design);
    const outward = by.get(p.owner).kind === 'expansion' ? (p.dir === 'in' ? -1 : 1) : p.dir === 'in' ? -1 : 1;
    const cands = down
      ? [[b.x + b.w + 3, outward < 0 ? b.y - s.h + 3 : b.y + b.h - 3], [b.x - s.w - 3, outward < 0 ? b.y - s.h + 3 : b.y + b.h - 3], [b.x + b.w + 3, outward < 0 ? b.y - s.h - 2 : b.y + b.h + 2]]
      : [[outward < 0 ? b.x - s.w + 3 : b.x + b.w - 3, b.y - s.h - 2], [outward < 0 ? b.x - s.w + 3 : b.x + b.w - 3, b.y + b.h + 2]];
    reqs.push({ lines, w: s.w, h: s.h, cands, owner: null });
  }
  for (const j of m.els.filter((e) => e.kind === 'join' && e.label)) {
    const b = box(abs.get(j.id));
    const t = /^\{/.test(j.label) ? j.label : `{joinSpec = ${j.label}}`;
    const lines = [{ text: t, role: 'mono' }];
    const s = linesSize(lines, design);
    const cands = down ? [[b.x + b.w + 6, b.y + b.h / 2 - s.h / 2], [b.x + b.w / 2 + 8, b.y + b.h + 4], [b.x - s.w - 6, b.y + b.h / 2 - s.h / 2]] : [[b.x + b.w / 2 - s.w / 2, b.y + b.h + 6], [b.x + b.w + 4, b.y + b.h / 2 + 8], [b.x + b.w / 2 - s.w / 2, b.y - s.h - 6]];
    reqs.push({ lines, w: s.w, h: s.h, cands, owner: null });
  }
  for (const { e, pts } of paths) {
    const lines = e.kind === 'handler' ? [] : edgeLines(e.label);
    if (!lines.length) continue;
    const s = linesSize(lines, design);
    reqs.push({ lines, w: s.w, h: s.h, cands: edgeCandidates(pts, s.w, s.h), owner: e.id });
  }
  const fixedTexts = geo.data.texts.map((t) => ({ x: t.x, y: t.y, w: t.w, h: t.h }));
  // lane and band borders count, more lightly than flows, as lines a label should not sit across
  const borders = geo.data.nodes.filter((n) => n.area && n.id !== frameId).flatMap((n) => [[[n.x, n.y], [n.x + n.w, n.y]], [[n.x, n.y + n.h], [n.x + n.w, n.y + n.h]], [[n.x, n.y], [n.x, n.y + n.h]], [[n.x + n.w, n.y], [n.x + n.w, n.y + n.h]]]).map(([p, q]) => ({ owner: 'border', p, q }));
  placeLabels(reqs, [...obstacles, ...fixedTexts], [...segments, ...borders], { x: 0, y: 0, w: W, h: Hh, penalty: frame ? 20 : 150 });
  for (const q of reqs) parts.labels.push(paintPlate(geo, q.lines, q.at, design));
  if (frame) {
    // the frame holds every label: widen it when one sits past either side
    const x0 = Math.min(fb.x, ...reqs.map((q) => q.at.x - 8));
    fb.w = Math.max(fb.x + fb.w, ...reqs.map((q) => q.at.x + q.at.w + 8)) - x0;
    fb.x = x0;
    Object.assign(geo.data.nodes.find((n) => n.id === frameId), { x: fb.x, w: fb.w });
    frameSvg = `<rect class="a-activity" x="${r1(fb.x)}" y="${r1(fb.y)}" width="${r1(fb.w)}" height="${r1(fb.h)}" rx="14"/>${frameSvg}`;
  }

  const body = `${frameSvg}<g class="a-lanes">${parts.lanes.join('')}</g><g class="a-regions">${parts.regions.join('')}</g><g class="a-edges">${parts.edges.join('')}</g><g class="a-nodes">${parts.nodes.join('')}</g><g class="a-labels">${parts.labels.join('')}</g>`;
  return finish(geo, body, W, Hh, segments, { gid, type: 'activity', title: m.title, desc: twin(m).join('. ') });
}

// ---- text version

function twin(m) {
  const S = structure(m);
  const { by } = S;
  const name = (id) => {
    const el = by.get(id);
    if (!el) return id;
    if (el.kind === 'pin') return `${el.label ? `pin ${el.label}` : 'pin'} of ${name(el.owner)}`;
    if (CONTROL.has(el.kind) && !el.label) return `${KIND_NAME[el.kind].toLowerCase()} ${id}`;
    return el.label || id;
  };
  const out = [];
  if (m.name) out.push(`Activity ${m.name}`);
  for (const p of m.els.filter((e) => e.kind === 'param')) out.push(`${p.dir === 'in' ? 'Input' : 'Output'} parameter ${p.label}`);
  for (const l of S.lanes) out.push(`Lane ${l.label}${l.parent ? ` inside ${by.get(l.parent)?.label ?? l.parent}` : ''}`);
  for (const b of m.els.filter((e) => e.kind === 'band')) out.push(`Band ${b.label}`);
  for (const r of m.els.filter((e) => S.isRegion(e.id))) out.push(r.kind === 'expansion' ? `Expansion region ${r.id} (${r.mode})` : `Interruptible region ${r.label ?? r.id}`);
  for (const el of m.els.filter((e) => NODE_KINDS.includes(e.kind))) {
    const where = [S.laneOf.get(el.id) && `lane ${by.get(S.laneOf.get(el.id)).label}`, S.bandOf.get(el.id) && `band ${by.get(S.bandOf.get(el.id)).label}`, S.container.get(el.id) && `region ${S.container.get(el.id)}`].filter(Boolean);
    const extra = el.kind === 'join' && el.label ? ` {joinSpec = ${el.label}}` : el.kind === 'decision' && el.label ? ` (decision input: ${el.label})` : '';
    out.push(`${KIND_NAME[el.kind]} ${CONTROL.has(el.kind) ? el.id : `"${el.label}"`}${extra}${where.length ? ` in ${where.join(', ')}` : ''}`);
  }
  for (const p of m.els.filter((e) => e.kind === 'pin' && !e.auto)) out.push(`${by.get(p.owner)?.kind === 'expansion' ? 'Expansion node' : p.dir === 'in' ? 'Input pin' : 'Output pin'}${p.label ? ` ${p.label}` : ''} on ${name(p.owner)}${by.get(p.owner)?.kind === 'expansion' ? ` (${p.dir})` : ''}`);
  for (const e of m.edges) {
    const kind = e.kind === 'interrupt' ? 'Interrupting flow' : e.kind === 'handler' ? 'Exception handler' : 'Flow';
    out.push(`${kind}: ${name(e.from)} → ${name(e.to)}${e.label ? ` ${e.kind === 'handler' ? `catches ${e.label}` : e.label}` : ''}`);
  }
  for (const n of m.els.filter((e) => e.kind === 'note')) out.push(`Note${n.target ? ` on ${name(n.target)}` : ''}: ${n.label}`);
  return out;
}

export default { directive, rowShape, build, check, ids, render, twin, orthogonal: true };
