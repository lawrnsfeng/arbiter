// Layered flow layout for activity-style diagrams (@activity, @overview): ranks along the flow, true swimlanes across
// it. ELK cannot pin a node to a lane column while keeping one rank order across lanes, so this is a small Sugiyama:
// cycle breaking, longest-path ranks (band constraints for 2-D partitions), dummy nodes for long and backward flows,
// barycentre ordering inside each lane, lane-bounded isotonic placement, then orthogonal routing through channel tracks.
//
// Coordinates are abstract: c runs across the flow (x when the flow goes down), r along it (y when down). The caller
// swaps axes for a left-to-right flow. Every node is { id, w, h } in those axes (w across, h along) and may carry:
//   lane, band       leaf lane index and band index (2-D partitions); bands are ranked in order
//   shape            'box' (default) | 'point' (initial, final, connector: one attach point) | 'diamond' | 'bar'
//   body             { c, half, r } the attach body when it is not the whole box (time event with its label beside)
//   ports            { id: { side: 'in'|'out', c, ext } } fixed attach points (pins, expansion nodes, region borders)
//   anchor           id of the node this one sits right beside (a note); not ranked by flows
//   boundary         'top' | 'bottom': a port on the enclosing border (rank first / last)
//   padBefore/After  room along the flow for text outside the node (pin names)
// Edges: { id, from, to, fromPort?, toPort?, label?: {w, h} }. Returns positions and polyline points per edge.

const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
// the shortest straight run into or out of a diamond's side vertex
const RUN = 28;

