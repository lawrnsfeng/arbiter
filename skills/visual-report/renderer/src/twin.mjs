// GitHub-markdown twin of the report: text only (no images), between stable markers for PR bodies.
import { UML } from './uml/plugins.mjs';
import { STATUS, TRACE, STAGE, CHANGE, EXAMPLE, GAUGE, LOG, groupQuestions, groupGauges, gaugeState, gaugeText } from './components.mjs';
import { needsOrder, BADGES, HIGHLIGHT, UNVERIFIED } from './registry.mjs';
import { sparkValues, sparkText, lineSummary } from './paint-charts.mjs';
import { sparkOk } from './md.mjs';
import { citer, slug } from './page.mjs';
import { twin as graphTwin } from './paint-graph.mjs';
import { esc } from './escape.mjs';

export const START = '<!-- visual-report:start -->';
export const END = '<!-- visual-report:end -->';
export const LIMIT = 60000;
const BADGE = new RegExp(`(?<!\\\\)\\{(${Object.keys(BADGES).join('|')}):([^}]*)\\}`, 'g');

const cellText = (s) => String(s ?? '').replace(/\|/g, '\\|').replace(/\n/g, ' ');
const tbl = (head, rows) => [`| ${head.join(' | ')} |`, `|${head.map(() => '---').join('|')}|`, ...rows.map((r) => `| ${r.map(cellText).join(' | ')} |`)].join('\n');
const fold = (summary, body) => `<details><summary>${summary}</summary>\n\n${body}\n\n</details>`;

