// @states model: rows -> elements, behaviours, transitions and notes; and the authoring checks the generic row-shape
// validator cannot see (UML 2.5.1 ch. 14 well-formedness rules that matter on a diagram).
import { ID } from './common.mjs';

/** Element keywords: a state (simple, composite or `name : Machine` submachine), a region, or a pseudostate. */
export const KINDS = ['state', 'region', 'initial', 'final', 'terminate', 'choice', 'junction', 'history', 'deep-history', 'fork', 'join', 'entry-point', 'exit-point'];
export const POINTS = new Set(['entry-point', 'exit-point']);
const WORD = { state: 'state', region: 'region', initial: 'initial pseudostate', final: 'final state', terminate: 'terminate pseudostate', choice: 'choice', junction: 'junction', history: 'shallow history', 'deep-history': 'deep history', fork: 'fork', join: 'join', 'entry-point': 'entry point', 'exit-point': 'exit point', note: 'note' };

const ELEMENT = new RegExp(`^(${KINDS.join('|')})\\s+(\\S+)$`);
const ARROW = /\s*-->\s*/;

/** The shape name of one row. */
export function rowShape(cells) {
  const c0 = cells[0] ?? '';
  if (ARROW.test(c0)) return 'transition';
  if (/^note\s+\S+$/.test(c0)) return 'note';
  if (ELEMENT.test(c0)) return 'element';
  if (/^[a-z][a-z0-9-]*$/.test(c0) && cells.length >= 2) return 'behavior';
  return null;
}

/** A submachine state is a state whose label reads `name : Machine` (UML 2.5.1 §14.2.4.4). */
export const submachineOf = (label) => {
  const i = (label || '').indexOf(' : ');
  return i > 0 ? { name: label.slice(0, i).trim(), machine: label.slice(i + 3).trim() } : null;
};

export function build(rows, args) {
  const m = { id: args.id, title: args.title, direction: args.direction, machine: args.machine, protocol: args.protocol === 'yes', elements: [], behaviors: [], transitions: [], notes: [] };
  for (const r of rows) {
    const c = r.cells;
    if (r.shape === 'transition') {
      const [from, to] = c[0].split(ARROW).map((x) => x.trim());
      m.transitions.push({ from, to, label: c[1] || '', line: r.line });
    } else if (r.shape === 'note') m.notes.push({ kind: 'note', id: c[0].replace(/^note\s+/, '').trim(), text: c[1] || '', on: c[2] || undefined, line: r.line });
    else if (r.shape === 'element') {
      const [, kind, id] = ELEMENT.exec(c[0]);
      m.elements.push({ kind, id, label: c[1] || '', parent: c[2] || undefined, line: r.line });
    } else if (r.shape === 'behavior') m.behaviors.push({ state: c[0], text: c[1] || '', line: r.line });
  }
  return m;
}

export const ids = (m) => [...m.elements.map((e) => e.id), ...m.notes.map((n) => n.id)];

/** The name a reader knows an element by. */
export function nameOf(e) {
  if (!e) return '?';
  if (e.kind === 'state') return e.label || e.id;
  if (e.kind === 'note') return `note ${e.id}`;
  return `${WORD[e.kind]} ${e.label || e.id}`;
}

