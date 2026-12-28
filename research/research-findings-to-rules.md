# Recurring findings → deterministic rules: when a review finding repeats in one repo, how does it become a lint, type or test, and who applies it?

Date: 2026-12-28. Keys: `[FR-n]`. Ledger: T-79. Issue: none.

## 1. Scope and reading depth

- Practice:
  - pstack `correct` skill `[FR-1]`: full.
  - pstack `no-prose` skill `[FR-2]`: full.
  - The interview with Lauren Tan `[FR-7]`: chapters 18:53 ("What is a software factory?") and 39:25 ("The poteto
    pyramid v2 and why skills burn tokens"), from YouTube's auto-generated captions. The captions carry no timestamps;
    the chapters were located by byte offset and keyword, so their edges are approximate.
- Detector tools:
  - ast-grep "Rule Essentials" `[FR-3]`: docs page, first 300 of 446 lines.
  - ast-grep "Test Your Rule" `[FR-4]`: docs page, the opening sections (concepts, test setup).
  - Semgrep "Write rules" overview `[FR-5]`: docs page, intro.
  - Semgrep "Test rules" `[FR-6]`: docs page, the annotation list.
  - Not read: clippy's lint-writing docs, `go/analysis` (go vet analyzers), typescript-eslint's custom-rule docs. Claims
    about them below are tagged `[INFERENCE]`.
- Inside arbiter:
  - `rulebook/README.md` (the owner's rulebook: clauses, `bad.py`/`good.py`, a `check.py` detector, `replay.py`; ledger
    R-08);
  - `research/rsi-guideline.md` §0-§1. At the time of writing this file is untracked in the main checkout
    (`~/relic/arbiter`), not on `master`;
  - `docs/roadmap.md` I5 (feedback-learned suppression);
  - the eval reports under `~/relic/arbiter/eval/results/` (gitignored), mined in `research/examples/findings-to-rules/`.

## 2. What it is

A review finding is prose: it tells one author about one diff. When the same mistake comes back, a check that runs
without a model stops it for good and costs no tokens per review `[FR-7]`. The pstack `correct` skill states the
practice: find mistake classes ("A class counts once it has happened twice"), then fix each "at the highest level that
works": architecture, then types, then "a lint or CI check whose error names the file, type, or function to use
instead", then a test, and "docs or agent rules last, only for judgment calls" `[FR-1]`. The interview gives the reason
for the order: "pros[e], which is like rules and skills and human review are the most expensive parts of an agent loop.
So you want to move upwards" `[FR-7]`.

What it needs: a class of findings that share a shape a detector can match, a detector, and proof the detector fires on
the mistake and not on the fix. What it cannot do: catch a bug whose shape is unique. Most findings in the four classes read here had no shared
shape (§3 Q4) `[INFERENCE]`.

Example, `research/examples/findings-to-rules/`: a miner over arbiter's 1,108 eval reports (1,069 used), one hand-written ast-grep
rule for a cal.com finding (`forEach(async ...)`), its check on bad and good code, and its replay over the PR's base and
head.

## 3. Findings

**Q1. The promotion ladder and how to pick the level.**

- Ladder: architecture → types → lint/CI → tests → prose, highest level that works `[FR-1]`. The skill asks the
  reply to say "the level you picked, and why a higher level didn't work" `[FR-1]`.
- A lint's message should name the replacement ("error names the file, type, or function to use instead") `[FR-1]`;
  `no-prose` repeats it ("lints whose error messages name the replacement") `[FR-2]`. `rule.yml` here names both fixes
  the review proposed (`await Promise.all(xs.map(async ...))` or `for...of` with `await`).
- The example class sits at the lint level: a type cannot reject `forEach(async ...)` in TypeScript without a lint
  `[INFERENCE]`, and architecture would mean banning `forEach`, which is wider than the mistake `[INFERENCE]`.
- Prose that survives must earn its place: `no-prose` deletes text that "restates code", converts enforceable rules to
  checks, and keeps the rest only if a blinded ablation shows it helps `[FR-2]`.

**Q2. Detector forms arbiter can generate and verify without a model.**

| Form | Languages | How a rule is checked | Key |
|---|---|---|---|
| rulebook `check.py` (stdlib `ast`) | Python | `bad.py` must fire, `good.py` must not; `replay.py` curates | `rulebook/README.md` |
| ast-grep YAML rule | Python, TypeScript/TSX, Go, Rust and more | `ast-grep scan --rule`; `ast-grep test` sorts cases into validated, noisy, missing, reported | `[FR-3]` `[FR-4]` |
| Semgrep YAML rule | many | `semgrep --test` with `ruleid:` / `ok:` annotations above test lines | `[FR-5]` `[FR-6]` |
| clippy lint, `go/analysis` analyzer, typescript-eslint rule | Rust, Go, TS | a compiled plugin per tool; heavier to generate and ship | `[INFERENCE]` (not read) |

- A tree-pattern rule is the cheapest form for arbiter to emit: one YAML file, no build `[INFERENCE]`. ast-grep's own example
  (`no-await-in-promise-all`) is the same family as the rule here `[FR-3]`.
- Measured: `rule.yml` (three patterns, one per arrow or function form; one document per language because `.tsx`
  parses as `Tsx`) fires 2 times on `bad.ts` and 0 times on `good.ts` (`scan.out`).

**Q3. How to verify a rule.**

- Fires on bad, silent on good: `scan.out` above. Both test tools make this a first-class check: ast-grep's "noisy"
  (fires on valid code) and "missing" (silent on invalid code) `[FR-4]`; Semgrep's `ok:` and `ruleid:` annotations
  `[FR-6]`.
- Silent on clean HEAD: **not true here.** At PR 8087's base the rule already hits 11 places in cal.com's `packages/`;
  at the head it hits 14 (`replay.out`). The 3 new hits are 3 of the 4 locations the review flagged
  (`vital/lib/reschedule.ts:125`, `wipemycalother/lib/reschedule.ts:125`, `viewer/bookings.tsx:553`). The 4th,
  `handleCancelBooking.ts:460`, sits inside the match that starts at line 458, which already matched at base: the PR
  changed the callback's body, not the `forEach`
  (`findings.out`: "The forEach(async) callback now awaits getCalendar").
- So a rule for a common pattern cannot gate on "zero hits". pstack's answer: "If the pattern is already common, fail
  only when a change adds more" `[FR-1]`. On this replay a count ratchet catches the 3 new hits and misses the modified
  4th; a diff-scoped check (hits on changed lines) would catch all 4 `[INFERENCE]`.
- Replayed over history: one base/head pair here. A real check replays the rule over the repo's recent merges and
  reports hits per commit `[INFERENCE]`; pstack asks to "Prove each new check fails on a real past mistake" `[FR-1]`.

**Q4. How many repeats justify a rule.**

- pstack: twice `[FR-1]`. The plan's miner threshold (≥3 distinct locations in ≥2 PRs) qualifies 73 of 519
  (repo, agent, axis) classes (`mine.out`).
- That class key does not find patterns. Of the top classes (`classes-inspected.out`):
  - the top class (sdk-python, no agent, `logic`, 69 locations) is pyright reporting unresolved `opentelemetry`
    imports: tool output from a sandbox without the dependency, already deterministic. Tool-emitted findings make up
    32 classes and 195 of 1,325 class-locations (a (file, line) per class; pyright 207 raw findings before dedupe,
    ruff 191, mypy 25, ...; `mine.out`);
  - langflow A1a `logic` (30 locations) and cal.com A1a `logic` (25) are unrelated bugs: wrong expected values in one
    test file, an inverted flag, `===` on two dayjs objects;
  - cal.com A2 `errors` (19 locations, 7 PRs) holds a family of unawaited promises. The only shape tried as a tree
    pattern is `forEach(async ...)`, and it occurs in one PR (`findings.out`: 4 locations, PR 8087). An un-awaited
    `navigator.clipboard.writeText` (PR 10600) is another candidate shape; no rule was tried on it.
- One pattern is split across agents and axes: the 13 `forEach(async ...)` findings come from A1a, A2 and A4, filed
  under `errors` and `concurrency` (`findings.out`). Counting per agent and axis undercounts it.
- Dedupe by `(file, line, claim[:120])` keeps restatements: 2,295 "distinct" findings sit on 1,325 class-locations
  (`mine.out`).
- So: count by matched pattern, not by agent and axis; the honest repeat count comes from running a candidate rule over
  history (Q3), not from counting review prose `[INFERENCE]`.

**Q5. Who applies the rule.**

- A human. pstack: a check is fixed "one commit each", exceptions carry "a reason, an expiry date, and a human's
  approval" `[FR-1]`. arbiter's RSI guideline makes CI guards write-denied for the improvement loop ("Never:
  write-deny, enforced outside the model") and harness code "Only by a human, through forge" (`research/rsi-guideline.md`
  §1). That section's table, quoted because the file is not on `master`: harness code, tools, orchestration: "Only by
  a human, through forge"; scorer, matcher, gold labels, corpora, CI guards: "**Never**: write-deny, enforced outside
  the model".
