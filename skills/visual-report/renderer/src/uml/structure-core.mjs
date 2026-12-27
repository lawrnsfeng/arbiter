// Shared core of @components and @deployment (UML 2.5.1 ch. 11 structured classifiers, ch. 19 deployments): the row
// grammar (element rows `| <kind> <id> | … |`, relation rows `| a <token> b | … |`), the authoring checks, the nested
// layout with ports and ball-and-socket interfaces, and the text version. Shapes are painted by structure-paint.mjs.
import { ID, geometry, layoutNested, svgRoot, MAX_WIDTH, tw, lineH } from './common.mjs';
import { measureEl, paintEl, paintEdges, placer, isBall, TOKENS, ELLIPSE } from './structure-paint.mjs';

export { isBall, TOKENS };

/** `<<x>>` is the ASCII way to write the keyword «x». */
/** `a` or `an` before a kind name. */
const an = (w) => `${/^[aeiou]/.test(w) ? 'an' : 'a'} ${w}`;
const KW = (s) => String(s).replace(/<<([^<>]+)>>/g, '«$1»');

export const rowShape = (kinds, tokens) => (cells) => {
  const p = (cells[0] ?? '').trim().split(/\s+/);
  if (p.length === 2 && kinds.includes(p[0])) return p[0];
  if (p.length === 3 && tokens.includes(p[1])) return 'relation';
  return null;
};

export function build(rows, args) {
  const m = { id: args.id, title: args.title, direction: args.direction, elements: [], relations: [] };
  const v = (x) => (x === undefined || x === '' ? undefined : KW(x.trim()));
  for (const r of rows) {
    const c = r.cells;
    const p = (c[0] ?? '').trim().split(/\s+/);
    // a dependency's one-word lowercase label is its keyword: manifest → «manifest»
    const label = p[1] === '..>' && /^[a-z][a-zA-Z]*$/.test(c[1] ?? '') ? `«${c[1]}»` : v(c[1]);
    if (r.shape === 'relation') m.relations.push({ from: p[0], token: p[1], to: p[2], label, tail: v(c[2]), head: v(c[3]), line: r.line });
    else if (r.shape) m.elements.push({ kind: r.shape, id: p[1], label: KW(c[1] ?? '').trim(), parent: v(c[2]), detail: v(c[3]), line: r.line });
  }
  return m;
}

// ---- model queries

export const provider = (iface, model) => model.relations.find((r) => r.to === iface.id && r.token === '-o');
export const requirer = (iface, model) => model.relations.find((r) => r.to === iface.id && r.token === '-(');
export const name = (el) => el?.label || el?.id || '';

// ---- checks

