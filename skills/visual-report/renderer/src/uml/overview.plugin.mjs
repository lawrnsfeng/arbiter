// @overview: UML 2.5.1 interaction overview diagrams (§17.10; UML Distilled ch. 16). Activity control flow (initial,
// final, decision/merge, fork/join) whose nodes are interaction uses (`ref` frames) and inline interactions (`sd` frames
// holding a small sequence diagram: lifeline heads, dashed lifelines, call/async/return messages), all inside the
// overview's own `sd` frame. Layout is the activity flow engine; shapes come from activity-shapes.mjs.
import { ID, frameTab, geometry, lineH, markerEnd, paintFrame, paintNote, r1, sizeNote, sizeOf, text, tw, useFonts } from './common.mjs';
import { layoutFlow, tidy } from './activity-layout.mjs';
import { edgeCandidates, edgeLines, edgePath, finish, linesSize, paintNode, paintPlate, placeLabels, sizeNode, wrap } from './activity-shapes.mjs';

const CONTROL = ['initial', 'final', 'flowfinal', 'decision', 'merge', 'fork', 'join'];
const KINDS = [...CONTROL, 'ref', 'sd', 'note'];
const STYLES = ['call', 'async', 'return'];

const directive = {
  name: 'overview',
  describe:
    'A UML 2.5.1 interaction overview diagram (§17.10; Distilled ch. 16): activity control flow between interactions, inside an `sd` frame named by name= with the lifelines= it covers. Node rows: initial, final, flowfinal, decision, merge, fork, join (label = join spec), ref (an interaction use: a `ref` frame naming another sequence diagram) and sd (an inline interaction). Message rows `a > b` right under an sd row draw that interaction as a small sequence diagram: lifelines in order of first use; style call (default, filled head), async (open head) or return (dashed). Flows: `a --> b` with an optional [guard] label. note rows attach a note to a node.',
  args: { id: { required: true, ...ID }, title: { required: true }, name: {}, lifelines: {}, flow: { values: ['down', 'right'] } },
  rows: [
    { shape: 'flow', match: 'first cell is "a --> b"', cells: [{ name: 'a --> b' }, { name: 'label', optional: true }] },
    { shape: 'message', match: 'first cell is "a > b" (under an sd row)', cells: [{ name: 'a > b' }, { name: 'label' }, { name: 'style', optional: true, values: STYLES }] },
    ...CONTROL.map((k) => ({ shape: k, match: `first cell is "${k} <id>"`, cells: [{ name: `${k} <id>` }, { name: k === 'join' ? 'join spec' : 'label', optional: true }] })),
    { shape: 'ref', match: 'first cell is "ref <id>"', cells: [{ name: 'ref <id>' }, { name: 'interaction' }] },
    { shape: 'sd', match: 'first cell is "sd <id>"', cells: [{ name: 'sd <id>' }, { name: 'name' }] },
    { shape: 'note', match: 'first cell is "note <id>"', cells: [{ name: 'note <id>' }, { name: 'text' }, { name: 'target', optional: true }] },
  ],
  example:
    '@overview id=order-example title="How an order is placed" name="Place order" lifelines=":Customer, :Shop, :Bank"\n| initial start |\n| ref browse | Browse catalogue |\n| sd pay | Pay |\n| :Shop > :Bank | authorise(card) |\n| :Bank > :Shop | approved | return |\n| decision ok |\n| ref ship | Ship order |\n| final end |\n| start --> browse |\n| browse --> pay |\n| pay --> ok |\n| ok --> ship | [approved] |\n| ok --> end | [else] |\n| ship --> end |',
};

function rowShape(cells) {
  const c0 = cells[0] ?? '';
  if (c0.includes(' --> ')) return 'flow';
  if (/^\S+\s+>\s+\S+$/.test(c0)) return 'message';
  const m = /^([a-z]+)\s+\S+$/.exec(c0);
  return m && KINDS.includes(m[1]) ? m[1] : null;
}

