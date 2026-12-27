// @communication: communication diagrams in UML 2.5.1 notation (§17.9; Distilled ch. 12). Lifelines are boxes named
// `name:Type` (or stick figures), joined by links; every message is a small arrow beside its link (filled head for a
// call, open for an asynchronous signal) with its sequence expression: decimal numbering for nesting (1, 1.1, 1.2),
// a letter for a concurrent thread (1a, 1b), a guard [cond] or an iteration *[i=1..n] (*|| runs in parallel), and an
// assigned return value x := op(). A message to itself runs on a self link drawn as a loop beside the box. Layout:
// ELK stress (the free arrangement of the textbook figures) at two link lengths, then layered left to right and top to
// bottom; links run straight where nothing is in the way, and the candidate whose message labels all sit clear of
// boxes, links and other labels wins.
import { MAX_WIDTH, checkGeometry, checkEdges, esc, useFonts, tw, lineH, sizeOf, text, r1, geometry, layoutNested, svgRoot, markerEnd, sizeCompartments, paintCompartments, path } from './common.mjs';
import { wrap, stick, FIG_W, FIG_H, clip, centre, simplify, inflate, placeBeside, segments, along, length, closest, rectSegDist, paintFitted, actorOutline, recordActor, idOf, idIssues, budgetIssues, labelIssues, rectsHit, segHitsRect } from './misc-shapes.mjs';

const MSG = /^(\S+)\s+>\s+(\S+)$/;
const LINK = /^(\S+)\s+--\s+(\S+)$/;
export const SEQ = /^\d+[a-z]?(\.\d+[a-z]?)*$/;
const COND = /^(\*(\|\|)?(\[.+\])?|\[.+\])$/;
const v = (x) => (x === undefined || x === '' ? undefined : x);

const directive = {
  name: 'communication',
  describe:
    'A communication diagram in UML 2.5.1 notation (§17.9). Lifelines are boxes named name:Type (form=actor draws a stick figure); a message row names sender > receiver, its sequence number and the message, and draws a small arrow beside the link between them (style=call: filled head; async: open head). Numbers nest with dots (1, 1.1, 1.2, 2) and a letter marks a concurrent thread (1a, 1b). The optional recurrence cell holds a guard [x > 0] or an iteration *[i=1..n] (*|| for parallel iteration). Write a return value as x := op(). A message to itself runs on a self link. Messages imply their links; a link row adds a link without messages or a label on it (a role or «local»).',
  args: { id: { required: true, pattern: /^[a-z][a-z0-9-]*$/, hint: 'lowercase letters, digits and -' }, title: { required: true } },
  rows: [
    { shape: 'lifeline', match: 'first cell starts with "lifeline "', cells: [{ name: 'lifeline <id>' }, { name: 'name:Type' }, { name: 'form', optional: true, values: ['box', 'actor'] }] },
    { shape: 'link', match: 'first cell is "a -- b"', cells: [{ name: 'a -- b' }, { name: 'label', optional: true }] },
    { shape: 'message', match: 'first cell is "a > b"', cells: [{ name: 'a > b' }, { name: 'number' }, { name: 'message' }, { name: 'recurrence', optional: true }, { name: 'style', optional: true, values: ['call', 'async'] }] },
  ],
  example:
    '@communication id=comm-price title="Pricing an order"\n| lifeline clerk | :Clerk | actor |\n| lifeline order | :Order |\n| lifeline line | line[i]:Order Line |\n| lifeline product | :Product |\n| clerk > order | 1 | total := price() |\n| order > line | 1.1 | sub := price() | *[i=1..n] |\n| line > product | 1.1.1 | p := unitPrice() |\n| order > order | 1.2 | applyDiscount() |\n| order > clerk | 2 | priced(total) | | async |\n| order -- product | «local» |',
};

function rowShape(cells) {
  const c0 = cells[0] ?? '';
  if (c0.startsWith('lifeline ')) return 'lifeline';
  if (MSG.test(c0)) return 'message';
  if (LINK.test(c0)) return 'link';
  return null;
}

