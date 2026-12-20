import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parse, splitRow, parseArgs } from '../src/parse.mjs';

const DRAFT = `@meta kind=explainer date=2026-12-11

# How it works {#top}

The answer first. Then one more sentence.

- reason one
- reason two

## Where does data go? {#where fold}

Some prose with a \`code\` span.

\`\`\`
@graph id=not-a-directive
## not a panel
\`\`\`

@graph id=g title="A \\"quoted\\" title"
| group web | Web |
| a | A \\| B | ui | web |
| a > b | calls |
| b | B |
`;

test('blocks keep their source lines; conclusion and reasons are lifted out of the head', () => {
  const { doc, diagnostics } = parse(DRAFT, 'd.vr.md');
  assert.deepEqual(diagnostics, []);
  assert.equal(doc.meta.line, 1);
  assert.equal(doc.metaFirst, true);
  assert.deepEqual(doc.title, { text: 'How it works', id: 'top', line: 3 });
  assert.equal(doc.conclusion.line, 5);
  assert.equal(doc.conclusion.text, 'The answer first. Then one more sentence.');
  assert.deepEqual(doc.reasons.map((r) => r.text), ['reason one', 'reason two']);
  assert.equal(doc.panels.length, 1);
  assert.deepEqual([doc.panels[0].id, doc.panels[0].fold, doc.panels[0].line], ['where', true, 10]);
});

test('fenced code is prose: directive and heading lines inside it are not parsed', () => {
  const { doc } = parse(DRAFT);
  assert.equal(doc.directives.filter((d) => d.name === 'graph').length, 1);
  const code = doc.panels[0].blocks[0].tokens.find((t) => t.type === 'code');
  assert.equal(code.line, 14);
  assert.match(code.text, /@graph id=not-a-directive/);
});

test('graph rows become groups, nodes and edges with their lines; escaped pipes stay in cells', () => {
  const g = parse(DRAFT).doc.directives.find((d) => d.name === 'graph');
  assert.equal(g.args.title, 'A "quoted" title');
  assert.deepEqual(g.graph.groups, [{ id: 'web', label: 'Web', line: 20 }]);
  assert.equal(g.graph.nodes[0].label, 'A | B');
  assert.equal(g.graph.nodes[0].group, 'web');
  assert.deepEqual([g.graph.edges[0].from, g.graph.edges[0].to, g.graph.edges[0].line], ['a', 'b', 22]);
});

test('splitRow and parseArgs edge cases', () => {
  assert.deepEqual(splitRow('| a | | c |'), ['a', '', 'c']);
  assert.deepEqual(splitRow('|a\\|b|'), ['a|b']);
  assert.deepEqual(parseArgs('a=1 b="x y"').args, { a: '1', b: 'x y' });
  assert.match(parseArgs('a=1 loose').error, /cannot read arguments at "loose"/);
  assert.match(parseArgs('a=1 a=2').error, /given twice/);
});

test('a second title and an unknown directive are reported at their lines', () => {
  const { diagnostics } = parse('@meta kind=status\n\n# One\n\nx.\n\n# Two\n\n@nope a=1\n');
  assert.deepEqual(diagnostics.map((d) => [d.line, d.component]), [[7, 'title'], [9, '@nope']]);
});

test('a directive body fence closes only on the same character, at least as long as the opener', () => {
  const t = '@meta kind=plan\n\n# T\n\nA.\n\n@json title="T"\n````json\n```\n~~~~\n````\n\nAfter.\n';
  const { doc, diagnostics } = parse(t);
  assert.deepEqual(diagnostics, []);
  assert.equal(doc.directives.find((d) => d.name === 'json').body.text, '```\n~~~~');
});
