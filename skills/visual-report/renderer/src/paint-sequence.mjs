// Sequence diagram with fixed geometry: actor columns, dashed lifelines, top-down messages.
// Notation follows UML 2.5.1: messages §17.4.4 (call = solid line, filled head; async = solid line, open head;
// return = dashed line, open head), execution specifications §17.2.4 (activation bars) and combined fragments
// §17.6 (alt, opt, loop: a frame with the operator in a pentagon, guards in brackets, alt operands split by dashes).
import { esc } from './escape.mjs';
import { textWidth, PHONE_WIDTH } from './measure.mjs';

const r1 = (n) => Math.round(n * 10) / 10;
const STEP = 36;
const HEAD_H = 34;
// fragment rows: an opener carries the pentagon and the guard, else a dashed separator and its guard, end the bottom edge
const FRAG_H = 50;
const ELSE_H = 34;
const END_H = 20;
const BAR = 10; // activation bar width
const NEST = 5; // a nested activation sits this far right of the one it runs inside
const SELF_OUT = 30; // how far a self-message loops out from its bar
const UNREPLIED = 8; // a bar with nothing after it reaches this far below its call

const guardText = (it) => (it.type === 'else' ? `[${it.guard || 'else'}]` : it.guard ? `[${it.guard}]` : '');

export function sequenceTwin(s) {
  const label = Object.fromEntries(s.actors.map((a) => [a.id, a.label || a.id]));
  const open = [];
  // non-breaking spaces keep the indent in the HTML list and the Markdown twin
  const ind = (n) => '\u00a0'.repeat(3 * n);
  const out = [];
  for (const it of s.items) {
    if (it.type === 'frag') {
      out.push(`${ind(open.length)}${it.op}${it.guard ? ` [${it.guard}]` : ''}:`);
      open.push(it.op);
    } else if (it.type === 'else') out.push(`${ind(open.length - 1)}else ${guardText(it)}:`);
    else if (it.type === 'end') {
      if (open.length) out.push(`${ind(open.length - 1)}end ${open.pop()}`);
    } else if (it.type === 'phase') out.push(`— ${it.label} —`);
    else out.push(`${ind(open.length)}${label[it.from]} → ${label[it.to]}: ${it.label}${it.style && it.style !== 'call' ? ` (${it.style})` : ''}`);
  }
  return out;
}

/** The y of every item: a message's line, a phase's row bottom, a fragment row's top. */
function rows(items) {
  let top = HEAD_H + 24;
  const ys = items.map((it) => {
    if (it.type === 'msg' || it.type === 'phase') return (top += STEP);
    const y = top;
    top += it.type === 'frag' ? FRAG_H : it.type === 'else' ? ELSE_H : END_H;
    return y;
  });
  return { ys, bottom: top };
}

/**
 * Activation bars from calls and returns. A call starts a bar on the receiver; the return that answers it (the next
 * return from the receiver to the caller, innermost first) ends it. A bar opened while the lifeline is already active
 * nests one step right. A call with no return ends when the caller sends again (or the diagram ends), at the last
 * message the receiver sent or received meanwhile, else at the next message after the call. A self-call with no return
 * is a short nested bar on its own row. Async messages start no bar. Each operand of an alt starts from the
 * activations open when the alt began, so a bar answered in every operand ends at the last answer. An opt or loop
 * body may not run, so after its end the activations open when it began are open again; a bar the body opened and
 * left unanswered ends at the operand's last touch, else at the separator or bottom edge.
 * Returns the bars and, per message, the bar level at each end (-1 = the bare lifeline).
 */
