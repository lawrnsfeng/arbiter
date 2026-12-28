# Findings → rules examples (T-79)

Date: 2026-12-28. Tools: Python 3.13 (stdlib; run with `uv run python`), ast-grep 0.51.4 (`uvx --from ast-grep-cli`),
jq, git. Input: arbiter's eval reports in the main checkout, `~/relic/arbiter/eval/results/**/report.json`
(gitignored, so not in this branch), and the cal.com checkout in arbiter's eval cache
(`~/relic/arbiter/eval/martian/cache/cal.com`).

| File | Command | What the output shows |
|---|---|---|
| `mine.out`, `classes.csv` | `uv run python mine.py` | 1,108 reports, 2,802 findings, 2,295 after dedupe, 519 classes (repo, agent, axis); 73 classes have ≥3 locations in ≥2 PRs; 32 classes (195 of 1,325 class-locations) come from tools with no agent (raw findings before dedupe: pyright 207, ruff 191, mypy 25 ...); the top 10 |
| `classes-inspected.out` | `uv run python show_class.py <repo> <agent> <axis> <limit>` for four of the top classes | the top class is pyright "could not be resolved" imports in one repo; the langflow and cal.com `logic` classes are unrelated bugs; cal.com A2 `errors` holds several unawaited-promise findings |
| `findings.out` | `uv run python findings.py cal.com forEach` | 13 deduped findings on `forEach(async ...)`: 4 locations, all in PR 8087, from agents A1a, A2 and A4 on axes `errors` and `concurrency`; every `quote` is null |
| `scan.out` | `uvx --from ast-grep-cli ast-grep scan --rule rule.yml bad.ts good.ts` | 2 hits, both in `bad.ts` (the code at the reviewed commit); none in `good.ts` (the findings' fixes); exit 1 because the rule's severity is `error` |
| `replay.out` | `./replay.sh` (worktrees of cal.com at PR 8087's base and head) | 11 hits at base, 14 at head; the 3 new hits are 3 of the 4 locations the review flagged; the 4th (`handleCancelBooking.ts`) already matched at base |

`bad.ts` is the code at PR 8087's head commit (`820d7fa8`) at the flagged lines, wrapped in functions so it parses;
the findings carry no `quote`. `good.ts` is the same code rewritten as the findings' `fix` fields say.
