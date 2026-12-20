import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync, rmSync, symlinkSync, mkdirSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { check, design, MINIMAL } from './helpers.mjs';
import { format } from '../src/validate.mjs';
import { renderPage } from '../src/page.mjs';
import { renderTwin } from '../src/twin.mjs';

const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64');
let dir;
let outside;
before(() => {
  dir = mkdtempSync(join(tmpdir(), 'vr-blocks-'));
  outside = mkdtempSync(join(tmpdir(), 'vr-outside-'));
  mkdirSync(join(dir, 'docs'));
  writeFileSync(join(dir, 'docs/dot.png'), PNG);
  writeFileSync(join(dir, 'docs/big.png'), Buffer.alloc(design.budgets['image-bytes'] + 1));
  writeFileSync(join(dir, 'docs/settings.json'), '{"retention": 7, "users": ["ana", "bo"], "nested": {"deep": {"x": null}}}');
  writeFileSync(join(dir, 'docs/bad.json'), '{\n  "a": 1,\n  "b": \n}');
  mkdirSync(join(dir, 'docs/d.json'));
  mkdirSync(join(dir, 'docs/dir.png'));
  writeFileSync(join(outside, 'secret.json'), '{"token": "s3cret"}');
  symlinkSync(join(outside, 'secret.json'), join(dir, 'docs/link.json'));
});
after(() => {
  rmSync(dir, { recursive: true, force: true });
  rmSync(outside, { recursive: true, force: true });
});

const msgs = (list) => list.map(format).join('\n');
const lineOf = (text, needle) => text.split('\n').findIndex((l) => l.includes(needle)) + 1;

const PLAN = `@meta kind=plan

# Retention plan waits on two answers

One question and one example are open.

@status state=partial

@needs
| check | E3. No backups: nothing deleted | Unconfirmed example | #e3 |
| decide | Q4. Keep 1 backup or 7? | Storage cost | #q4 |
| fix | Restore the missing index | The sweep scans every row |

## What do you need to answer? {#questions}

@questions
| Q4 | Keep 1 backup or 7? | cost | Seven cost 7x the storage |
| option | Keep 7 | Weekly history |
| option | Keep 1 | Smallest storage | recommended |

## Which examples pin it? {#examples}

@examples
| E3 | a user with no backups | the sweep runs | nothing is deleted | unconfirmed |
| E4 | \`retention=0\` | | the setting is refused | approved |
`;

