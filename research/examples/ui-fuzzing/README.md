# UI property fuzzing examples (T-77)

Date: 2026-12-28. Tool: Bombadil 0.9.0 (`~/.cache/arbiter/bin/bombadil`, release binary `bombadil-x86_64-linux`),
npm `@antithesishq/bombadil@0.9.0` for the spec types only. Browser: Playwright's Chromium 1248
(`CHROME=~/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome`; without it Bombadil 0.9.0 exits 1 with
`failed to locate chromium/chrome executable`, see `chrome-missing.out`). Playwright Test 1.66.1 for the comparison. Linux x86-64 under WSL2.

The fixture `app/index.html` is one static page served by `python3 -m http.server 8931` from `app/`. Two bugs are
planted:

- **Bug A.** Three `+` presses, then Escape (in any focused field), throws an uncaught `TypeError`.
- **Bug B.** Returning to the list with the browser's Back or Forward (a `hashchange`) binds the Delete handler a second time, so one Delete
  removes one row but lowers the badge by two. Invariant broken: the badge equals the number of `li` rows.

`app-fixed/index.html` is the same page with Bug A fixed (one line, `undoStack?.pop()`). `cli.py` is a line-echo CLI
that exits 1 on any character above U+FFFF.

Traces go to `out/` (gitignored: 17-19 MB per 2-minute browser trace with screenshots). Every `*.out` is the
verbatim stdout and stderr, with the exit code appended as `exit: N`. The full outputs of the 2-minute runs
(`default-*`, `custom-*`, `term-*`, `eov`, `replay-1..3`; 113k lines, mostly repeated violation reports) are not
kept: `run-browser.sh`, `run-terminal.sh` and `run-replay.sh` regenerate them. `summary.out` (`python3 summarize.py`,
computed from them) and `excerpts.out` (verbatim whole-line slices the research and deck quote) are kept.

| File | Command | What the output shows |
|---|---|---|
| `cli-help.out` | `bombadil --version`, `--help`, and `--help` of `browser`, `browser test/fuzz/shrink`, `terminal`, `terminal test`, `trace` | the real flags: `--time-limit`, `--exit-on-violation`, `--reproduce`, `browser shrink`; there is no seed flag |
| `default-{1,2,3}.out` (not kept; `summary.out`, `excerpts.out`) | `run-browser.sh`: `bombadil browser test --headless --time-limit 2m --output-path out/default-N http://localhost:8931` | default spec: Bug A (`noUncaughtExceptions`) found in 3 of 3 runs, first at 1.98 s, 41.3 s, 12.4 s; Bug B never (no default property sees it) |
| `custom-{1,2,3}.out` (not kept; `summary.out`, `excerpts.out`) | same with `spec.ts` (defaults + `badgeEqualsRows`) | Bug B found in 3 of 3 runs, first at 7.62 s, 1.30 s, 0.21 s; Bug A also in 3 of 3 |
| `term-{1,2,3}.out` (not kept; `summary.out`, `excerpts.out`) | `run-terminal.sh`: `bombadil terminal test --specification=term-spec.ts --time-limit 2m --output-path out/term-N python3 cli.py` | `exitSuccess` violated in 3 of 3 runs at 1.15-1.19 s after an emoji was typed; exit 2 |
| `playwright.out` | `cd pw && npx playwright test` (`happy.spec.ts`) | the scripted happy path passes (`1 passed`) with both bugs present |
| `eov.out` (not kept; `summary.out`, `excerpts.out`) | `run-replay.sh`: `browser test --headless --exit-on-violation --time-limit 2m --output-path out/eov ... spec.ts` | stops at the first violation: 341 actions, Bug A at 7.97 s, exit 2 |
| `replay-{1,2,3}.out` (not kept; `summary.out`, `excerpts.out`) | `browser test --headless --reproduce out/eov --output-path out/replay-N ... spec.ts` | the 341-action trace replays to the same violation 3 of 3 times, exit 2 |
| `shrink.out` | `browser shrink --headless --trace out/eov --output-path out/shrunk --time-limit 3m ... spec.ts` | 341 → 5 actions in 60 runs, 94 s; reproduced 2/2 |
| `shrunk-trace.out` | `bombadil trace out/shrunk` | the 5 actions: `+` three times, click the Label field, Escape |
| `replay-fixed.out` | `--reproduce out/shrunk` with `app-fixed/` served on :8931 | the shrunk trace replays without divergence and without a violation on the fix, exit 0 |
| `replay-pw-buggy.out`, `replay-pw-fixed.out` | `npx playwright test replay-bug-a.spec.ts` against `app/`, then `app-fixed/` | the shrunk trace rewritten as a Playwright test fails on the bug (exit 1) and passes on the fix (exit 0) |
| `sandbox-probe.out` | `uv run python research/examples/ui-fuzzing/sandbox-probe.py` (repo root) | Bombadil + Chromium + the fixture server run inside `arbiter.sandbox.bwrap_argv(net=False)` (network unshared), with and without `--no-sandbox`; both exit 2 with Bug A found |
| `chrome-missing.out` | `env -u CHROME bombadil browser test --headless --time-limit 5s ... http://localhost:8931` | without `CHROME` the binary finds no browser: exit 1 |
| `sizes.out` | `du -sh out/*` | trace sizes: 17-19 MB per 2-minute browser trace with screenshots, 1.3 MB for 341 actions, 4-8 KB per terminal trace |
| `shrunk-actions.out` | `./shrunk-actions.sh` (`bombadil trace out/shrunk --json` through `jq`) | one line per state of the shrunk trace, for the deck |
| `summary.out` | `python3 summarize.py` | time to first violation per property, action count, exit code per run |
| `dry-use/` | the edited e2e-design skill run by a fresh subagent: `req.md --design-only --slug fixture-counter-list --out-dir /tmp/e2e-uifuzz` against this fixture (T-77 step 4a check) | 5 obligations with `"technique": "UIPBT"` and an `Exploration:` line in `final-message.md` |
