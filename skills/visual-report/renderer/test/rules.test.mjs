import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { check, design, MINIMAL } from './helpers.mjs';
import { makeFixtureRepo } from './fixture-repo.mjs';
import { format } from '../src/validate.mjs';
import { renderTwin } from '../src/twin.mjs';
import { renderPage } from '../src/page.mjs';

let repo;
before(() => (repo = makeFixtureRepo()));
after(() => repo.cleanup());

const lineOf = (text, needle) => text.split('\n').findIndex((l) => l.includes(needle)) + 1;
const msgs = (list) => list.map(format).join('\n');

test('@needs anchor: #id of a panel resolves, a missing # or an unknown id is an error on that row', () => {
  const ok = MINIMAL.status.replace('| 5 GB left |', '| 5 GB left | #log |').replace('@stages', '## Log {#log}\n\n@stages');
  assert.deepEqual(check(ok).errors, []);
  const bare = ok.replace('| #log |', '| log |');
  const e1 = check(bare).errors;
  assert.equal(e1.length, 1, msgs(e1));
  assert.equal(e1[0].line, lineOf(bare, '| log |'));
  assert.match(e1[0].message, /anchor "log" is not a link/);
  const unknown = ok.replace('| #log |', '| #nope |');
  const e2 = check(unknown).errors;
  assert.equal(e2.length, 1, msgs(e2));
  assert.match(e2[0].message, /anchor "#nope" points at no id/);
  assert.match(e2[0].fix, /#log/);
});

test('@needs anchor may name the slug of a panel heading without {#id}', () => {
  const t = MINIMAL.status.replace('| 5 GB left |', '| 5 GB left | #what-ran-so-far |').replace('@stages', '## What ran so far?\n\n@stages');
  assert.deepEqual(check(t).errors, []);
});

test('@changes without @meta base/head is a plain list: no git, no --repo-root, path and note on the page and in the twin', async () => {
  const t = MINIMAL.implementation.replace(' base=main head=feature', '').replace('| src/cart.js |', '| docs/not-in-git.md |');
  const { doc, errors } = check(t, {});
  assert.deepEqual(errors, []);
  const ev = doc.directives.find((d) => d.name === 'changes').evidence;
  assert.deepEqual(ev, { plain: true, rows: [{ path: 'docs/not-in-git.md', note: 'Rounds per line.' }], others: [] });
  const md = renderTwin(doc, { design });
  assert.match(md, /\| File \| Note \|/);
  assert.match(md, /`docs\/not-in-git\.md` \| Rounds per line\./);
  const html = await renderPage(doc, design);
  assert.match(html, /<li class="chg chg-plain"><code class="p">docs\/not-in-git\.md<\/code><span class="note">Rounds per line\.<\/span><\/li>/);
});

test('every git prerequisite is reported in one run: half a range, no --repo-root, @diff without a range', () => {
  const half = `${MINIMAL.implementation.replace(' base=main', '')}\n@diff path=src/cart.js lines=1:9\n`;
  const { errors } = check(half, {});
  const all = msgs(errors);
  assert.match(all, /t\.vr\.md:1: error: @meta: head= without base=/);
  assert.match(all, /@changes: needs --repo-root/);
  assert.match(all, /@diff: needs --repo-root/);
  const plainDiff = `${MINIMAL.explainer}\n@diff path=src/cart.js lines=1:9\n`;
  const e = check(plainDiff, { repoRoot: repo.dir }).errors;
  assert.equal(e.length, 1, msgs(e));
  assert.match(e[0].message, /needs @meta base= and head=/);
});

test('@status state=done while a @trace row is not-met is an error on that row', () => {
  const t = MINIMAL.implementation.replace('| met |', '| not-met |');
  const { errors } = check(t, { repoRoot: repo.dir });
  assert.equal(errors.length, 1, msgs(errors));
  assert.equal(errors[0].line, lineOf(t, '| R1 |'));
  assert.match(errors[0].message, /state=done while R1 is not-met/);
  assert.deepEqual(check(t.replace('state=done', 'state=partial'), { repoRoot: repo.dir }).errors, []);
});

test('a percent-complete number is an error in implementation and status reports', () => {
  const t = MINIMAL.implementation.replace('Tests pass.', 'The work is 90% complete.');
  const { errors } = check(t, { repoRoot: repo.dir });
  assert.equal(errors.length, 1, msgs(errors));
  assert.match(errors[0].message, /percent-complete number "90% complete"/);
  assert.deepEqual(check(MINIMAL.research.replace('Edge crossings', '90% complete edge crossings')).errors, []);
});

test('status: "almost done" and a blocked stage in a folded panel are errors', () => {
  const almost = MINIMAL.status.replace('No errors so far.', 'We are almost done.');
  assert.match(msgs(check(almost).errors), /"almost done"/);
  const folded = MINIMAL.status.replace('@stages', '## Stages {#stages fold}\n\n@stages').replace('| Review | running |', '| Review | blocked |');
  const { errors } = check(folded);
  assert.equal(errors.length, 1, msgs(errors));
  assert.equal(errors[0].line, lineOf(folded, '| Review |'));
  assert.match(errors[0].message, /blocked stage "Review" hidden in a folded panel/);
});

test('explainer: two diagrams in one panel is an error on the second', () => {
  const t = MINIMAL.explainer.replace('@steps', '@sequence id=seq title="Flow"\n| actor a | A |\n| actor b | B |\n| a > b | go |\n\n@steps');
  const { errors } = check(t);
  assert.equal(errors.length, 1, msgs(errors));
  assert.equal(errors[0].line, lineOf(t, '@sequence'));
});

test('a duplicate id names the block that holds it first and suggests a suffixed id', () => {
  const t = MINIMAL.explainer.replace('{#map}', '{#parts}');
  const { errors } = check(t);
  assert.equal(errors.length, 1, msgs(errors));
  assert.match(errors[0].message, /duplicate id "parts": the panel heading \{#parts\} at line \d+ already uses it/);
  assert.match(errors[0].fix, /id=parts-graph/);
});

test('plan: a decide row may run to 12 words; a check row keeps the 8-word limit', () => {
  const twelve = 'Q4. Keep one backup per user, or seven for weekly history?';
  const t = MINIMAL.plan.replace('Keep one backup or seven?', twelve);
  assert.deepEqual(check(t).warnings.filter((w) => /instruction over/.test(w.message)), []);
  const over = MINIMAL.plan.replace('Keep one backup or seven?', `${twelve} Really sure?`);
  assert.match(msgs(check(over).warnings), /instruction over 12 words/);
  const checkRow = MINIMAL.plan.replace('| decide | Keep one backup or seven?', `| check | ${twelve}`);
  assert.match(msgs(check(checkRow).warnings), /instruction over 8 words/);
});

test('@trace: code and test may be empty only while the status is check', () => {
  const pending = MINIMAL.implementation.replace('| R1 | Round per line | met | `cart.js:5` | `cart.test.js` |', '| R1 | Round per line | check |');
  assert.deepEqual(check(pending, { repoRoot: repo.dir }).errors, []);
  const met = pending.replace('| check |', '| met |');
  const { errors } = check(met, { repoRoot: repo.dir });
  assert.deepEqual(errors.map((e) => e.message), ['cell "code" is empty', 'cell "test" is empty']);
});

test('twin: a needs item ending in ? gets no extra period', () => {
  const { doc } = check(MINIMAL.plan);
  const md = renderTwin(doc, { design });
  assert.match(md, /\*\*decide:\*\* Keep one backup or seven\? Changes storage cost/);
  assert.doesNotMatch(md, /\?\./);
});
