// Markdown → HTML for prose and cells, with the report's link, citation, badge and table rules.
import { Marked } from 'marked';
import { esc, safeUrl } from './escape.mjs';
import { BADGES, PHASE_MAX, SPARK_MAX } from './registry.mjs';
import { paintSpark, sparkValues } from './paint-charts.mjs';

const BADGE = new RegExp(`\\{(${Object.keys(BADGES).join('|')}):([^}]*)\\}`, 'g');
const PHASE = /\{phase:(\d+)\/(\d+)(?:\s+([^}]*))?\}/g;
const SPARK = /\{spark:([^}]*)\}/g;
/** Sparkline numbers when the list is valid (2 to SPARK_MAX numbers), else null. */
export const sparkOk = (list) => {
  const v = sparkValues(list);
  return v.length >= 2 && v.length <= SPARK_MAX && v.every(Number.isFinite) ? v : null;
};
/** A table that scrolls inside its own box; the hint shows while more of it is off to the right (page.css). `sort` marks it for sortable headers (page.js). */
export const tableBox = (table, sort = false) => `<div class="tablebox"${sort ? ' data-sort' : ''}><span class="hint" aria-hidden="true">scroll →</span><div class="scroll" tabindex="0">${table}</div></div>`;
/** n of N pips, the current one ringed, then "n of N: name" as text (counted units, never a percent); the pips only repeat the words. */
const phaseHtml = (n, total, name) =>
  `<span class="phase"><span class="pips" aria-hidden="true">${Array.from({ length: total }, (_, i) => `<i${i + 1 < n ? ' class="on"' : i + 1 === n ? ' class="cur"' : ''}></i>`).join('')}</span> <span class="pn">${n} of ${total}${name ? `: ${name.trim()}` : ''}</span></span>`;
const badgeHtml = (html) =>
  html
    .replace(BADGE, (_, k, t) => `<span class="badge b-${k}"><span aria-hidden="true">${BADGES[k]}</span> ${t.trim()}</span>`)
    .replace(PHASE, (m, n, total, name) => (+n >= 1 && +n <= +total && +total <= PHASE_MAX ? phaseHtml(+n, +total, name) : m))
    .replace(SPARK, (m, list) => {
      const v = sparkOk(list);
      return v ? paintSpark(v) : m;
    });

/** ==fact== → a marker-pen highlight; parse.mjs lexes prose with it too, so prose tokens carry it. */
export const MARK = {
  name: 'mark',
  level: 'inline',
  start: (src) => src.indexOf('=='),
  tokenizer(src) {
    const hit = /^==(?=\S)([^=\n]+?)(?<=\S)==(?!=)/.exec(src);
    if (hit) return { type: 'mark', raw: hit[0], tokens: this.lexer.inlineTokens(hit[1]) };
  },
  renderer(t) {
    return `<mark class="hl">${this.parser.parseInline(t.tokens)}</mark>`;
  },
};

/** ctx.cite(id) → citation number (assigned on first use). */
export function makeMd(ctx, design) {
  const cap = design.budgets['table-rows'];
  let whole = false; // a table inside a fold shows every row: the reader already opened it
  const m = new Marked({ gfm: true });
  let inCell = false; // badges apply to text in table cells only, never inside attributes or code
  const inCellDo = (fn) => {
    inCell = true;
    try {
      return fn();
    } finally {
      inCell = false;
    }
  };
  m.use({
    extensions: [MARK],
    renderer: {
      html: (t) => esc(t.text ?? t.raw),
      text(t) {
        const out = t.tokens ? this.parser.parseInline(t.tokens) : t.escaped ? t.text : esc(t.text);
        return inCell ? badgeHtml(out) : out;
      },
      image: (t) => esc(t.text || ''),
      link(t) {
        const inner = this.parser.parseInline(t.tokens);
        if (t.href.startsWith('source:')) {
          const id = t.href.slice(7);
          const n = ctx.cite(id);
          return `${inner ? `${inner} ` : ''}<a class="cite" href="#src-${esc(id)}" aria-label="source ${n}">[${n}]</a>`;
        }
        const u = safeUrl(t.href);
        return u ? `<a href="${esc(u)}"${u.startsWith('http') ? ' rel="noopener noreferrer"' : ''}>${inner}</a>` : inner;
      },
      code: (t) =>
        `<div class="codeblock"><button type="button" class="copy" data-copy>Copy</button><pre><code${t.lang ? ` data-lang="${esc(t.lang)}"` : ''}>${esc(t.text)}</code></pre></div>`,
      table(t) {
        const cell = (c, tag) => `<${tag}${c.align ? ` class="al-${c.align}"` : ''}>${inCellDo(() => this.parser.parseInline(c.tokens))}</${tag}>`;
        const head = `<thead><tr>${t.header.map((c) => cell(c, 'th')).join('')}</tr></thead>`;
        const body = (rows) => `<tbody>${rows.map((r) => `<tr>${r.map((c) => cell(c, 'td')).join('')}</tr>`).join('')}</tbody>`;
        const sort = t.rows.length > cap;
        const table = (rows, s) => tableBox(`<table>${head}${body(rows)}</table>`, s);
        if (whole || !sort) return table(t.rows, sort);
        return `${table(t.rows.slice(0, cap), true)}<details class="more"><summary>${t.rows.length - cap} more rows</summary>${table(t.rows.slice(cap))}</details>`;
      },
    },
  });
  return {
    block: (tokens, all = false) => {
      whole = all;
      try {
        return m.parser(tokens);
      } finally {
        whole = false;
      }
    },
    inline: (text) => m.parseInline(String(text ?? '')),
    cell: (text) => inCellDo(() => m.parseInline(String(text ?? ''))),
  };
}
