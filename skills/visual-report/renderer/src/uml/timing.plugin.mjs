// @timing: timing diagrams in UML 2.5.1 notation (§17.8 Fig. 17.27-17.30; Distilled ch. 17). One horizontal compartment
// per lifeline inside an `sd` frame: a state lifeline is a stepped line across its named states (the full form), a
// value lifeline is a band of hexagons, one per value (the compact form). Messages run between lifelines at their send
// and receive times; duration constraints {d..3d} and observations sit on a dimension line over their interval, time
// constraints {t..t+3} and observations (t = now) on a tick at their time. A time axis with ticks and the unit runs
// along the bottom. Painted on the time axis itself: no graph layout.
import { esc, useFonts, tw, lineH, sizeOf, text, r1, geometry, svgRoot, markerEnd, markerStart, frameTab, paintFrame, MAX_WIDTH } from './common.mjs';
import { placeBeside, idOf, idIssues, budgetIssues, labelIssues } from './misc-shapes.mjs';

const NUM = /^-?\d+(\.\d+)?$/;
const AT = /^([^\s@>]+)\s*@\s*(\S+)$/;
const MSG = /^([^\s@>]+)\s*@\s*(\S+)\s+>\s+([^\s@>]+)\s*@\s*(\S+)$/;
const RANGE = /^(-?\d+(?:\.\d+)?)\s*\.\.\s*(-?\d+(?:\.\d+)?)$/;
const v = (x) => (x === undefined || x === '' ? undefined : x);
const list = (s) => (s ? s.split(/[;,]/).map((x) => x.trim()).filter(Boolean) : []);

const directive = {
  name: 'timing',
  describe:
    'A timing diagram in UML 2.5.1 notation (§17.8): time runs left to right in an sd frame, one compartment per lifeline. form=state (default) draws a stepped line across the named states, listed top to bottom (separated by ;); form=value draws the compact form, a band of hexagons, one per value. A change row `id @ t` sets the state or value from time t on. A message row `a@t1 > b@t2` runs from a at t1 to b at t2 (style call: filled head; async: open head; reply: dashed). `duration <id>` over t1..t2 draws a constraint ({d..3*d}, in braces) or an observation (d) on a dimension line; `time <id>` at t draws a time constraint ({t..t+3}) or observation (t = now). unit= names the time unit on the axis, tick= the step between ticks, end= the last time shown.',
  args: {
    id: { required: true, pattern: /^[a-z][a-z0-9-]*$/, hint: 'lowercase letters, digits and -' },
    title: { required: true },
    unit: {},
    tick: { pattern: /^\d+(\.\d+)?$/, hint: 'a positive number' },
    end: { pattern: /^-?\d+(\.\d+)?$/, hint: 'a number' },
  },
  rows: [
    { shape: 'lifeline', match: 'first cell starts with "lifeline "', cells: [{ name: 'lifeline <id>' }, { name: 'name:Type' }, { name: 'form', optional: true, values: ['state', 'value'] }, { name: 'states', optional: true }] },
    { shape: 'change', match: 'first cell is "id @ time"', cells: [{ name: 'id @ time' }, { name: 'state or value' }] },
    { shape: 'message', match: 'first cell is "a@t1 > b@t2"', cells: [{ name: 'a@t1 > b@t2' }, { name: 'message' }, { name: 'style', optional: true, values: ['call', 'async', 'reply'] }] },
    { shape: 'duration', match: 'first cell starts with "duration "', cells: [{ name: 'duration <lifeline>' }, { name: 't1..t2' }, { name: 'label' }] },
    { shape: 'time', match: 'first cell starts with "time "', cells: [{ name: 'time <lifeline>' }, { name: 't' }, { name: 'label' }] },
  ],
  example:
    '@timing id=tm-door title="Card access" unit=s tick=1 end=10\n| lifeline user | :User | state | Idle; WaitCard; WaitAccess |\n| lifeline sys | :Access Control | value |\n| user @ 0 | Idle |\n| user @ 1 | WaitCard |\n| user @ 4 | WaitAccess |\n| user @ 7 | Idle |\n| sys @ 0 | Locked |\n| sys @ 5 | Open |\n| sys @ 8 | Locked |\n| user@1 > sys@2 | code |\n| sys@5 > user@6 | open | async |\n| duration user | 1..4 | {d..3*d} |\n| time sys | 5 | t = now |',
};

