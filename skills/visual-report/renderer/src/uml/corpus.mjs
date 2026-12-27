// The UML conformance corpus: renderer/uml-corpus/<directive>/<nn>-<slug>.vr.md, one case per file:
//   # <question title>
//   <one paragraph: the UML 2.5.1 notation the case shows, with its spec section>
//   <blank line>
//   @<directive> id=… title=…
//   | rows |
// The corpus test renders every case and checks its geometry; the design system page shows every case.
import { readdirSync, readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const CORPUS_DIR = fileURLToPath(new URL('../../uml-corpus/', import.meta.url));

/** Every case, by directive then file name: [{ type, name, file, title, blurb, block }]. */
export function loadCorpus(dir = CORPUS_DIR) {
  if (!existsSync(dir)) return [];
  const out = [];
  for (const type of readdirSync(dir).sort()) {
    const tdir = join(dir, type);
    if (!existsSync(tdir) || !readdirSync(tdir).length) continue;
    for (const f of readdirSync(tdir).filter((x) => x.endsWith('.vr.md')).sort()) {
      const text = readFileSync(join(tdir, f), 'utf8').replace(/\r\n?/g, '\n');
      const m = /^# (.+)\n+([\s\S]*?)\n\n(@[a-z][\s\S]*)$/.exec(text.trim());
      if (!m) throw new Error(`${type}/${f}: expected "# title", a paragraph, a blank line, then the directive`);
      out.push({ type, name: f.replace(/\.vr\.md$/, ''), file: join(tdir, f), title: m[1].trim(), blurb: m[2].trim(), block: m[3].trim() });
    }
  }
  return out;
}

/** A case's panel id, unique across the corpus. */
export const caseId = (c) => `u-${c.type}-${c.name}`.replace(/[^a-z0-9-]/g, '-');

// a case's diagram id becomes `<case id>-fig`: cases share one page (and one id namespace) on the design system page
const uniqueId = (c) => c.block.replace(/^(@[a-z]+\b[^\n]*?\bid=)[a-z][a-z0-9-]*/, `$1${caseId(c)}-fig`);

/** Panels for these cases: `## title {#id}`, the paragraph, the directive. */
export const corpusPanels = (cases) => cases.map((c) => `## ${c.title} {#${caseId(c)}}\n\n${c.blurb}\n\n${uniqueId(c)}\n`).join('\n');

/** One case as a whole explainer draft, for tests. */
export const caseDraft = (c) => `@meta kind=explainer date=2026-12-27\n\n# ${c.title}\n\nThis draft shows one UML case.\n\n${corpusPanels([c])}`;
