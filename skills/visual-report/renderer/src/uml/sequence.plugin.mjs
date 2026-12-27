// @sequence: UML 2.5.1 sequence diagrams (ch. 17 Interactions; UML Distilled ch. 4). Rows run top to bottom in
// draft order; geometry and paint live in sequence-layout.mjs.
import { ID } from './common.mjs';
import { paint, structure, OPS, LOOP_BOUNDS, MULTI, PSEUDO, opBase, opLabel, guardOf } from './sequence-layout.mjs';

const STYLES = ['call', 'async', 'return', 'create', 'delete'];
const KIND = ['object', 'actor'];
const v = (x) => (x === undefined || x === '' ? undefined : x);
const after = (c, kw) => c.slice(kw.length).trim();
const isOp = (c) => OPS.includes(c) || LOOP_BOUNDS.test(c);

function rowShape(cells) {
  const c0 = (cells[0] ?? '').trim();
  if (c0.includes(' > ')) return 'message';
  if (/^actor\s+\S/.test(c0)) return 'lifeline';
  if (c0 === 'phase') return 'phase';
  if (isOp(c0)) return 'fragment';
  if (c0 === 'else' || c0 === 'end' || c0 === 'time') return c0;
  if (/^ref(\s|$)/.test(c0)) return 'ref';
  if (/^note(\s|$)/.test(c0)) return 'note';
  if (/^state\s+\S/.test(c0)) return 'state';
  if (/^destroy\s+\S/.test(c0)) return 'destroy';
  if (/^duration\s+\S/.test(c0)) return 'duration';
  if (/^order\s+\S/.test(c0)) return 'order';
  return null;
}

// a guard written with its brackets keeps one pair
const guard = (c) => v(c?.replace(/^\[(.*)\]$/, '$1').trim());

function build(rows, args) {
  const m = { id: args.id, title: args.title, lifelines: [], items: [] };
  for (const r of rows) {
    const c = r.cells.map((x) => (x ?? '').trim());
    const line = r.line;
    const ids = (kw) => after(c[0], kw).split(/[\s,]+/).filter(Boolean);
    switch (r.shape) {
      case 'lifeline':
        m.lifelines.push({ id: after(c[0], 'actor'), label: v(c[1]) ?? after(c[0], 'actor'), kind: v(c[2]) ?? 'object', line });
        break;
      case 'message': {
        const [from, to] = c[0].split(' > ').map((x) => x.trim());
        m.items.push({ type: 'msg', from, to, label: c[1] ?? '', style: v(c[2]) ?? 'call', name: v(c[3]), line });
        break;
      }
      case 'fragment':
        m.items.push({ type: 'frag', op: c[0].replace(/\s+/g, ''), guard: guard(c[1]), line });
        break;
      case 'else':
        m.items.push({ type: 'else', guard: guard(c[1]), line });
        break;
      case 'end':
        m.items.push({ type: 'end', line });
        break;
      case 'phase':
        m.items.push({ type: 'phase', label: c[1] ?? '', line });
        break;
      case 'ref':
        m.items.push({ type: 'ref', covers: ids('ref'), label: c[1] ?? '', line });
        break;
      case 'note':
        m.items.push({ type: 'note', on: v(after(c[0], 'note')), text: c[1] ?? '', line });
        break;
      case 'state':
        m.items.push({ type: 'state', on: after(c[0], 'state'), text: c[1] ?? '', line });
        break;
      case 'destroy':
        m.items.push({ type: 'destroy', on: after(c[0], 'destroy'), line });
        break;
      case 'time':
        m.items.push({ type: 'time', label: c[1] ?? '', end: v(c[2]) ?? 'send', line });
        break;
      case 'duration':
      case 'order': {
        const [from, to] = ids(r.shape);
        m.items.push({ type: r.shape, from, to, label: c[1] ?? '', line });
        break;
      }
    }
  }
  return m;
}

