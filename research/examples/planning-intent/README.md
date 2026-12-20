# planning-intent examples: field log of one owner's planning sessions

Measured 2026-12-20 from one owner's agent session archive and planning state files (two application repositories,
a Rust/Dioxus client and a Go service). Raw source files stay on the owner's machine; the outputs here are verbatim.

| File | Command (summary) | Tool | Date | What it shows |
|---|---|---|---|---|
| `acceptance.out` | Session archive: every `ask` form since 2026-10-15 whose radio labels contain `(Recommended)`; compare each answer with the recommended value | omp session archive (`archive.calls`), Python 3 regex | 2026-12-20 | 407 questions, 331 (81%) answered with the recommendation. The recommended radio was preselected, so a timed-out form counts as accepted |
| `overrides.out` | Same set: every answer that differs from the recommended value, with both labels | same | 2026-12-20 | 76 overrides. The first 45, hand-classified: ~24 richer (control, configuration, coverage, both options), ~16 domain facts, research requests or explain requests, ~5 cut a sub-feature |
| `counts.out` | Planning state files with a filed issue: count `D<n>` decision entries; tendency file picks; prose spec folders; AC-prefixed test names | `grep`, `jq`, `ls \| wc -l` | 2026-12-20 | see below |

`counts.out`, verbatim summary:

```text
filed plans=92  decisions per plan avg=6.27 max=18 (one plan, 5 rounds)  written assumptions avg=0.84
tendency picks (last 50, tag of the picked option): simpler=22 richer=15 neutral=13 -> not established
prose spec folders: client repo 208 entries (7.5 MB), service repo 132 entries (5.8 MB)
test names with an issue-local AC/EC prefix: Rust `fn (ac|ec)[0-9]+_` = 5373, Go `func Test*_?(AC|EC)[0-9]+` = 1164; prefix `ac1` alone = 383
repeat misreading (owner's words in a later plan): "and again, NOT ONLY English + Japanese, it's wrong from its description already ... it should not bind to any language"
```
