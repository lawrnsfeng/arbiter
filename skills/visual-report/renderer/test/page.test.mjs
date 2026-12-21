import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { check, design, MINIMAL } from './helpers.mjs';
import { makeFixtureRepo } from './fixture-repo.mjs';
import { renderPage } from '../src/page.mjs';
import { renderTwin, START, END, LIMIT } from '../src/twin.mjs';

let repo;
before(() => (repo = makeFixtureRepo()));
after(() => repo.cleanup());

const HOSTILE = '</script><img src=x onerror=alert(1)>';

async function render(text) {
  const { doc, errors } = check(text, { repoRoot: repo.dir });
  assert.deepEqual(errors, []);
  return { doc, html: await renderPage(doc, design) };
}

test('hostile text in a node label, a claim, a change note and a step stays escaped', async () => {
  const pr = MINIMAL.pr.replace('| total | Total |', '| total | `' + HOSTILE + '` |').replace('| src/cart.js | Rounds per line. |', '| src/cart.js | `' + HOSTILE + '` |').replace('| Total sums |', '| `' + HOSTILE + '` |');
  const research = MINIMAL.research.replace('| Crossings dominate. |', '| `' + HOSTILE + '` |');
  for (const t of [pr, research]) {
    const md = renderTwin((await render(t)).doc, { design });
    assert.doesNotMatch(md.replace(/`[^`\n]*`/g, ''), /<img|<\/script/); // inside code spans HTML is inert
    const { html } = await render(t);
    assert.doesNotMatch(html, /<img/);
    assert.equal((html.match(/<script>/g) || []).length, 1);
    assert.match(html, /&lt;\/script&gt;&lt;img src=x onerror=alert\(1\)&gt;/);
  }
});

test('no style attributes; CSP hashes match the inlined CSS and JS', async () => {
  for (const kind of Object.keys(MINIMAL)) {
    const { html } = await render(MINIMAL[kind]);
    assert.doesNotMatch(html, /\sstyle=/, kind);
    const css = html.match(/<style>([\s\S]*?)<\/style>/)[1];
    const js = html.match(/<script>([\s\S]*?)<\/script>/)[1];
    const h = (s) => createHash('sha256').update(s, 'utf8').digest('base64');
    assert.ok(html.includes(`style-src 'sha256-${h(css)}'`), kind);
    assert.ok(html.includes(`script-src 'sha256-${h(js)}'`), kind);
    assert.match(html, /default-src 'none'/);
  }
});

test('a PR page has no status chip even with a status-like value elsewhere; an implementation page has one', async () => {
  const pr = (await render(MINIMAL.pr)).html;
  assert.doesNotMatch(pr.slice(pr.indexOf('<header'), pr.indexOf('</header>')), /class="st st-/);
  const impl = (await render(MINIMAL.implementation)).html;
  assert.match(impl.slice(impl.indexOf('<header'), impl.indexOf('</header>')), /class="st st-done"><span class="g" aria-hidden="true">✔<\/span> done/);
});

test('a diagram with steps in the same panel renders as a tour with node hooks', async () => {
  const { html } = await render(MINIMAL.pr);
  assert.match(html, /<div class="tour"><div class="tour-fig"><figure class="diagram fig-graph" id="fig-flow">/);
  assert.match(html, /<li data-node="cart" tabindex="0">/);
  assert.match(html, /id="flow-cart" data-node="cart"/);
  assert.match(html, /<summary>Text version<\/summary>/);
});

test('citations are numbered by first use and link to the sources list', async () => {
  const { html } = await render(MINIMAL.research);
  assert.match(html, /href="#src-p97" aria-label="source 1">\[1\]/);
  assert.match(html, /<li id="src-p97"><b>Purchase 1997<\/b>/);
});

test('twin: markers, IMPORTANT alert for needs, no glyph on a PR title', async () => {
  const { doc } = await render(MINIMAL.status);
  const md = renderTwin(doc, { design });
  assert.ok(md.startsWith(`${START}\n`) && md.trimEnd().endsWith(END));
  assert.match(md, /> \[!IMPORTANT\]\n> \*\*Needs you\*\*/);
  assert.match(md, /> 1\. \[ \] \*\*check:\*\* Free disk before 18:00/);
  assert.match(md, /^### ◐ running: Benchmark is running$/m);
  const pr = renderTwin((await render(MINIMAL.pr)).doc, { design });
  assert.match(pr, /^### Cart rounding per line$/m);
  assert.doesNotMatch(pr, /IMPORTANT/);
  assert.match(pr, /\| `src\/cart\.js` \| ~ modified \| \+7 −3 \| Rounds per line\. \|/);
});

test('twin: a hard cut inside a code fence closes the fence before the end marker', async () => {
  const fence = "```\n" + Array.from({ length: 4000 }, (_, i) => `x = ${i}  # filler line`).join("\n") + "\n```";
  const md = renderTwin((await render(`${MINIMAL.explainer}\n## Body {#body}\n\n${fence}\n`)).doc, { design });
  assert.ok(md.length <= LIMIT);
  assert.equal((md.match(/^```/gm) || []).length % 2, 0);
  assert.match(md, /\n```\n\nTruncated: open the HTML report\.\n<!-- visual-report:end -->\n$/);
});

test('twin: a cut inside a ~~~ fence closes it, and quoted markers cannot end the block', async () => {
  const fence = "~~~python\n" + Array.from({ length: 4000 }, (_, i) => `x = ${i}  # filler line`).join("\n") + "\n~~~";
  const md = renderTwin((await render(`${MINIMAL.explainer}\n## Body {#body}\n\nQuoted: \`<!-- visual-report:end -->\`.\n\n${fence}\n`)).doc, { design });
  assert.match(md, /\n~~~\n\nTruncated: open the HTML report\.\n<!-- visual-report:end -->\n$/);
  assert.equal(md.split("<!-- visual-report:end -->").length - 1, 1);
});

test('badges never rewrite link targets', async () => {
  const t = MINIMAL.research.replace('| Licence |', '| Licence |').replace('@options', '@compare columns="A"\n| see | [doc](https://x.test/{good:y}) {good:ok} |\n\n@options');
  const { html } = await render(t);
  assert.match(html, /href="https:\/\/x\.test\/\{good:y\}"/);
  assert.match(html, /<span class="badge b-good"><span aria-hidden="true">✔<\/span> ok<\/span>/);
});

test('twin: over the size limit, folded panels go first, then a hard cut with a pointer to the HTML', async () => {
  const big = (n) => Array.from({ length: n }, (_, i) => `Paragraph ${i} ${'word '.repeat(20)}.`).join('\n\n');
  const t1 = `${MINIMAL.explainer}\n## Appendix {#appendix fold}\n\n${big(700)}\n`;
  const md1 = renderTwin((await render(t1)).doc, { design });
  assert.ok(md1.length <= LIMIT);
  assert.doesNotMatch(md1, /Paragraph 5 /);
  assert.match(md1, /Truncated: open the HTML report\./);
  const t2 = `${MINIMAL.explainer}\n## Body {#body}\n\n${big(700)}\n`;
  const md2 = renderTwin((await render(t2)).doc, { design });
  assert.ok(md2.length <= LIMIT);
  assert.match(md2, /Truncated: open the HTML report\.\n<!-- visual-report:end -->\n$/);
});

test('twin escapes plain-text arguments printed in its tables and meta line', async () => {
  const t = MINIMAL.research.replace('@meta kind=research', '@meta kind=research repo="</sub><b>x</b>"').replace('@options', '@compare columns="A,<b>B</b>"\n| c | 1 | 2 |\n\n@options');
  const md = renderTwin((await render(t)).doc, { design });
  assert.doesNotMatch(md, /<b>|<\/sub><b>/);
  assert.match(md, /&lt;b&gt;B&lt;\/b&gt;/);
});

const ABOUT = MINIMAL.pr.replace(
  '@steps id=tour diagram=flow',
  '@about diagram=flow\n| cart | note | Rounds each **line**. |\n| cart | ask | Does the total move? | By at most a cent. |\n| total | open | Should totals cache? |\n\n@steps id=tour diagram=flow',
);

test('a graph gets a component panel: change list, links both ways, notes, questions and an Ask button', async () => {
  const { html, doc } = await render(ABOUT);
  const panel = html.slice(html.indexOf('<aside class="inspector"'), html.indexOf('</aside>'));
  assert.match(panel, /<ol class="ledger"[^>]*><li class="ch-modified"><span class="num">1<\/span>.*?<a href="#flow-cart" data-select="cart">Cart<\/a><span class="lnote">Rounds each <strong>line<\/strong>\.<\/span>/);
  const cart = panel.slice(panel.indexOf('<li class="comp" data-node="cart">'), panel.indexOf('<li class="comp" data-node="total">'));
  assert.match(cart, /<span class="ktag">~ CHANGED · MODULE<\/span>Cart<\/h3>/);
  assert.match(cart, /<b>Sends to<\/b> <a href="#flow-total" data-select="total">Total<\/a> <span class="elab">\(sums lines\)<\/span>/);
  assert.doesNotMatch(cart, /Receives from/);
  assert.match(cart, /<dt>Does the total move\?<\/dt><dd>By at most a cent\.<\/dd>/);
  assert.match(cart, /data-ask>Ask about this<\/button>/);
  const total = panel.slice(panel.indexOf('<li class="comp" data-node="total">'));
  assert.match(total, /<b>Receives from<\/b> <a href="#flow-cart"/);
  assert.match(total, /Should totals cache\? <em>open question<\/em>/);
  const md = renderTwin(doc, { design });
  assert.match(md, /<summary>Components: Total flow<\/summary>\n\n- \*\*Cart\*\*\n  - Rounds each \*\*line\*\*\.\n  - Q: Does the total move\? A: By at most a cent\.\n- \*\*Total\*\*\n  - Open question: Should totals cache\?/);
});

test('@about must point at a graph and at its nodes; raw HTML in a note is an error', () => {
  const bad = (rows, diagram = 'flow') => check(MINIMAL.pr.replace('@steps id=tour diagram=flow', `@about diagram=${diagram}\n${rows}\n\n@steps id=tour diagram=flow`), { repoRoot: repo.dir }).errors.map((e) => e.message);
  assert.deepEqual(bad('| nope | note | x |'), ['unknown node "nope" in flow']);
  assert.deepEqual(bad('| cart | note | x |', 'nowhere'), ['diagram "nowhere" does not exist']);
  assert.deepEqual(bad('| cart | hint | x |'), ['cannot tell what row "cart" is']);
  assert.deepEqual(bad('| cart | ask | why? |'), ['ask row has 3 cells, expected 4']);
  assert.deepEqual(bad('| cart | note | <b>x</b> |'), ['raw HTML is not allowed']);
});