export function check(model, { design }, cfg) {
  const out = [];
  const err = (line, message, fix) => out.push({ line, severity: 'error', message, fix });
  const warn = (line, message, fix) => out.push({ line, severity: 'warning', message, fix });
  const B = design.budgets;
  const by = new Map();
  for (const e of model.elements) {
    if (!ID.pattern.test(e.id ?? '')) err(e.line, `id "${e.id}" is not valid`, `write ${ID.hint}`);
    if (by.has(e.id)) err(e.line, `id "${e.id}" is used twice`, 'give every element its own id');
    else by.set(e.id, e);
  }
  for (const e of model.elements) {
    const p = e.parent && by.get(e.parent);
    if (e.kind === 'port') {
      if (!p) err(e.line, `port "${e.id}" sits on unknown element "${e.parent}"`, `put the port on one of: ${cfg.portOwners.join(', ')}`);
      else if (!cfg.portOwners.includes(p.kind)) err(e.line, `a port cannot sit on ${an(p.kind)}`, `put the port on one of: ${cfg.portOwners.join(', ')}`);
      continue;
    }
    if (e.parent && !p) err(e.line, `"${e.id}" is inside unknown element "${e.parent}"`, 'use the id of an element defined in this diagram, or leave the cell empty');
    else if (p && !cfg.contains[p.kind]?.includes(e.kind)) err(e.line, `${an(p.kind)} cannot contain ${an(e.kind)}`, cfg.contains[p.kind] ? `${an(p.kind)} holds: ${cfg.contains[p.kind].join(', ')}` : `only ${Object.keys(cfg.contains).join(', ')} hold elements`);
    if (cfg.needsParent[e.kind] && !e.parent) err(e.line, `${an(e.kind)} must sit inside ${cfg.needsParent[e.kind].map(an).join(' or ')}`, `name its owner in the third cell`);
    if (e.kind !== 'note' && name(e).length > B['label-chars']) warn(e.line, `name over ${B['label-chars']} characters`, 'shorten the name');
  }
  // nesting cycles
  for (const e of model.elements) {
    const seen = new Set([e.id]);
    for (let p = by.get(e.parent); p; p = by.get(p.parent)) {
      if (seen.has(p.id)) {
        err(e.line, `"${e.id}" is nested inside itself`, 'break the cycle in the in cells');
        break;
      }
      seen.add(p.id);
    }
  }
  const kids = new Set(model.elements.filter((e) => e.kind !== 'port').map((e) => e.parent));
  for (const e of model.elements) if (kids.has(e.id) && e.detail && cfg.contains[e.kind] && !cfg.headerProps?.includes(e.kind)) err(e.line, `"${e.id}" holds elements and also lists compartments`, 'show either the white-box view (elements inside) or the black-box compartments, in two diagrams');
  for (const r of model.relations) {
    const [a, b] = [by.get(r.from), by.get(r.to)];
    if (!cfg.tokens.includes(r.token)) err(r.line, `relation "${r.token}" is not used in this diagram`, `use one of ${cfg.tokens.join(' ')}`);
    if (!a) err(r.line, `unknown element "${r.from}"`, 'use an id defined in this diagram');
    if (!b) err(r.line, `unknown element "${r.to}"`, 'use an id defined in this diagram');
    if (!a || !b) continue;
    if (r.token === '-o' || r.token === '-(') {
      if (b.kind !== 'interface') err(r.line, `${r.token} must point at an interface, "${r.to}" is a ${b.kind}`, `add | interface ${r.to} | … | and point at it`);
      if (!cfg.interfaceOwners.includes(a.kind)) err(r.line, `${an(a.kind)} cannot ${r.token === '-o' ? 'provide' : 'require'} an interface`, `start the relation at one of: ${cfg.interfaceOwners.join(', ')}`);
    }
    if (r.from === r.to) err(r.line, `"${r.from}" relates to itself`, 'connect two different elements');
  }
  for (const i of model.elements.filter((e) => isBall(e, model))) {
    const prov = model.relations.filter((r) => r.to === i.id && r.token === '-o');
    const req = model.relations.filter((r) => r.to === i.id && r.token === '-(');
    if (prov.length > 1) err(prov[1].line, `interface "${i.id}" is provided twice; one ball has one owner`, 'add a second interface row with the same name for the second provider');
    if (req.length > 1) err(req[1].line, `interface "${i.id}" is required twice; one socket has one owner`, 'add a second interface row with the same name for the second client');
    if (prov.length && req.length && prov[0].from === req[0].from) err(req[0].line, `"${req[0].from}" provides and requires the same interface`, 'give the required side its own interface row');
  }
  const n = model.elements.filter((e) => e.kind !== 'port').length;
  const m = model.relations.length;
  if (n > B['hard-nodes'] || m > B['hard-edges']) err(null, `${n} elements / ${m} relations is over the hard budget (${B['hard-nodes']} / ${B['hard-edges']})`, 'split the diagram or drop detail the text does not need');
  else if (n > B['soft-nodes'] || m > B['soft-edges']) warn(null, `${n} elements / ${m} relations is over the soft budget (${B['soft-nodes']} / ${B['soft-edges']})`, 'consider splitting the diagram');
  for (const r of model.relations) if ((r.label || '').length > B['label-chars']) warn(r.line, `label over ${B['label-chars']} characters`, 'shorten the label');
  return out;
}

// ---- layout

/**
 * Port side when the row gives none, from how its lines flow in the layout (client → supplier, a ball drawn from the
 * interface to its provider): a port whose lines leave the owner, or arrive from inside it, faces downstream (E / S);
 * one fed from outside, or feeding inward, faces upstream (W / N).
 */
