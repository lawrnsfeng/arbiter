---
name: visual-report
description: "Turn agent work into a readable visual report: implementation report, PR/MR recap, research report, documentation/explainer page, status page, or plan report. Writes a Markdown draft in a small directive language and renders one offline HTML file (own SVG diagrams, light/dark) plus a GitHub-markdown twin, after a validate gate that checks budgets, references and git evidence. Draws genuine UML 2.5.1 diagrams from text (class, object, package, component, composite structure, deployment, use case, activity, state machine, sequence, communication, interaction overview, timing). Use when asked for a report, recap, write-up, explainer page, visual summary or PR description, and when asked to explain how something works, its structure, flow, states or deployment, or to draw a diagram or UML."
---

# visual-report

Write a `*.vr.md` draft, run `vr render`, and hand the reader one HTML file plus a Markdown twin. The renderer lays out
the diagrams itself (ELK, own SVG painter), reads its whole look from `DESIGN.md`, and refuses to write anything while
the draft has errors.

**When not to use it:** a one-line answer, or a routine "done, tests pass". Reply in chat instead.

`SKILL` below means this skill's directory: `$(readlink -f ~/.omp/agent/skills/visual-report)` under omp, and
`$(readlink -f ~/.claude/skills/visual-report)` under Claude Code.

## Steps

1. **Gather facts first.** Note the git range (`git merge-base`, `git diff --stat base..head`), and the commands you
   actually ran with their real results. A report states only what you observed.
2. **Pick the kind**: `implementation`, `pr`, `research`, `explainer`, `status` or `plan`. Read `SKILL/references/kinds.md`,
   `SKILL/references/writing.md` and `SKILL/references/draft-language.md`. Copy `SKILL/templates/<kind>.vr.md` to a work
   directory as `<slug>.vr.md`. Delete the template's `sample=true` and its made-up content.
   The `implementation` and `pr` templates cite `base=main head=feature` and `src/cart.js`, which exist only in the
   renderer's throwaway fixture repo, so `vr check` on them fails in any other checkout. To see every template
   rendered, run `node SKILL/renderer/gallery.mjs --out <dir>`: it builds the fixture repo and renders all kinds
   against it.
3. **Write the draft.** Conclusion first, then `@status` (every kind but `pr`), then `@needs` for anything the reader
   must do, then panels titled as questions. Each `@needs` link is `#<id>` of a panel or block on the page; a row
   that starts with a question or example id (`Q4.`, `E3.`) links to that `@questions` / `@examples` item (`#q4`).
   Use a diagram only where the text would need more than three sentences to say the same thing.
4. **Render.** On a fresh checkout, first run `npm ci --prefix SKILL/renderer` once.

   ```bash
   mkdir -p /mnt/c/Users/ThinkPad/Downloads/agent-reports   # only when /mnt/c/Users/ThinkPad/Downloads exists
   node SKILL/renderer/bin/vr.mjs render <slug>.vr.md --repo-root <repo> \
     --copy-to /mnt/c/Users/ThinkPad/Downloads/agent-reports --keep-days 30
   ```

   - `--repo-root` is needed when the draft uses `@code`, `@diff`, `@source path=`, or `@changes` with `@meta base=`
     and `head=`. Work outside git: leave `base=`/`head=` out and `@changes` lists the paths plainly.
   - Pass `--copy-to` only when the Downloads folder exists. The HTML lands in `<copy-to>/<kind>/<slug>.html`; give
     the reader that path in Windows form (`C:\Users\ThinkPad\Downloads\agent-reports\<kind>\<slug>.html`).
   - `--keep-days 30` deletes `.html` reports older than 30 days from the `<copy-to>/<kind>/` folders (one per kind),
     nothing else.
     Never point `--copy-to` at Downloads itself.
   - Output goes to `~/.local/share/visual-report/<kind>-<slug>-<time>/` unless you pass `--out-dir`.
5. **On exit 1**, fix each diagnostic at its `file:line` (each one names its fix) and run render again. Use
   `vr check <draft>` for a dry run. Treat warnings as advice.
6. **Look at it.** When a browser tool is available, open the HTML at 320 px, 390 px and 1440 px wide. At each width,
   check that the page does not scroll sideways (`document.documentElement.scrollWidth <= innerWidth`; only a table or
   diagram may scroll inside its own box) and that every diagram reads at its natural size.
7. **PR recap.** Update the PR only when the user asks. Run
   `node SKILL/renderer/bin/vr.mjs pr-attach <n> --md <slug>.md --dry-run` first, then without `--dry-run`. This
   replaces the text between the `visual-report` markers in the PR body, or appends the block. It works on GitHub only
   and adds text only, because `gh` cannot upload images. For a GitLab MR, paste the `.md` file.
8. **Reply** with the conclusion in 1–3 lines, then the Windows path (when copied) and the WSL path of the HTML. Never
   paste the draft or list the gates you ran.

## Explaining with UML

When the user asks how something works (its structure, a flow, its states, where it runs, who uses it), answer with
an `explainer` whose diagrams are UML 2.5.1:

1. Read `SKILL/references/uml.md`: its table maps the user's question to the diagram that answers it, and lists every
   UML directive's syntax. Then read that directive's page, `SKILL/references/uml/<directive>.md`: the notation it
   covers and complete verified examples. Start from the closest example.
2. Read the real code, issue or docs before drawing. Every element in the diagram must exist in what you read.
3. One diagram per panel, the panel titled as the question it answers; prose around it says what to notice.
4. `vr check`, fix each diagnostic, `vr render`. Reply as in step 8.

The manifest is generated from the renderer (`node SKILL/renderer/bin/vr.mjs uml --write`), so it always matches
what renders. From code, import `render(text, opts)` from `SKILL/renderer/src/index.mjs`: draft text in, HTML and
Markdown out, no files written.

## Tuning the look

Every colour, font, spacing, diagram geometry value and budget is in `SKILL/DESIGN.md` (front matter). Pass
`--design <file>` to try a variant, or `--theme <id>` for another colour scheme from `SKILL/themes/` (badwolf, paper,
tokyo, …). Fonts are `typography.heading`, `body` and `mono`, any id from `renderer/src/fonts.mjs`. Page CSS is in
`renderer/assets/page.css` and `renderer/assets/diagram.css`. Node shapes are in `renderer/src/paint-graph.mjs`
(`shape()`). To see every component, scheme and font, run `npm run design --prefix SKILL/renderer`: it builds the design
system page into `/tmp/vr-design-system/` and rebuilds it on every change.
