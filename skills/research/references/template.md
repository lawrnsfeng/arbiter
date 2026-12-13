# research-<slug>.md template

Copy the headings exactly. Keep each section to what the sources support.

```markdown
# <Topic>: <one-line question this file answers>

Date: YYYY-MM-DD. Keys: `[<PREFIX>-n]`. Ledger: <booking id>. Issue: #16.

## 1. Scope and reading depth
What was read and how deeply (`full`, `abstract`, `README`, `docs page`, `second-hand`, `not read`: reason).

## 2. What it is
The technique in plain words for a newcomer: what it checks, what it needs, what it cannot see. One small example,
pointing at `research/examples/<slug>/`.

## 3. Findings
Short paragraphs, each claim keyed. Measured results with their setting (size, language, tool version).
Mark `[INFERENCE]` where no source states it.

## 4. Tools and current practice
| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
Only tools relevant to arbiter's languages: Python, TypeScript, Go, Rust.

## 5. SDLC map
| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | | planner, forge spec | |
| Design review | | EGM-style fresh review (T-49, T-50) | |
| Implement | | rulebook, go/rust engineers | |
| Code review | | arbiter agents A1-A8, gates, state gate, verifier, proof agent | |
| Test | | e2e-design, e2e-judge, test-engineer | |
| Release | | A8, forge release step | |
| Operate | | runtime traces, metrics, alerts | |

## 6. Relation to the other booked topics
Which of T-51..T-64 it overlaps, complements or depends on.

## 7. Proposals
Draft ledger rows: `| id (TBD) | title | status proposed | evidence (keys, size) | where | next |`.
Each says what review or SDLC behaviour changes, and the cheapest experiment that would decide it.

## 8. Risks and open questions

## 9. Sources
| Key | Title | Author / owner | Date | URL | Read |
```

## Examples folder

`research/examples/<slug>/README.md`: one row per example: file, command, tool and version, date, what the output
shows. Outputs are saved verbatim (`*.out`).