function activations(items, ys) {
  const clone = (o) => Object.fromEntries(Object.entries(o).map(([a, st]) => [a, [...st]]));
  // walk the rows, restoring the per-lifeline stacks at each else (to the state the alt began with) and at the end
  // of an opt or loop; y is the separator or bottom edge (14px below the row top, as fragments() draws them)
  const walk = (state, onMsg) => {
    const snaps = [];
    let k = 0;
    items.forEach((it, i) => {
      if (it.type === 'frag') snaps.push({ op: it.op, s: clone(state.s) });
      else if (it.type === 'else' && snaps.length) state.restore(snaps.at(-1).s, ys[i] + 14);
      else if (it.type === 'end' && snaps.length) {
        const snap = snaps.pop();
        if (snap.op !== 'alt') state.restore(snap.s, ys[i] + 14);
      } else if (it.type === 'msg') onMsg(it, ys[i], k++);
    });
  };
  const answer = new Map(); // return index → index of the call it answers
  const answered = new Set();
  const p = { s: {}, restore: (snap) => (p.s = clone(snap)) };
  walk(p, (m, _y, k) => {
    if (m.style === 'call') (p.s[m.to] ??= []).push({ k, caller: m.from });
    else if (m.style === 'return') {
      const st = p.s[m.from] ?? [];
      const j = st.findLastIndex((e) => e.caller === m.to);
      if (j >= 0) {
        answer.set(k, st[j].k);
        answered.add(st[j].k);
        st.length = j;
      }
    }
  });
  const msgYs = items.flatMap((it, i) => (it.type === 'msg' ? [ys[i]] : []));
  const bars = [];
  const levels = [];
  const lapse = (b) => close(b, b.touch ?? msgYs[b.k + 1] ?? b.start + UNREPLIED);
  const st = {
    s: {},
    restore: (snap, y) => {
      // bars opened in the operand and still open end inside it; bars open when the fragment began reopen
      const keep = new Set(Object.values(snap).flat());
      for (const b of bars) if (b.end === undefined && !keep.has(b)) close(b, b.touch ?? y);
      for (const b of keep) if (b.end !== undefined) [b.prev, b.end] = [Math.max(b.prev ?? -Infinity, b.end), undefined];
      st.s = clone(snap);
    },
  };
  const stack = (a) => (st.s[a] ??= []);
  const top = (a) => stack(a).at(-1)?.level ?? -1;
  function close(b, y) {
    b.end = Math.max(y, b.prev ?? -Infinity);
    const s = stack(b.actor);
    if (s.includes(b)) s.splice(s.indexOf(b), 1);
  }
  walk(st, (m, y, k) => {
    for (const b of bars) if (b.end === undefined && !answered.has(b.k) && b.caller === m.from && b.actor !== m.from) lapse(b);
    for (const a of new Set([m.from, m.to])) for (const b of stack(a)) b.touch = y;
    const from = top(m.from);
    const call = answer.has(k) ? bars.find((b) => b.k === answer.get(k) && b.end === undefined) : null;
    if (m.style === 'call') {
      const b = { actor: m.to, caller: m.from, k, start: y, level: stack(m.to).length };
      bars.push(b);
      if (m.from === m.to && !answered.has(k)) b.end = y + UNREPLIED;
      else stack(m.to).push(b);
      levels.push([from, b.level]);
    } else if (call) {
      const s = stack(call.actor);
      for (const x of s.slice(s.indexOf(call) + 1).reverse()) lapse(x);
      close(call, y);
      levels.push([call.level, top(m.to)]);
    } else levels.push([from, top(m.to)]);
  });
  for (const b of bars) if (b.end === undefined) lapse(b);
  return { bars, levels };
}

/** Fragments from the flat rows: frame extents, operands, nesting, and the context of every message inside. */
function fragments(items, ys) {
  const frames = [];
  const open = [];
  const ctx = new Map(); // item → "loop [each candidate] › alt [ok]"
  items.forEach((it, i) => {
    if (it.type === 'frag') {
      const f = { it, top: ys[i] + 14, operands: [{ it, y: ys[i] }], actors: new Set(), msgs: [], inner: 0 };
      frames.push(f);
      open.push(f);
    } else if (it.type === 'else') open.at(-1)?.operands.push({ it, y: ys[i] });
    else if (it.type === 'end') {
      const f = open.pop();
      if (!f) return;
      f.bottom = ys[i] + 14;
      if (open.length) open.at(-1).inner = Math.max(open.at(-1).inner, f.inner + 1);
    } else if (it.type === 'msg' && open.length) {
      for (const f of open) {
        f.actors.add(it.from).add(it.to);
        f.msgs.push(it);
      }
      ctx.set(it, open.map((f) => `${f.it.op} ${guardText(f.operands.at(-1).it)}`.trim()).join(' › '));
    }
  });
  for (const f of open) f.bottom = (ys.at(-1) ?? f.top) + 14;
  return { frames, ctx };
}

