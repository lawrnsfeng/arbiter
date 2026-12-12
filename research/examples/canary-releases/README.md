# Canary release examples (T-64)

Run on 2026-12-12 on Linux (WSL2). Python examples use a scratch venv
(`uv venv /tmp/canary-releases-venv`, then `uv pip install scipy`): CPython 3.13.15, SciPy 1.18.1.
The TypeScript example uses Node v24.19.0 (`node --test` runs `.ts` by stripping types) and was
type-checked with `npx -p typescript@5.9 tsc --noEmit --strict --allowImportingTsExtensions --target es2022 --module nodenext versions.ts` (TypeScript 5.9.3, exit 0).
Every `*.out` file is the verbatim stdout+stderr of the command, with the exit code appended as `exit=N`.

| Example | Command (run inside the folder) | Output | What it shows |
|---|---|---|---|
| `01-canary-judge/` (`service.py`, `canary.py`) | `python canary.py v2` | `v2.out` (exit 1) | Release candidate v2 has two defects: a `KeyError` on an empty coupon field and an N+1 DB lookup. It runs as a 5% canary beside a 5% baseline of v1. The fleet-wide error rate is only 0.0112. The canary's own error rate is 0.2246 against a baseline of 0. The judge classifies `error_rate` High (critical), so the score is 0, the verdict FAIL and the action rollback. |
| same | `python canary.py v3` | `v3.out` (exit 0) | v3, the fixed candidate, gets score 100, PASS and promotion. `db_calls_per_request` rises 1.07x, from the coupon lookups that now succeed. That is inside `allowedIncrease` 1.2. |
| `02-rollback-safety/` (`versions.ts`, `rollback.test.ts`) | `RELEASE=one-step node --test rollback.test.ts` | `one-step.out` (exit 1) | An upgrade-downgrade test in the shape AWS describes: deploy to half the fleet, then to all of it, then roll back, with traffic in each stage. A one-step change of the stored format (`{total}` to `{v:2,cents}`) fails while old and new servers coexist: `cannot parse {"total":1.25}`. Only this one test runs for `one-step`. |
| same | `RELEASE=two-phase node --test rollback.test.ts` | `two-phase.out` (exit 0) | The same change split into prepare (read both formats, write the old one) and activate (write the new one). Each step is safe to roll forward and back. A third test, run only for `two-phase`, pins AWS's caveat: rolling from activate straight back to v1 is not safe. |
| `03-dormant-path/dormant.py` | `python dormant.py unsafe` | `unsafe.out` (exit 1) | The canary passes with 0/1000 errors, and 0/1 lines of the new `limits_check` run during it. A later policy push with a blank `limits` field then crashes every server. This is the shape of Google Cloud's 2025-06-12 incident. |
| same | `python dormant.py flagged` | `flagged.out` (exit 0) | The new path sits behind a default-off flag and ignores a blank block, so the same push is served. The canary still did not exercise the new path. Turning the flag on is its own staged rollout. |

The judge in `canary.py` is a teaching model of Spinnaker's documented default judge. It uses per-interval samples, a one-sided Mann-Whitney U test at 98% confidence, an `allowedIncrease` effect-size gate and critical metrics. It is not Kayenta: Kayenta's confidence-interval tolerance band and outlier removal are left out.