function check(model, { design }) {
  const B = design.budgets;
  const out = [];
  const err = (line, message, fix) => out.push({ line, severity: 'error', message, fix });
  const warn = (line, message, fix) => out.push({ line, severity: 'warning', message, fix });
  const known = new Set();
  for (const l of model.lifelines) {
    if (!ID.pattern.test(l.id)) err(l.line, `lifeline id "${l.id}" is not valid`, `write ${ID.hint}`);
    if (known.has(l.id)) err(l.line, `duplicate lifeline "${l.id}"`, 'give each lifeline its own id');
    known.add(l.id);
    if (!KIND.includes(l.kind)) err(l.line, `lifeline kind "${l.kind}" is not allowed`, `use one of ${KIND.join(', ')}`);
  }
  const lifeline = (id, line, what) => {
    if (known.has(id)) return true;
    err(line, `${what} refers to unknown lifeline "${id}"`, `add "| actor ${id} | Label |" or fix the id`);
    return false;
  };
  const items = model.items;
  const names = new Map();
  const seen = new Set(); // lifelines that already took part, so a create must come first
  const gone = new Map(); // destroyed lifeline → the row that destroyed it
  const createdBy = new Map();
  const use = (id, line) => {
    if (gone.has(id)) err(line, `lifeline "${id}" is used after it is destroyed (row ${gone.get(id)})`, 'move the destruction below its last use, or drop this row');
    seen.add(id);
  };
  let lastMsg = null; // the message a note or time row attaches to: the one just above, past other notes and time rows
  const open = [];
  for (const it of items) {
    if (it.type !== 'note' && it.type !== 'time' && it.type !== 'msg') lastMsg = null;
    if (it.type === 'msg') {
      const m = it;
      lastMsg = m;
      if (m.label.length > B['label-chars']) warn(m.line, `message over ${B['label-chars']} characters`, 'shorten the message');
      if (m.from in PSEUDO && m.to in PSEUDO) err(m.line, 'a message needs a lifeline at one end at least', 'replace one end with a lifeline id');
      for (const end of [m.from, m.to]) if (!(end in PSEUDO)) lifeline(end, m.line, 'message');
      if (m.to in PSEUDO && m.from in PSEUDO) continue;
      if ((m.style === 'create' || m.style === 'delete') && (m.to in PSEUDO || m.from === m.to)) err(m.line, `a ${m.style} message needs another lifeline as its target`, `point it at the lifeline it ${m.style === 'create' ? 'creates' : 'destroys'}`);
      if (m.name) {
        if (!ID.pattern.test(m.name)) err(m.line, `message name "${m.name}" is not valid`, `write ${ID.hint}`);
        if (names.has(m.name)) err(m.line, `duplicate message name "${m.name}"`, 'give each named message its own name');
        names.set(m.name, m);
      }
      if (m.style === 'create' && known.has(m.to)) {
        if (createdBy.has(m.to)) err(m.line, `lifeline "${m.to}" is created twice`, 'keep one create message');
        else if (seen.has(m.to)) err(m.line, `lifeline "${m.to}" is created after it already took part`, 'move the create message above its first use');
        createdBy.set(m.to, m);
      }
      for (const end of new Set([m.from, m.to])) if (known.has(end)) use(end, m.line);
      if (m.style === 'delete' && known.has(m.to)) gone.set(m.to, m.line);
    } else if (it.type === 'frag') {
      const base = opBase(it.op);
      if ((it.guard || '').length > B['label-chars']) warn(it.line, `guard over ${B['label-chars']} characters`, 'shorten the condition');
      const bounded = it.op !== base;
      if (['alt', 'opt', 'break'].includes(base) || (base === 'loop' && !bounded)) {
        if (!it.guard) err(it.line, `${it.op} has no guard`, `write its condition: | ${it.op} | ${base === 'loop' ? 'each candidate' : 'token is valid'} |`);
      } else if (base === 'ignore' || base === 'consider') {
        if (!it.guard) err(it.line, `${base} names no messages`, `list them: | ${base} | ping, status |`);
      } else if (it.guard && base !== 'loop') err(it.line, `${base} takes no guard`, `remove the guard, or wrap the body in | opt | ${it.guard} |`);
      if (open.length >= B['seq-fragment-depth'])
        err(it.line, `${it.op} nests ${open.length + 1} fragments deep (budget ${B['seq-fragment-depth']})`, 'move the inner fragment into its own sequence and reference it with | ref | Name |, or describe it in the message label');
      open.push({ it, base, operands: [{ it, n: 0 }] });
    } else if (it.type === 'else') {
      if ((it.guard || '').length > B['label-chars']) warn(it.line, `guard over ${B['label-chars']} characters`, 'shorten the condition');
      const f = open.at(-1);
      if (f && MULTI.has(f.base)) {
        if (it.guard && f.base !== 'alt') err(it.line, `a ${f.base} operand takes no guard`, 'remove the guard');
        f.operands.push({ it, n: 0 });
      } else err(it.line, `else outside an alt, par, strict or seq${f ? ` (inside ${f.it.op})` : ''}`, 'start the operands with | alt | guard | (or | par |) above it, or remove the else row');
    } else if (it.type === 'end') {
      const f = open.pop();
      if (!f) err(it.line, 'end closes no fragment', 'remove it, or open one above with | alt | guard |, | opt | guard | or | loop | guard |');
      else for (const o of f.operands) if (!o.n) err(o.it.line, `${o.it.type === 'else' ? 'else' : f.it.op} operand holds no message`, 'add a message row under it, or remove the operand');
    } else if (it.type === 'phase') {
      if (open.length) err(it.line, `phase inside ${open.at(-1).it.op}`, 'put the phase row before the fragment opens or after its | end |');
    } else if (it.type === 'ref') {
      for (const id of it.covers) if (lifeline(id, it.line, 'ref')) use(id, it.line);
      if (!it.label) err(it.line, 'ref names no interaction', 'write the interaction it uses: | ref a b | Check stock |');
      if (it.label.length > B['label-chars']) warn(it.line, `ref name over ${B['label-chars']} characters`, 'shorten the name');
    } else if (it.type === 'note') {
      if (it.on) {
        if (lifeline(it.on, it.line, 'note')) use(it.on, it.line);
      } else if (!lastMsg) err(it.line, 'a note without a lifeline attaches to the message just above, and there is none', 'put the note right under a message, or name a lifeline: | note api | … |');
      if (!it.text) err(it.line, 'note is empty', 'write the note');
    } else if (it.type === 'state') {
      if (lifeline(it.on, it.line, 'state invariant')) use(it.on, it.line);
    } else if (it.type === 'destroy') {
      if (lifeline(it.on, it.line, 'destroy')) {
        use(it.on, it.line);
        gone.set(it.on, it.line);
      }
    } else if (it.type === 'time') {
      if (!lastMsg) err(it.line, 'a time row attaches to the message just above, and there is none', 'put it right under the message it times');
      if (!['send', 'receive'].includes(it.end)) err(it.line, `time end "${it.end}" is not allowed`, 'use send or receive');
      if (!it.label) err(it.line, 'time row is empty', 'write the observation or constraint: t=now, {t..t+3}');
    }
    // messages, refs and states fill an operand
    if (['msg', 'ref', 'state'].includes(it.type)) for (const f of open) f.operands.at(-1).n++;
  }
  for (const f of open) err(f.it.line, `${f.it.op} is never closed`, 'add | end | after its last message');
  const order = new Map(items.filter((x) => x.type === 'msg').map((x, k) => [x, k]));
  for (const it of items.filter((x) => x.type === 'duration' || x.type === 'order')) {
    const ends = [it.from, it.to].map((nm) => names.get(nm));
    for (const [k, nm] of [it.from, it.to].entries()) if (!ends[k]) err(it.line, nm ? `${it.type} refers to unknown message "${nm}"` : `${it.type} needs two message names`, `name the messages in their 4th cell: | a > b | label | call | ${nm || 'm1'} |`);
    if (ends[0] && ends[1] && order.get(ends[0]) >= order.get(ends[1])) err(it.line, `"${it.to}" does not come after "${it.from}"`, 'name the earlier message first');
    if (it.type === 'duration' && !it.label) err(it.line, 'duration has no constraint', 'write it: {0..3 s}');
  }
  const msgs = items.filter((x) => x.type === 'msg');
  // a fragment row takes about a message row of height, so operand rows count toward the message budget
  const rowCount = msgs.length + items.filter((x) => x.type === 'frag' || x.type === 'else').length;
  const what = rowCount > msgs.length ? `${rowCount} messages and fragment rows` : `${msgs.length} messages`;
  const n = model.lifelines.length;
  if (n > 2 * B['seq-actors'] || rowCount > 2 * B['seq-messages']) err(null, `${n} lifelines / ${what} is over twice the budget (${B['seq-actors']} / ${B['seq-messages']})`, 'split the sequence and reference the parts with | ref | Name |');
  else if (n > B['seq-actors'] || rowCount > B['seq-messages']) warn(null, `${n} lifelines / ${what} is over the budget (${B['seq-actors']} / ${B['seq-messages']})`, 'consider splitting the sequence');
  return out;
}