function build(rows, args) {
  const m = { id: args.id, title: args.title, name: args.name, lifelines: args.lifelines, flow: args.flow === 'right' ? 'right' : 'down', els: [], edges: [], orphans: [] };
  let sd = null;
  for (const r of rows) {
    const c = r.cells;
    if (r.shape === 'flow') {
      const [from, to] = c[0].split(' --> ').map((x) => x.trim());
      m.edges.push({ id: `e${m.edges.length}`, from, to, label: c[1] || undefined, line: r.line });
    } else if (r.shape === 'message') {
      const [from, to] = c[0].split('>').map((x) => x.trim());
      const msg = { from, to, label: c[1] ?? '', style: c[2] || 'call', line: r.line };
      if (sd) sd.messages.push(msg);
      else m.orphans.push(msg);
    } else if (r.shape) {
      const el = { id: c[0].replace(/^[a-z]+\s+/, '').trim(), kind: r.shape, label: c[1] || '', line: r.line };
      if (r.shape === 'note') el.target = c[2] || undefined;
      if (r.shape === 'sd') el.messages = [];
      m.els.push(el);
      sd = r.shape === 'sd' ? el : sd && (r.shape === 'note' || r.shape === 'ref' || CONTROL.includes(r.shape)) ? null : sd;
    }
  }
  return m;
}

function check(m, { design }) {
  const out = [];
  const err = (line, message, fix) => out.push({ line, severity: 'error', message, fix });
  const warn = (line, message, fix) => out.push({ line, severity: 'warning', message, fix });
  const by = new Map();
  for (const el of m.els) {
    if (!ID.pattern.test(el.id)) err(el.line, `id "${el.id}" is not valid`, `write ${ID.hint}`);
    if (by.has(el.id)) err(el.line, `id "${el.id}" is used twice`, 'give every node its own id');
    by.set(el.id, el);
  }
  for (const msg of m.orphans) err(msg.line, 'message row outside an sd node', 'put message rows right under the sd row of the interaction they belong to');
  for (const el of m.els.filter((e) => e.kind === 'sd')) {
    if (!el.messages.length) err(el.line, `inline interaction "${el.id}" has no messages`, 'add message rows `| a > b | label |` under it, or make it a ref');
    for (const msg of el.messages) if (msg.from === msg.to) err(msg.line, `self message ${msg.from} > ${msg.to} in an inline interaction`, 'draw it in its own @sequence and reference that with a ref node');
    const lifelines = new Set(el.messages.flatMap((x) => [x.from, x.to]));
    if (lifelines.size > 4) warn(el.line, `inline interaction "${el.id}" has ${lifelines.size} lifelines`, 'keep an inline interaction to four lifelines; move a larger one into a ref');
    if (el.messages.length > 6) warn(el.line, `inline interaction "${el.id}" has ${el.messages.length} messages`, 'keep it to six; move a longer one into a ref');
  }
  for (const n of m.els.filter((e) => e.kind === 'note')) if (n.target && !by.has(n.target)) err(n.line, `note target "${n.target}" is not declared`, 'name a node, or leave the cell empty');
  const inc = new Map();
  const outg = new Map();
  for (const e of m.edges) {
    for (const id of [e.from, e.to]) {
      if (!by.has(id)) err(e.line, `"${id}" is not declared`, 'declare the node first, or fix the id');
      else if (by.get(id).kind === 'note') err(e.line, `a flow cannot end on note "${id}"`, 'attach notes with their target cell');
    }
    if (e.from === e.to) err(e.line, `"${e.from}" flows to itself`, 'loop back through a merge node');
    (outg.get(e.from) ?? outg.set(e.from, []).get(e.from)).push(e);
    (inc.get(e.to) ?? inc.set(e.to, []).get(e.to)).push(e);
    if (e.label && e.label.length > design.budgets['label-chars']) warn(e.line, `label of ${e.label.length} characters (limit ${design.budgets['label-chars']})`, 'shorten the guard');
  }
  const n = (map, id) => (map.get(id) || []).length;
  for (const x of m.els) {
    const i = n(inc, x.id);
    const o = n(outg, x.id);
    if (x.kind === 'initial' && i) err(x.line, `initial node "${x.id}" has an incoming flow`, 'flows leave an initial node; never enter it');
    if ((x.kind === 'final' || x.kind === 'flowfinal') && o) err(x.line, `final node "${x.id}" has an outgoing flow`, 'a final node ends the flow');
    if (x.kind === 'fork' && (i !== 1 || o < 2)) err(x.line, `fork "${x.id}" has ${i} incoming and ${o} outgoing flows`, 'a fork takes one flow in and splits it into two or more');
    if (x.kind === 'join' && (o < 1 || i < 2)) err(x.line, `join "${x.id}" has ${i} incoming and ${o} outgoing flows`, 'a join gathers two or more flows into one (two or more out make it a combined join and fork)');
    if (x.kind === 'decision' && (i < 1 || o < 2)) err(x.line, `decision "${x.id}" has ${i} incoming and ${o} outgoing flows`, 'a decision takes one flow in and offers two or more guarded branches');
    if (x.kind === 'merge' && (o !== 1 || i < 2)) err(x.line, `merge "${x.id}" has ${i} incoming and ${o} outgoing flows`, 'a merge brings two or more alternative flows into one');
    if (x.kind === 'decision') for (const e of outg.get(x.id) || []) if (!/\[[^\]]*\]/.test(e.label || '')) warn(e.line, `branch ${e.from} --> ${e.to} has no guard`, 'write the condition as [guard], or [else]');
  }
  const B = design.budgets;
  const count = m.els.filter((e) => e.kind !== 'note').length;
  if (count > B['hard-nodes']) err(null, `${count} nodes (limit ${B['hard-nodes']})`, 'split the overview');
  else if (count > B['soft-nodes']) warn(null, `${count} nodes (soft limit ${B['soft-nodes']})`, 'consider splitting the overview');
  if (m.edges.length > B['hard-edges']) err(null, `${m.edges.length} flows (limit ${B['hard-edges']})`, 'split the overview');
  else if (m.edges.length > B['soft-edges']) warn(null, `${m.edges.length} flows (soft limit ${B['soft-edges']})`, 'consider splitting the overview');
  return out;
}

