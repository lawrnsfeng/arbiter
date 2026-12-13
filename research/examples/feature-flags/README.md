# Feature-flag examples (T-63)

All run on 2026-12-12. Outputs are verbatim (`*.out`; the first line of each is the command).
Tools lived only in scratch places: `/tmp/feature-flags-venv` (Python 3.13.15: openfeature-sdk 0.11.0, pytest 9.2.0,
coverage 7.18.0), `/tmp/feature-flags-pir-venv` (Python 3.12.13: polyglot-piranha 0.4.9; it has no wheel for 3.13 and
its sdist build fails on 3.13 because PyO3 0.20.3 caps at 3.12), `/tmp/ff-ts` (`npm install @openfeature/server-sdk`
1.23.0 with @openfeature/core 1.12.0, Node v24.19.0), Go go1.26.5. No `node_modules`, venv or build output is kept here.

| Dir / file | Command (from that dir unless noted) | Shows |
|---|---|---|
| `py-both-states/off_only.out` | `pytest -q -p no:cacheprovider -k off test_pricing.py` | A suite that only runs the default (flag off) state passes: 3 passed. |
| `py-both-states/both_states.out` | `pytest -q -p no:cacheprovider test_pricing.py` | Running every test in both flag states (OpenFeature `InMemoryProvider`) finds the defect on the flag-on path: totals of -300 and -270 cents. |
| `py-both-states/fixed.out` | `PRICING_MODULE=pricing_fixed pytest -q -p no:cacheprovider test_pricing.py` | After the fix (`max(subtotal - coupon, 0)` on the new path) all 6 pass. |
| `ts-safe-default/buggy.out` | copy `*.ts` and `package.json` to a scratch dir, `npm install`, `node --test payments.test.ts` | The new payment path is read with default `true`. When the flag is missing (`errorCode=FLAG_NOT_FOUND reason=ERROR`) or disabled, the SDK returns the default and the risky path runs: 2 of 4 tests fail. |
| `ts-safe-default/fixed.out` | `PAYMENTS_MODULE=./payments_fixed.ts node --test payments.test.ts` | Default `false` (legacy behaviour when off): 4 of 4 pass. |
| `flag-registry/buggy.out` | `python flagcheck.py flags.json app 2026-12-12` | A 50-line stdlib checker compares flag keys in code with a registry: an unknown key (typo `new-chekout`), an expired release flag still read, and a flag with no owner or expiry. Exit 1. |
| `flag-registry/fixed.out` | `python flagcheck.py flags_fixed.json app_fixed 2026-12-12` | The fixed code and registry: `ok`, exit 0. |
| `flag-registry/typo_demo.out` | `python typo_demo.py` | The typo at run time: with `new-checkout` turned on, the buggy code still returns `legacy`; the SDK reports `FLAG_NOT_FOUND` and returns the default, silently. |
| `piranha-cleanup/go_test_before.out` | `go test ./...` in a copy of `before/` | Go service with a stale release flag; 3 tests (flag on, flag off, empty cart) pass. |
| `piranha-cleanup/piranha.out` | `python piranha_go.py <copy>` (Piranha venv) | Polyglot Piranha replaces `flags.IsEnabled("new-checkout")` with `true` and its built-in Go rule simplifies `true && len(cart) > 0` to `len(cart) > 0`. |
| `piranha-cleanup/go_test_after.out` | `go test ./...` after the cleanup | The flag-off test now fails: it pins the removed behaviour. |
| `piranha-cleanup/go_test_after_fix.out` | `go test ./...` after deleting `TestCheckoutFlowFlagOff` (`after/`) | Passes: a flag-removal change must delete the obsolete flag tests too. |
| `piranha-cleanup/piranha_py_ts.out` | `python piranha_py_ts.py` (Piranha venv) | The same seed rule and edge on Python and TypeScript snippets: the seed rewrite applies, but no built-in cleanup follows (`if True and cart:` and `if (true && ...)` stay). |
| `a8-trigger/a8_trigger.out` | `PYTHONPATH=. python research/examples/feature-flags/a8-trigger/a8_trigger.py` from the repo root | arbiter's A8 trigger regexes (`arbiter/triggers.py` `A8_PATH`, `A8_LINE`, at 22a7ed1) stay silent on four flag-evaluation lines in `src/` and fire only on an env var read and a `config/` file. |
| `state-gate-coverage/needed_lines.out` | `PYTHONPATH=. python research/examples/feature-flags/state-gate-coverage/needed_lines.py` from the repo root | The state gate's `needed_lines` for `pricing.py` are the flag-on branch body, lines 12 and 13; the flag-off fall-through (line 14) is not required. |
| `state-gate-coverage/coverage_off.out`, `coverage_on.out` | `coverage run --include=pricing.py -m pytest ... -k off` / `-k "not off"` in `py-both-states/` | A flag-off-only suite misses lines 12-13, so the state gate would report `arbiter-state-coverage`. A flag-on-only suite misses only line 14, which the gate does not require. |
