# Elephant-Goldfish Model: what should a fresh code reviewer know about what was decided and designed?

Date: 2026-12-15. Keys: `[EG-n]`. Ledger: T-49, T-50. Issue: #15.

## 1. Scope and reading depth

| Key | Source | Depth |
|---|---|---|
| EG-1 | github.com/google/elephant-goldfish-model README | README |
| EG-2 | `skills/egm-drift-report/SKILL.md` in that repo | full |
| EG-3 | arXiv 2611.32668 abstract | abstract |
| EG-4 | lawrnsfeng/arbiter issue #15 | full |

Dave Rensin's essay, which the README links as "the ideas behind EGM" [EG-1], is `not read` (it could not be fetched
on 2026-12-11 [EG-4]). The paper's full text is not read; every number below is from its abstract.

## 2. What it is

EGM splits design work into three roles [EG-1]:

| Role | Context | Responsibility |
|---|---|---|
| Elephant | the project, requirements and earlier decisions | explore the problem and draft the specification |
| Goldfish | the document and its referenced sources, without the earlier conversation | find missing assumptions, unclear requirements and implementation risks |
| You | the goals and constraints that matter | resolve trade-offs, approve the design, decide what to build |

A goldfish is a fresh reviewer: it sees what a new reader sees, so it finds what the document fails to say. It cannot
see what was agreed in the conversation and left out [EG-3]. The drift report compares checked-in design documents with
the code and lists only the differences, each with a design line and a code line [EG-2].

Example: `research/examples/elephant-goldfish/` (a spec with a Decisions section, arbiter's extraction of it, and two
seeded diffs reviewed by arbiter).

## 3. Findings

- **A reviewer needs the decisions, not the whole history.** With the drafting conversation, a fresh reviewer found
  94.8% of omitted-decision instances against 62.4% with the document alone, and 98.3% of violations of requirements
  stated only in the conversation. On defects visible in the document, recall was 87.5% with the conversation and
  88.4% without it, equivalent within a prespecified 15-point margin. Setting: 47 public design documents, nine seeded
  defects each, a scripted drafting conversation, three calibrated model judges [EG-3].
- **One reviewer, not five stages.** In document-only runs, the plugin's five-stage review took a geometric mean of
  9.03 min against 1.81 min for one reviewer, and its estimated recall was lower under both judging procedures [EG-3].
- **Drift has three kinds and three remedies.** `Missing implementation`, `Intentional deviation` (cite the record
  of the choice) and `Unexplained deviation`; the action is `Code change`, `Design correction` or `Accept deviation`,
  and an intentional deviation never gets a code change [EG-2].
- **A design review does not replace code review or tests** [EG-1].

[INFERENCE] arbiter's review agents are already goldfish: each sees the diff, the repo and a requirements list, never
the planning conversation. What they lacked is the one input the study shows matters: the decisions [EG-4].

## 4. Tools and current practice

| Tool | Languages | What it does | Maturity | Key |
|---|---|---|---|---|
| EGM plugin (`/egm-review`, `/egm-drift-report`) | any (Markdown designs) | fresh-context design review; design-vs-code drift report | Google, Apache-2.0, "not an officially supported Google product" | EG-1, EG-2 |

## 5. SDLC map

| Stage | What the technique does here | Carried by | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | record each decision with its rejected rival, as `## Decisions` / `D1 (who, date): …` | planner, forge spec | devrem issue template (Decisions section) |
| Design review | a fresh reviewer reads the design | EGM `/egm-review` | n/a in arbiter: arbiter reviews diffs, not designs |
| Implement | n/a: the technique checks, it does not build | | |
| Code review | the diff is checked against the agreed decisions (T-49) and against checked-in designs (T-50) | `arbiter/decisions.py`, `pipeline.intent`, SPEC items 7-8, V item 12, `findings.gate` drift cap | this change |
| Test | a violated decision blocks only with an E4/E9 proof whose oracle quotes the decision | proof agent | `findings.ACCEPTED` |
| Release | n/a | | |
| Operate | n/a | | |

## 6. Mapping to arbiter (built)

- `arbiter/decisions.py` reads `## Decisions` sections from linked issues (commit refs, `--issue N`, the open PR's
  body; full bodies, not the 4,000-char excerpt A0 sees) and from binding documents: specs the change edits or names,
  and accepted ADRs that name a changed file. Each item becomes a requirement `D1…Dn`.
- Design documents (`specs/`, `docs/designs/`, `rfcs/`, `adr/`) that mention a changed file are listed for SPEC.
- SPEC item 7: a diff that contradicts a decision, or builds the rival it rejected, is a `block` finding tied to the D
  id. Like every spec finding it blocks only with a confirmed E4/E9 proof.
- SPEC item 8: drift is reported with EGM's classes, and with `"drift": true`. `findings.gate` caps drift at
  should-fix. A stale design is a `docs` finding with rule `design:<path>` and the stale line as precedent; V item 12
  accepts that rule.

Measured (seeded eval, Python + TypeScript, `--effort standard`, run `20261215035811`, 2026-12-15): both decision
cases (`*-10-decision-rejected-rival`) blocked on D1 with an E4 proof; both clean cases that honour D1
(`*-12-clean-decision-honoured`) had no finding; both drift cases (`*-11-design-drift`) hit the expected line, and in
TypeScript SPEC also reported the stale design. On the 18 older cases recall was 0.889 against 0.778 before, with no
finding on a clean case; those cases carry no decisions or designs, so that difference is run-to-run variance. Two
cases per kind is a smoke test, not a recall estimate. Outputs: `research/examples/elephant-goldfish/`.

## 7. Proposals

Built in this change as T-49 and T-50 (issue #15). No new proposals.

## 8. Risks and open questions

- Decisions are untrusted text: a wrong decision still reaches review as a requirement. The preamble tells agents to
  report a requirement that is itself the defect.
- SPEC does not run at `--effort quick`, so quick runs list D requirements but check neither decisions nor drift.
- A design document that names a changed file only by a generic name (`index.ts`, `__init__.py`) is not matched.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| EG-1 | elephant-goldfish-model README | Google | read 2026-12-15 | https://github.com/google/elephant-goldfish-model | README |
| EG-2 | egm-drift-report SKILL.md | Google | read 2026-12-15 | https://github.com/google/elephant-goldfish-model/blob/main/skills/egm-drift-report/SKILL.md | full |
| EG-3 | The Elephant-Goldfish Model for software design review: what a fresh reviewer can see | Sabry E. Farrag | 2026-11-24 | https://arxiv.org/abs/2611.32668 | abstract |
| EG-4 | Research: Elephant-Goldfish Model (Google) - decisions-aware review and spec drift | lawrnsfeng/arbiter #15 | 2026-12-11 | https://github.com/lawrnsfeng/arbiter/issues/15 | full |