- The findings carried no `quote` (`findings.out`: every `quote: None`), so `bad.ts` had to be cut from the reviewed
  commit. A generator needs the code at the finding's lines, which arbiter has during the review `[INFERENCE]`.

**Q6. Relation to RSI (E-25) and roadmap I5.**

See §5, row Maintain, and §6.

## 4. Tools and current practice

| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
|---|---|---|---|---|
| pstack `correct` | any | agent skill: mistake classes → highest-level fix, proven on a past mistake, plus a rule table | cursor/plugins: 28,119 stars, no releases checked, Cursor | `[FR-1]` |
| pstack `no-prose` | any | agent skill: delete restating prose, convert enforceable prose to checks, ablate the rest | cursor/plugins (same repository), Cursor | `[FR-2]` |
| ast-grep | Python, TS/TSX, Go, Rust, ... | tree-pattern search, lint (`scan`), rule tests (`test`) | 17,245 stars, 0.51.4 2026-12-12 (used here), MIT |  `[FR-3]` `[FR-4]` |
| Semgrep | many | pattern rules with dataflow, `--test` with annotations | 18,557 stars, v1.190.0 2026-12-17, LGPL-2.1; not run here | `[FR-5]` `[FR-6]` |
| rulebook | Python | the owner's rules with `check.py` detectors and `replay.py` | in this repo (R-08) | `rulebook/README.md` |