test('plan: Q and E items render as linkable cards that Needs you links to, decisions numbered before checks', async () => {
  const { doc, errors } = check(PLAN);
  assert.deepEqual(errors, [], msgs(errors));
  const html = await renderPage(doc, design);
  const needs = html.slice(html.indexOf('<section class="needs"'), html.indexOf('</section>'));
  // fix, then decide, then check; one numbering across all three
  assert.deepEqual([...needs.matchAll(/<span class="num" aria-hidden="true">(\d+)<\/span><div>(?:<label class="tick"><input[^>]*><\/label> )?<span class="kind">(\w+)/g)].map((m) => `${m[1]} ${m[2]}`), ['1 fix', '2 decide', '3 check']);
  // only the check gets a box, inside a label that is its 24×24 px hit area
  assert.equal([...needs.matchAll(/<label class="tick"><input type="checkbox" id="need-2" aria-label="done: E3\.[^"]*"><\/label>/g)].length, 1);
  assert.equal([...needs.matchAll(/type="checkbox"/g)].length, 1);
  const css = readFileSync(new URL('../assets/page.css', import.meta.url), 'utf8');
  assert.match(css, /\.need \.tick \{[^}]*min-width: 24px; min-height: 24px;/);
  assert.match(needs, /href="#q4">details<\/a>/);
  assert.match(needs, /href="#e3">details<\/a>/);
  // the target cards exist with those ids; the recommended option is listed first and marked
  assert.match(html, /<li class="q" id="q4"><p class="qh"><span class="qid">Q4<\/span> <b>Keep 1 backup or 7\?<\/b><\/p><p class="qmeta"><span class="axis">axis: cost<\/span> · Seven cost 7x the storage<\/p><ol class="options"><li class="rec"><b>Keep 1<\/b> <span class="recommended">Recommended<\/span>/);
  assert.match(html, /<li class="ex" id="e3"><p class="qh"><span class="qid">E3<\/span> <span class="st st-check">.*?unconfirmed<\/span><\/p><dl class="gwt"><div><dt>Given<\/dt><dd>a user with no backups<\/dd><\/div><div><dt>When<\/dt>/);
  assert.match(html, /<li class="ex" id="e4">.*?<dt>Input<\/dt><dd><code>retention=0<\/code><\/dd><\/div><div><dt>Outcome<\/dt>/);
  const md = renderTwin(doc, { design });
  assert.match(md, /> 1\. \[ \] \*\*fix:\*\*.*\n> 2\. \[ \] \*\*decide:\*\* Q4\..*\n> 3\. \[ \] \*\*check:\*\* E3\./);
  assert.match(md, /\*\*Q4\. Keep 1 backup or 7\?\*\* \(axis: cost\)\nSeven cost 7x the storage\n\n1\. \*\*Keep 1\*\* \(recommended\): Smallest storage\n2\. \*\*Keep 7\*\*: Weekly history/);
  assert.match(md, /\| E3 \| a user with no backups \| the sweep runs \| nothing is deleted \| ○ unconfirmed \|/);
});

test('a non-plan report keeps checks before decisions, numbered as one list', async () => {
  const t = MINIMAL.status.replace('@needs\n', '@needs\n| decide | Keep the tolerance? | Finance asked |\n');
  const { doc, errors } = check(t);
  assert.deepEqual(errors, [], msgs(errors));
  const html = await renderPage(doc, design);
  assert.deepEqual([...html.matchAll(/<span class="num" aria-hidden="true">(\d+)<\/span><div>(?:<label class="tick"><input[^>]*><\/label> )?<span class="kind">(\w+)/g)].map((m) => `${m[1]} ${m[2]}`), ['1 check', '2 decide']);
  assert.match(renderTwin(doc, { design }), /> 1\. \[ \] \*\*check:\*\* Free disk before 18:00\.[^\n]*\n> 2\. \[ \] \*\*decide:\*\* Keep the tolerance\?/);
});

test('@needs: a row starting with an item id must link to a block holding that item', () => {
  // the panel holding Q4 is fine; a panel that does not hold it, no link, or an unknown item are errors on that row
  assert.deepEqual(check(PLAN.replace('| #q4 |', '| #questions |')).errors, []);
  for (const [from, to, re] of [
    ['| #q4 |', '| #examples |', /anchor "#examples" does not hold Q4/],
    ['| Storage cost | #q4 |', '| Storage cost |', /Q4 has no link/],
    ['| E3. No backups', '| E9. No backups', /anchor "#e3" does not hold E9/],
  ]) {
    const t = PLAN.replace(from, to);
    const { errors } = check(t);
    assert.equal(errors.length, 1, msgs(errors));
    assert.match(errors[0].message, re);
    assert.equal(errors[0].line, lineOf(t, to.includes('E9') ? 'E9.' : '| decide |'));
  }
});

test('@questions: each question needs exactly one recommended option; an option needs a question; ids are unique', () => {
  const none = PLAN.replace('| Smallest storage | recommended |', '| Smallest storage |');
  assert.match(msgs(check(none).errors), new RegExp(`:${lineOf(none, '| Q4 |')}: error: @questions: Q4 has 0 recommended options`));
  const two = PLAN.replace('| Weekly history |', '| Weekly history | yes |');
  assert.match(msgs(check(two).errors), /Q4 has 2 recommended options/);
  const orphan = PLAN.replace('| Q4 | Keep 1 backup or 7? | cost | Seven cost 7x the storage |\n', '');
  assert.match(msgs(check(orphan).errors), /an option before any question/);
  const dup = PLAN.replace('| E4 |', '| E3 |');
  assert.match(msgs(check(dup).errors), /duplicate id "e3"/);
  const badAxis = PLAN.replace('| cost |', '| money |');
  assert.match(msgs(check(badAxis).errors), /axis "money" is not allowed/);
});

test('@json: inline and file content render as a tree, open at the top only; the twin gets a json block', async () => {
  const inline = MINIMAL.plan.replace('@needs', '@json title="Saved"\n```json\n{"a": [1, "x<y"], "b": {}}\n```\n\n@needs');
  const { doc, errors } = check(inline);
  assert.deepEqual(errors, [], msgs(errors));
  const html = await renderPage(doc, design);
  assert.match(html, /<figure class="json"><figcaption>Saved<\/figcaption><ul class="jtree"><li><details open><summary><span class="jt">\{ 2 keys \}<\/span><\/summary><ul><li><details><summary><span class="jk">&quot;a&quot;<\/span>: <span class="jt">\[ 2 items \]<\/span><\/summary><ul><li><span class="ji">0<\/span> <span class="jv j-number">1<\/span><\/li><li><span class="ji">1<\/span> <span class="jv j-string">&quot;x&lt;y&quot;<\/span><\/li><\/ul><\/details><\/li><li><span class="jk">&quot;b&quot;<\/span>: <span class="jv">\{\}<\/span><\/li>/);
  assert.match(renderTwin(doc, { design }), /<details><summary>JSON: Saved<\/summary>\n\n```json\n\{\n {2}"a": \[\n {4}1,\n {4}"x<y"\n {2}\],\n {2}"b": \{\}\n\}\n```\n\n<\/details>/);
  const file = MINIMAL.plan.replace('@needs', '@json title="Settings" path=docs/settings.json\n\n@needs');
  const f = check(file, { repoRoot: dir });
  assert.deepEqual(f.errors, [], msgs(f.errors));
  assert.match(await renderPage(f.doc, design), /<figcaption>Settings <code>docs\/settings\.json<\/code><\/figcaption>.*&quot;retention&quot;.*&quot;deep&quot;/s);
});

test('@json errors: bad JSON at its line, over the byte budget, no content, both contents, outside --repo-root', () => {
  const bad = MINIMAL.plan.replace('@needs', '@json title="T"\n```json\n{\n  "a": 1,\n  "b": \n}\n```\n\n@needs');
  const e = check(bad).errors;
  assert.equal(e.length, 1, msgs(e));
  assert.match(e[0].message, /not valid JSON/);
  assert.equal(e[0].line, lineOf(bad, '}'));
  const big = MINIMAL.plan.replace('@needs', `@json title="T"\n\`\`\`json\n"${'x'.repeat(design.budgets['json-bytes'])}"\n\`\`\`\n\n@needs`);
  assert.match(msgs(check(big).errors), /bytes; at most 16384/);
  assert.match(msgs(check(MINIMAL.plan.replace('@needs', '@json title="T"\n\n@needs')).errors), /@json: has no content/);
  assert.match(msgs(check(MINIMAL.plan.replace('@needs', '@json title="T" path=docs/settings.json\n```json\n{}\n```\n\n@needs'), { repoRoot: dir }).errors), /has both path= and a fenced block/);
  assert.match(msgs(check(MINIMAL.plan.replace('@needs', '@json title="T" path=docs/link.json\n\n@needs'), { repoRoot: dir }).errors), /is outside --repo-root/);
  assert.match(msgs(check(MINIMAL.plan.replace('@needs', '@json title="T" path=docs/settings.json\n\n@needs')).errors), /needs --repo-root/);
});

test('@image: inlined as a data URI with its alt (no request leaves the page); twin names the path', async () => {
  const t = MINIMAL.plan.replace('@needs', '@image path=docs/dot.png alt="A blue dot" caption="The *dot*"\n\n@needs');
  const { doc, errors } = check(t, { repoRoot: dir });
  assert.deepEqual(errors, [], msgs(errors));
  const html = await renderPage(doc, design);
  assert.ok(html.includes(`<figure class="image"><img src="data:image/png;base64,${PNG.toString('base64')}" alt="A blue dot" loading="lazy"><figcaption>The <em>dot</em></figcaption></figure>`));
  assert.match(html, /img-src data:/);
  assert.doesNotMatch(html, /src="(?!data:)/);
  assert.match(renderTwin(doc, { design }), /\*\*Image:\*\* A blue dot \(The \*dot\*\): `docs\/dot\.png`/);
  const abs = check(MINIMAL.plan.replace('@needs', `@image path=${join(dir, 'docs/dot.png')} alt="Dot"\n\n@needs`));
  assert.deepEqual(abs.errors, [], msgs(abs.errors));
});

test('@image errors: alt missing or empty, over the per-image and per-page budgets, an unknown type', () => {
  const img = (args) => MINIMAL.plan.replace('@needs', `${args}\n\n@needs`);
  assert.match(msgs(check(img('@image path=docs/dot.png'), { repoRoot: dir }).errors), /argument "alt" is required/);
  assert.match(msgs(check(img('@image path=docs/dot.png alt=""'), { repoRoot: dir }).errors), /alt= is empty/);
  assert.match(msgs(check(img('@image path=docs/big.png alt="Big"'), { repoRoot: dir }).errors), /307201 bytes; at most 307200 per image/);
  assert.match(msgs(check(img('@image path=docs/settings.json alt="No"'), { repoRoot: dir }).errors), /not an image this page can inline/);
  const perPage = Math.ceil(design.budgets['page-image-bytes'] / PNG.length) + 1;
  const page = check(img(Array.from({ length: perPage }, () => '@image path=docs/dot.png alt="Dot"').join('\n')), { repoRoot: dir });
  assert.match(msgs(page.errors), /per page/);
});

test('@trace cells carry their column label for the phone card layout; empty code and test are marked', async () => {
  const { doc } = check(MINIMAL.plan.replace('@needs', '@trace\n| AC1 | Keeps the newest | check |\n\n@needs'));
  const html = await renderPage(doc, design);
  assert.match(html, /<td data-label="ID"><code>AC1<\/code><\/td><td data-label="Requirement">Keeps the newest<\/td><td data-label="Status">.*?<\/td><td data-label="Code" class="empty"><\/td><td data-label="Test" class="empty"><\/td>/);
  assert.match(html, /<div class="tablebox"><span class="hint" aria-hidden="true">scroll →<\/span><div class="scroll" tabindex="0"><table class="trace cards">/);
});

test('a path= naming a directory is an error on its line, and the run keeps its other diagnostics', () => {
  const t = MINIMAL.plan.replace('@needs', '@json title="T" path=docs/d.json\n\n@image path=docs/dir.png alt="Dir"\n\n@needs\n| fix | Restore it | x | #nowhere |');
  const e = check(t, { repoRoot: dir }).errors;
  assert.deepEqual(e.filter((x) => /is not a file/.test(x.message)).map((x) => [x.line, x.component, x.message]), [
    [lineOf(t, '@json'), '@json', 'docs/d.json is not a file'],
    [lineOf(t, '@image'), '@image', 'docs/dir.png is not a file'],
  ]);
  assert.match(msgs(e), /anchor "#nowhere" points at no id/);
});

test('@needs links to a diagram or a source land on the ids the page renders', async () => {
  const t = MINIMAL.explainer.replace('## What are the parts?', `@needs
| check | Read the parts diagram | It moved | #parts |
| check | Open the paper | Cited | #p97 |
| check | Walk the tour | Steps | #tour |

@source id=p97 title="Purchase 1997" url=https://link.springer.com/chapter/10.1007/3-540-63938-1_67 checked="abstract"

[Purchase](source:p97) found it.

## What are the parts?`);
  const { doc, errors } = check(t);
  assert.deepEqual(errors, [], msgs(errors));
  const html = await renderPage(doc, design);
  const needs = html.slice(html.indexOf('<section class="needs"'), html.indexOf('</section>'));
  const hrefs = [...needs.matchAll(/class="more" href="#([\w-]+)"/g)].map((m) => m[1]);
  assert.deepEqual(hrefs, ['fig-parts', 'src-p97', 'tour']);
  for (const id of hrefs) assert.match(html, new RegExp(`id="${id}"`), `#${id} has no target`);
});