function portSide(port, model, dir) {
  if (port.detail) return port.detail;
  const by = new Map(model.elements.map((e) => [e.id, e]));
  const inside = (id) => {
    for (let p = by.get(id); p; p = by.get(p.parent)) if (p.parent === port.parent) return true;
    return false;
  };
  let vote = 0;
  for (const r of model.relations) {
    if (r.from !== port.id && r.to !== port.id) continue;
    const other = r.from === port.id ? r.to : r.from;
    const source = r.token === '-o' ? r.to === port.id : r.from === port.id;
    vote += (source ? !inside(other) : inside(other)) ? 1 : -1;
  }
  const down = vote > 0;
  return dir === 'right' ? (down ? 'E' : 'W') : down ? 'S' : 'N';
}

function makeSpec(model, design, dir, sizes, pads) {
  const els = model.elements.filter((e) => e.kind !== 'port');
  const side = new Map(model.elements.filter((p) => p.kind === 'port').map((p) => [p.id, portSide(p, model, dir)]));
  // generalizations and realizations into one element share one end point, so their lines join into one arrowhead
  const tri = (r) => r.token === '--|>' || r.token === '..|>';
  const shared = new Set(model.relations.filter((r) => tri(r) && model.relations.filter((q) => tri(q) && q.to === r.to && q.token === r.token).length > 1).map((r) => r.to));
  const nodes = els.map((e) => {
    const s = sizes.get(e.id);
    const ball = s.ball ? s.ball[dir] : null;
    if (ball)
      return {
        id: e.id,
        parent: e.parent,
        w: ball.w,
        h: ball.h,
        ports: [
          { id: `${e.id}::in`, side: dir === 'right' ? 'W' : 'N', w: 0, h: 0 },
          { id: `${e.id}::out`, side: dir === 'right' ? 'E' : 'S', w: 0, h: 0 },
        ],
      };
    const mine = model.elements.filter((p) => p.kind === 'port' && p.parent === e.id);
    const ports = mine.map((p) => ({ id: p.id, side: side.get(p.id), w: 12, h: 12 }));
    if (shared.has(e.id)) ports.push({ id: `${e.id}::gen`, side: dir === 'right' ? 'W' : 'N', w: 0, h: 0 });
    // room for every port and its name: a name sits beside its port, so ports on one side keep a label apart
    const on = (sd) => mine.filter((p) => side.get(p.id) === sd);
    // ports on a side stack below the header, a name's height apart; names inside the box sit side by side
    const tall = Math.max(...['W', 'E'].map((sd) => s.h + on(sd).length * 2 * lineH('mono', design)));
    const label = (sd) => Math.max(0, ...on(sd).map((p) => tw(p.label || '', 'mono', design)));
    const wide = Math.max(...['N', 'S'].map((sd) => on(sd).reduce((n, p) => n + tw(p.label || '', 'mono', design) + 30, 30)), label('W') + label('E') + 48);
    return { id: e.id, parent: e.parent, w: Math.ceil(Math.max(s.w, wide)), h: Math.ceil(Math.max(s.h, mine.length ? tall : 0)), padding: pads?.get(e.id) ?? s.padding, ports };
  });
  const by = new Map(model.elements.map((e) => [e.id, e]));
  const up = (sd) => sd === 'W' || sd === 'N';
  const edges = [];
  model.relations.forEach((r, i) => {
    const iface = model.elements.find((e) => e.id === r.to);
    const ball = iface && sizes.get(iface.id)?.ball;
    // the layout flows from client to supplier: requirer → socket → ball → provider; a lone ball or socket on a port
    // hangs on the side the port faces
    let [from, to, reversed] = [r.from, r.to, false];
    const assembly = ball && provider(iface, model) && requirer(iface, model);
    const owner = by.get(r.from);
    const inward = ball && !assembly && owner?.kind === 'port' ? up(side.get(owner.id)) : r.token === '-o';
    if (ball && inward) [from, to, reversed] = [`${r.to}::out`, r.from, true];
    else if (ball) to = `${r.to}::in`;
    else if (shared.has(r.to) && tri(r)) to = `${r.to}::gen`;
    const labels = [];
    const center = r.label ?? (r.token === '-(' && !ball ? '«use»' : undefined);
    if (center && !ball) labels.push({ text: center, role: 'mono', at: 'center' });
    if (r.tail) labels.push({ text: r.tail, role: 'mono', at: reversed ? 'head' : 'tail' });
    if (r.head) labels.push({ text: r.head, role: 'mono', at: reversed ? 'tail' : 'head' });
    edges.push({ id: `e${i}`, from, to, labels, rel: r, reversed });
  });
  return { nodes, edges };
}