## 5. SDLC map

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | n/a: a rule comes from a mistake seen in code, after planning | n/a | n/a |
| Design review | n/a: no code to match yet | n/a | n/a |
| Implement | The repo's linter runs the adopted rule on every edit, before review `[FR-7]` | the reviewed repo's CI and pre-commit config, applied by a human | none: arbiter ships no rules into a reviewed repo |
| Code review | A finding whose shape matches a candidate rule cites the rule; a class seen twice yields a candidate rule with bad/good and a history replay (P1-P3) | a new "Rule candidates" section of the arbiter report (`arbiter/report.py`, proposed P1), after I5 | `rulebook/` detectors exist but arbiter's review does not run them (R-08) |
| Test | The rule's own tests: fires on bad, silent on good, ratchet on HEAD `[FR-4]` `[FR-6]` | the candidate's `ast-grep test` / `semgrep --test` files (P1) | none |
| Release | n/a: rules gate merges, not releases | n/a | n/a |
| Operate | n/a: rules act before merge; nothing runs in production | n/a | n/a |
| Maintain | **RSI relation.** RSI (E-25) edits arbiter's own instruction surfaces and is write-denied on code and CI guards (`research/rsi-guideline.md` §1). T-79 proposes deterministic rules for the reviewed repo, applied by a human. Both need I5's per-repo accepted and dismissed findings. | roadmap I5 first; then P1-P4 | `docs/roadmap.md` I5 (not built) |

## 6. Relation to the other booked topics

- E-25 RSI and `research/rsi-guideline.md`: the same "move prose into checks" direction, aimed at arbiter's own
  briefs, not at the reviewed repo (§5 Maintain).
- I5: the data source. Accepted findings are the mistakes; dismissed ones are the false positives a candidate rule must
  not reproduce `[INFERENCE]`.