function rowShape(cells) {
  const c0 = cells[0] ?? '';
  if (c0.startsWith('lifeline ')) return 'lifeline';
  if (c0.startsWith('duration ')) return 'duration';
  if (c0.startsWith('time ')) return 'time';
  if (MSG.test(c0)) return 'message';
  if (AT.test(c0)) return 'change';
  return null;
}

function build(rows, args) {
  const m = { id: args.id, title: args.title, unit: v(args.unit), tick: args.tick ? +args.tick : undefined, end: args.end !== undefined ? +args.end : undefined, lifelines: [], changes: [], messages: [], notes: [] };
  for (const { shape, cells: c, line } of rows) {
    if (shape === 'lifeline') m.lifelines.push({ id: idOf(c[0], 'lifeline'), name: c[1] ?? '', form: v(c[2]) ?? 'state', states: list(c[3]), line });
    else if (shape === 'change') {
      const [, id, t] = AT.exec(c[0]);
      m.changes.push({ id, t: NUM.test(t) ? +t : NaN, raw: t, value: c[1] ?? '', line });
    } else if (shape === 'message') {
      const [, from, t1, to, t2] = MSG.exec(c[0]);
      m.messages.push({ from, to, t1: NUM.test(t1) ? +t1 : NaN, t2: NUM.test(t2) ? +t2 : NaN, raw: [t1, t2], text: c[1] ?? '', style: v(c[2]) ?? 'async', line });
    } else if (shape === 'duration') {
      const r = RANGE.exec(c[1] ?? '');
      m.notes.push({ kind: 'duration', id: idOf(c[0], 'duration'), t1: r ? +r[1] : NaN, t2: r ? +r[2] : NaN, raw: c[1], text: c[2] ?? '', line });
    } else if (shape === 'time') m.notes.push({ kind: 'time', id: idOf(c[0], 'time'), t1: NUM.test(c[1] ?? '') ? +c[1] : NaN, raw: c[1], text: c[2] ?? '', line });
  }
  return m;
}

// ---- the time scale, shared by check (does every value fit its band?) and render

const SLANT = 6; // half the width of a value crossing
const BAND_PAD = 10;
/** Timeline segments of a lifeline: [{value, t1, t2}] in time order, the last running to the end. */
function segmentsOf(m, id, end) {
  const cs = m.changes.filter((c) => c.id === id && Number.isFinite(c.t)).sort((a, b) => a.t - b.t);
  return cs.map((c, i) => ({ value: c.value, t1: c.t, t2: cs[i + 1]?.t ?? end }));
}
/** A tick step giving 5 to 12 ticks: 1, 2 or 5 times a power of ten. */
const niceStep = (span) => {
  const raw = span / 8;
  const p = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 5, 10].map((k) => k * p).find((s) => span / s <= 12);
};
function scale(m, design) {
  const times = [...m.changes.map((c) => c.t), ...m.messages.flatMap((x) => [x.t1, x.t2]), ...m.notes.flatMap((n) => [n.t1, n.t2])].filter(Number.isFinite);
  const t0 = Math.min(0, ...times);
  const last = Math.max(...times, t0 + 1);
  const tick = m.tick ?? niceStep(last - t0 || 1);
  const end = m.end ?? Math.ceil((last + tick) / tick) * tick;
  const lw = labelColumn(m, design);
  const maxPlot = MAX_WIDTH - lw - 2 * FRAME_PAD - 2 * OUT - 24;
  // px per time unit: every value fits its hexagon, then stretch toward a comfortable width
  let need = 0;
  const tight = [];
  for (const l of m.lifelines.filter((x) => x.form === 'value'))
    for (const s of segmentsOf(m, l.id, end)) {
      const per = (tw(s.value, 'body', design) + 2 * SLANT + 2 * BAND_PAD) / Math.max(s.t2 - s.t1, 1e-9);
      need = Math.max(need, per);
      tight.push({ l, s, per });
    }
  const span = end - t0;
  const k = Math.max(need, Math.min(maxPlot, 640) / span);
  return { t0, end, tick, k, lw, plotW: span * k, maxPlot, tooTight: tight.filter((x) => x.per * span > maxPlot) };
}

// ---- layout constants
const OUT = 8; // canvas to frame
const FRAME_PAD = 16; // frame to content
const ROW = 26; // one state row
const BAND = 30; // a value band
const LANE = 26; // one annotation lane
const COMP_PAD = 10;

