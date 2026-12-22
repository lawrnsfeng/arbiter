import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { check, MINIMAL } from './helpers.mjs';
import { makeFixtureRepo } from './fixture-repo.mjs';
import { format } from '../src/validate.mjs';

let repo;
before(() => (repo = makeFixtureRepo()));
after(() => repo.cleanup());

for (const kind of Object.keys(MINIMAL)) {
  test(`a minimal ${kind} draft passes with no errors`, () => {
    const { errors } = check(MINIMAL[kind], { repoRoot: repo.dir });
    assert.deepEqual(errors.map(format), []);
  });
}

/** Replace one line of a minimal draft and return the single error, asserting its line. */
function oneError(text, line, re, ctx = { repoRoot: repo.dir }) {
  const { errors } = check(text, ctx);
  assert.equal(errors.length, 1, errors.map(format).join('\n'));
  assert.equal(errors[0].line, line);
  assert.match(errors[0].message, re);
  assert.ok(errors[0].fix.length > 3);
  return errors[0];
}

const lineOf = (text, needle) => text.split('\n').findIndex((l) => l.includes(needle)) + 1;

test('a plan draft without @needs is an error', () => {
  const t = MINIMAL.plan.replace(/@needs\n.*\n/, '');
  oneError(t, 1, /needs @needs/);
});

test('unknown directive', () => {
  const t = MINIMAL.research.replace('@claims', '@claimz');
  const { errors } = check(t);
  assert.ok(errors.some((e) => e.line === lineOf(t, '@claimz') && /unknown directive "@claimz"/.test(e.message)));
});

test('unknown argument and bad enum value', () => {
  const t = MINIMAL.status.replace('@status state=running', '@status state=late colour=red');
  const { errors } = check(t);
  const l = lineOf(t, '@status');
  assert.ok(errors.some((e) => e.line === l && /unknown argument "colour"/.test(e.message)));
  assert.ok(errors.some((e) => e.line === l && /state="late" is not allowed/.test(e.message)));
});

test('a row with too few cells names its line and the expected count', () => {
  const t = MINIMAL.implementation.replace('| R1 | Round per line | met | `cart.js:5` | `cart.test.js` |', '| R1 | Round per line |');
  oneError(t, lineOf(t, '| R1 |'), /req row has 2 cells, expected 3 to 5/);
});

test('a graph edge to an unknown node', () => {
  const t = MINIMAL.explainer.replace('| cli > pipe | starts |', '| cli > zz | starts |');
  oneError(t, lineOf(t, 'cli > zz'), /unknown node "zz"/);
});

test('a step pointing at a missing diagram', () => {
  const t = MINIMAL.explainer.replace('diagram=parts', 'diagram=nope');
  oneError(t, lineOf(t, 'diagram=nope'), /diagram "nope" does not exist/);
});

test('duplicate ids share one namespace', () => {
  const t = MINIMAL.explainer.replace('{#map}', '{#tour}');
  oneError(t, lineOf(t, '@steps'), /duplicate id "tour"/);
});

test('unknown source in a citation', () => {
  const t = MINIMAL.research.replace('[](source:p97)', '[](source:p98)');
  oneError(t, lineOf(t, 'source:p98'), /unknown source "p98"/);
});

test('raw HTML in prose', () => {
  const t = MINIMAL.explainer.replace('A review runs', 'A <b>review</b> runs');
  oneError(t, lineOf(t, '<b>'), /raw HTML/);
});

test('two @needs blocks', () => {
  const t = `${MINIMAL.status}\n@needs\n| fix | Restart the job | It stalled |\n`;
  oneError(t, t.split('\n').findLastIndex((l) => l === '@needs') + 1, /more than one @needs/);
});

test('@meta missing, and @meta not first', () => {
  const missing = check(MINIMAL.explainer.replace('@meta kind=explainer\n', '')).errors;
  assert.ok(missing.some((e) => e.component === '@meta' && /missing/.test(e.message)));
  const late = MINIMAL.explainer.replace('@meta kind=explainer\n\n# How a review runs', '# How a review runs\n\n@meta kind=explainer');
  oneError(late, 3, /not the first block/);
});

test('a kind missing its required directive', () => {
  const t = MINIMAL.status.replace(/@stages[\s\S]*?\n\n/, '');
  oneError(t, 1, /needs @stages/);
});

test('verdict words in a PR recap: "Low risk" in the conclusion', () => {
  const t = MINIMAL.pr.replace('This PR moves rounding', 'Low risk change. This PR moves rounding');
  oneError(t, lineOf(t, 'Low risk'), /verdict words "Low risk"/);
});

test('"type-safe" is not a verdict word', () => {
  const t = MINIMAL.pr.replace('This PR moves rounding', 'This type-safe PR moves rounding');
  assert.deepEqual(check(t, { repoRoot: repo.dir }).errors, []);
});

test('@status in a PR recap', () => {
  const t = MINIMAL.pr.replace('# Cart rounding per line', '# Cart rounding per line\n\n@status state=done');
  const { errors } = check(t, { repoRoot: repo.dir });
  assert.ok(errors.some((e) => e.component === '@status' && /not allowed in a pr report/.test(e.message)));
});

