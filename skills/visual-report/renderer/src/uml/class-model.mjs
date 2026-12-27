// Draft rows → model for @classes and @packages: element rows, member rows, relation tokens, end labels, checks.
// Shared by class.plugin.mjs and package.plugin.mjs; painting lives in class-paint.mjs.
import { ID } from './common.mjs';

/** `<<use>>` → `«use»`: drafts type ASCII, figures print guillemets. */
export const guillemets = (s) => String(s ?? '').replace(/<<\s*([^<>]*?)\s*>>/g, '«$1»');
const v = (x) => (x === undefined || x === '' ? undefined : x);
const list = (s) => (s || '').split(',').map((x) => x.trim()).filter(Boolean);

// ---- relation tokens: [start end] line [end end]. One grammar, every UML line end:
// line `--` solid, `..` dashed; start: x non-navigable, o aggregation, * composition, + nesting (circle-plus), < navigable;
// end: > navigable / dependency, |> generalization / realization, x non-navigable, () provided interface, ( required.
const TOKEN = /^(x|o|\*|\+|<)?(--|\.\.)(\|>|>|x|\(\)|\()?$/;
const START = { x: 'cross', o: 'diamond', '*': 'diamond-filled', '+': 'circle', '<': 'open' };
const END = { '>': 'open', '|>': 'triangle', x: 'cross' };
export const RELATION = /^(\S+)\s+(\S+)\s+(\S+)$/;

/** A relation token's meaning, or { error } with the reason. */
export function token(t) {
  const m = TOKEN.exec(/^-\(\)?$/.test(t) ? `-${t}` : t);
  if (!m) return { error: `"${t}" is not a relation token` };
  const [, s, line, e] = m;
  const dashed = line === '..';
  if (e === '|>' && s) return { error: `"${t}" puts an end on a generalization; write --|> or ..|>` };
  if ((e === '()' || e === '(') && (s || dashed)) return { error: `"${t}": an interface ball or socket hangs on a plain solid line; write -() or -(` };
  if (s === '+' && (e || dashed)) return { error: `"${t}": nesting is a plain solid line with the circle-plus at the owner; write +--` };
  if (dashed && (s === 'o' || s === '*')) return { error: `"${t}": aggregation and composition are solid lines; write ${s}--` };
  const kind =
    e === '|>' ? (dashed ? 'realization' : 'generalization')
    : e === '()' ? 'provided'
    : e === '(' ? 'required'
    : s === '+' ? 'nesting'
    : s === 'o' ? 'aggregation'
    : s === '*' ? 'composition'
    : dashed ? (e === '>' ? 'dependency' : 'link')
    : 'association';
  return { kind, dashed, a: START[s] ?? null, b: END[e] ?? null, token: t };
}

/** The row's relation parts when the first cell reads `a <token> b`. */
export function relationCell(c0) {
  const m = RELATION.exec(c0 || '');
  return m && /^[-.ox*+<>|()]+$/.test(m[2]) && /[-.]{2}|^-\(/.test(m[2]) ? { a: m[1], tok: m[2], b: m[3] } : null;
}

/**
 * `--|>` and `..|>` hold the table's cell separator: splitRow cut `| a --|> b |` into `a --` and `> b`.
 * Join them back in place, so every later step (validator cell counts too) sees one relation cell.
 */
export function joinPipe(cells) {
  if (cells.length > 1 && /\s(?:x|o|\*|\+|<)?(?:--|\.\.)$/.test(cells[0]) && /^>\s/.test(cells[1])) cells.splice(0, 2, `${cells[0]}|${cells[1]}`);
  return cells;
}

// ---- ends: `role 0..* {ordered} [key]` → role, multiplicity (+ property strings), qualifier
const MULT = /^(\*|\d+(\.\.(\d+|\*))?)$/;
export function end(raw) {
  if (!raw) return null;
  let s = guillemets(raw);
  let qualifier;
  s = s.replace(/\[([^\]]*)\]/, (_, q) => ((qualifier = q.trim()), ' ')).trim();
  const props = (s.match(/\{[^}]*\}/g) || []).join(' ');
  const words = s.replace(/\{[^}]*\}/g, ' ').split(/\s+/).filter(Boolean);
  const mult = words.filter((w) => MULT.test(w)).join(' ');
  const role = words.filter((w) => !MULT.test(w)).join(' ');
  const out = { role: v(role), mult: v([mult, props].filter(Boolean).join(' ')), qualifier: v(qualifier) };
  return out.role || out.mult || out.qualifier ? out : null;
}

