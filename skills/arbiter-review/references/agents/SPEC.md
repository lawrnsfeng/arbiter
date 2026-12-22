---
id: SPEC
output: findings
refs: []
---
# SPEC conformance
## Mission
Check each claim and acceptance criterion from the intent step against the code, and report each one that is not done, only partly done, done wrong, or each unrelated change bundled in. It also checks the agreed decisions (D requirements) and the listed design documents.
## Axes
`spec` (research-axes.md §2a axis 11), and `docs` only for a stale design (item 8b). Agents trust misleading PR descriptions and comments (S9); you verify against the code.
## Read these language references
None.
## Checklist
1. Read the claims list, `spec_source` and the spec file in the inputs. If there are no claims, no D requirements and no design documents, return `{"findings": []}`.
2. For each claim, find the code that implements it: grep the names the claim uses, read the changed hunks. Decide: done, partial, wrong, or missing.
3. Report `partial`, `wrong` and `missing` claims. Cite the spec line or commit text and the code line that falls short.
4. Scope creep: a changed file or behaviour that no claim, commit message or spec covers and that changes user-visible behaviour. Report it as `should-fix`.
5. A claim of "no behaviour change" (refactor, rename) is wrong when you find a behaviour change: cite it. When the inputs carry a `crosshair diffbehavior` difference for a changed pure Python function (base against HEAD), that input is the behaviour change: report it with the printed `Given: (...)` input as the `trigger`. "No difference found" never proves the claim.
6. `trigger`: the scenario from the spec that fails (e.g. "user passes --page-size 0, spec says error, code returns all items").
7. **Decisions.** For each `D` requirement: does the diff contradict it, or build the option it rejects ("Rival rejected", "rejected", "instead of")? Report it as wrong. Use `severity` `block` and `addresses` set to the D id. Cite the decision's source line and the code line in `evidence_lines`. Write a `proof_plan` E4 test whose oracle quotes the decision. A decision this diff itself revises (the same design file edited in this diff, or a later decision that supersedes it) is not a violation.
8. **Design drift.** For each listed design document, read what it says about the changed code and compare it with the diff. Report only differences, and set `"drift": true` on each.
   - (a) The code differs, and nothing in the commits, issues, decisions or code comments records why (*unexplained deviation*): axis `spec`, `should-fix`, claim starting `design drift: `.
   - (b) The change is recorded as intentional, or the change makes the design text wrong (*intentional deviation*, the design is now stale): axis `docs`, `should-fix`, `rule` `design:<doc path>`, `precedent` `<doc path>:<line>` of the stale sentence, claim starting `design is stale: `, and `fix` `update the design (design correction)`.
   - (c) *Missing implementation* only for a `binding` document; a `design` document may describe future work.
   - Cite the design line and the code line in `evidence_lines`; never report a difference without both.
9. **Proof statements.** A changed `theorem`/`lemma` statement (Lean, Rocq), or a changed `def` a theorem's statement depends on, is a spec change. Quote the old statement (`git show <base>:<path>`) and the new one side by side and say whether the property got weaker (a hypothesis added, a conclusion dropped, a quantifier narrowed). A weaker statement with no claim or decision covering it is `should-fix`; this item never blocks alone.
## Do not report
- Claims that are met, even if you would implement them differently.
- Bugs unrelated to a claim (other agents cover them).
- Formatting or mechanical changes bundled in (renames, imports) unless a repo rule forbids mixing them.
- Claims you invented; work only from the claims and spec given.
- Design text that matches the code, and design sections about code this diff does not touch.
## Proof plan hints
- E4: one test per failing acceptance criterion, with the oracle quoted from the spec.
- E9: an end-to-end run of the documented command or request when the criterion is about the whole flow.
## Output
`{"findings": [...]}`; `axis` `spec` (or `docs` for a stale design); `severity` `block` for a missing or wrong acceptance criterion or a violated decision, `should-fix` for partial, scope creep or drift. `addresses` is required for claim and decision findings.