const less = (a, b) => {
  const i = a.findIndex((x, k) => x !== b[k]);
  return i >= 0 && a[i] < b[i];
};
const bends = (l) => Object.values(l.edges).reduce((n, e) => n + Math.max(0, e.points.length - 2), 0);

/** Lay out once per direction (twice when a collaboration ellipse must grow round its roles) and keep the best. */
/**
 * Lay out in each direction, with ports fixed to their sides and again with the ports of white-box elements free
 * (the layout engine routes lines that leave a nested element far better then), and keep the layout that fits the
 * width, then crosses fewest elements, then bends least, then is smallest. A collaboration ellipse is laid out twice:
 * the second pass grows it round its roles.
 */
async function layout(model, design, sizes) {
  const dirs = model.direction ? [model.direction] : ['down', 'right'];
  const ellipses = model.elements.filter((e) => sizes.get(e.id)?.ellipse && model.elements.some((c) => c.parent === e.id && c.kind !== 'port'));
  const nested = model.elements.some((p) => p.kind === 'port' && model.elements.some((c) => c.parent === p.parent && c.kind !== 'port'));
  const variants = nested ? [(x) => x, freePorts] : [(x) => x];
  let best = null;
  for (const dir of dirs)
    for (const variant of variants) {
      let spec = variant(makeSpec(model, design, dir, sizes));
      let l = await tryLayout(spec, design, dir);
      if (!l) continue;
      if (ellipses.length) {
        spec = variant(makeSpec(model, design, dir, sizes, ellipsePads(model, sizes, l, ellipses)));
        l = (await tryLayout(spec, design, dir)) ?? l;
      }
      l.spec = spec;
      l.key = [l.width <= MAX_WIDTH ? 0 : 1, crossings(model, l), bends(l), l.width * l.height];
      if (!best || less(l.key, best.key)) best = l;
    }
  if (!best) throw new Error(`@${model.id}: the layout engine failed in every direction`);
  return best;
}

/** Padding that makes each collaboration ellipse circumscribe its roles' box and its name. */
function ellipsePads(model, sizes, l, ellipses) {
  const pads = new Map();
  for (const e of ellipses) {
    const cs = model.elements.filter((c) => c.parent === e.id && c.kind !== 'port').map((c) => l.nodes[c.id]);
    const cw = Math.max(...cs.map((c) => c.x + c.w)) - Math.min(...cs.map((c) => c.x));
    const ch = Math.max(...cs.map((c) => c.y + c.h)) - Math.min(...cs.map((c) => c.y));
    const s = sizes.get(e.id);
    const boxW = Math.max(cw, s.nameW) + 16;
    const boxH = ch + s.nameH + 10;
    // the ellipse through the box's corners with aspect A: (boxW / W)² + (boxH / H)² = 1, W = A·H; never taller than wide
    const A = Math.max(1.2, boxW / boxH);
    const H = Math.hypot(boxW / A, boxH) * ELLIPSE;
    const W = A * H;
    const side = Math.ceil((W - cw) / 2);
    const vert = Math.ceil((H - boxH) / 2);
    pads.set(e.id, { top: vert + s.nameH + 10, bottom: vert, left: side, right: side });
  }
  return pads;
}

/** How many (line, element) pairs cross: a line through an element that is neither its end nor holds an end. */
function crossings(model, l) {
  const by = new Map(model.elements.map((e) => [e.id, e]));
  const up = (id) => {
    const out = new Set([id]);
    for (let p = by.get(id)?.parent; p && !out.has(p); p = by.get(p)?.parent) out.add(p);
    return out;
  };
  let n = 0;
  for (const x of l.spec.edges) {
    const pts = l.edges[x.id]?.points ?? [];
    const skip = new Set([...up(x.rel.from), ...up(x.rel.to)]);
    for (const [id, b] of Object.entries(l.nodes)) {
      if (skip.has(id)) continue;
      const [x0, y0, x1, y1] = [b.x + 3, b.y + 3, b.x + b.w - 3, b.y + b.h - 3];
      if (pts.some((p, i) => i > 0 && Math.max(p[0], pts[i - 1][0]) > x0 && Math.min(p[0], pts[i - 1][0]) < x1 && Math.max(p[1], pts[i - 1][1]) > y0 && Math.min(p[1], pts[i - 1][1]) < y1)) n++;
    }
  }
  return n;
}