function build(rows, args) {
  const m = { id: args.id, title: args.title, lifelines: [], links: [], messages: [] };
  for (const { shape, cells: c, line } of rows) {
    if (shape === 'lifeline') m.lifelines.push({ id: idOf(c[0], 'lifeline'), name: c[1] ?? '', form: v(c[2]) ?? 'box', line });
    else if (shape === 'link') {
      const [, a, b] = LINK.exec(c[0]);
      m.links.push({ a, b, label: v(c[1]), line });
    } else if (shape === 'message') {
      const [, from, to] = MSG.exec(c[0]);
      m.messages.push({ from, to, num: c[1] ?? '', text: c[2] ?? '', cond: v(c[3]), style: v(c[4]) ?? 'call', line });
    }
  }
  return m;
}

/** Numeric order of sequence numbers: 1 < 1.1 < 1.1a < 1.1b < 1.2 < 2 < 10. */
export function seqCompare(a, b) {
  const pa = a.split('.');
  const pb = b.split('.');
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
    if (pa[i] === undefined) return -1;
    if (pb[i] === undefined) return 1;
    const [, na, sa] = /^(\d+)([a-z]*)$/.exec(pa[i]) ?? [, 0, pa[i]];
    const [, nb, sb] = /^(\d+)([a-z]*)$/.exec(pb[i]) ?? [, 0, pb[i]];
    if (+na !== +nb) return +na - +nb;
    if (sa !== sb) return sa < sb ? -1 : 1;
  }
  return 0;
}
const label = (x) => `${x.num}${x.cond ? ` ${x.cond}` : ''}: ${x.text}`;
const key = (a, b) => (a < b ? `${a}|${b}` : `${b}|${a}`);

function check(m, { design }) {
  const out = idIssues(m.lifelines, 'lifeline');
  const known = new Set(m.lifelines.map((l) => l.id));
  const e = (line, message, fix, severity = 'error') => out.push({ line, severity, message, fix });
  for (const x of [...m.links.map((l) => ({ ...l, ends: [l.a, l.b] })), ...m.messages.map((x) => ({ ...x, ends: [x.from, x.to] }))])
    for (const end of x.ends) if (!known.has(end)) e(x.line, `refers to unknown lifeline "${end}"`, `add "| lifeline ${end} | name:Type |" or fix the id`);
  const nums = new Map();
  for (const x of m.messages) {
    if (!SEQ.test(x.num)) e(x.line, `sequence number "${x.num}" is not valid`, 'write decimal numbers like 1, 1.2 or 2.1.3, with a letter for a concurrent thread: 1a, 1b');
    else if (nums.has(x.num)) e(x.line, `sequence number "${x.num}" is used twice`, 'give each message its own number; use 1a, 1b for concurrent threads');
    nums.set(x.num, x);
    if (x.cond && !COND.test(x.cond)) e(x.line, `recurrence "${x.cond}" is not a guard or an iteration`, 'write [guard], *, *[i=1..n] or *||[i=1..n]');
  }
  for (const x of m.messages) {
    const parent = x.num.split('.').slice(0, -1).join('.');
    if (parent && SEQ.test(x.num) && ![...nums.keys()].some((n) => n === parent || n.replace(/[a-z]$/, '') === parent.replace(/[a-z]$/, '')))
      e(x.line, `message ${x.num} is nested in ${parent}, which no message has`, `add message ${parent} that triggers it, or renumber`, 'warning');
  }
  const links = new Set();
  for (const l of m.links) {
    if (links.has(key(l.a, l.b))) e(l.line, `link ${l.a} -- ${l.b} is declared twice`, 'keep one link row per pair; put both labels in one');
    links.add(key(l.a, l.b));
  }
  const pairs = new Set([...links, ...m.messages.map((x) => key(x.from, x.to))]);
  out.push(...budgetIssues(m.lifelines.length, pairs.size, design));
  const B = design.budgets;
  if (m.messages.length > B['seq-messages']) out.push({ severity: 'warning', message: `${m.messages.length} messages is over the budget of ${B['seq-messages']}`, fix: 'split the interaction or drop detail the text does not need' });
  out.push(...labelIssues([...m.lifelines.map((l) => ({ text: l.name, line: l.line, what: 'lifeline' })), ...m.messages.map((x) => ({ text: x.text, line: x.line, what: 'message' }))], design));
  return out;
}

