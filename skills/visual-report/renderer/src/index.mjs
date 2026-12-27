// visual-report's public API: a draft's text in; diagnostics, the offline HTML page and its Markdown twin out.
// Rendering only: no files written, no network, no git writes. The CLI (bin/vr.mjs) is the delivery layer on top
// (output folders, --copy-to and pruning, pr-attach); arbiter and agents call either.
import { parse } from './parse.mjs';
import { validate, format } from './validate.mjs';
import { loadDesign, DEFAULT_DESIGN, themes } from './tokens.mjs';
import { renderPage, prepareDiagrams } from './page.mjs';
import { renderTwin } from './twin.mjs';
import { spec } from './registry.mjs';
import { umlManifest } from './uml/manifest.mjs';
import { PLUGIN_ERRORS } from './uml/plugins.mjs';

export { format, spec, umlManifest, themes, DEFAULT_DESIGN };

/**
 * Parse and validate a draft. opts: { file (for diagnostics), design (a loaded design), designPath, theme, repoRoot
 * (for @code, @diff, @source path=, @changes) }. Returns { doc, design, diagnostics, errors }; diagnostics are sorted by
 * line and include layout warnings when the draft has no errors.
 */
export async function check(text, opts = {}) {
  const file = opts.file ?? 'draft.vr.md';
  const design = opts.design ?? loadDesign(opts.designPath ?? DEFAULT_DESIGN, { theme: opts.theme });
  const { doc, diagnostics } = parse(text, file);
  // a plugin that failed to load is left out; say so, since a draft using its directive then reads as unknown
  const broken = PLUGIN_ERRORS.map((e) => ({ file, line: 1, severity: 'warning', component: 'renderer', message: `UML plugin ${e.file} failed to load (${e.message}); its directive is unavailable`, fix: 'fix the plugin; reports that do not use it still render' }));
  const all = [...broken, ...diagnostics, ...validate(doc, design, { file, repoRoot: opts.repoRoot })];
  const errors = all.filter((d) => d.severity === 'error');
  if (!errors.length) {
    await prepareDiagrams(doc, design);
    all.push(...doc.layoutDiagnostics);
  }
  all.sort((a, b) => a.line - b.line);
  return { doc, design, diagnostics: all, errors };
}

/**
 * Render a draft. Same opts as check. Returns { html, markdown, kind, diagnostics }, or { errors, diagnostics } with
 * no html when the draft has errors: a page is never written from an invalid draft.
 */
export async function render(text, opts = {}) {
  const { doc, design, diagnostics, errors } = await check(text, opts);
  if (errors.length) return { errors, diagnostics };
  const html = await renderPage(doc, design);
  return { html, markdown: renderTwin(doc, { design }), kind: doc.meta.args.kind, diagnostics };
}