const ids = (m) => m.els.filter((e) => e.kind !== 'note').map((e) => e.id);

// ---- an inline interaction: a compact sequence diagram in an sd frame

function sizeSd(el, design) {
  const L = (r) => lineH(r, design);
  const lifes = [...new Set(el.messages.flatMap((x) => [x.from, x.to]))];
  const headW = lifes.map((l) => Math.ceil(tw(l, 'name', design) + 18));
  const gaps = lifes.slice(1).map((_, i) => (headW[i] + headW[i + 1]) / 2 + 18);
  // every message label fits between the lifelines it joins
  for (const msg of [...el.messages].sort((a, b) => Math.abs(lifes.indexOf(a.from) - lifes.indexOf(a.to)) - Math.abs(lifes.indexOf(b.from) - lifes.indexOf(b.to)))) {
    const [i, j] = [lifes.indexOf(msg.from), lifes.indexOf(msg.to)].sort((a, b) => a - b);
    const need = tw(msg.label, 'body', design) + 24;
    const have = gaps.slice(i, j).reduce((a, b) => a + b, 0);
    if (have < need) gaps[j - 1] += need - have;
  }
  const tab = frameTab(`sd ${el.label}`, design);
  const pad = 14;
  const xs = [pad + headW[0] / 2];
  gaps.forEach((g, i) => xs.push(xs[i] + g));
  const w = Math.ceil(Math.max(xs.at(-1) + headW.at(-1) / 2 + pad, tab.w + 24));
  const headH = L('name') + 10;
  const rowH = L('body') + 14;
  const top = tab.h + 10;
  const h = Math.ceil(top + headH + 8 + el.messages.length * rowH + 12);
  // centre the lifelines when the tab makes the frame wider
  const shift = (w - (xs.at(-1) + headW.at(-1) / 2 + pad)) / 2;
  return { w, h, shape: 'box', sd: { lifes, headW, xs: xs.map((x) => x + shift), headH, rowH, top } };
}