export function layoutFlow(g, o = {}) {
  const gap = o.gap ?? 28;
  const base = o.base ?? 40;
  const lanePad = o.lanePad ?? 18;
  const track = 10;
  const margin = 14;
  const lanes = g.lanes?.length ? g.lanes : [{ min: 0 }];
  const items = new Map();
  g.nodes.forEach((n, i) => items.set(n.id, { ...n, lane: n.lane ?? 0, band: n.band ?? 0, ports: n.ports || {}, key: i, dummy: false }));
  const nodes = [...items.values()];
  const free = nodes.filter((n) => !n.anchor);
  const edges = g.edges.filter((e) => e.from !== e.to && items.has(e.from) && items.has(e.to));

  // ---- cycle breaking: an edge into a node on the DFS stack, or up a band, is drawn as a loop back
  const outs = new Map(nodes.map((n) => [n.id, []]));
  for (const e of edges) outs.get(e.from).push(e);
  const back = new Set(edges.filter((e) => items.get(e.from).band > items.get(e.to).band));
  const state = new Map();
  const hasIn = new Set(edges.map((e) => e.to));
  const visit = (v) => {
    state.set(v, 1);
    for (const e of outs.get(v)) {
      if (back.has(e)) continue;
      const s = state.get(e.to);
      if (s === 1) back.add(e);
      else if (!s) visit(e.to);
    }
    state.set(v, 2);
  };
  for (const n of [...free.filter((x) => x.boundary === 'top'), ...free.filter((x) => !hasIn.has(x.id)), ...free]) if (!state.has(n.id)) visit(n.id);

  // ---- ranks: longest path, bands stacked in order, sources pulled down next to their first successor
  const fwd = edges.filter((e) => !back.has(e) && !items.get(e.from).anchor && !items.get(e.to).anchor);
  const preds = new Map(free.map((n) => [n.id, []]));
  const succs = new Map(free.map((n) => [n.id, []]));
  for (const e of fwd) {
    preds.get(e.to).push(e.from);
    succs.get(e.from).push(e.to);
  }
  const indeg = new Map(free.map((n) => [n.id, preds.get(n.id).length]));
  const topo = [];
  const queue = free.filter((n) => !indeg.get(n.id)).map((n) => n.id);
  while (queue.length) {
    const v = queue.shift();
    topo.push(v);
    for (const w of succs.get(v)) {
      indeg.set(w, indeg.get(w) - 1);
      if (!indeg.get(w)) queue.push(w);
    }
  }
  const hasTop = free.some((n) => n.boundary === 'top');
  const min = new Map(free.map((n) => [n.id, n.boundary === 'top' ? 0 : hasTop ? 1 : 0]));
  const rank = new Map();
  const assign = () => {
    for (const v of topo) rank.set(v, Math.max(min.get(v), ...preds.get(v).map((u) => rank.get(u) + 1)));
  };
  const bands = [...new Set(free.map((n) => n.band))].sort((a, b) => a - b);
  for (let it = 0; it < 40; it++) {
    assign();
    let changed = false;
    let top = -1;
    for (const b of bands) {
      const inB = free.filter((n) => n.band === b && !n.boundary);
      if (top >= 0)
        for (const n of inB)
          if (min.get(n.id) < top + 1) {
            min.set(n.id, top + 1);
            changed = true;
          }
      for (const n of inB) top = Math.max(top, rank.get(n.id));
    }
    if (!changed) break;
  }
  // a side chain that starts on its own (a time event and the action it triggers) sits just above where it joins
  // the main flow, not at the top: a node may move down when every predecessor is such a chain feeding only it
  const bandEnd = new Map();
  for (const n of free) if (!n.boundary && bands.length > 1) bandEnd.set(n.band, Math.max(bandEnd.get(n.band) ?? -1, rank.get(n.id)) );
  for (const [b, r] of bandEnd) bandEnd.set(b, r + 1);
  const chain = new Set();
  for (const v of topo) {
    if (items.get(v).boundary) continue;
    if (preds.get(v).every((u) => chain.has(u) && succs.get(u).length === 1)) chain.add(v);
  }
  for (const v of [...topo].reverse()) {
    const n = items.get(v);
    if (!chain.has(v) || n.boundary || !succs.get(v).length) continue;
    // never below the last rank its own band already holds
    const r = Math.min(bandEnd.get(n.band) ?? Infinity, ...succs.get(v).map((w) => rank.get(w))) - 1;
    if (r > rank.get(v)) rank.set(v, r);
  }
  const inner = free.filter((n) => !n.boundary);
  const last = Math.max(hasTop ? 0 : -1, ...inner.map((n) => rank.get(n.id)));
  for (const n of free) if (n.boundary === 'bottom') rank.set(n.id, last + 1);
  const used = [...new Set(free.map((n) => rank.get(n.id)))].sort((a, b) => a - b);
  const compact = new Map(used.map((r, i) => [r, i]));
  for (const n of free) n.rank = compact.get(rank.get(n.id));
  const root = (n) => (n.anchor ? root(items.get(n.anchor)) : n);
  for (const n of nodes) if (n.anchor) {
    n.rank = root(n).rank;
    n.lane = root(n).lane;
  }
  const K = used.length;
  const layers = Array.from({ length: K }, () => []);
  for (const n of nodes) layers[n.rank].push(n);

  // ---- dummies: long forward edges pass through one per rank; a loop back runs up beside its two ends
  let dn = 0;
  const mk = (rk, lane, anchor = null) => {
    const d = { id: `__d${dn++}`, w: 8, h: 0, lane, rank: rk, anchor, ports: {}, dummy: true, key: 0 };
    items.set(d.id, d);
    layers[rk].push(d);
    return d;
  };
  const hops = [];
  const chains = [];
  for (const e of edges) {
    const a = items.get(e.from);
    const b = items.get(e.to);
    if (!back.has(e)) {
      const ch = [a];
      for (let k = a.rank + 1; k < b.rank; k++) ch.push(Object.assign(mk(k, b.lane), { key: a.key + 0.5 }));
      ch.push(b);
      for (let i = 0; i + 1 < ch.length; i++) hops.push({ kind: 'v', a: ch[i], b: ch[i + 1], ka: i === 0 ? e.fromPort : null, kb: i === ch.length - 2 ? e.toPort : null, e });
      chains.push({ e, ch, back: false });
    } else {
      const ch = [b];
      for (let k = b.rank; k <= a.rank; k++) ch.push(mk(k, k === b.rank ? b.lane : a.lane, k === b.rank ? b.id : k === a.rank ? a.id : null));
      ch.push(a);
      hops.push({ kind: 'top', a: b, b: ch[1], ka: e.toPort, e });
      for (let i = 1; i + 2 < ch.length; i++) hops.push({ kind: 'v', a: ch[i], b: ch[i + 1], e });
      hops.push({ kind: 'bot', a: ch.at(-2), b: a, kb: e.fromPort, e });
      chains.push({ e, ch, back: true });
    }
  }
  const vh = hops.filter((h) => h.kind === 'v');
  const up = new Map();
  const down = new Map();
  for (const h of vh) {
    (down.get(h.a.id) ?? down.set(h.a.id, []).get(h.a.id)).push(h);
    (up.get(h.b.id) ?? up.set(h.b.id, []).get(h.b.id)).push(h);
  }

  // ---- order inside each rank: lanes left to right, barycentre inside a lane, anchored nodes right of their anchor
  const pos = new Map();
  const index = (L) => L.forEach((n, i) => pos.set(n.id, i));
  const arrange = (k, key) => {
    const L = layers[k];
    const anch = L.filter((n) => n.anchor).sort((a, b) => Number(b.dummy) - Number(a.dummy));
    const rest = L.filter((n) => !n.anchor).map((n) => [n, key(n)]).sort((a, b) => a[0].lane - b[0].lane || a[1] - b[1]).map((x) => x[0]);
    const out = [];
    const put = (n) => {
      out.push(n);
      for (const m of anch) if (m.anchor === n.id) put(m);
    };
    for (const n of rest) put(n);
    for (const m of anch) if (!out.includes(m)) out.push(m);
    layers[k] = out;
    index(out);
  };
  for (let k = 0; k < K; k++) arrange(k, (n) => n.key);
  // a fixed port counts as a fraction of a slot, so flows from a wide region's left port order left
  const at = (n, k) => pos.get(n.id) + (k && n.ports[k] ? (n.ports[k].c / n.w - 0.5) * 0.9 : 0);
  const crossings = () => {
    let c = 0;
    for (let k = 0; k + 1 < K; k++) {
      const hs = vh.filter((h) => h.a.rank === k).map((h) => [at(h.a, h.ka), at(h.b, h.kb)]);
      for (let i = 0; i < hs.length; i++) for (let j = i + 1; j < hs.length; j++) if ((hs[i][0] - hs[j][0]) * (hs[i][1] - hs[j][1]) < 0) c++;
    }
    return c;
  };
  let best = layers.map((L) => [...L]);
  let bestC = crossings();
  for (let it = 0; it < 8; it++) {
    const dn2 = it % 2 === 0;
    for (let s = 1; s < K; s++) {
      const k = dn2 ? s : K - 1 - s;
      const nb = dn2 ? up : down;
      arrange(k, (n) => {
        const l = nb.get(n.id) || [];
        return l.length ? l.reduce((sum, h) => sum + (dn2 ? at(h.a, h.ka) : at(h.b, h.kb)), 0) / l.length : pos.get(n.id);
      });
    }
    const c = crossings();
    if (c < bestC) {
      bestC = c;
      best = layers.map((L) => [...L]);
    }
  }
  for (let k = 0; k < K; k++) {
    layers[k] = best[k];
    index(layers[k]);
  }

  // ---- placement across the flow: lanes as wide as their busiest rank, nodes pulled toward their neighbours
  const sep = (a, b) => (a.w + b.w) / 2 + (a.dummy || b.dummy ? 12 : gap);
  const group = (k, l) => layers[k].filter((n) => n.lane === l);
  const span = (G) => (G.length ? G[0].w / 2 + G.at(-1).w / 2 + G.slice(1).reduce((s, n, i) => s + sep(G[i], n), 0) : 0);
  const laneW = lanes.map((l, i) => Math.max(l.min ?? 0, Math.max(0, ...layers.map((_, k) => span(group(k, i)))) + 2 * lanePad));
  const laneC = [];
  laneW.reduce((c, w, i) => ((laneC[i] = c), c + w), 0);
  const x = new Map();
  for (let k = 0; k < K; k++)
    for (let l = 0; l < lanes.length; l++) {
      const G = group(k, l);
      let c = laneC[l] + (laneW[l] - span(G)) / 2;
      G.forEach((n, i) => {
        if (i) c += sep(G[i - 1], n);
        else c += n.w / 2;
        x.set(n.id, c);
      });
    }
  const off = (n, k) => (k && n.ports[k] ? n.ports[k].c - n.w / 2 : n.body ? n.body.c - n.w / 2 : 0);
  const wt = (h) => (h.a.dummy && h.b.dummy ? 8 : h.a.dummy || h.b.dummy ? 3 : 1);
  const solve = (G, l) => {
    const n = G.length;
    if (!n) return;
    const des = [];
    const w = [];
    for (const m of G) {
      let s = 0;
      let ws = 0;
      if (m.anchor && !m.dummy) {
        const a = items.get(m.anchor);
        s = (x.get(a.id) + sep(a, m)) * 4;
        ws = 4;
      }
      for (const h of mode !== 'down' ? down.get(m.id) || [] : []) {
        s += wt(h) * (x.get(h.b.id) + off(h.b, h.kb) - off(m, h.ka));
        ws += wt(h);
      }
      for (const h of mode !== 'up' ? up.get(m.id) || [] : []) {
        s += wt(h) * (x.get(h.a.id) + off(h.a, h.ka) - off(m, h.kb));
        ws += wt(h);
      }
      des.push(ws ? s / ws : x.get(m.id));
      w.push(ws || 0.05);
    }
    const o2 = [0];
    for (let i = 1; i < n; i++) o2[i] = o2[i - 1] + sep(G[i - 1], G[i]);
    const blocks = [];
    for (let i = 0; i < n; i++) {
      blocks.push({ v: des[i] - o2[i], w: w[i], n: 1 });
      while (blocks.length > 1 && blocks.at(-2).v > blocks.at(-1).v) {
        const b2 = blocks.pop();
        const b1 = blocks.at(-1);
        b1.v = (b1.v * b1.w + b2.v * b2.w) / (b1.w + b2.w);
        b1.w += b2.w;
        b1.n += b2.n;
      }
    }
    const y = blocks.flatMap((b) => Array(b.n).fill(b.v));
    const lo = G.map((m, i) => laneC[l] + lanePad + m.w / 2 - o2[i]);
    const hi = G.map((m, i) => laneC[l] + laneW[l] - lanePad - m.w / 2 - o2[i]);
    for (let i = 1; i < n; i++) lo[i] = Math.max(lo[i], lo[i - 1]);
    for (let i = n - 2; i >= 0; i--) hi[i] = Math.min(hi[i], hi[i + 1]);
    G.forEach((m, i) => x.set(m.id, clamp(y[i], lo[i], hi[i]) + o2[i]));
  };
  let mode = 'down';
  for (const m of ['down', 'up', 'down', 'up', 'both', 'down', 'both']) {
    mode = m;
    const ks = [...Array(K).keys()];
    for (const k of m === 'up' ? ks.reverse() : ks) for (let l = 0; l < lanes.length; l++) solve(group(k, l), l);
  }

  // ---- fork and join bars stretch over the flows they split or gather, short of their neighbours
  for (const L of layers)
    L.forEach((n, i) => {
      if (n.shape !== 'bar') return;
      const ends = [...(up.get(n.id) || []).map((h) => x.get(h.a.id) + off(h.a, h.ka)), ...(down.get(n.id) || []).map((h) => x.get(h.b.id) + off(h.b, h.kb))];
      if (!ends.length) return;
      const lo = Math.max(i ? x.get(L[i - 1].id) + L[i - 1].w / 2 + 16 : -Infinity, laneC[n.lane] + 8);
      const hi = Math.min(i + 1 < L.length ? x.get(L[i + 1].id) - L[i + 1].w / 2 - 16 : Infinity, laneC[n.lane] + laneW[n.lane] - 8);
      const a = clamp(Math.min(x.get(n.id) - n.w / 2, Math.min(...ends) - 14), lo, x.get(n.id) - n.w / 2);
      const b = clamp(Math.max(x.get(n.id) + n.w / 2, Math.max(...ends) + 14), x.get(n.id) + n.w / 2, hi);
      n.w = b - a;
      x.set(n.id, (a + b) / 2);
    });

  // ---- ports: a flow drops straight down when its two ends overlap; a diamond branches from its side corner
  const cx = (n) => x.get(n.id) + off(n);
  const range = (n, k) => {
    if (k && n.ports[k]) {
      const p = x.get(n.id) - n.w / 2 + n.ports[k].c;
      return [p, p, true];
    }
    if (n.dummy || n.shape === 'point' || n.shape === 'diamond') return [cx(n), cx(n), true];
    const left = x.get(n.id) - n.w / 2;
    if (n.shape === 'bar') return [left + 3, left + n.w - 3, false];
    // the attach range stops short of the rounded corners (radius 12), no further: a flow nearly in line drops straight
    const inset = Math.min(10, n.w / 4);
    return [left + inset, left + n.w - inset, false];
  };
  const layerOf = (k) => layers[k].filter((m) => !m.dummy);
  const clear = (n, from, to) => {
    const [lo, hi] = [Math.min(from, to) - 6, Math.max(from, to) + 6];
    return !layerOf(n.rank).some((m) => m !== n && x.get(m.id) - m.w / 2 < hi && x.get(m.id) + m.w / 2 > lo);
  };
  const half = (n) => (n.body ? n.body.half : n.w / 2);
  // a loop leaves its decision and enters its merge at the right corner: keep that corner for it
  const sideUsed = new Set(hops.filter((h) => (h.kind === 'top' && !h.ka) || (h.kind === 'bot' && !h.kb)).map((h) => `${h.kind === 'top' ? h.a.id : h.b.id}1`));
  for (const h of vh) {
    const [a0, a1, af] = range(h.a, h.ka);
    const [b0, b1, bf] = range(h.b, h.kb);
    const lo = Math.max(a0, b0);
    const hi = Math.min(a1, b1);
    if (lo <= hi + 0.5) {
      const p = af ? a0 : bf ? b0 : clamp(a1 - a0 < b1 - b0 ? (a0 + a1) / 2 : (b0 + b1) / 2, lo, hi);
      h.pa = h.pb = p;
      continue;
    }
    // a near miss of a few px would draw a tiny jog: let the flow attach nearer the box corner and drop straight
    if (lo - hi < 8) {
      const loose = (n, k, r) => (r[2] || n.shape === 'bar' ? r : [x.get(n.id) - n.w / 2 + 5, x.get(n.id) + n.w / 2 - 5]);
      const [c0, c1] = loose(h.a, h.ka, [a0, a1, af]);
      const [d0, d1] = loose(h.b, h.kb, [b0, b1, bf]);
      if (Math.max(c0, d0) <= Math.min(c1, d1)) {
        h.pa = h.pb = af ? a0 : bf ? b0 : (Math.max(c0, d0) + Math.min(c1, d1)) / 2;
        continue;
      }
    }
    h.pa = clamp((b0 + b1) / 2, a0, a1);
    h.pb = clamp(h.pa, b0, b1);
    if (h.a.shape === 'diamond' && !h.ka) {
      const s = Math.sign(h.pb - cx(h.a));
      const v = cx(h.a) + s * half(h.a);
      if (Math.abs(h.pb - cx(h.a)) > half(h.a) + 2 && !sideUsed.has(`${h.a.id}${s}`) && clear(h.a, v, h.pb)) {
        sideUsed.add(`${h.a.id}${s}`);
        h.side = 'out';
        h.vx = v;
        // a run long enough that the rounded corner never turns into a slanted stub at the vertex
        h.pb = clamp(s > 0 ? Math.max(h.pb, v + RUN) : Math.min(h.pb, v - RUN), b0, b1);
        continue;
      }
    }
    if (h.b.shape === 'diamond' && !h.kb) {
      h.pa = clamp(cx(h.b), a0, a1);
      const s = Math.sign(h.pa - cx(h.b));
      const v = cx(h.b) + s * half(h.b);
      if (Math.abs(h.pa - cx(h.b)) > half(h.b) + 2 && !sideUsed.has(`${h.b.id}${s}`) && clear(h.b, v, h.pa)) {
        sideUsed.add(`${h.b.id}${s}`);
        h.side = 'in';
        h.vx = v;
        h.pa = clamp(s > 0 ? Math.max(h.pa, v + RUN) : Math.min(h.pa, v - RUN), a0, a1);
        continue;
      }
      h.pb = cx(h.b);
    }
  }
  // two flows never share a diamond's top or bottom vertex: a second one moves to a free side corner when its other
  // end reaches past that corner (a fork bar or a wide box), the one reaching furthest that way first
  for (const d of nodes.filter((n) => n.shape === 'diamond')) {
    for (const [end, other, key, port, side] of [['a', 'b', 'pb', 'kb', 'out'], ['b', 'a', 'pa', 'ka', 'in']]) {
      const shared = vh.filter((h) => h[end] === d && !h.side && !(end === 'a' ? h.ka : h.kb));
      if (shared.length < 2) continue;
      for (const s of [1, -1]) {
        if (sideUsed.has(`${d.id}${s}`) || shared.filter((h) => !h.side).length < 2) continue;
        const v = cx(d) + s * half(d);
        const want = s * RUN + v;
        const fit = shared
          .filter((h) => !h.side)
          .map((h) => [h, range(h[other], h[port])])
          .filter(([, [lo, hi]]) => (s > 0 ? hi >= want : lo <= want) && clear(d, v, want))
          .sort((p, q) => s * ((q[1][0] + q[1][1]) - (p[1][0] + p[1][1])))[0];
        if (!fit) continue;
        const [h, [lo, hi]] = fit;
        sideUsed.add(`${d.id}${s}`);
        h.side = side;
        h.vx = v;
        h[key] = clamp(s > 0 ? Math.max(h[key], want) : Math.min(h[key], want), lo, hi);
      }
    }
  }
  // two flows on one side of a box or bar never share a point
  const spread = (list, end, keyOf) => {
    const by = new Map();
    for (const h of list) {
      const n = h[end];
      if (n.dummy || n.shape === 'point' || n.shape === 'diamond' || (end === 'a' ? h.ka : h.kb) || (h.side === 'out' && end === 'a') || (h.side === 'in' && end === 'b')) continue;
      (by.get(n.id) ?? by.set(n.id, []).get(n.id)).push(h);
    }
    for (const [id, hs] of by) {
      if (hs.length < 2) continue;
      const [lo, hi] = range(items.get(id));
      hs.sort((p, q) => p[keyOf] - q[keyOf] || x.get((end === 'a' ? p.b : p.a).id) - x.get((end === 'a' ? q.b : q.a).id));
      const step = Math.min(18, (hi - lo) / (hs.length - 1));
      const v = hs.map((h) => h[keyOf]);
      for (let i = 1; i < v.length; i++) v[i] = Math.max(v[i], v[i - 1] + step);
      v[v.length - 1] = Math.min(v.at(-1), hi);
      for (let i = v.length - 2; i >= 0; i--) v[i] = Math.min(v[i], v[i + 1] - step);
      hs.forEach((h, i) => (h[keyOf] = clamp(v[i], lo, hi)));
    }
  };
  spread(vh, 'a', 'pa');
  spread(vh, 'b', 'pb');

  // ---- channels: every bent flow gets its own track in the gap below its upper rank
  const H = layers.map((L) => Math.max(0, ...L.map((n) => n.h)));
  const segs = new Map();
  const seg = (k, h, x1, x2) => {
    const s = { h, a: Math.min(x1, x2), b: Math.max(x1, x2) };
    (segs.get(k) ?? segs.set(k, []).get(k)).push(s);
    return s;
  };
  for (const h of vh) if (!h.side && Math.abs(h.pa - h.pb) > 0.5) h.seg = seg(h.a.rank, h, h.pa, h.pb);
  for (const h of hops) {
    if (h.kind === 'top' && h.ka) h.seg = seg(h.a.rank - 1, h, range(h.a, h.ka)[0], x.get(h.b.id));
    if (h.kind === 'bot' && h.kb) h.seg = seg(h.b.rank, h, x.get(h.a.id), range(h.b, h.kb)[0]);
  }
  const tracks = new Map();
  for (const [k, list] of segs) {
    list.sort((p, q) => p.a - q.a);
    const ends = [];
    for (const s of list) {
      let t = ends.findIndex((e) => e < s.a - 8);
      if (t < 0) t = ends.push(0) - 1;
      ends[t] = s.b;
      s.t = t;
    }
    tracks.set(k, ends.length);
  }
  // label room near each flow's source: guards sit just below their decision
  const lab = new Map();
  for (const c of chains) {
    if (!c.e.label) continue;
    const k = c.back ? Math.max(-1, c.ch.at(-1).rank - 1) : c.ch[0].rank;
    lab.set(k, Math.max(lab.get(k) ?? 0, c.e.label.h));
  }
  const padA = (k) => (k >= 0 && k < K ? Math.max(0, ...layers[k].map((n) => (n.padAfter ?? 0) - (H[k] - n.h) / 2)) : 0);
  const padB = (k) => (k >= 0 && k < K ? Math.max(0, ...layers[k].map((n) => (n.padBefore ?? 0) - (H[k] - n.h) / 2)) : 0);
  const gapOf = (k) => {
    const T = tracks.get(k) ?? 0;
    const pa = padA(k);
    const pb = padB(k + 1);
    const L = lab.get(k) ?? 0;
    const need = pa + pb + (L ? L + 12 : 0) + (T ? 2 * margin + (T - 1) * track : 0);
    if (k < 0 || k >= K - 1) return need + (o.edgePad ?? 0);
    return Math.max(base, need + 12);
  };
  const R = [];
  let r = gapOf(-1);
  const head = o.header;
  let headerR = null;
  for (let k = 0; k < K; k++) {
    if (head && head.before === k) {
      headerR = r;
      r += head.size;
    }
    R[k] = r;
    r += H[k] + gapOf(k);
  }
  const height = r;
  const chanEnd = (k) => (k + 1 < K ? R[k + 1] : height);
  const trackY = (k, t) => {
    const T = tracks.get(k);
    return chanEnd(k) - padB(k + 1) - margin - (T - 1 - t) * track;
  };
  for (const [k, list] of segs) for (const s of list) s.y = trackY(k, s.t);

  // ---- points
  const rc = (n) => R[n.rank] + H[n.rank] / 2;
  const bodyR = (n) => (n.body?.r ?? n.h / 2);
  const face = (n, k, dir) => {
    if (n.dummy) return dir > 0 ? R[n.rank] + H[n.rank] : R[n.rank];
    const ext = k && n.ports[k] ? n.ports[k].ext ?? 0 : 0;
    return rc(n) + dir * (bodyR(n) + ext);
  };
  const right = (n) => x.get(n.id) - n.w / 2 + (n.body ? n.body.c + n.body.half : n.w);
  const hopPts = (h) => {
    if (h.kind === 'top') {
      const dx = x.get(h.b.id);
      if (h.ka) {
        const p = range(h.a, h.ka)[0];
        return [[p, face(h.a, h.ka, -1)], [p, h.seg.y], [dx, h.seg.y], [dx, R[h.b.rank] + H[h.b.rank]]];
      }
      return [[right(h.a), rc(h.a)], [dx, rc(h.a)], [dx, R[h.b.rank] + H[h.b.rank]]];
    }
    if (h.kind === 'bot') {
      const dx = x.get(h.a.id);
      if (h.kb) {
        const p = range(h.b, h.kb)[0];
        return [[dx, R[h.a.rank]], [dx, h.seg.y], [p, h.seg.y], [p, face(h.b, h.kb, 1)]];
      }
      return [[dx, R[h.a.rank]], [dx, rc(h.b)], [right(h.b), rc(h.b)]];
    }
    const ya = face(h.a, h.ka, 1);
    const yb = face(h.b, h.kb, -1);
    if (h.side === 'out') return [[h.vx, rc(h.a)], [h.pb, rc(h.a)], [h.pb, yb]];
    if (h.side === 'in') return [[h.pa, ya], [h.pa, rc(h.b)], [h.vx, rc(h.b)]];
    if (h.seg) return [[h.pa, ya], [h.pa, h.seg.y], [h.pb, h.seg.y], [h.pb, yb]];
    return [[h.pa, ya], [h.pb, yb]];
  };
  const edgesOut = {};
  for (const c of chains) {
    const hs = hops.filter((h) => h.e === c.e);
    let pts = hs.flatMap(hopPts);
    if (c.back) pts = pts.reverse();
    edgesOut[c.e.id] = { points: tidy(pts), back: c.back, e: c.e };
  }
  const nodesOut = {};
  for (const n of nodes) nodesOut[n.id] = { c: x.get(n.id) - n.w / 2, r: rc(n) - n.h / 2, w: n.w, h: n.h, rank: n.rank };
  unjog(edgesOut, nodes.filter((n) => !n.dummy).map((n) => ({ id: n.id, ...nodesOut[n.id], shape: n.shape })));
  for (const v of Object.values(edgesOut)) delete v.e;
  // band breaks: the middle of the channel where the band changes
  const breaks = [];
  for (let k = 0; k + 1 < K; k++) {
    const b1 = layers[k].filter((n) => !n.dummy && !n.boundary).map((n) => n.band);
    const b2 = layers[k + 1].filter((n) => !n.dummy && !n.boundary).map((n) => n.band);
    if (b1.length && b2.length && Math.max(...b1) < Math.min(...b2)) breaks.push({ r: (R[k] + H[k] + R[k + 1]) / 2, band: Math.min(...b2) });
  }
  const bandSpan = new Map();
  for (const n of free)
    if (!n.boundary) {
      const s = bandSpan.get(n.band) ?? { k0: Infinity, k1: -Infinity };
      s.k0 = Math.min(s.k0, n.rank);
      s.k1 = Math.max(s.k1, n.rank);
      bandSpan.set(n.band, s);
    }
  return {
    width: laneW.reduce((a, b) => a + b, 0),
    height,
    headerR,
    nodes: nodesOut,
    lanes: laneW.map((w, i) => ({ c: laneC[i], w })),
    ranks: R.map((r0, k) => ({ r: r0, h: H[k] })),
    breaks,
    bands: [...bandSpan].map(([b, s]) => ({ band: b, r0: R[s.k0], r1: R[s.k1] + H[s.k1] })),
    hasTop: free.some((n) => n.boundary === 'top'),
    hasBottom: free.some((n) => n.boundary === 'bottom'),
    edges: edgesOut,
  };
}