// ---- members: `+ name(params): Type [m] = default {props}`; {static} underlines, {abstract} sets italic
/** A member line split into a name run (body) and a technical run (mono). */
export function member(raw, slot = false) {
  let s = guillemets(raw).trim();
  const flags = {};
  s = s.replace(/\{\s*(static|abstract)\s*\}/gi, (_, f) => ((flags[f.toLowerCase()] = true), '')).replace(/\s+/g, ' ').trim();
  // name ends at the parameter list, the type colon, the default, the multiplicity or the property string
  const cut = s.search(slot ? /\s*=/ : /\(|\s*[:=[{]/);
  const name = cut < 0 ? s : s.slice(0, cut);
  const rest = cut < 0 ? '' : s.slice(cut);
  return { text: s, name, rest, static: !!flags.static, abstract: !!flags.abstract };
}

// ---- element kinds and the keyword each prints (UML 2.5.1 Annex B, §10.2-10.5, §11.4)
export const KINDS = {
  class: null,
  abstract: null,
  interface: 'interface',
  enum: 'enumeration',
  datatype: 'dataType',
  primitive: 'primitive',
  signal: 'signal',
  active: null,
  object: null,
};
/** Stereotype cell: `entity, {leaf}` → keyword lines «entity» and property line {leaf}. */
export function stereotypes(cell) {
  const items = list(guillemets(cell));
  return { keywords: items.filter((x) => !x.startsWith('{')).map((x) => (x.startsWith('«') ? x : `«${x}»`)), props: items.filter((x) => x.startsWith('{')) };
}

/** Shared relation row → relation model (the caller supplies the line). */
export function relation(cells, line) {
  const r = relationCell(cells[0]);
  const t = token(r.tok);
  return { from: r.a, to: r.b, ...t, label: v(guillemets(cells[1])), aEnd: end(cells[2]), bEnd: end(cells[3]), assocClass: v(cells[4]), line };
}

/** The reading-direction mark of an association name: `places >` or `< places`. */
export function reading(label) {
  if (!label) return { text: label, dir: 0 };
  if (/\s>$/.test(label)) return { text: label.replace(/\s*>$/, ''), dir: 1 };
  if (/^<\s/.test(label)) return { text: label.replace(/^<\s*/, ''), dir: -1 };
  return { text: label, dir: 0 };
}

// ---- checks shared by both directives
/** Id, duplicate, unknown-end and budget checks. elements: [{id, line}], relations: model relations. */
export function checkCommon(model, design, { what = 'element', declare = (id) => `| class ${id} | Name |` } = {}) {
  const B = design.budgets;
  const out = [];
  const err = (line, message, fix) => out.push({ line, severity: 'error', message, fix });
  const warn = (line, message, fix) => out.push({ line, severity: 'warning', message, fix });
  const seen = new Map();
  for (const e of model.elements) {
    if (!ID.pattern.test(e.id)) err(e.line, `id "${e.id}" is not valid`, `write ${ID.hint}`);
    if (seen.has(e.id)) err(e.line, `duplicate id "${e.id}" (first on line ${seen.get(e.id).line})`, 'give each element its own id');
    else seen.set(e.id, e);
    if (e.box && (e.name || '').length > B['label-chars']) warn(e.line, `name over ${B['label-chars']} characters`, 'shorten the name');
  }
  for (const r of model.relations) {
    if (r.error) {
      err(r.line, r.error, 'tokens: -- --> <--> x--> --|> ..|> ..> .. o-- *-- +-- -() -(');
      continue;
    }
    for (const id of [r.from, r.to]) if (!seen.has(id)) err(r.line, `relation refers to unknown ${what} "${id}"`, `add "${declare(id)}" or fix the id`);
    if ((r.label || '').length > B['label-chars']) warn(r.line, `relation label over ${B['label-chars']} characters`, 'shorten the label');
    if ((r.kind === 'generalization' || r.kind === 'realization') && r.from === r.to) err(r.line, `"${r.from}" cannot specialize itself`, 'point the triangle at the general classifier');
    if ((r.kind === 'generalization' || r.kind === 'realization' || r.kind === 'dependency') && (r.aEnd || r.bEnd))
      err(r.line, `a ${r.kind} has no role names or multiplicities`, 'drop the end cells; only associations carry them');
  }
  const n = model.elements.filter((e) => e.box).length;
  const m = model.relations.length;
  if (n > B['hard-nodes'] || m > B['hard-edges']) err(model.line, `${n} elements / ${m} relations is over the hard budget (${B['hard-nodes']} / ${B['hard-edges']})`, 'split the diagram by package or by concern');
  else if (n > B['soft-nodes'] || m > B['soft-edges']) warn(model.line, `${n} elements / ${m} relations is over the soft budget (${B['soft-nodes']} / ${B['soft-edges']})`, 'consider splitting the diagram');
  return { out, seen, err, warn };
}

export { v, list };