/** Text version: lifelines, then one line per row, fragment bodies indented, each fragment closed by name. */
function twin(model) {
  const name = Object.fromEntries(model.lifelines.map((l) => [l.id, l.label]));
  const end = (id, from) => name[id] ?? (id === '*' ? (from ? '(found)' : '(lost)') : '(frame edge)');
  const labelOf = new Map(model.items.filter((x) => x.type === 'msg' && x.name).map((x) => [x.name, x.label]));
  const { frames } = structure(model);
  const opened = new Map(frames.filter((f) => !f.ref).map((f) => [f.i, f]));
  const open = [];
  // non-breaking spaces keep the indent in the HTML list and the Markdown twin
  const ind = (k) => '\u00a0'.repeat(3 * k);
  const out = [`Lifelines: ${model.lifelines.map((l) => `${l.label}${l.kind === 'actor' ? ' (actor)' : ''}`).join(', ')}`];
  model.items.forEach((it, i) => {
    const pad = ind(open.length);
    if (it.type === 'frag') {
      const f = opened.get(i);
      const g = guardOf(f.base, it);
      out.push(`${pad}${opLabel(f)}${g ? ` ${g}` : ''}:`);
      open.push(f);
    } else if (it.type === 'else') {
      const g = guardOf(open.at(-1)?.base ?? 'alt', it);
      out.push(`${ind(open.length - 1)}${open.at(-1)?.base === 'alt' ? 'else' : 'and'}${g ? ` ${g}` : ''}:`);
    } else if (it.type === 'end') {
      if (open.length) out.push(`${ind(open.length - 1)}end ${open.pop().base}`);
    } else if (it.type === 'phase') out.push(`— ${it.label} —`);
    else if (it.type === 'msg') out.push(`${pad}${end(it.from, true)} → ${end(it.to, false)}: ${it.label}${it.style !== 'call' ? ` (${it.style})` : ''}`);
    else if (it.type === 'ref') out.push(`${pad}ref ${it.label} (over ${(it.covers.length ? it.covers : model.lifelines.map((l) => l.id)).map((id) => name[id] ?? id).join(', ')})`);
    else if (it.type === 'note') out.push(`${pad}Note${it.on ? ` on ${name[it.on] ?? it.on}` : ' on the message above'}: ${it.text}`);
    else if (it.type === 'state') out.push(`${pad}${name[it.on] ?? it.on} is in ${it.text}`);
    else if (it.type === 'destroy') out.push(`${pad}${name[it.on] ?? it.on} is destroyed`);
    else if (it.type === 'time') out.push(`${pad}Time at the ${it.end} of the message above: ${it.label}`);
    else if (it.type === 'duration') out.push(`${pad}Duration from "${labelOf.get(it.from) ?? it.from}" to "${labelOf.get(it.to) ?? it.to}": ${it.label}`);
    else if (it.type === 'order') out.push(`${pad}"${labelOf.get(it.from) ?? it.from}" happens before "${labelOf.get(it.to) ?? it.to}"`);
  });
  return out;
}