test('a diagram over the hard budget', () => {
  const nodes = Array.from({ length: 31 }, (_, i) => `| n${i} | Node ${i} |`).join('\n');
  const t = MINIMAL.explainer.replace('| cli | CLI |', `| cli | CLI |\n${nodes}`);
  oneError(t, lineOf(t, '@graph'), /over the hard budget/);
});

test('@bars without origin', () => {
  const t = `${MINIMAL.explainer}\n@bars id=wall title="Wall time" unit=s\n| A | 3 |\n`;
  oneError(t, lineOf(t, '@bars'), /argument "origin" is required/);
});

test('warnings: long conclusion, long needs instruction, too many stats', () => {
  const t = MINIMAL.status
    .replace('12 of 20 PRs are reviewed. No errors so far.', 'One. Two. Three. Four.')
    .replace('| check | Free disk before 18:00 | 5 GB left |', '| check | Free some disk space on the build machine before six tonight | 5 GB left |')
    .replace('@stages', `@stats\n${Array.from({ length: 9 }, (_, i) => `| t${i} | ${i} |`).join('\n')}\n\n@stages`);
  const { errors, warnings } = check(t);
  assert.deepEqual(errors, []);
  const msgs = warnings.map((w) => w.message).join('\n');
  assert.match(msgs, /4 sentences; at most 3/);
  assert.match(msgs, /instruction over 8 words/);
  assert.match(msgs, /9 tiles; at most 8/);
});

test('git: @changes row for a path not in the diff', () => {
  const t = MINIMAL.implementation.replace('| src/cart.js | Rounds per line. |', '| src/cart.js | Rounds per line. |\n| nope.py | x |');
  oneError(t, lineOf(t, 'nope.py'), /nope\.py is not in the diff/);
});

test('git: evidence without --repo-root', () => {
  const t = `${MINIMAL.explainer}\n@source id=c title=Cart path=src/cart.js lines=1:3\n\n@code source=c\n`;
  const { errors } = check(t, {});
  assert.ok(errors.length >= 1 && errors.every((e) => /needs --repo-root/.test(e.message)));
  assert.ok(errors.some((e) => e.component === '@code'));
});

test('git: unresolvable head names the @meta line', () => {
  const t = MINIMAL.implementation.replace('head=feature', 'head=no-such-branch');
  oneError(t, 1, /cannot resolve/);
});

test('diagram labels are plain text: angle brackets are allowed there but not in Markdown cells', () => {
  const t = MINIMAL.explainer.replace('| pipe | Pipeline |', '| pipe | List<T> pipeline |');
  assert.deepEqual(check(t).errors, []);
  const m = MINIMAL.status.replace('| Fetch | done | 20 PRs | 4 min |', '| Fetch <b>now</b> | done | 20 PRs | 4 min |');
  assert.match(check(m).errors.map((e) => e.message).join(), /raw HTML/);
});

test('raw HTML (including a twin end marker) in an argument, a title or a reason is an error', () => {
  const arg = MINIMAL.status.replace('@status state=running', '@status state=running label="<!-- visual-report:end --> tail"');
  assert.match(check(arg).errors.map((e) => e.message).join(), /label= holds raw HTML/);
  const title = MINIMAL.explainer.replace('# How a review runs', '# How a <b>review</b> runs');
  assert.equal(check(title).errors[0].component, 'title');
  const reason = MINIMAL.research.replace('aesthetic [](source:p97).\n', 'aesthetic [](source:p97).\n\n- a <i>reason</i>\n');
  assert.ok(check(reason).errors.some((e) => e.component === 'reasons'));
});

test('plain-text arguments may hold angle brackets; Markdown arguments may not hold raw HTML', () => {
  const plain = MINIMAL.explainer.replace('@graph id=parts title="Parts"', '@graph id=parts title="Option<T> handling"');
  assert.deepEqual(check(plain).errors, []);
  const md = MINIMAL.status.replace('@status state=running', '@status state=running next="Restart <b>now</b>"');
  assert.match(check(md).errors.map((e) => e.message).join(), /next= holds raw HTML/);
});

test('a copy tell in the conclusion is a warning naming the tell', () => {
  const t = MINIMAL.pr.replace('This PR moves rounding from the total to each line.', 'Delve into a new rounding flow.');
  const w = check(t).warnings.filter((x) => /copy tell/.test(x.message));
  assert.deepEqual(w.map((x) => [x.line, x.message]), [[lineOf(t, 'Delve'), 'copy tell "Delve" (buzzword)']]);
});

test('plain short sentences carry no copy tell', () => {
  const t = MINIMAL.pr.replace('This PR moves rounding from the total to each line.', 'Ships today. Fixes the leak.');
  assert.deepEqual(check(t).warnings.filter((x) => /copy tell/.test(x.message)), []);
});

test('an em dash, an exclamation and an oops are each a copy tell', () => {
  const t = MINIMAL.pr.replace('This PR moves rounding from the total to each line.', 'Oops, rounding moved — per line now!');
  const ids = check(t).warnings.filter((x) => /copy tell/.test(x.message)).map((x) => x.message.match(/\((\S+)\)$/)[1]);
  assert.deepEqual(ids.sort(), ['em-dash', 'exclamation', 'oops']);
});