export function renderTwin(doc, ctx = {}) {
  const design = ctx.design;
  const { cite, order } = citer();
  // citations and badges become plain text
  const txt = (s) =>
    String(s ?? '')
      .replace(/\[([^\]]*)\]\(source:([^)\s]*)\)/g, (_, t, id) => `${t ? `${t} ` : ''}[${cite(id)}]`)
      .replace(BADGE, (_, k, t) => `${BADGES[k]} ${t.trim()}`)
      .replace(/(?<!\\)\{phase:(\d+)\/(\d+)(?:\s+([^}]*))?\}/g, (_, n, total, name) => `phase ${n} of ${total}${name ? `: ${name.trim()}` : ''}`)
      .replace(/(?<!\\)\{spark:([^}]*)\}/g, (m, list) => (sparkOk(list) ? sparkText(sparkValues(list)) : m))
      .replace(HIGHLIGHT, '**$1**');
  const kind = doc.meta.args.kind;
  const status = doc.directives.find((d) => d.name === 'status');
  const cap = design?.budgets['changes-rows'] ?? 15;
  const tcap = design?.budgets['table-rows'] ?? 10;
  const capRows = (head, rows) => (rows.length <= tcap ? tbl(head, rows) : `${tbl(head, rows.slice(0, tcap))}\n\n${fold(`${rows.length - tcap} more rows`, tbl(head, rows.slice(tcap)))}`);

  const block = (b) => {
    if (b.type === 'prose') return b.tokens.map((t) => txt(t.raw).trim()).join('\n\n');
    if (b.type === 'fold') return fold(txt(b.title), blocks(b.blocks));
    const r = b.rows.map((x) => x.cells);
    if (UML[b.name]) return fold(`Diagram: ${esc(b.args.title)}`, UML[b.name].twin(b.uml).map((l) => `- ${esc(l)}`).join('\n'));
    switch (b.name) {
      case 'stats':
        return r
          .map(([l, v, n, s, c, tr]) => `- **${txt(v)}** ${txt(l)}${c ? `, ${txt(c)}` : ''}${n ? ` (${txt(n)})` : ''}${s ? ` ${STATUS[s][0]} ${STATUS[s][1]}` : ''}${tr ? `, ${sparkText(sparkValues(tr))}` : ''}`)
          .join('\n');
      case 'facts':
        return tbl(['', ''], r.map(([l, v]) => [txt(l), txt(v)]));
      case 'callout':
        return `> **${esc(b.args.title || b.args.level)}**\n${r.map(([p]) => `> ${txt(p)}`).join('\n>\n')}`;
      case 'steps':
        return r.map(([t, d], i) => `${i + 1}. **${txt(t)}**: ${txt(d)}`).join('\n');
      case 'changes': {
        if (!b.evidence) return '';
        if (b.evidence.plain) return tbl(['File', 'Note'], b.evidence.rows.map((f) => [`\`${f.path}\``, txt(f.note)]));
        const row = (f) => [`\`${f.oldPath ? `${f.oldPath} → ` : ''}${f.path}\``, `${CHANGE[f.kind][0]} ${CHANGE[f.kind][1]}`, f.binary ? 'binary' : `+${f.add} −${f.del}`, txt(f.note ?? '')];
        const head = ['File', 'Change', '+/−', 'Note'];
        const rows = b.evidence.rows.map(row);
        let out = tbl(head, rows.slice(0, cap));
        if (rows.length > cap) out += `\n\n${fold(`${rows.length - cap} more listed files`, tbl(head, rows.slice(cap)))}`;
        if (b.evidence.others.length) out += `\n\n${fold(`Other changed files: ${b.evidence.others.length}`, tbl(head, b.evidence.others.map(row)))}`;
        return out;
      }
      case 'trace':
        return capRows(['ID', 'Requirement', 'Status', 'Code', 'Test'], r.map(([id, q, s, c, t]) => [id, txt(q), `${TRACE[s][0]} ${TRACE[s][1]}`, txt(c), txt(t)]));
      case 'compare':
        return capRows(['', ...b.args.columns.split(',').map((s) => esc(s.trim()))], r.map((c) => c.map(txt)));
      case 'claims':
        return tbl(['Claim', 'Sources', 'Strength'], r.map(([c, ids, s]) => [txt(c), ids.split(',').map((x) => `[${cite(x.trim())}]`).join(' '), s ?? '']));
      case 'options': {
        const rows = [...r].sort((a, x) => Number(!!x[2]) - Number(!!a[2]));
        return `${rows.map(([o, c, rec], i) => `${i + 1}. **${txt(o)}**${rec ? ' (recommended)' : ''}: ${txt(c)}`).join('\n')}\n\n**If you don't reply:** ${txt(b.args.noreply)}`;
      }
      case 'questions':
        return groupQuestions(b.rows)
          .map((q) => {
            const opts = [...q.options].sort((a, x) => Number(!!x[2]) - Number(!!a[2]));
            const word = q.id[0] === 'V' ? 'decided' : 'recommended';
            return `**${q.id}. ${txt(q.text)}**${q.axis !== 'none' ? ` (axis: ${q.axis})` : ''}\n${txt(q.why)}\n\n${opts.map(([l, c, rec], i) => `${i + 1}. **${txt(l)}**${rec ? ` (${word})` : ''}: ${txt(c)}`).join('\n')}`;
          })
          .join('\n\n');
      case 'examples':
        return tbl(['ID', 'Given', 'When', 'Then', 'State'], r.map(([id, g, w, t, s]) => [id, txt(g), txt(w ?? ''), txt(t), `${EXAMPLE[s][0]} ${EXAMPLE[s][1]}`]));
      case 'json': {
        if (!b.evidence) return '';
        // a fence longer than any backtick run in the content keeps it closed
        const text = JSON.stringify(b.evidence.value, null, 2);
        const fence = '`'.repeat(Math.max(3, ...(text.match(/`+/g) || []).map((x) => x.length + 1)));
        return fold(`JSON: ${esc(b.args.title)}${b.args.path ? ` (${esc(b.args.path)})` : ''}`, `${fence}json\n${text}\n${fence}`);
      }
      case 'image':
        return `**Image:** ${esc(b.args.alt)}${b.args.caption ? ` (${txt(b.args.caption)})` : ''}: \`${b.args.path}\``;
      case 'gauges':
        return `${b.args.title ? `**${esc(b.args.title)}**\n\n` : ''}${groupGauges(b.rows)
          .map(({ cells, segs }) => {
            const s = gaugeState(Number(cells[1]), cells[4], cells[5]);
            const extra = [...segs.map(([n, v]) => `${txt(n)} ${v}`), cells[4] && `high from ${cells[4]}`, cells[5] && `critical from ${cells[5]}`, cells[6] && txt(cells[6])].filter(Boolean);
            return `- **${txt(cells[0])}:** ${gaugeText(cells)}${s ? ` ${GAUGE[s][0]} ${GAUGE[s][1]}` : ''}${extra.length ? ` (${extra.join(' · ')})` : ''}`;
          })
          .join('\n')}`;
      case 'log':
        return capRows(['Time', 'Level', 'Subject', 'What happened'], r.map(([t, lv, s, x]) => [t, `${LOG[lv][0]} ${LOG[lv][1]}`, txt(s ?? ''), txt(x)]));
      case 'stages':
        return tbl(['Stage', 'State', 'Detail', 'Elapsed'], r.map(([s, st, d, e]) => [txt(s), `${STAGE[st][0]} ${STAGE[st][1]}`, txt(d ?? ''), e ?? '']));
      case 'code':
        return b.evidence ? `\`${b.evidence.label}\` lines ${b.evidence.start}–${b.evidence.start + b.evidence.lines.length - 1}\n\n\`\`\`${b.args.language ?? ''}\n${b.evidence.lines.join('\n')}\n\`\`\`` : '';
      case 'diff':
        return b.evidence ? `\`${b.evidence.path}\` base → head\n\n\`\`\`diff\n${b.evidence.hunks.map((h) => `@@ line ${h.newStart} @@\n${h.lines.map((l) => `${l.t}${l.text}`).join('\n')}`).join('\n')}\n\`\`\`` : '';
      case 'graph':
        return fold(`Diagram: ${esc(b.args.title)}`, graphTwin(b.graph).map((l) => `- ${esc(l)}`).join('\n'));
      case 'about': {
        const g = doc.directives.find((x) => x.graph && x.args.id === b.args.diagram)?.graph;
        const name = (id) => g?.nodes.find((n) => n.id === id)?.label ?? id;
        const line = ([, s, a, ans]) => (s === 'note' ? `  - ${txt(a)}` : s === 'ask' ? `  - Q: ${txt(a)} A: ${txt(ans)}` : `  - Open question: ${txt(a)}`);
        const list = [...new Set(r.map((c) => c[0]))].map((id) => [`- **${esc(name(id))}**`, ...r.filter((c) => c[0] === id).map(line)].join('\n'));
        return fold(`Components: ${esc(g?.title ?? b.args.diagram)}`, list.join('\n'));
      }
      case 'bars':
      case 'line': {
        const series = (b.args.series || '').split(',').map((s) => s.trim()).filter(Boolean);
        const n = Math.max(1, series.length);
        const notes = r.some((c) => c[3]);
        const head = ['', ...(series.length ? series.map(esc) : ['Value']), ...(notes ? ['Note'] : [])];
        const origin = b.args.origin.startsWith('source:') ? `source [${cite(b.args.origin.slice(7))}]` : b.args.origin;
        const rows = r.map((c) => [c[0], ...c.slice(1, 1 + n), ...(notes ? [c[3] ?? ''] : [])].map((x) => esc(x ?? '')));
        const summary = b.name === 'line' ? `\n\n${lineSummary(r.map((c) => ({ x: c[0], values: [c[1], c[2]].filter((x) => x !== undefined && x !== '').map(Number) })), series, b.args.unit).map((l) => `- ${esc(l)}`).join('\n')}` : '';
        return `**${esc(b.args.title)}**${b.args.unit ? ` (${esc(b.args.unit)})` : ''}${summary}\n\n${b.name === 'line' ? fold('Readings', tbl(head, rows)) : tbl(head, rows)}\n\nOrigin: ${origin}`;
      }
      default:
        return '';
    }
  };
  const blocks = (list) => list.filter((b) => b.name !== 'needs').map(block).filter(Boolean).join('\n\n');

  const parts = [];
  const glyph = status && kind !== 'pr' ? `${STATUS[status.args.state][0]} ${STATUS[status.args.state][1]}: ` : '';
  parts.push(`### ${glyph}${txt(doc.title.text)}`);
  const g = doc.git;
  const meta = [doc.meta.args.repo && esc(doc.meta.args.repo), g?.base && g?.head ? `\`${g.base.slice(0, 8)}..${g.head.slice(0, 8)}\`` : '', doc.meta.args.date, doc.meta.args.updated && `updated ${doc.meta.args.updated}`, kind].filter(Boolean);
  parts.push(`<sub>${meta.join(' · ')}${doc.meta.args.sample === 'true' ? ' · sample data' : ''}</sub>`);
  parts.push(txt(doc.conclusion.text));
  if (doc.reasons.length) parts.push(doc.reasons.map((r) => `- ${txt(r.text)}`).join('\n'));
  if (status?.args.next && kind !== 'pr') parts.push(`**Next:** ${txt(status.args.next)}`);
  const needs = doc.directives.find((d) => d.name === 'needs');
  if (needs) {
    const order = needsOrder(kind);
    const items = [...needs.rows].sort((a, b) => order[a.cells[0]] - order[b.cells[0]]).map(({ cells: [t, w, y] }, i) => `> ${i + 1}. [ ] **${t}:** ${txt(w)}${/[.?!]$/.test(w) ? '' : '.'} ${txt(y)}`);
    parts.push(`> [!IMPORTANT]\n> **Needs you**\n>\n${items.join('\n')}`);
  }
  const head = blocks(doc.head);
  if (head) parts.push(head);
  const open = [];
  const folded = [];
  for (const p of doc.panels) {
    const body = blocks(p.blocks);
    if (p.fold) folded.push({ i: parts.length + open.length + folded.length, text: fold(txt(p.title), body) });
    else open.push({ i: parts.length + open.length + folded.length, text: `#### ${txt(p.title)}\n\n${body}` });
  }
  const sources = doc.directives.filter((d) => d.name === 'source');
  for (const s of sources) cite(s.args.id);
  const byId = new Map(sources.map((s) => [s.args.id, s]));
  const src = order.length
    ? `#### Sources\n\n${order
        .map((id, i) => {
          const s = byId.get(id);
          if (!s) return null;
          const checked = s.args.checked ? ` (${s.args.checked === UNVERIFIED ? 'not opened' : `checked: ${esc(s.args.checked)}`})` : '';
          return `${i + 1}. ${esc(s.args.title)}: ${s.args.url ?? `\`${s.evidence?.label ?? s.args.path}${s.args.lines ? `:${s.args.lines}` : ''}\``}${checked}`;
        })
        .filter(Boolean)
        .join('\n')}`
    : '';

  const assemble = (withFolded) => {
    const panels = [...open, ...(withFolded ? folded : [])].sort((a, b) => a.i - b.i).map((x) => x.text);
    // a quoted marker inside the content would end the block early for pr-attach
    const body = [...parts, ...panels, src].filter(Boolean).join('\n\n').replaceAll('<!-- visual-report:', '<!-- visual-report :');
    return `${START}\n${body}\n${END}\n`;
  };
  let md = assemble(true);
  if (md.length > LIMIT) md = assemble(false);
  if (md.length > LIMIT) {
    const note = '\n\nTruncated: open the HTML report.\n';
    // cut at a block boundary, then close a code fence or <details> the cut left open
    let body = md.slice(0, LIMIT - note.length - END.length - 200);
    const para = body.lastIndexOf('\n\n');
    body = body.slice(0, Math.max(para > body.length - 2000 ? para : body.lastIndexOf('\n'), START.length));
    let fence = null; // the open fence string (``` or ~~~, any length), as the parser accepts both
    for (const line of body.split('\n')) {
      const f = /^\s{0,3}(`{3,}|~{3,})/.exec(line);
      if (f && !fence) fence = f[1];
      else if (fence && line.trim().startsWith(fence)) fence = null;
    }
    const details = (body.match(/<details>/g) || []).length - (body.match(/<\/details>/g) || []).length;
    body += (fence ? `\n${fence}` : '') + '\n\n</details>'.repeat(Math.max(0, details));
    md = `${body}${note}${END}\n`;
  } else if (folded.length && md !== assemble(true)) md = md.replace(`\n${END}`, `\n\nTruncated: open the HTML report.\n${END}`);
  return md;
}
