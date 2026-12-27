import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parse } from '../src/parse.mjs';
import { validate, format } from '../src/validate.mjs';
import { loadDesign } from '../src/tokens.mjs';
import { UML } from '../src/uml/plugins.mjs';
import { loadCorpus, caseDraft } from '../src/uml/corpus.mjs';
import { checkGeometry, checkEdges } from '../src/uml/common.mjs';

const design = loadDesign();
const cases = loadCorpus();

test('every UML plugin has corpus cases', () => {
  for (const name of Object.keys(UML)) assert.ok(cases.some((c) => c.type === name), `@${name} has no cases in uml-corpus/${name}/`);
});

for (const c of cases)
  test(`UML corpus ${c.type}/${c.name}: valid, rendered, every text inside its box, nothing overlapping`, async () => {
    assert.ok(UML[c.type], `no plugin for @${c.type}`);
    const { doc, diagnostics } = parse(caseDraft(c), c.file);
    const errors = [...diagnostics, ...validate(doc, design, { file: c.file })].filter((d) => d.severity === 'error');
    assert.deepEqual(errors.map(format), []);
    const d = doc.directives.find((x) => x.name === c.type);
    const { svg, geometry } = await UML[c.type].render(d.uml, design);
    assert.match(svg, /^<svg [^>]*class="vr-graph vr-uml/);
    assert.doesNotMatch(svg, /NaN|undefined/);
    assert.deepEqual(checkGeometry(geometry), []);
    // lines stop at the outline of what they connect and cross nothing else; box diagrams route orthogonally
    assert.deepEqual(checkEdges(svg, geometry, { orthogonal: UML[c.type].orthogonal === true }), []);
    assert.ok(UML[c.type].twin(d.uml).length > 0, 'text version is empty');
  });
