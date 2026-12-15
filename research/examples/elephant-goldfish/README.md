# Elephant-Goldfish examples: decisions and design drift in arbiter

All outputs are verbatim. Report excerpts are trimmed only with `...` lines (the dropped lines are the proof commands,
which carry local paths). arbiter commit `2c8482c` (branch `feat/egm-decisions`), date 2026-12-15.

| File | What it is | Command |
|---|---|---|
| `10-spec-012-retry.md` | the spec of seeded case python/10, with a `## Decisions` section | copy of `eval/seeded/python/10-decision-rejected-rival/base/specs/012-retry.md` |
| `decisions.out` | arbiter's extraction of that section | `uv run python -c "import json; from pathlib import Path; from arbiter import decisions; print(json.dumps(decisions.parse(Path('eval/seeded/python/10-decision-rejected-rival/base/specs/012-retry.md').read_text(), 'specs/012-retry.md'), indent=2))"` |
| `10-change.patch` | the diff: a fixed delay, the rival D1 rejected | copy of `eval/seeded/python/10-decision-rejected-rival/change.patch` |
| `10-report.md` | requirements table and finding #1 from arbiter's review of it | `uv run arbiter eval seeded run --lang python,ts --effort standard --harness omp --state report` (run `20261215035811`), `python-10-decision-rejected-rival/report.md` |
| `11-design-cache.md` | the design of seeded case python/11 | copy of `eval/seeded/python/11-design-drift/base/docs/designs/cache.md` |
| `11-change.patch` | the diff: `get` stops counting as a use | copy of `eval/seeded/python/11-design-drift/change.patch` |
| `11-report.md` | finding #1 from the same run, `python-11-design-drift/report.md` | as above |
| `ts-11-stale-design.md` | the SPEC drift finding (design is stale) from the TypeScript twin, `ts-11-design-drift/report.md` | as above |

Models: finders `anthropic/claude-haiku-5-5`, verifiers `anthropic/claude-sonnet-5-5` (the eval defaults).