function labelColumn(m, design) {
  const names = m.lifelines.map((l) => tw(l.name, 'name', design));
  const states = m.lifelines.flatMap((l) => (l.form === 'state' ? statesOf(m, l) : []).map((s) => tw(s, 'body', design) + 16));
  const unit = tw(unitLabel(m), 'mono', design);
  return Math.ceil(Math.max(...names, ...states, unit, 60) + 20);
}
const unitLabel = (m) => (m.unit ? `time (${m.unit})` : 'time');
/** A state lifeline's states, top to bottom: the declared list, else in order of first appearance. */
const statesOf = (m, l) => (l.states.length ? l.states : [...new Set(m.changes.filter((c) => c.id === l.id).map((c) => c.value))]);

function check(m, { design }) {
  useFonts(design);
  const out = idIssues(m.lifelines, 'lifeline');
  const e = (line, message, fix, severity = 'error') => out.push({ line, severity, message, fix });
  const by = new Map(m.lifelines.map((l) => [l.id, l]));
  const unknown = (id, line) => {
    if (by.has(id)) return false;
    e(line, `refers to unknown lifeline "${id}"`, `add "| lifeline ${id} | name:Type |" or fix the id`);
    return true;
  };
  const seen = new Set();
  for (const c of m.changes) {
    if (unknown(c.id, c.line)) continue;
    if (!Number.isFinite(c.t)) e(c.line, `time "${c.raw}" is not a number`, 'write a plain number; put the unit in unit=');
    else if (seen.has(`${c.id}@${c.t}`)) e(c.line, `"${c.id}" changes twice at ${c.t}`, 'keep one change per lifeline and time');
    seen.add(`${c.id}@${c.t}`);
    const l = by.get(c.id);
    if (l.form === 'state' && l.states.length && !l.states.includes(c.value)) e(c.line, `state "${c.value}" is not one of ${l.id}'s states`, `use one of ${l.states.join(', ')}, or add it to the lifeline's states`);
  }
  for (const l of m.lifelines) if (!m.changes.some((c) => c.id === l.id)) e(l.line, `lifeline "${l.id}" has no state or value`, `add "| ${l.id} @ 0 | ${l.states[0] ?? 'Idle'} |"`);
  const first = (id) => Math.min(...m.changes.filter((c) => c.id === id && Number.isFinite(c.t)).map((c) => c.t));
  for (const x of m.messages) {
    if (unknown(x.from, x.line) | unknown(x.to, x.line)) continue;
    if (!Number.isFinite(x.t1) || !Number.isFinite(x.t2)) {
      e(x.line, `message times "${x.raw.join('", "')}" are not numbers`, 'write a@1 > b@2');
      continue;
    }
    if (x.t2 < x.t1) e(x.line, `message "${x.text}" arrives at ${x.t2}, before it is sent at ${x.t1}`, 'make the receive time the same as or later than the send time');
    for (const [id, t] of [[x.from, x.t1], [x.to, x.t2]]) if (t < first(id)) e(x.line, `"${id}" has no state at ${t}`, `add a change "| ${id} @ ${t} | … |" or move the message`);
  }
  for (const n of m.notes) {
    if (unknown(n.id, n.line)) continue;
    if (n.kind === 'duration' && (!Number.isFinite(n.t1) || !Number.isFinite(n.t2) || n.t2 <= n.t1)) e(n.line, `interval "${n.raw}" is not t1..t2 with t1 < t2`, 'write the start and end times, like 2..5');
    if (n.kind === 'time' && !Number.isFinite(n.t1)) e(n.line, `time "${n.raw}" is not a number`, 'write a plain number');
  }
  if (m.end !== undefined) {
    const late = [...m.changes.map((c) => c.t), ...m.messages.flatMap((x) => [x.t1, x.t2]), ...m.notes.flatMap((n) => [n.t1, n.t2])].filter((t) => Number.isFinite(t) && t > m.end);
    if (late.length) e(undefined, `end=${m.end} cuts off time ${Math.max(...late)}`, `raise end= to at least ${Math.max(...late)}`);
  }
  if (!out.some((x) => x.severity === 'error') && m.changes.length) {
    const s = scale(m, design);
    for (const { l, s: seg } of s.tooTight)
      e(m.changes.find((c) => c.id === l.id && c.t === seg.t1)?.line, `value "${seg.value}" needs more room than ${seg.t2 - seg.t1} time units leave at 1000px`, 'shorten the value, lengthen its interval, or set a later end=');
  }
  out.push(...budgetIssues(m.lifelines.length, m.messages.length + m.notes.length, design));
  const B = design.budgets;
  if (m.lifelines.length > B['seq-actors']) e(undefined, `${m.lifelines.length} lifelines is over the budget of ${B['seq-actors']}`, 'split the diagram', 'warning');
  out.push(...labelIssues([...m.lifelines.map((l) => ({ text: l.name, line: l.line, what: 'lifeline' })), ...m.messages.map((x) => ({ text: x.text, line: x.line, what: 'message' }))], design));
  return out;
}