export function paintSequence(s, design) {
  const fs = design.diagram['font-size'];
  const sid = s.id || 'seq';
  const idx = Object.fromEntries(s.actors.map((a, i) => [a.id, i]));
  const headW = s.actors.map((a) => Math.max(80, textWidth(a.label || a.id, fs) + 24));
  // gap between neighbouring columns: wide enough for both heads and the longest message spanning them
  const gaps = s.actors.slice(1).map((_, i) => {
    let need = (headW[i] + headW[i + 1]) / 2 + 24;
    for (const it of s.items) {
      if (it.type !== 'msg') continue;
      const [a, b] = [idx[it.from], idx[it.to]].sort((x, y) => x - y);
      if (a <= i && b >= i + 1) need = Math.max(need, (textWidth(it.label, fs - 1) + 48) / (b - a));
    }
    return need;
  });
  const left = 16 + Math.max(headW[0] / 2, 60);
  const xs = [left];
  for (const g of gaps) xs.push(xs.at(-1) + g);
  const { ys, bottom } = rows(s.items);
  const msgs = s.items.flatMap((m, i) => (m.type === 'msg' ? [{ m, y: ys[i] }] : []));
  const { bars, levels } = activations(s.items, ys);
  // a message leaves and enters at the edge of the bar it runs on, facing the other end
  const edge = (a, lvl, dir) => xs[idx[a]] + (lvl < 0 ? 0 : lvl * NEST + (dir * BAR) / 2);
  const geo = msgs.map(({ m, y }, k) => {
    const [lf, lt] = levels[k];
    if (m.from === m.to) {
      const x1 = edge(m.from, lf, 1);
      const x2 = edge(m.to, lt, 1);
      const out = Math.max(x1, x2) + SELF_OUT;
      return { m, y, self: true, x1, x2, out, right: out + 6 + textWidth(m.label, fs - 1) + 8 };
    }
    const dir = xs[idx[m.to]] > xs[idx[m.from]] ? 1 : -1;
    return { m, y, self: false, x1: edge(m.from, lf, dir), x2: edge(m.to, lt, -dir), dir };
  });
  const { frames, ctx } = fragments(s.items, ys);
  const rightOf = new Map(geo.filter((g) => g.self).map((g) => [g.m, g.right]));
  for (const f of frames) {
    const cols = f.actors.size ? [...f.actors].map((a) => xs[idx[a]]) : xs;
    const pad = 20 + 10 * f.inner;
    f.pw = textWidth(f.it.op, fs - 1) + 16;
    f.left = Math.min(...cols) - pad;
    const labels = Math.max(f.pw, ...f.operands.map((o) => textWidth(guardText(o.it), fs - 1) + 8));
    f.right = Math.max(Math.max(...cols) + pad, f.left + labels + 12, ...f.msgs.map((m) => (rightOf.get(m) ?? 0) + 4));
  }
  // nested frames are laid out inside-out, so an outer frame reaches past every inner one
  for (const f of [...frames].reverse()) {
    const inner = frames.filter((g) => g !== f && g.top > f.top && g.bottom < f.bottom);
    for (const g of inner) {
      f.left = Math.min(f.left, g.left - 10);
      f.right = Math.max(f.right, g.right + 10);
    }
  }
  const W = Math.ceil(Math.max(xs.at(-1) + headW.at(-1) / 2 + 16, ...geo.filter((g) => g.self).map((g) => g.right), ...frames.map((f) => f.right + 8)));
  const H = Math.ceil(bottom + 16);
  const out = [
    // role=group, not img: page.js makes actors and messages buttons, and an img hides its children from screen readers
    `<svg xmlns="http://www.w3.org/2000/svg" class="vr-seq${W > PHONE_WIDTH ? ' vr-x' : ''}" role="group" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-labelledby="${esc(sid)}-t ${esc(sid)}-d">`,
    `<title id="${esc(sid)}-t">${esc(s.title || sid)}</title><desc id="${esc(sid)}-d">${esc(
      sequenceTwin(s)
        .map((l) => l.trim())
        .join('; '),
    )}</desc>`,
    `<defs><marker id="${esc(sid)}-af" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path class="arrow" d="M0 0 L10 5 L0 10 Z"/></marker>` +
      `<marker id="${esc(sid)}-ao" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path class="arrow-open" d="M1 1 L9 5 L1 9"/></marker></defs>`,
  ];
  s.items.forEach((it, i) => {
    if (it.type !== 'phase') return;
    const y = ys[i];
    out.push(`<g class="phase"><rect x="8" y="${r1(y - STEP + 8)}" width="${W - 16}" height="${STEP - 10}" rx="4"/><text x="16" y="${r1(y - STEP / 2 + 7)}">${esc(it.label)}</text></g>`);
  });
  // frames under the lifelines, their labels over them (on a halo), so a lifeline never strikes through a guard
  const frameLabels = [];
  for (const f of frames) {
    const { left: l, right: r, top: t } = f;
    const seps = f.operands.slice(1).map((o) => `<path class="sep" d="M${r1(l)} ${r1(o.y + 14)} H${r1(r)}"/>`);
    out.push(`<g class="frag" data-op="${esc(f.it.op)}"><rect x="${r1(l)}" y="${r1(t)}" width="${r1(r - l)}" height="${r1(f.bottom - t)}"/>${seps.join('')}</g>`);
    // a canvas plate under each guard, so a lifeline or activation bar never shows through the text
    const guards = f.operands.map((o, j) => {
      const g = guardText(o.it);
      const y = j ? o.y + 30 : t + 32;
      return g
        ? `<rect class="guard-bg" x="${r1(l + 6)}" y="${r1(y - fs + 1)}" width="${r1(textWidth(g, fs - 1) + 4)}" height="${fs + 2}"/><text class="guard" x="${r1(l + 8)}" y="${r1(y)}">${esc(g)}</text>`
        : '';
    });
    frameLabels.push(
      `<g class="frag-label"><path class="op" d="M${r1(l)} ${r1(t)} H${r1(l + f.pw)} V${r1(t + 12)} L${r1(l + f.pw - 6)} ${r1(t + 18)} H${r1(l)} Z"/><text class="opname" x="${r1(l + 6)}" y="${r1(t + 13)}">${esc(f.it.op)}</text>${guards.join('')}</g>`,
    );
  }
  s.actors.forEach((a, i) => {
    const x = xs[i];
    // bars sit inside their actor, so selecting the actor highlights them with its lifeline
    const own = bars
      .filter((b) => b.actor === a.id)
      .sort((p, q) => p.level - q.level)
      .map((b) => `<rect class="bar" x="${r1(x - BAR / 2 + b.level * NEST)}" y="${r1(b.start - 2)}" width="${BAR}" height="${r1(b.end - b.start + 4)}"/>`);
    out.push(
      `<g class="actor" data-node="${esc(a.id)}" id="${esc(sid)}-${esc(a.id)}"><path class="lifeline" d="M${r1(x)} ${HEAD_H + 8} V${H - 8}"/>${own.join('')}<rect class="head" x="${r1(x - headW[i] / 2)}" y="8" width="${r1(headW[i])}" height="${HEAD_H}" rx="6"/><text x="${r1(x)}" y="${r1(8 + HEAD_H / 2 + fs * 0.35)}" text-anchor="middle">${esc(a.label || a.id)}</text></g>`,
    );
  });
  out.push(...frameLabels);
  geo.forEach((g, k) => {
    const { m, y } = g;
    const style = m.style || 'call';
    const cls = `msg ${style === 'return' ? 'dashed' : ''}`.trim();
    const marker = style === 'call' ? 'af' : 'ao';
    const d = g.self ? `M${r1(g.x1)} ${r1(y - 12)} H${r1(g.out)} V${r1(y + 4)} H${r1(g.x2 + 2)}` : `M${r1(g.x1)} ${r1(y)} H${r1(g.x2 - g.dir * 2)}`;
    const text = g.self
      ? `<text class="mlabel" x="${r1(g.out + 6)}" y="${r1(y - 2)}">${esc(m.label)}</text>`
      : `<text class="mlabel" x="${r1((g.x1 + g.x2) / 2)}" y="${r1(y - 6)}" text-anchor="middle">${esc(m.label)}</text>`;
    const inside = ctx.get(m);
    // the wide transparent .hit copy gives the thin line a 24px tap target
    out.push(
      `<g class="m" data-from="${esc(m.from)}" data-to="${esc(m.to)}" data-kind="${esc(style)}" data-n="${k + 1}"${inside ? ` data-in="${esc(inside)}"` : ''}><path class="hit" d="${d}"/><path class="${cls}" d="${d}" marker-end="url(#${esc(sid)}-${marker})"/>${text}</g>`,
    );
  });
  out.push('</svg>');
  return out.join('');
}
