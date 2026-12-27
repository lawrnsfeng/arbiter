// The UML diagram plugins: every src/uml/<name>.plugin.mjs, found by file name and loaded in name order. Dropping a
// plugin file in this folder is all the wiring it needs: the registry, parser, validator, page, twin and design system
// read this list.
//
// A plugin module's default export is:
// {
//   directive: a registry entry { name, describe, args, rows: [{shape, match, cells}], example },
//   rowShape(cells) -> the shape name of one row, or null (the validator reports a row that matches none),
//   build(rows, args) -> model; rows are [{shape, cells, line}] in draft order,
//   check(model, ctx) -> [{line, severity: 'error'|'warning', message, fix}]; ctx = { design },
//   ids(model) -> the element ids @steps may name,
//   render(model, design) -> Promise<{ svg, geometry }>: svg from common.svgRoot, geometry from common.geometry().data,
//   twin(model) -> text-version lines, one fact each,
//   hint?: the status line under the figure before anything is selected (default: select an element to see its links),
//   orthogonal?: true when the diagram routes lines rectilinearly (box diagrams); the corpus test then fails on any
//     slanted segment. Every plugin's lines are checked: they stop at the outline of what they connect and cross
//     nothing else (record each element with geometry.node(..., {shape, area}) so the check knows its outline),
// }
// CSS for a plugin lives in assets/uml/<name>.css; page.mjs inlines every file there.
import { readdirSync } from 'node:fs';

const files = readdirSync(new URL('./', import.meta.url)).filter((f) => f.endsWith('.plugin.mjs')).sort();
// one broken plugin must not take down every report: it is left out, and its error is kept for `vr check` and the tests
export const PLUGIN_ERRORS = [];
const loaded = await Promise.all(
  files.map((f) =>
    import(`./${f}`).then(
      (m) => m.default,
      (e) => {
        PLUGIN_ERRORS.push({ file: f, message: String(e?.message ?? e).split('\n')[0] });
        return null;
      },
    ),
  ),
);
export const PLUGINS = loaded.filter(Boolean);

export const UML = Object.fromEntries(PLUGINS.map((p) => [p.directive.name, p]));
export const UML_DIRECTIVES = PLUGINS.map((p) => p.directive);