- T-78 verification map: a recurring "what usually lies" bullet is a candidate for a check too `[INFERENCE]`.
- R-08 rulebook: the Python detector format (`check.py`, `bad.py`, `good.py`, `replay.py`) is the in-house precedent for
  a rule with proof; ast-grep could extend it to TS, Go and Rust `[INFERENCE]`.

## 7. Proposals

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| P1 | Candidate rule in the report: when ≥2 accepted findings in one repo match one tree pattern, the report carries an ast-grep rule, `bad`/`good` cut from the reviewed commit and the fixes, and its scan; a human applies it | proposed | `[FR-1]` `[FR-3]` `[FR-4]`; `scan.out` (2/0 on bad/good). Size: one rule, hand-written | arbiter report, after I5 | hand-write rules for 3 more classes from I5 data; count how many recur in later PRs |
| P2 | Count by pattern, not by agent and axis: dedupe across agents and axes and drop tool-emitted findings before mining | proposed | `[FR-1]` ("A class counts once it has happened twice"); `mine.out` (32 tool classes, 195 class-locations), `findings.out` (one pattern over 3 agents, 2 axes), `classes-inspected.out`. Size: 1,108 reports, 13 findings for one pattern | the I5 store's mining query | rerun `mine.py` with pattern keys on the I5 store |
| P3 | Ratchet or diff-scoped gating: a candidate rule for a pattern already in the repo fails only on added or changed hits, never on HEAD's count | proposed | `[FR-1]`; `replay.out` (11 hits at base, +3 at head). Size: one replay | the candidate rule's run mode | replay the rule over the last 50 merges of one repo |
| P4 | A rule table per repo: each adopted rule paired with what enforces it, as pstack keeps in the agent instruction file | proposed | `[FR-1]`. Size: no data, a source claim only | the reviewed repo's agent file; arbiter reads it as SPEC context | owner decision |

No product code in this change: a miner over eval results is not field data. The build waits for I5.

## 8. Risks and open questions

- **Most findings have no shape.** Of the four top classes read, one had a matchable pattern, and it occurred in one PR
  (§3 Q4). A rule generator may rarely fire.
- **Common patterns are already in HEAD.** 11 base hits (`replay.out`): a zero-hit gate would fail at base and at head;
  a ratchet is required (P3).
- **Eval data is not field data.** The corpus is arbiter's benchmark runs, with repeated runs per PR; I5's accepted and
  dismissed findings do not exist yet (`docs/roadmap.md` I5).
- **Tool noise in the corpus.** 195 locations come from tool output, some of it environment noise (pyright cannot
  resolve an optional dependency) `[INFERENCE]`.
- **Open:** do review prompts get cheaper when a rule replaces a recurring finding? Not measured.
- **Open:** where does a candidate rule live before a human adopts it: the report only, or a branch in the reviewed
  repo? Owner decision.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| FR-1 | pstack `correct` skill | Cursor | fetched 2026-12-28 | https://github.com/cursor/plugins/blob/main/pstack/skills/correct/SKILL.md | full |
| FR-2 | pstack `no-prose` skill | Cursor | fetched 2026-12-28 | https://github.com/cursor/plugins/blob/main/pstack/skills/no-prose/SKILL.md | full |
| FR-3 | ast-grep: Rule Essentials | ast-grep | fetched 2026-12-28 | https://ast-grep.github.io/guide/rule-config.html | docs page, lines 1-300 of 446 |
| FR-4 | ast-grep: Test Your Rule | ast-grep | fetched 2026-12-28 | https://ast-grep.github.io/guide/test-rule.html | docs page, opening sections |
| FR-5 | Semgrep: Write rules (overview) | Semgrep | fetched 2026-12-28 | https://semgrep.dev/docs/writing-rules/overview | docs page, intro |
| FR-6 | Semgrep: Test rules | Semgrep | fetched 2026-12-28 | https://semgrep.dev/docs/writing-rules/testing-rules | docs page, annotation list |
| FR-7 | Software factories, the future of engineering, and mindset with Lauren Tan | M. Palmer, L. Tan | 2026-12-10 | https://www.youtube.com/watch?v=7_kbBlaCQ9k | chapters 18:53 and 39:25, auto-generated captions |