const ids = (m) => m.lifelines.map((l) => l.id);

function twin(m) {
  const name = new Map(m.lifelines.map((l) => [l.id, l.name]));
  const u = m.unit ? ` ${m.unit}` : '';
  const out = [];
  for (const l of m.lifelines) {
    const segs = segmentsOf(m, l.id, m.end ?? Infinity);
    out.push(`${l.name} (${l.form === 'value' ? 'values' : 'states'}): ${segs.map((s) => `${s.value} from ${s.t1}${u}`).join(', ')}.`);
  }
  for (const x of m.messages) out.push(`${name.get(x.from) ?? x.from} sends ${x.text} at ${x.t1}${u}, ${name.get(x.to) ?? x.to} receives it at ${x.t2}${u}.`);
  for (const n of m.notes) {
    const c = /^\{.*\}$/.test(n.text.trim());
    out.push(n.kind === 'duration' ? `Duration ${c ? 'constraint' : 'observation'} on ${name.get(n.id) ?? n.id} from ${n.t1} to ${n.t2}${u}: ${n.text}.` : `Time ${c ? 'constraint' : 'observation'} on ${name.get(n.id) ?? n.id} at ${n.t1}${u}: ${n.text}.`);
  }
  return out;
}

// ---- render

async function render(m, design) {
  useFonts(design);
  const geo = geometry();
  const gid = `uml-${m.id}`;
  const S = scale(m, design);
  const mono = lineH('mono', design);
  const tab = frameTab(`sd ${m.title}`, design);
  const fx = OUT;
  const fy = OUT;
  const X0 = fx + FRAME_PAD + S.lw; // time t0
  const x = (t) => X0 + (t - S.t0) * S.k;
  const fw = FRAME_PAD + S.lw + S.plotW + FRAME_PAD + 12;

  // annotation lanes per lifeline: greedy, by horizontal extent of line and label
  const lanes = new Map(m.lifelines.map((l) => [l.id, []]));
  const notes = m.notes.map((n) => {
    const w = tw(n.text, 'mono', design) + 8;
    const mid = n.kind === 'duration' ? (x(n.t1) + x(n.t2)) / 2 : x(n.t1);
    const a = Math.min(n.kind === 'duration' ? x(n.t1) : mid, mid - w / 2) - 6;
    const b = Math.max(n.kind === 'duration' ? x(n.t2) : mid, mid + w / 2) + 6;
    const ls = lanes.get(n.id);
    let k = ls.findIndex((spans) => spans.every(([p, q]) => b <= p || a >= q));
    if (k < 0) k = ls.push([]) - 1;
    ls[k].push([a, b]);
    return { ...n, w, mid, lane: k };
  });

  // compartments, top to bottom
  const nameH = lineH('name', design) + 6;
  let y = fy + tab.h + 8;
  const comps = m.lifelines.map((l) => {
    const nl = lanes.get(l.id).length;
    const states = l.form === 'state' ? statesOf(m, l) : [];
    const head = Math.max(nameH, nl * LANE + 4);
    const plotH = l.form === 'state' ? states.length * ROW : BAND;
    const c = { l, y, head, plotTop: y + COMP_PAD + head, h: COMP_PAD + head + plotH + COMP_PAD, states, lanes: nl };
    y += c.h;
    return c;
  });
  const axisY = y + 10;
  const fh = axisY + 10 + mono + 10 - fy;
  const W = fx + fw + OUT;
  const H = fy + fh + OUT;
  const fid = `sd:${m.id}`; // not a valid draft id, so no lifeline can share it
  geo.node(fid, fx, fy, fw, fh, null, { area: true });
  const level = (c, value) => (c.l.form === 'state' ? c.plotTop + c.states.indexOf(value) * ROW + ROW / 2 : c.plotTop + BAND / 2);

  const body = [];
  const lines = []; // segments labels must keep off: timelines, band edges, compartment rules
  const bands = []; // value bands, which labels must not cover
  const plates = []; // labels, painted last so no line crosses them
  body.push(`<g class="u-sd">${paintFrame(geo, fid, `sd ${m.title}`, fx, fy, fw, fh, design)}</g>`);
  // tick grid and axis
  const ticks = [];
  for (let t = Math.ceil(S.t0 / S.tick) * S.tick; t <= S.end + 1e-9; t += S.tick) ticks.push(+t.toFixed(6));
  const gridTop = comps[0]?.y ?? axisY;
  body.push(`<path class="u-grid" d="${ticks.map((t) => `M${r1(x(t))} ${r1(gridTop)} V${r1(axisY)}`).join(' ')}"/>`);
  body.push(`<path class="u-axis" d="M${r1(x(S.t0))} ${r1(axisY)} H${r1(x(S.end))} ${ticks.map((t) => `M${r1(x(t))} ${r1(axisY)} v5`).join(' ')}"/>`);
  for (const t of ticks) body.push(text(geo, String(t), x(t), axisY + 6 + mono * 0.8, 'mono', design, { anchor: 'middle', owner: fid }));
  body.push(text(geo, unitLabel(m), X0 - 12, axisY + 6 + mono * 0.8, 'mono', design, { anchor: 'end', owner: fid }));

  // compartments: rules, names, state labels, timelines
  comps.forEach((c, i) => {
    const l = c.l;
    geo.node(l.id, fx, c.y, fw, c.h, fid, { area: true }); // a lane: messages cross it
    const parts = [];
    if (i > 0) {
      parts.push(`<path class="u-rule" d="M${r1(fx)} ${r1(c.y)} H${r1(fx + fw)}"/>`);
      lines.push([[fx, c.y], [fx + fw, c.y]]);
    }
    parts.push(`<path class="u-rule" d="M${r1(X0 - 6)} ${r1(c.y + 6)} V${r1(c.y + c.h - 6)}"/>`);
    parts.push(text(geo, l.name, fx + FRAME_PAD, c.y + COMP_PAD + lineH('name', design) * 0.8, 'name', design, { owner: l.id }));
    const segs = segmentsOf(m, l.id, S.end);
    if (l.form === 'state') {
      c.states.forEach((s, k) => parts.push(text(geo, s, X0 - 14, c.plotTop + k * ROW + ROW / 2 + sizeOf('body', design) * 0.35, 'body', design, { anchor: 'end', owner: l.id })));
      parts.push(`<path class="u-levels" d="${c.states.map((s, k) => `M${r1(X0)} ${r1(c.plotTop + k * ROW + ROW / 2)} H${r1(x(S.end))}`).join(' ')}"/>`);
      if (segs.length) {
        let d = `M${r1(x(segs[0].t1))} ${r1(level(c, segs[0].value))}`;
        segs.forEach((s, k) => {
          if (k) {
            d += ` V${r1(level(c, s.value))}`;
            lines.push([[x(s.t1), level(c, segs[k - 1].value)], [x(s.t1), level(c, s.value)]]);
          }
          d += ` H${r1(x(s.t2))}`;
          lines.push([[x(s.t1), level(c, s.value)], [x(s.t2), level(c, s.value)]]);
        });
        parts.push(`<path class="u-timeline" d="${d}"/>`);
      }
    } else {
      const top = c.plotTop;
      const bot = c.plotTop + BAND;
      const mid = top + BAND / 2;
      segs.forEach((s, k) => {
        const [a, b] = [x(s.t1), x(s.t2)];
        const bid = `${l.id}:v${k}`;
        geo.node(bid, a, top, b - a, BAND, l.id, { area: true }); // a timing band: messages meet its edge
        lines.push([[a, top], [b, top]], [[a, bot], [b, bot]]);
        bands.push({ x: a, y: top, w: b - a, h: BAND });
        parts.push(`<path class="u-band" d="M${r1(a)} ${r1(mid)} L${r1(a + SLANT)} ${r1(top)} H${r1(b - SLANT)} L${r1(b)} ${r1(mid)} L${r1(b - SLANT)} ${r1(bot)} H${r1(a + SLANT)} Z"/>`);
        parts.push(text(geo, s.value, (a + b) / 2, mid + sizeOf('body', design) * 0.35, 'body', design, { anchor: 'middle', owner: bid }));
      });
    }
    body.push(`<g class="n u-tl" data-node="${esc(l.id)}">${parts.join('')}</g>`);
  });

  // annotations: dimension lines and ticks in the lanes over each compartment, guides down to the timeline
  const compOf = new Map(comps.map((c) => [c.l.id, c]));
  const valueAt = (id, t) => segmentsOf(m, id, S.end).filter((s) => s.t1 <= t).at(-1)?.value;
  for (const n of notes) {
    const c = compOf.get(n.id);
    const ly = c.plotTop - 4 - n.lane * LANE - 6; // the dimension line
    const con = /^\{.*\}$/.test(n.text.trim());
    const guide = (t) => `<path class="u-guide" d="M${r1(x(t))} ${r1(ly - 4)} V${r1(level(c, valueAt(n.id, t) ?? c.states[0]) - (c.l.form === 'value' ? BAND / 2 : 0))}"/>`;
    if (n.kind === 'duration') {
      const [a, b] = [x(n.t1), x(n.t2)];
      body.push(guide(n.t1), guide(n.t2));
      body.push(`<path class="u-dim" d="M${r1(a)} ${r1(ly)} H${r1(b)}"${con ? `${markerStart(gid, 'open')}${markerEnd(gid, 'open')}` : ''}/>`);
    } else {
      body.push(guide(n.t1), `<path class="u-dim" d="M${r1(x(n.t1) - 5)} ${r1(ly)} H${r1(x(n.t1) + 5)}"/>`);
    }
    plates.push(`<g class="u-elabel"><rect class="u-plate" x="${r1(n.mid - n.w / 2)}" y="${r1(ly - mono - 3)}" width="${r1(n.w)}" height="${r1(mono)}" rx="2"/>${text(geo, n.text, n.mid, ly - 7, 'mono', design, { anchor: 'middle', owner: n.id, cls: con ? 'u-con' : '' })}</g>`);
  }

  // messages: from the sender's timeline at t1 to the receiver's at t2; a value band is met at its edge
  const msgs = m.messages.map((msg) => {
    const [ca, cb] = [compOf.get(msg.from), compOf.get(msg.to)];
    const down = cb.y > ca.y;
    // a value band is met at its edge facing the other lifeline, a state line at the state's level
    const edge = (c, t, facingDown) => (c.l.form === 'value' ? level(c, '') + (facingDown ? BAND / 2 : -BAND / 2) : level(c, valueAt(c.l.id, t)));
    return { msg, p1: [x(msg.t1), edge(ca, msg.t1, down)], p2: [x(msg.t2), edge(cb, msg.t2, !down)] };
  });
  const placed = [];
  for (const { msg, p1, p2 } of msgs) {
    const dash = msg.style === 'reply' ? ' dashed' : '';
    body.push(`<path class="edge u-tmsg${dash}" data-from="${esc(msg.from)}" data-to="${esc(msg.to)}" d="M${r1(p1[0])} ${r1(p1[1])} L${r1(p2[0])} ${r1(p2[1])}"${markerEnd(gid, msg.style === 'call' ? 'filled' : 'open')}/>`);
    const w = Math.ceil(tw(msg.text, 'mono', design) + 8);
    const h = mono + 2;
    const at = [0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8];
    const segs = [...lines, ...msgs.filter((o) => o.msg !== msg).map((o) => [o.p1, o.p2])];
    const rects = [...geo.data.texts, ...placed, ...bands];
    const r =
      placeBeside([p1, p2], w, h, { rects, segs, gap: 3, at }) ??
      placeBeside([p1, p2], w, h, { rects, segs: lines, gap: 3, at }) ??
      placeBeside([p1, p2], w, h, { rects, gap: 3, at }) ??
      placeBeside([p1, p2], w, h, { rects: [...geo.data.texts, ...placed], gap: 3, at }) ??
      placeBeside([p1, p2], w, h, { gap: 3 });
    placed.push(r);
    plates.push(`<g class="u-elabel"><rect class="u-plate" x="${r1(r.x)}" y="${r1(r.y)}" width="${r1(r.w)}" height="${r1(r.h)}" rx="2"/>${text(geo, msg.text, r.x + r.w / 2, r.y + r.h / 2 + sizeOf('mono', design) * 0.35, 'mono', design, { anchor: 'middle', owner: fid })}</g>`);
  }
  body.push(...plates);

  geo.data.width = W;
  geo.data.height = H;
  const desc = `Timing diagram: ${m.lifelines.length} lifelines from ${S.t0} to ${S.end}${m.unit ? ` ${m.unit}` : ''}, ${m.messages.length} messages.`;
  return { svg: svgRoot({ gid, type: 'timing', width: W, height: H, title: m.title, desc, body: body.join('') }), geometry: geo.data };
}

export default { directive, rowShape, build, check, ids, render, twin };