/** Drop repeated and collinear points. */
export function tidy(pts) {
  const out = [];
  for (const p of pts) {
    const q = out.at(-1);
    if (q && Math.abs(q[0] - p[0]) < 0.01 && Math.abs(q[1] - p[1]) < 0.01) continue;
    out.push(p);
  }
  for (let i = out.length - 2; i > 0; i--) {
    const [a, b, c] = [out[i - 1], out[i], out[i + 1]];
    if ((Math.abs(a[0] - b[0]) < 0.01 && Math.abs(b[0] - c[0]) < 0.01) || (Math.abs(a[1] - b[1]) < 0.01 && Math.abs(b[1] - c[1]) < 0.01)) out.splice(i, 1);
  }
  return out;
}

/**
 * Remove short jogs: a horizontal step under 16px between two vertical runs is drawn as one straight run when one of
 * the runs can move sideways without touching a node, another flow's run, or leaving the face its end attaches to.
 */
function unjog(edges, boxes) {
  const near = (b, p, pad) => p[0] >= b.c - pad && p[0] <= b.c + b.w + pad && p[1] >= b.r - pad && p[1] <= b.r + b.h + pad;
  const endBox = (p) => boxes.filter((b) => near(b, p, 8)).sort((a, b) => a.w * a.h - b.w * b.h)[0];
  const accepts = (p, fixed, c) => {
    if (fixed) return false;
    const b = endBox(p);
    if (!b) return true;
    if (b.shape === 'point' || b.shape === 'diamond') return false;
    const inset = b.shape === 'bar' ? 3 : 6;
    return c >= b.c + inset && c <= b.c + b.w - inset;
  };
  const vertical = (a, b) => Math.abs(a[0] - b[0]) < 0.01;
  const runs = (skip) =>
    Object.values(edges)
      .filter((v) => v !== skip)
      .flatMap((v) => v.points.slice(1).map((q, i) => [v.points[i], q]))
      .filter(([a, b]) => vertical(a, b));
  const free = (c, r0, r1, skip, ends) => {
    const [lo, hi] = [Math.min(r0, r1), Math.max(r0, r1)];
    if (boxes.some((b) => !ends.includes(b) && c > b.c + 1 && c < b.c + b.w - 1 && hi > b.r + 1 && lo < b.r + b.h - 1)) return false;
    return !runs(skip).some(([a, b]) => Math.abs(a[0] - c) < 5 && Math.min(a[1], b[1]) < hi && Math.max(a[1], b[1]) > lo);
  };
  for (const v of Object.values(edges)) {
    for (let again = true; again; ) {
      again = false;
    const p = v.points;
    const ends = [endBox(p[0]), endBox(p.at(-1))].filter(Boolean);
    const fixedStart = !!v.e.fromPort;
    const fixedEnd = !!v.e.toPort;
    for (let i = 1; i + 2 < p.length; i++) {
      if (vertical(p[i], p[i + 1]) || Math.abs(p[i][0] - p[i + 1][0]) >= 16 || !vertical(p[i - 1], p[i]) || !vertical(p[i + 1], p[i + 2])) continue;
      const last = i + 2 === p.length - 1;
      const first = i - 1 === 0;
      // move the later run onto the earlier one's line, else the earlier onto the later's
      if ((!last || accepts(p[i + 2], fixedEnd, p[i][0])) && free(p[i][0], p[i + 1][1], p[i + 2][1], v, ends)) {
        p[i + 1][0] = p[i + 2][0] = p[i][0];
      } else if ((!first || accepts(p[i - 1], fixedStart, p[i + 1][0])) && free(p[i + 1][0], p[i - 1][1], p[i][1], v, ends)) {
        p[i - 1][0] = p[i][0] = p[i + 1][0];
      } else continue;
      v.points = tidy(p);
      again = true;
      break;
    }
    }
  }
}