function paintSd(geo, gid, el, s, b, design) {
  const { lifes, headW, xs, headH, rowH, top } = s.sd;
  const id = el.id;
  let out = paintFrame(geo, id, `sd ${el.label}`, b.x, b.y, b.w, b.h, design, { cls: 'box o-sd' });
  const y0 = b.y + top;
  lifes.forEach((l, i) => {
    const x = b.x + xs[i];
    out += `<path class="o-lifeline" d="M${r1(x)} ${r1(y0 + headH)} V${r1(b.y + b.h - 8)}"/>`;
    out += `<rect class="o-head" x="${r1(x - headW[i] / 2)}" y="${r1(y0)}" width="${r1(headW[i])}" height="${r1(headH)}" rx="2"/>`;
    out += text(geo, l, x, y0 + headH / 2 + sizeOf('name', design) * 0.35, 'name', design, { anchor: 'middle', owner: id });
  });
  el.messages.forEach((msg, k) => {
    const y = y0 + headH + 8 + (k + 1) * rowH;
    const [x1, x2] = [b.x + xs[lifes.indexOf(msg.from)], b.x + xs[lifes.indexOf(msg.to)]];
    const dir = Math.sign(x2 - x1);
    const end = msg.style === 'call' ? 'filled' : 'open';
    out += `<path class="o-msg${msg.style === 'return' ? ' dashed' : ''}" d="M${r1(x1)} ${r1(y)} H${r1(x2 - dir * 1.5)}"${markerEnd(gid, end)}/>`;
    out += text(geo, msg.label, (x1 + x2) / 2, y - 5, 'body', design, { anchor: 'middle', owner: id });
  });
  return out;
}

