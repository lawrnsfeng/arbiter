// Markdown → HTML for prose and cells, with the report's link, citation, badge and table rules.
import { Marked } from 'marked';
import { esc, safeUrl } from './escape.mjs';

const BADGE = /\{(good|caution|bad):([^}]*)\}/g;
const BADGE_GLYPH = { good: '✔', caution: '▲', bad: '✖' };
/** A table that scrolls inside its own box; the hint shows while more of it is off to the right (page.css). */
export const tableBox = (table) => `<div class="tablebox"><span class="hint" aria-hidden="true">scroll →</span><div class="scroll" tabindex="0">${table}</div></div>`;
const badgeHtml = (html) => html.replace(BADGE, (_, k, t) => `<span class="badge b-${k}"><span aria-hidden="true">${BADGE_GLYPH[k]}</span> ${t.trim()}</span>`);

/** ctx.cite(id) → citation number (assigned on first use). */
export function makeMd(ctx, design) {
  const cap = design.budgets['table-rows'];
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
        const table = (rows) => tableBox(`<table>${head}${body(rows)}</table>`);
        if (t.rows.length <= cap) return table(t.rows);
        return `${table(t.rows.slice(0, cap))}<details class="more"><summary>${t.rows.length - cap} more rows</summary>${table(t.rows.slice(cap))}</details>`;
      },
    },
  });
  return {
    block: (tokens) => m.parser(tokens),
    inline: (text) => m.parseInline(String(text ?? '')),
    cell: (text) => inCellDo(() => m.parseInline(String(text ?? ''))),
  };
}