/** The trigger part of a transition label: what comes before the first [ or /. */
const triggerOf = (label) => label.split(/[[/]/)[0].trim();

export function check(m, { design }) {
  const B = design.budgets;
  const out = [];
  const E = (line, message, fix) => out.push({ line, severity: 'error', message, fix });
  const W = (line, message, fix) => out.push({ line, severity: 'warning', message, fix });
  const by = new Map();
  for (const e of [...m.elements, ...m.notes]) {
    if (!ID.pattern.test(e.id)) E(e.line, `id "${e.id}" is not valid`, `write ${ID.hint}`);
    if (by.has(e.id)) E(e.line, `duplicate id "${e.id}"`, 'give each element its own id');
    else by.set(e.id, e);
  }
  if (m.protocol && !m.machine) E(undefined, 'protocol=yes needs the machine name', 'add machine="<Name>": the frame carries {protocol}');
  const kids = new Map();
  for (const e of m.elements) if (e.parent) kids.set(e.parent, [...(kids.get(e.parent) || []), e]);
  const regionsOf = (id) => (kids.get(id) || []).filter((k) => k.kind === 'region');
  const isSub = (e) => e.kind === 'state' && !!submachineOf(e.label);

  // nesting
  for (const e of m.elements) {
    const point = POINTS.has(e.kind);
    if (!e.parent) {
      if (e.kind === 'region') E(e.line, `region "${e.id}" names no state`, 'write the composite state id in the third cell');
      else if (point && !m.machine) E(e.line, `${WORD[e.kind]} "${e.id}" sits on no border`, 'write the composite or submachine state in the third cell, or add machine= so it sits on the frame');
      else if (e.kind === 'history' || e.kind === 'deep-history') E(e.line, `${WORD[e.kind]} "${e.id}" is not inside a composite state`, 'write the composite state (or region) in the third cell');
      continue;
    }
    const p = by.get(e.parent);
    if (!p) {
      E(e.line, `"${e.id}" is in unknown "${e.parent}"`, `add "| state ${e.parent} | Name |" or fix the id`);
      continue;
    }
    if (e.kind === 'region') {
      if (p.kind !== 'state' || isSub(p)) E(e.line, `region "${e.id}" is in ${nameOf(p)}`, 'a region belongs to a composite state');
    } else if (point) {
      if (p.kind !== 'state') E(e.line, `${WORD[e.kind]} "${e.id}" is on ${nameOf(p)}`, 'put it on a composite or submachine state');
    } else if (p.kind !== 'state' && p.kind !== 'region') E(e.line, `"${e.id}" is inside ${nameOf(p)}`, 'only a state or a region holds states and pseudostates');
    else if (isSub(p)) E(e.line, `"${e.id}" is inside submachine state "${p.id}"`, 'a submachine state shows no substates; draw the submachine in its own diagram');
    else if (p.kind === 'state' && regionsOf(p.id).length) E(e.line, `"${e.id}" is directly in "${p.id}", which has regions`, `put it in one of: ${regionsOf(p.id).map((r) => r.id).join(', ')}`);
  }
  const chain = (id) => {
    const seen = [];
    for (let x = by.get(id); x && !seen.includes(x.id); x = by.get(x.parent)) seen.push(x.id);
    return seen;
  };
  for (const e of m.elements) {
    const c = chain(e.id);
    if (by.get(c.at(-1))?.parent && by.has(by.get(c.at(-1)).parent)) E(e.line, `"${e.id}" is nested inside itself`, 'break the cycle of third cells');
  }
  const initials = new Map();
  for (const e of m.elements.filter((x) => x.kind === 'initial')) {
    const k = e.parent || '';
    if (initials.has(k)) E(e.line, `second initial pseudostate in ${k ? `"${k}"` : 'the top level'}`, 'a region has one initial pseudostate');
    initials.set(k, e);
  }
  for (const [id, rs] of new Map([...kids].map(([id]) => [id, regionsOf(id)])))
    for (const r of rs) if (!(kids.get(r.id) || []).length) W(r.line, `region "${r.id}" of "${id}" is empty`, 'add its states, or drop the region');

  // behaviours: entry / exit / do, internal transitions, deferred events
  for (const b of m.behaviors) {
    const s = by.get(b.state);
    if (!s) E(b.line, `behaviour for unknown state "${b.state}"`, `add "| state ${b.state} | Name |" or fix the id`);
    else if (s.kind !== 'state') E(b.line, `${nameOf(s)} has no behaviours`, 'only states have entry, exit, do and internal transitions');
    if (m.protocol) E(b.line, 'a protocol state machine has no entry, exit or do behaviours', 'drop the row, or drop protocol=yes');
    const t = /^([^/]*\S)\s*\/\s*(\S.*)$/.exec(b.text);
    if (!t) E(b.line, `"${b.text}" is not "label / behaviour"`, 'write entry / <action>, exit / <action>, do / <activity>, <event> [guard] / <effect> or <event> / defer');
    else if (/^\[/.test(t[1])) E(b.line, `internal transition "${b.text}" has no trigger`, 'write the event before the guard: <event> [guard] / <effect>');
    else if (/^(entry|exit|do)\b/.test(t[1]) && !/^(entry|exit|do)$/.test(t[1])) E(b.line, `"${t[1]}" uses a reserved word`, 'entry, exit and do take no trigger or guard; write entry / <action>');
    if (b.text.length > B['label-chars'] + 8) W(b.line, `behaviour over ${B['label-chars'] + 8} characters`, 'shorten it; name the action, not its steps');
  }

  // transitions
  const ins = new Map();
  const outs = new Map();
  const push = (map, k, t) => map.set(k, [...(map.get(k) || []), t]);
  for (const t of m.transitions) {
    let ok = true;
    for (const end of [t.from, t.to]) {
      const x = by.get(end);
      if (!x) {
        E(t.line, `transition refers to unknown "${end}"`, `add "| state ${end} | Name |" or fix the id`);
        ok = false;
      } else if (x.kind === 'note' || x.kind === 'region') {
        E(t.line, `a transition cannot ${end === t.from ? 'leave' : 'enter'} ${nameOf(x)}`, x.kind === 'region' ? 'target a state inside the region, or the composite state' : 'attach a note with its third cell');
        ok = false;
      }
    }
    if (t.label.length > B['label-chars']) W(t.line, `transition label over ${B['label-chars']} characters`, 'shorten it; move detail into a note or the text');
    if ((t.label.match(/\[/g) || []).length !== (t.label.match(/\]/g) || []).length) E(t.line, `unbalanced [ ] in "${t.label}"`, 'write the guard as [condition]');
    if (m.protocol && /\/\s*[^\s[]/.test(t.label)) E(t.line, `protocol transition "${t.label}" has an effect`, 'a protocol transition reads [precondition] event / [postcondition]');
    if (!ok) continue;
    push(outs, t.from, t);
    push(ins, t.to, t);
    // UML 2.5.1 Transition constraints: a transition never joins two orthogonal regions of one state directly
    const a = chain(t.from);
    const b = chain(t.to);
    const lca = a.find((x) => b.includes(x));
    if (lca && regionsOf(lca).length) {
      const ra = a[a.indexOf(lca) - 1];
      const rb = b[b.indexOf(lca) - 1];
      if (ra && rb && ra !== rb && by.get(ra).kind === 'region' && by.get(rb).kind === 'region')
        E(t.line, `transition crosses from region "${ra}" to region "${rb}" of "${lca}"`, 'orthogonal regions run side by side; use a fork or join outside the state, or send an event');
    }
  }
  for (const e of m.elements) {
    const i = ins.get(e.id) || [];
    const o = outs.get(e.id) || [];
    const at = e.line;
    const w = WORD[e.kind];
    if (e.kind === 'initial') {
      if (i.length) E(i[0].line, `a transition enters the initial pseudostate "${e.id}"`, 'target the first state instead');
      if (o.length !== 1) (o.length ? E : W)(at, `initial pseudostate "${e.id}" has ${o.length} outgoing transitions`, 'give it exactly one, to the default state');
      for (const t of o) if (t.label && !/^\//.test(t.label)) E(t.line, `the transition from initial "${e.id}" has a trigger or guard`, 'an initial transition carries at most an effect: / action');
    } else if (e.kind === 'final' || e.kind === 'terminate') {
      if (o.length) E(o[0].line, `a transition leaves ${w} "${e.id}"`, 'nothing follows a final state or terminate; drop the transition');
    } else if (e.kind === 'choice') {
      if (!i.length) W(at, `choice "${e.id}" has no incoming transition`, 'add the transition that reaches the decision');
      if (o.length < 2) W(at, `choice "${e.id}" has ${o.length} outgoing transition${o.length === 1 ? '' : 's'}`, 'a choice picks between two or more guarded paths');
      for (const t of o) if (!/\[[^\]]+\]/.test(t.label)) E(t.line, `the branch from choice "${e.id}" has no guard`, 'write [condition] or [else]');
      if (o.filter((t) => /\[\s*else\s*\]/.test(t.label)).length > 1) E(at, `choice "${e.id}" has two [else] branches`, 'keep one [else]');
    } else if (e.kind === 'junction') {
      if (!i.length || !o.length) E(at, `junction "${e.id}" needs incoming and outgoing transitions`, 'a junction chains transitions; connect both sides');
    } else if (e.kind === 'fork') {
      if (i.length !== 1) E(at, `fork "${e.id}" has ${i.length} incoming transitions`, 'a fork has exactly one incoming transition');
      if (o.length < 2) E(at, `fork "${e.id}" has ${o.length} outgoing transition${o.length === 1 ? '' : 's'}`, 'a fork splits into two or more regions');
      for (const t of o) if (t.label) E(t.line, `the transition from fork "${e.id}" has a label`, 'transitions out of a fork carry no trigger or guard');
    } else if (e.kind === 'join') {
      if (i.length < 2) E(at, `join "${e.id}" has ${i.length} incoming transition${i.length === 1 ? '' : 's'}`, 'a join merges two or more regions');
      if (o.length !== 1) E(at, `join "${e.id}" has ${o.length} outgoing transitions`, 'a join has exactly one outgoing transition');
      for (const t of i) if (triggerOf(t.label) || /\[/.test(t.label)) E(t.line, `the transition into join "${e.id}" has a trigger or guard`, 'transitions into a join carry no trigger or guard');
    } else if (e.kind === 'history' || e.kind === 'deep-history') {
      if (o.length > 1) E(at, `${w} "${e.id}" has ${o.length} default transitions`, 'a history pseudostate has at most one default transition');
    } else if (POINTS.has(e.kind)) {
      if (!i.length && !o.length) W(at, `${w} "${e.id}" has no transitions`, 'connect it: a transition through the point, or drop the point');
    }
  }
  for (const n of m.notes) if (n.on && !by.has(n.on)) E(n.line, `note on unknown "${n.on}"`, 'fix the id in the third cell');

  const nodes = m.elements.filter((e) => e.kind !== 'region').length + m.notes.length;
  const edges = m.transitions.length;
  if (nodes > B['hard-nodes'] || edges > B['hard-edges']) E(undefined, `${nodes} elements / ${edges} transitions is over the hard budget (${B['hard-nodes']} / ${B['hard-edges']})`, 'split the machine: draw a composite as a submachine state and give it its own diagram');
  else if (nodes > B['soft-nodes'] || edges > B['soft-edges']) W(undefined, `${nodes} elements / ${edges} transitions is over the soft budget (${B['soft-nodes']} / ${B['soft-edges']})`, 'consider a submachine state for one composite');
  return out;
}

/** Text version: one fact per line. */
export function twin(m) {
  const by = new Map([...m.elements, ...m.notes].map((e) => [e.id, e]));
  const lines = [];
  if (m.machine) lines.push(`${m.protocol ? 'Protocol state machine' : 'State machine'} ${m.machine}`);
  for (const e of m.elements) {
    const sub = e.kind === 'state' && submachineOf(e.label);
    const head = sub ? `Submachine state ${sub.name}, running ${sub.machine}` : POINTS.has(e.kind) ? `${WORD[e.kind][0].toUpperCase()}${WORD[e.kind].slice(1)} ${e.label || e.id} on ${e.parent ? nameOf(by.get(e.parent)) : 'the frame'}` : nameOf(e).replace(/^./, (c) => c.toUpperCase());
    const where = e.parent && !POINTS.has(e.kind) ? ` in ${nameOf(by.get(e.parent))}` : '';
    const beh = m.behaviors.filter((b) => b.state === e.id).map((b) => b.text);
    lines.push(`${head}${e.kind === 'state' && !sub ? ' (state)' : ''}${where}${beh.length ? `: ${beh.join('; ')}` : ''}`);
  }
  for (const t of m.transitions) lines.push(`${nameOf(by.get(t.from))} → ${nameOf(by.get(t.to))}${t.label ? `: ${t.label}` : by.get(t.from)?.kind === 'state' ? ' (completion)' : ''}`);
  for (const n of m.notes) lines.push(`Note${n.on ? ` on ${nameOf(by.get(n.on))}` : ''}: ${n.text}`);
  return lines;
}