// ELK's network-simplex placement throws when a box with fixed-side ports also holds an element whose line leaves it
// for another box (layoutNested then falls back to Brandes-Köpf placement); with those ports free it works
const freePorts = (spec) => ({
  ...spec,
  nodes: spec.nodes.map((n) => (n.ports?.length && spec.nodes.some((c) => c.parent === n.id) ? { ...n, options: { ...n.options, 'elk.portConstraints': 'FREE' } } : n)),
});
async function tryLayout(spec, design, dir) {
  try {
    return await layoutNested(spec, design, { direction: dir });
  } catch {
    return null;
  }
}

// ---- render

export async function render(model, design, cfg) {
  const geo = geometry();
  const sizes = new Map(model.elements.filter((e) => e.kind !== 'port').map((e) => [e.id, measureEl(e, model, design)]));
  const l = await layout(model, design, sizes);
  geo.data.width = l.width;
  geo.data.height = l.height;
  const by = new Map(model.elements.map((e) => [e.id, e]));
  const depth = (e) => {
    let d = 0;
    for (let p = by.get(e.parent); p && d < 50; p = by.get(p.parent)) d++;
    return d;
  };
  const gid = `u-${model.id}`;
  const ctx = { model, design, geo, l, sizes, by, gid, dir: l.direction, overlays: [] };
  const boxes = model.elements.filter((e) => e.kind !== 'port').sort((a, b) => depth(a) - depth(b));
  const body = [];
  for (const e of boxes) body.push(paintEl(ctx, e));
  const edgeOut = paintEdges(ctx);
  body.push(edgeOut.lines, ...ctx.overlays);
  for (const e of model.elements.filter((x) => x.kind === 'port')) body.push(paintEl(ctx, e));
  body.push(edgeOut.ends, edgeOut.labels);
  const place = placer(ctx);
  for (const e of model.elements.filter((x) => x.kind === 'port' && x.label)) body.push(place.port(e));
  return { svg: svgRoot({ gid, type: cfg.type, width: l.width, height: l.height, title: model.title, desc: twin(model, cfg).join(' '), body: body.join('') }), geometry: geo.data };
}

// ---- text version

export function twin(model, cfg) {
  const by = new Map(model.elements.map((e) => [e.id, e]));
  const out = [];
  for (const e of model.elements) {
    const where = e.parent && by.get(e.parent) ? (e.kind === 'port' ? ` on ${name(by.get(e.parent))}` : ` inside ${name(by.get(e.parent))}`) : '';
    if (e.kind === 'note') out.push(`Note${where}: ${e.label}`);
    else if (e.kind === 'port') out.push(`Port ${e.label || e.id}${where}`);
    else if (e.kind === 'interface' && isBall(e, model)) out.push(`Interface ${name(e)}${where}`);
    else {
      const mult = ['part', 'ref', 'role'].includes(e.kind) && e.detail ? ` [${e.detail.replace(/^\[|\]$/g, '')}]` : '';
      const comps = !['part', 'ref', 'role', 'port'].includes(e.kind) && e.detail ? `: ${e.detail.split(';').map((s) => s.trim()).join(', ')}` : '';
      out.push(`${cfg.nouns[e.kind]} ${name(e)}${mult}${where}${comps}`);
    }
  }
  for (const r of model.relations) {
    const [a, b] = [by.get(r.from), by.get(r.to)];
    const note = a?.kind === 'note' || b?.kind === 'note';
    const verb = note ? 'annotates' : (cfg.say?.[r.token] ?? TOKENS[r.token]?.say ?? r.token);
    const ends = [r.tail && `${name(a)} end ${r.tail}`, r.head && `${name(b)} end ${r.head}`].filter(Boolean).join(', ');
    out.push(`${note && b?.kind === 'note' ? `Note ${name(b)}` : name(a)} ${verb} ${note && b?.kind === 'note' ? name(a) : name(b)}${r.label ? ` (${r.label})` : ''}${ends ? `; ${ends}` : ''}`);
  }
  for (const i of model.elements.filter((e) => isBall(e, model))) {
    const [p, q] = [provider(i, model), requirer(i, model)];
    if (p && q) out.push(`Assembly: ${name(by.get(q.from))} plugs into ${name(i)} provided by ${name(by.get(p.from))}`);
  }
  return out;
}

export const ids = (model) => model.elements.map((e) => e.id);