const ids = (m) => m.lifelines.map((l) => l.id);

function twin(m) {
  const name = new Map(m.lifelines.map((l) => [l.id, l.name]));
  const out = [`Lifelines: ${m.lifelines.map((l) => l.name).join(', ')}.`];
  for (const l of m.links) out.push(`Link ${name.get(l.a) ?? l.a} – ${name.get(l.b) ?? l.b}${l.label ? ` (${l.label})` : ''}.`);
  for (const x of [...m.messages].sort((a, b) => seqCompare(a.num, b.num)))
    out.push(`${x.num}: ${name.get(x.from) ?? x.from} ${x.style === 'async' ? 'signals' : 'calls'} ${name.get(x.to) ?? x.to}: ${x.text}${x.cond ? (x.cond.startsWith('*') ? `, repeated ${x.cond}` : `, if ${x.cond}`) : ''}.`);
  return out;
}

// ---- render

const ARROW = 30; // message arrow length
const GAP = 18; // line to label block: the arrow runs in this gap

async function render(m, design) {
  useFonts(design);
  const gid = `uml-${m.id}`;
  const mono = lineH('mono', design);
  // links: declared ones plus the ones messages imply, in draft order; each knows its messages per direction
  const links = new Map();
  const linkOf = (a, b) => {
    const k = key(a, b);
    if (!links.has(k)) links.set(k, { a, b, label: undefined, fwd: [], back: [], id: `l${links.size}` });
    return links.get(k);
  };
  for (const l of m.links) linkOf(l.a, l.b).label = l.label;
  for (const x of m.messages) {
    const l = linkOf(x.from, x.to);
    (x.from === l.a ? l.fwd : l.back).push(x);
  }
  for (const l of links.values()) for (const g of [l.fwd, l.back]) g.sort((p, q) => seqCompare(p.num, q.num));
  const block = (msgs) => (msgs.length ? { lines: msgs.map(label), w: Math.ceil(Math.max(...msgs.map((x) => tw(label(x), 'mono', design))) + 8), h: msgs.length * mono + 6 } : null);

  // lifeline sizes; a self link reserves its loop and labels above the box
  const size = new Map();
  for (const l of m.lifelines) {
    let s;
    if (l.form === 'actor') {
      const lines = wrap(l.name, 'name', design, 140);
      s = { w: Math.ceil(Math.max(FIG_W + 8, ...lines.map((x) => tw(x, 'name', design) + 4))), h: FIG_H + 8 + lines.length * lineH('name', design), lines };
    } else {
      const box = sizeCompartments({ header: [{ text: l.name, role: 'name' }] }, design, { padX: 16, padY: 10, min: 64 });
      s = { w: box.w, h: box.headerH, box };
    }
    const self = links.get(key(l.id, l.id));
    s.boxW = s.w;
    s.boxH = s.h;
    s.top = 0;
    if (self) {
      const b = block([...self.fwd, ...self.back]);
      const lab = self.label ? tw(self.label, 'mono', design) + 8 : 0;
      s.self = { block: b, labW: lab };
    }
    size.set(l.id, s);
  }
  // a self link's room: above the box when lifelines run left to right or spread freely, right of it when they run down
  const reserve = (mode) => {
    for (const s of size.values()) {
      s.top = 0;
      s.w = s.boxW;
      s.h = s.boxH;
      if (!s.self) continue;
      const { block: b, labW: lab } = s.self;
      if (mode !== 'down') {
        s.top = 30 + (b ? b.h + 6 : 0) + (lab ? mono + 6 : 0);
        s.w = Math.max(s.boxW, (b?.w ?? 0) + 8, lab + 8, 90);
        s.h += s.top;
      } else s.w = s.boxW + 44 + Math.max(b?.w ?? 0, lab);
    }
  };
  // ELK reserves room for each link's labels: one label per text line keeps the stack as tall as the blocks
  const edges = [...links.values()]
    .filter((l) => l.a !== l.b)
    .map((l) => ({
      id: l.id,
      from: l.a,
      to: l.b,
      labels: [...[...l.fwd, ...l.back].map((x) => ({ text: label(x), role: 'mono' })), ...(l.label ? [{ text: l.label, role: 'mono' }] : []), { text: '→→→', role: 'mono' }],
    }));
  // candidate layouts: spread out by stress (the free look of the textbook figures, links straight) at two link
  // lengths, and layered left to right or top to bottom; the one whose labels all find a clear place wins
  const longest = Math.max(0, ...[...links.values()].flatMap((l) => [block(l.fwd)?.w ?? 0, block(l.back)?.w ?? 0]));
  const base = { 'elk.edgeRouting': 'POLYLINE', 'elk.spacing.nodeNode': '40', 'elk.layered.spacing.nodeNodeBetweenLayers': '56', 'elk.padding': '[top=16,left=16,bottom=16,right=16]' };
  const candidates = [
    { mode: 'stress', direction: 'right', options: { ...base, 'elk.algorithm': 'stress', 'elk.stress.desiredEdgeLength': String(Math.round(Math.max(200, longest * 0.9))) } },
    { mode: 'stress', direction: 'right', options: { ...base, 'elk.algorithm': 'stress', 'elk.stress.desiredEdgeLength': String(Math.round(Math.max(260, longest * 1.2))) } },
    { mode: 'right', direction: 'right', options: base },
    { mode: 'down', direction: 'down', options: base },
  ];
  let best = null;
  for (const c of candidates) {
    reserve(c.mode);
    const spec = { nodes: m.lifelines.map((l) => ({ id: l.id, w: size.get(l.id).w, h: size.get(l.id).h })), edges };
    const L = await layoutNested(spec, design, { direction: c.direction, options: c.options });
    const out = paintFitted(L, (at) => paint(at, c.mode));
    // any geometry or line problem costs a lot
    out.penalty += 20 * (checkGeometry(out.geo.data).length + checkEdges(out.body, out.geo.data).length);
    out.key = [out.geo.data.width > MAX_WIDTH ? 1 : 0, out.penalty, out.geo.data.width * out.geo.data.height];
    if (!best || less(out.key, best.key)) best = out;
    if (!best.key[0] && !best.key[1] && c.mode === 'stress') break;
  }
  const desc = `Communication diagram: ${m.lifelines.length} lifelines, ${m.messages.length} messages.`;
  return { svg: svgRoot({ gid, type: 'communication', width: best.width, height: best.height, title: m.title, desc, body: best.body }), geometry: best.geo.data };

  function paint(L, mode) {
    const geo = geometry();
    let penalty = 0;
    // the drawn box of a lifeline (below its self-link area)
    const box = (id) => {
      const n = L.nodes[id];
      const s = size.get(id);
      return { x: mode === 'down' ? n.x : n.x + (n.w - s.boxW) / 2, y: n.y + s.top, w: s.boxW, h: s.boxH };
    };
    const outline = (id, p) => {
      const b = box(id);
      return m.lifelines.find((l) => l.id === id).form === 'actor' ? actorOutline(b, p) : inflate(b, 1);
    };
    const rects = m.lifelines.map((l) => ({ id: l.id, r: box(l.id) }));
    const paths = new Map();
    for (const l of links.values()) {
      if (l.a === l.b) continue;
      const e = L.edges[l.id];
      // from centre to centre through ELK's route: its end points stay as bends unless the shortcut past them is clear
      let pts = [centre(box(l.a)), ...e.points.map((p) => [...p]), centre(box(l.b))];
      pts = simplify(pts, rects.filter((x) => x.id !== l.a && x.id !== l.b).map((x) => inflate(x.r, 8)));
      pts[0] = clip(outline(l.a, pts[1]), pts[1]);
      pts[pts.length - 1] = clip(outline(l.b, pts.at(-2)), pts.at(-2));
      paths.set(l.id, pts);
    }

    const body = [];
    const placed = [];
    const arrows = [];
    const texts = [];
    const plates = []; // a canvas plate under each message block, so no line shows through its text
    const allSegs = () => [...paths.values()].flatMap(segments);
    const bounds = { x: 4, y: 4, w: L.width - 8, h: L.height - 8 };
    // self links first: the loop goes on the first side of the box no link leaves from, its arrow and texts beyond it
    const selfDraw = [];
    for (const l of m.lifelines) {
      const s = size.get(l.id);
      if (!s.self) continue;
      const link = links.get(key(l.id, l.id));
      const msgs = [...link.fwd, ...link.back];
      const b = box(l.id);
      const [cx, cy] = centre(b);
      const bw = s.self.block?.w ?? 0;
      const bh = s.self.block?.h ?? 0;
      const lab = link.label ? { w: s.self.labW, h: mono + 2 } : null;
      const sides = {
        top: () => ({ loop: [[cx - 22, b.y], [cx - 22, b.y - 22], [cx + 22, b.y - 22], [cx + 22, b.y]], arrow: [[cx - 16, b.y - 30], [cx + 16, b.y - 30]], block: { x: cx - bw / 2, y: b.y - 36 - bh, w: bw, h: bh }, label: lab && { x: cx - lab.w / 2, y: b.y - 38 - bh - lab.h, ...lab } }),
        bottom: () => ({ loop: [[cx - 22, b.y + b.h], [cx - 22, b.y + b.h + 22], [cx + 22, b.y + b.h + 22], [cx + 22, b.y + b.h]], arrow: [[cx + 16, b.y + b.h + 30], [cx - 16, b.y + b.h + 30]], block: { x: cx - bw / 2, y: b.y + b.h + 36, w: bw, h: bh }, label: lab && { x: cx - lab.w / 2, y: b.y + b.h + 38 + bh, ...lab } }),
        right: () => ({ loop: [[b.x + b.w, cy - 12], [b.x + b.w + 22, cy - 12], [b.x + b.w + 22, cy + 12], [b.x + b.w, cy + 12]], arrow: [[b.x + b.w + 30, cy - 14], [b.x + b.w + 30, cy + 14]], block: { x: b.x + b.w + 38, y: cy - bh / 2, w: bw, h: bh }, label: lab && { x: b.x + b.w + 38, y: cy - bh / 2 - lab.h - 2, ...lab } }),
        left: () => ({ loop: [[b.x, cy - 12], [b.x - 22, cy - 12], [b.x - 22, cy + 12], [b.x, cy + 12]], arrow: [[b.x - 30, cy + 14], [b.x - 30, cy - 14]], block: { x: b.x - 38 - bw, y: cy - bh / 2, w: bw, h: bh }, label: lab && { x: b.x - 38 - lab.w, y: cy - bh / 2 - lab.h - 2, ...lab }, end: true }),
      };
      const zone = (z) => [{ x: Math.min(...z.loop.map((p) => p[0])), y: Math.min(...z.loop.map((p) => p[1])), w: Math.max(...z.loop.map((p) => p[0])) - Math.min(...z.loop.map((p) => p[0])) || 1, h: Math.max(...z.loop.map((p) => p[1])) - Math.min(...z.loop.map((p) => p[1])) || 1 }, ...(bw ? [z.block] : []), ...(z.label ? [z.label] : [])].map((r) => inflate(r, 3));
      const others = [...rects.filter((x) => x.id !== l.id).map((x) => x.r), ...placed];
      const W = L.width;
      const H = L.height;
      const free = (z) => zone(z).every((r) => r.x >= 0 && r.y >= 0 && r.x + r.w <= W && r.y + r.h <= H && !others.some((o) => rectsHit(r, o)) && !allSegs().some(([a, q]) => segHitsRect(a, q, r)));
      const order = mode === 'down' ? ['right', 'left', 'bottom', 'top'] : ['top', 'bottom', 'right', 'left'];
      const z = order.map((k) => sides[k]()).find(free) ?? ((penalty += 12), sides[order[0]]());
      placed.push(...zone(z));
      selfDraw.push({ l, z, link });
      if (bw) {
        arrows.push({ from: l.id, to: l.id, a: z.arrow[0], b: z.arrow[1], async: msgs.every((x) => x.style === 'async') });
        plates.push(z.block);
        s.self.block.lines.forEach((t, i) => texts.push({ t, x: z.end ? z.block.x + z.block.w - 4 : z.block.x + 4, y: z.block.y + 3 + (i + 1) * mono - mono * 0.28, end: z.end }));
      }
    }
    // a message block beside a link: arrow in the gap next to the line, the texts beyond it, hugging the line
    const place = (l, msgs, dir, prefer) => {
      const b = block(msgs);
      if (!b) return;
      const pts = paths.get(l.id);
      const others = [...paths.entries()].filter(([k]) => k !== l.id).flatMap(([, p]) => segments(p));
      const blockers = [...rects.map((x) => inflate(x.r, 2)), ...placed];
      // the arrow runs parallel to the link, 8px off it, level with the block's corner nearest the line, and stays on
      // the line: at least half an arrow plus 6px from either end
      const L0 = length(pts);
      const half = Math.min(ARROW / 2, L0 / 2 - 6);
      const arrowOf = (r) => {
        const corner = [r.x + r.w / 2 - (Math.sign(r.n[0]) * r.w) / 2, r.y + r.h / 2 - (Math.sign(r.n[1]) * r.h) / 2];
        const here = closest(pts, r.p);
        const t = Math.max(half + 6 - here, Math.min(L0 - half - 6 - here, (corner[0] - r.p[0]) * r.u[0] + (corner[1] - r.p[1]) * r.u[1]));
        const mid = [r.p[0] + r.u[0] * t + r.n[0] * 8, r.p[1] + r.u[1] * t + r.n[1] * 8];
        const u = r.u.map((k) => k * dir);
        const a = [mid[0] - u[0] * half, mid[1] - u[1] * half];
        const z = [mid[0] + u[0] * half, mid[1] + u[1] * half];
        return { a, b: z, box: inflate({ x: Math.min(a[0], z[0]), y: Math.min(a[1], z[1]), w: Math.abs(a[0] - z[0]), h: Math.abs(a[1] - z[1]) }, 5) };
      };
      const arrowClear = (r) => !placed.some((q) => rectsHit(arrowOf(r).box, q));
      // a block reads as its own link's: nearer to it than to any other link, by a clear margin
      const ownSegs = segments(pts);
      const ours = (r) => {
        const mine = Math.min(...ownSegs.map(([a, q]) => rectSegDist(r, a, q)));
        return others.every(([a, q]) => rectSegDist(r, a, q) > mine + 10);
      };
      const along8 = [0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8, 0.12, 0.88];
      const tiers = [
        { rects: blockers, segs: others, bounds, at: along8, ok: (r) => arrowClear(r) && ours(r) },
        { rects: blockers, segs: others, bounds, ok: arrowClear },
        { rects: blockers, segs: others, ok: arrowClear },
        { rects: blockers, ok: arrowClear },
        {},
      ];
      let r = null;
      for (const [k, t] of tiers.entries()) {
        r = placeBeside(pts, b.w, b.h, { ...t, gap: GAP, sides: k < 4 ? [prefer, -prefer] : [prefer] });
        if (r) {
          penalty += [0, 2, 3, 6, 12][k];
          break;
        }
      }
      placed.push(r);
      const ar = arrowOf(r);
      arrows.push({ from: msgs[0].from, to: msgs[0].to, a: ar.a, b: ar.b, async: msgs.every((x) => x.style === 'async') });
      placed.push(ar.box);
      const end = r.n[0] < -0.3;
      plates.push(r);
      b.lines.forEach((s, i) => texts.push({ t: s, x: end ? r.x + r.w - 4 : r.x + 4, y: r.y + 3 + (i + 1) * mono - mono * 0.28, end }));
    };
    for (const l of links.values()) {
      if (l.a === l.b) continue;
      place(l, l.fwd, 1, 1);
      place(l, l.back, -1, -1);
    }
    // link labels (roles, «local») beside the middle of the line
    const linkLabels = [];
    for (const l of links.values()) {
      if (!l.label || l.a === l.b) continue;
      const w = Math.ceil(tw(l.label, 'mono', design) + 8);
      const h = mono + 2;
      const pts = paths.get(l.id);
      const blockers = [...rects.map((x) => inflate(x.r, 2)), ...placed];
      const r = placeBeside(pts, w, h, { rects: blockers, segs: allSegs(), gap: 3, bounds }) ?? placeBeside(pts, w, h, { rects: blockers, segs: allSegs(), gap: 3 }) ?? placeBeside(pts, w, h, { rects: blockers, gap: 3 }) ?? (() => {
        penalty += 12;
        const { p } = along(pts, length(pts) / 2);
        return { x: p[0] - w / 2, y: p[1] - h / 2, w, h };
      })();
      placed.push(r);
      linkLabels.push({ ...r, text: l.label });
    }
    for (const { z, link } of selfDraw) if (z.label) linkLabels.push({ ...z.label, text: link.label });

    for (const l of links.values()) if (l.a !== l.b) body.push(`<path class="edge u-link" data-from="${esc(l.a)}" data-to="${esc(l.b)}" d="${path(paths.get(l.id), 0)}"/>`);
    for (const { l, z } of selfDraw) body.push(`<path class="edge u-link" data-from="${esc(l.id)}" data-to="${esc(l.id)}" d="${path(z.loop, 6)}"/>`);
    for (const l of m.lifelines) {
      const b = box(l.id);
      const s = size.get(l.id);
      const parts = [];
      if (s.box) {
        geo.node(l.id, b.x, b.y, b.w, b.h);
        parts.push(paintCompartments(geo, l.id, s.box, b.x, b.y, design, { h: b.h }));
      } else {
        const nameId = recordActor(geo, l.id, b);
        parts.push(`<rect class="u-hit" x="${r1(b.x)}" y="${r1(b.y)}" width="${r1(b.w)}" height="${r1(b.h)}"/>${stick(b.x + b.w / 2 - FIG_W / 2, b.y)}`);
        let y = b.y + FIG_H + 6;
        for (const t of s.lines) {
          y += lineH('name', design);
          parts.push(text(geo, t, b.x + b.w / 2, y - 5, 'name', design, { anchor: 'middle', owner: nameId }));
        }
      }
      body.push(`<g class="n u-lifeline" data-node="${esc(l.id)}">${parts.join('')}</g>`);
    }
    for (const a of arrows) body.push(`<path class="u-msg${a.async ? ' async' : ''}" data-from="${esc(a.from)}" data-to="${esc(a.to)}" d="M${r1(a.a[0])} ${r1(a.a[1])} L${r1(a.b[0])} ${r1(a.b[1])}"${markerEnd(gid, a.async ? 'open' : 'filled')}/>`);
    for (const q of plates) body.push(`<rect class="u-plate" x="${r1(q.x)}" y="${r1(q.y)}" width="${r1(q.w)}" height="${r1(q.h)}" rx="2"/>`);
    for (const t of texts) body.push(text(geo, t.t, t.x, t.y, 'mono', design, { cls: 'u-msgtext', anchor: t.end ? 'end' : 'start' }));
    for (const l of linkLabels) {
      const s = sizeOf('mono', design);
      body.push(`<g class="u-elabel"><rect class="u-plate" x="${r1(l.x)}" y="${r1(l.y)}" width="${r1(l.w)}" height="${r1(l.h)}" rx="2"/>${text(geo, l.text, l.x + l.w / 2, l.y + l.h / 2 + s * 0.35, 'mono', design, { anchor: 'middle' })}</g>`);
    }
    // links that cross each other cost a little
    const segs = [...paths.values()].map(segments);
    for (let i = 0; i < segs.length; i++) for (let j = i + 1; j < segs.length; j++) for (const [a, b] of segs[i]) for (const [c, d] of segs[j]) if (crosses(a, b, c, d)) penalty += 2;
    return { body: body.join(''), geo, penalty };
  }
}

/** Lexicographic order of two score keys. */
function less(a, b) {
  const i = a.findIndex((x, k) => x !== b[k]);
  return i >= 0 && a[i] < b[i];
}

/** Whether segments a-b and c-d cross in their interiors (shared end points do not count). */
function crosses(a, b, c, d) {
  const o = (p, q, r) => Math.sign((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]));
  return o(a, b, c) * o(a, b, d) < 0 && o(c, d, a) * o(c, d, b) < 0;
}

export default { directive, rowShape, build, check, ids, render, twin };