async function render(m, design) {
  useFonts(design);
  const down = m.flow === 'down';
  const A = (w, h) => (down ? { w, h } : { w: h, h: w });
  const geo = geometry();
  const gid = `uml-${m.id}`;
  const real = new Map();
  for (const el of m.els) {
    if (el.kind === 'note') continue;
    real.set(el.id, el.kind === 'sd' ? sizeSd(el, design) : sizeNode(el, design, m.flow));
  }
  const notes = m.els.filter((e) => e.kind === 'note').map((n) => ({ ...n, size: sizeNote(wrap(n.label, 'body', 210, design), design) }));
  const nodes = [];
  for (const [id, rs] of real) nodes.push({ id, ...A(rs.w, rs.h), shape: rs.shape });
  for (const n of notes) nodes.push({ id: n.id, ...A(n.size.w, n.size.h), anchor: n.target && real.has(n.target) ? n.target : undefined });
  const edges = m.edges.map((e) => {
    const lines = edgeLines(e.label);
    const s = lines.length ? linesSize(lines, design) : null;
    return { id: e.id, from: e.from, to: e.to, label: s ? A(s.w, s.h) : null };
  });
  const lay = layoutFlow({ nodes, edges }, { lanePad: 18, gap: 32, base: 40 });
  // the overview's own sd frame around everything
  const label = `sd ${m.name ?? m.id}${m.lifelines ? ` lifelines ${m.lifelines}` : ''}`;
  const tab = frameTab(label, design);
  const pad = 14;
  const [ox, oy] = [pad, tab.h + 8];
  const X = (c, r) => (down ? [ox + c, oy + r] : [ox + r, oy + c]);
  const box = (n) => {
    const [x, y] = X(n.c, n.r);
    return down ? { x, y, w: n.w, h: n.h } : { x, y, w: n.h, h: n.w };
  };
  const [lw, lh] = down ? [lay.width, lay.height] : [lay.height, lay.width];
  let W = Math.ceil(Math.max(ox + lw + pad, tab.w + 40));
  const H = Math.ceil(oy + lh + pad);
  const frameId = `${m.id}~frame`;
  const obstacles = [{ x: 0, y: 0, w: tab.w, h: tab.h }];
  const parts = [];
  for (const el of m.els) {
    if (el.kind === 'note') continue;
    const b = box(lay.nodes[el.id]);
    geo.node(el.id, b.x, b.y, b.w, b.h, frameId, { shape: ['initial', 'final', 'flowfinal'].includes(el.kind) ? 'circle' : el.kind === 'decision' || el.kind === 'merge' ? 'diamond' : 'rect' });
    obstacles.push(b);
    const rs = real.get(el.id);
    parts.push(`<g class="n" data-node="${el.id}">${el.kind === 'sd' ? paintSd(geo, gid, el, rs, b, design) : paintNode(geo, { ...el, ...rs }, b, design)}</g>`);
  }
  for (const n of notes) {
    const b = box(lay.nodes[n.id]);
    geo.node(n.id, b.x, b.y, b.w, b.h, frameId);
    obstacles.push(b);
    let anchor = '';
    if (n.target && real.has(n.target)) {
      const tb = box(lay.nodes[n.target]);
      const [p, q] = down ? [[b.x, b.y + b.h / 2], [tb.x + tb.w, b.y + b.h / 2]] : [[b.x + b.w / 2, b.y], [b.x + b.w / 2, tb.y + tb.h]];
      anchor = `<path class="u-anchor" d="M${r1(p[0])} ${r1(p[1])} L${r1(q[0])} ${r1(q[1])}"/>`;
    }
    parts.push(`${anchor}${paintNote(geo, n.id, n.size, b.x, b.y, design)}`);
  }
  const segments = [];
  const edgeSvg = [];
  const reqs = [];
  for (const e of m.edges) {
    const pts = tidy(lay.edges[e.id]?.points || []).map(([c, r]) => X(c, r));
    for (let i = 0; i + 1 < pts.length; i++) segments.push({ owner: e.id, p: pts[i], q: pts[i + 1] });
    edgeSvg.push(edgePath(gid, pts, { from: e.from, to: e.to }));
    const lines = edgeLines(e.label);
    if (lines.length) {
      const s = linesSize(lines, design);
      reqs.push({ lines, w: s.w, h: s.h, cands: edgeCandidates(pts, s.w, s.h), owner: e.id });
    }
  }
  for (const j of m.els.filter((e) => e.kind === 'join' && e.label)) {
    const b = box(lay.nodes[j.id]);
    const lines = [{ text: /^\{/.test(j.label) ? j.label : `{joinSpec = ${j.label}}`, role: 'mono' }];
    const s = linesSize(lines, design);
    reqs.unshift({ lines, w: s.w, h: s.h, cands: down ? [[b.x + b.w + 6, b.y + b.h / 2 - s.h / 2], [b.x + b.w / 2 + 8, b.y + b.h + 4], [b.x - s.w - 6, b.y + b.h / 2 - s.h / 2]] : [[b.x + b.w / 2 - s.w / 2, b.y + b.h + 6], [b.x + b.w / 2 - s.w / 2, b.y - s.h - 6]], owner: null });
  }
  placeLabels(reqs, [...obstacles, ...geo.data.texts.map((t) => ({ x: t.x, y: t.y, w: t.w, h: t.h }))], segments, { x: 0, y: tab.h, w: W, h: H - tab.h });
  const labels = reqs.map((q) => paintPlate(geo, q.lines, q.at, design)).join('');
  // the frame holds every label too
  W = Math.ceil(Math.max(W, ...reqs.map((q) => q.at.x + q.at.w + pad)));
  geo.node(frameId, 0.75, 0.75, W - 1.5, H - 1.5, null, { area: true });
  for (const n of geo.data.nodes) if (n.id !== frameId && !n.parent) n.parent = frameId;
  const frame = paintFrame(geo, frameId, label, 0.75, 0.75, W - 1.5, H - 1.5, design);
  const body = `${frame}<g class="a-edges">${edgeSvg.join('')}</g><g class="a-nodes">${parts.join('')}</g><g class="a-labels">${labels}</g>`;
  return finish(geo, body, W, H, segments, { gid, type: 'overview', title: m.title, desc: twin(m).join('. ') });
}

function twin(m) {
  const by = new Map(m.els.map((e) => [e.id, e]));
  const name = (id) => {
    const el = by.get(id);
    if (!el) return id;
    if (el.kind === 'ref') return `ref ${el.label}`;
    if (el.kind === 'sd') return `sd ${el.label}`;
    return `${el.kind} ${id}`;
  };
  const out = [`Interaction overview sd ${m.name ?? m.id}${m.lifelines ? ` covering lifelines ${m.lifelines}` : ''}`];
  for (const el of m.els) {
    if (el.kind === 'ref') out.push(`Interaction use: ref ${el.label}`);
    else if (el.kind === 'sd') {
      out.push(`Inline interaction sd ${el.label}`);
      for (const msg of el.messages) out.push(`In ${el.label}: ${msg.from} → ${msg.to}: ${msg.label}${msg.style === 'call' ? '' : ` (${msg.style})`}`);
    } else if (el.kind === 'join' && el.label) out.push(`Join ${el.id} {joinSpec = ${el.label}}`);
  }
  for (const e of m.edges) out.push(`Flow: ${name(e.from)} → ${name(e.to)}${e.label ? ` ${e.label}` : ''}`);
  for (const n of m.els.filter((e) => e.kind === 'note')) out.push(`Note${n.target ? ` on ${name(n.target)}` : ''}: ${n.label}`);
  return out;
}

export default { directive, rowShape, build, check, ids, render, twin, orthogonal: true };
