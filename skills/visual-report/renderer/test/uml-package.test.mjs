import { test } from 'node:test';
import assert from 'node:assert/strict';
import { check, design } from './helpers.mjs';
import { UML } from '../src/uml/plugins.mjs';
import { checkGeometry } from '../src/uml/common.mjs';

const P = UML.packages;
const draft = (rows) => `@meta kind=explainer date=2026-12-27\n\n# Packages\n\nOne diagram.\n\n## How? {#how}\n\n@packages id=p title="Packages"\n${rows.trim()}\n`;
const model = (rows) => check(draft(rows)).doc.directives.find((d) => d.name === 'packages').uml;
const errors = (rows) => check(draft(rows)).errors.map((e) => e.message);

const LAYERS = `
| package app | Application |
| package web | Web | app |
| class ctl | + Controller | web |
| package domain | Domain | app |
| interface repo | + Repository | domain |
| class rules | - Rules | domain |
| package data | Data | app |
| class sql | + SqlRepository | data |
| package util | Utilities |
| web ..> domain | «import» |
| data ..> domain | «access» |
| sql ..|> repo |
| app ..> util | «import» |
`;

test('packages with contents hold their elements; the name sits in the tab, a name-only package names its body', async () => {
  const { svg, geometry } = await P.render(model(LAYERS), design);
  assert.deepEqual(checkGeometry(geometry), []);
  const by = Object.fromEntries(geometry.nodes.map((n) => [n.id, n]));
  const inside = (a, b) => a.x >= b.x && a.y >= b.y && a.x + a.w <= b.x + b.w && a.y + a.h <= b.y + b.h;
  for (const [child, parent] of [['web', 'app'], ['domain', 'app'], ['data', 'app'], ['ctl', 'web'], ['repo', 'domain'], ['sql', 'data']]) {
    assert.ok(inside(by[child], by[parent]), `${child} inside ${parent}`);
    assert.equal(by[child].parent, parent);
  }
  const nameY = (name) => geometry.texts.find((t) => t.str === name).y;
  assert.ok(nameY('Web') < by.ctl.y, 'a full package names itself in the tab, above its contents');
  assert.ok(nameY('Utilities') > by.util.y + 12, 'a name-only package names itself in the body, under the tab');
  assert.match(svg, />«import»</);
  assert.match(svg, />«access»</);
  assert.match(svg, /class="edge dashed c-realization" data-from="sql" data-to="repo"/);
});

test('containment with the circle-plus: one mark at the owner for everything it nests', async () => {
  const { svg, geometry } = await P.render(model('| package pay | Payments |\n| package gw | Gateways |\n| package led | Ledger |\n| class svc | + Service |\n| pay +-- gw |\n| pay +-- led |\n| pay +-- svc |'), design);
  assert.deepEqual(checkGeometry(geometry), []);
  const starts = new Set([...svg.matchAll(/class="edge c-nesting"[^>]* d="M([\d.]+) ([\d.]+)/g)].map((m) => `${m[1]},${m[2]}`));
  assert.equal(starts.size, 1);
  assert.match(svg, /c-nesting"[^>]*marker-start="url\(#uml-p-circle\)"/);
});

test('check reports nesting errors', () => {
  const e = errors(`
| package a | A | ghost |
| class c | C |
| package b | B | c |
| package x | X | y |
| package y | Y | x |
| package z | Z |
| package w | W | z |
| z +-- w |
| c +-- z |
| a -() b | Port |
`);
  for (const w of [/inside unknown package "ghost"/, /which is a class, not a package/, /ends up inside itself/, /nested with \+-- as well/, /only a package owns with the circle-plus/, /balls and sockets belong in @classes/])
    assert.ok(e.some((m) => w.test(m)), `${w} not in ${JSON.stringify(e)}`);
});

test('the text version gives each package, what it holds and each dependency', () => {
  const lines = P.twin(model('| package a | App | | model |\n| class c | + Order | a |\n| package u | Util |\n| a ..> u | «import» |'));
  assert.deepEqual(lines, ['App: package «model»', '+ Order: class, in App', 'Util: package', 'App depends on Util «import»']);
});

test('the directive example renders cleanly', async () => {
  const { doc, errors: errs, warnings } = check(`@meta kind=explainer date=2026-12-27\n\n# Example\n\nOne diagram.\n\n## How? {#how}\n\n${P.directive.example}\n`);
  assert.deepEqual([...errs, ...warnings].filter((d) => d.component === '@packages'), []);
  const { geometry } = await P.render(doc.directives.find((d) => d.name === 'packages').uml, design);
  assert.deepEqual(checkGeometry(geometry), []);
});