export default {
  directive: {
    name: 'sequence',
    describe:
      'A sequence diagram in UML 2.5.1 notation (UML 2.5.1 ch. 17), drawn inside an sd frame named by title=. Rows are lifelines, then the interaction top to bottom. Lifeline: `| actor <id> | label | kind? |`; the label is written the UML way (`order:Order`, `:Order`, `line[i]:OrderLine`); kind actor draws the stick figure. Message: `| a > b | label | style? | name? |`; style call (default; solid line, filled head: the sender waits), async (open head: no wait), return (dashed line, open head; write the value: `total = sum(): 42`), create (the target\'s head starts at this row), delete (the target ends in an X). An end `*` is a found message (`* > b`, from a dot) or a lost one (`a > *`); `[` and `]` are gates on the left and right frame edge. name (an id) lets duration and order rows point at the message. Activation bars come from the messages: a call starts a bar on the receiver, the return from the receiver to the caller ends it, and a call into an active lifeline (a self-call, recursion) nests one step right; a call with no return ends when the caller sends again. Fragments: `| <operator> | guard? |` … `| else | guard? |` … `| end |` with operator alt, opt, loop, loop(min,max), par, break, critical, neg, assert, strict, seq, ignore, consider. alt, opt, break and an unbounded loop need a guard, shown as [guard] under the pentagon; else splits alt, par, strict and seq operands (a guardless alt else reads [else]); ignore and consider list the message names in the guard cell. Fragments nest up to `seq-fragment-depth` and frame exactly the lifelines their rows touch. `| ref a b | Name |` is an interaction use over those lifelines (all when none). `| note a | text |` sits beside lifeline a; `| note | text |` attaches to the message above. `| state a | text |` is a state invariant on a (`{balance >= 0}` as a constraint, a bare name as a state). `| destroy a |` ends a lifeline. `| time | t=now | send? |` puts a time observation or constraint at the send or receive end of the message above; `| duration m1 m2 | {0..3 s} |` draws a duration constraint between two named messages; `| order m1 m2 |` is a general ordering. `| phase | label |` is a band across the diagram, outside fragments. On the page a reader selects a lifeline to see its messages, or a message to see its ends, kind and the fragments around it.',
    args: { id: { required: true, ...ID }, title: { required: true } },
    rows: [
      { shape: 'lifeline', match: 'first cell starts with "actor "', cells: [{ name: 'actor <id>' }, { name: 'label' }, { name: 'kind', optional: true, values: KIND }] },
      { shape: 'message', match: 'first cell contains " > "', cells: [{ name: 'a > b' }, { name: 'label', optional: true }, { name: 'style', optional: true, values: STYLES }, { name: 'name', optional: true }] },
      { shape: 'fragment', match: 'first cell is an operator: alt, opt, loop, loop(min,max), par, break, critical, neg, assert, strict, seq, ignore or consider', cells: [{ name: 'operator' }, { name: 'guard', optional: true }] },
      { shape: 'else', match: 'first cell is "else" (inside alt, par, strict or seq)', cells: [{ name: 'else', values: ['else'] }, { name: 'guard', optional: true }] },
      { shape: 'end', match: 'first cell is "end"', cells: [{ name: 'end', values: ['end'] }] },
      { shape: 'ref', match: 'first cell is "ref" or "ref <ids>"', cells: [{ name: 'ref <ids>?' }, { name: 'interaction' }] },
      { shape: 'note', match: 'first cell is "note" or "note <id>"', cells: [{ name: 'note <id>?' }, { name: 'text' }] },
      { shape: 'state', match: 'first cell starts with "state "', cells: [{ name: 'state <id>' }, { name: 'invariant' }] },
      { shape: 'destroy', match: 'first cell starts with "destroy "', cells: [{ name: 'destroy <id>' }] },
      { shape: 'time', match: 'first cell is "time"', cells: [{ name: 'time', values: ['time'] }, { name: 'label' }, { name: 'end', optional: true, values: ['send', 'receive'] }] },
      { shape: 'duration', match: 'first cell starts with "duration "', cells: [{ name: 'duration <m1> <m2>' }, { name: 'constraint' }] },
      { shape: 'order', match: 'first cell starts with "order "', cells: [{ name: 'order <m1> <m2>' }] },
      { shape: 'phase', match: 'first cell is "phase"', cells: [{ name: 'phase', values: ['phase'] }, { name: 'label' }] },
    ],
    example:
      '@sequence id=checkout title="Place an order"\n| actor c | Customer | actor |\n| actor ui | :CheckoutPage |\n| actor o | order:Order |\n| actor pay | :PaymentGateway |\n| c > ui | placeOrder() |\n| ui > o | new(cart) | create |\n| ui > o | confirm() |\n| o > o | total = sum() |\n| note | sums every line, then tax |\n| opt | coupon given |\n| o > o | applyCoupon(code) |\n| end |\n| alt | card on file |\n| o > pay | charge(total) | call | charge |\n| pay > o | receipt | return | paid |\n| else |\n| o > ui | askForCard() | async |\n| end |\n| duration charge paid | {0..3 s} |\n| o > ui | confirmed | return |\n| ui > c | thank-you page | return |',
  },
  rowShape,
  build,
  check,
  ids: (model) => model.lifelines.map((l) => l.id),
  hint: 'Select a lifeline to see its messages, or a message to see who sends it and what kind it is.',
  async render(model, design) {
    return paint(model, design, twin(model).map((l) => l.trim()).join('; '));
  },
  twin,
  // messages are horizontal lines and rectangular self loops
  orthogonal: true,
};
