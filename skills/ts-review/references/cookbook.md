# TypeScript command cookbook

`V` = verified in the source column. `†` = from memory. Every command runs in the sandbox from §4.

| Task | Command |
|---|---|
| **Enumerate modules** | `codegraph files --format package` V (S10). `tsc -b` with project references † |
| **Dependency graph** | `npx depcruise src --include-only "^src" --output-type json` V (S36). `madge --circular --ts-config tsconfig.json src` (`--circular`, `--json`, `--depends`) V (S37) |
| **Graph-agnostic** | `codegraph impact <sym> --depth 2 --json`; `codegraph affected <files>`; `codegraph cycles` V (S10) |
| **Single test** | `npx vitest run file.test.ts -t "name"` † |
| **Property testing** | `fc.assert(fc.property(fc.string(), ...), { seed: 42 })` V (S42); the fixed seed makes the run repeat. Save the shrunk `Counterexample:` as an E4 test `arbiter_proof_<id>`. No symbolic checker: translate the condition to z3 by hand and replay its model as a concrete call (E3 snippet or E4 test) |
| **Stateful property** | `fc.assert(fc.property(fc.commands(cmds, { maxCommands: 10 }), (c) => fc.modelRun(() => ({ model, real }), c)), { seed: 42 })`: one `fc.Command` class per operation with `check` (guard) and `run` (act, then assert) † |
| **Fuzzing** | `npx jazzer FuzzTarget`; Jest `it.fuzz(...)` via `@jazzer.js/jest-runner` V (S42). Replay a find: `npx jazzer FuzzTarget <crash file>`, then copy the input into an E4 regression test † |
| **Mutation (test strength)** | `npx stryker run --incremental --force --mutate src/a.ts:5-7` V (S30). E7 needs a non-zero exit on survival, so run each surviving or hand-written patch mutant through a wrapper: `sh -c 'git apply M.patch || exit 2; npx vitest run <tests>; s=$?; git apply -R M.patch; [ $s -eq 0 ] && { echo "survived: M.patch"; exit 1; }; exit 0'`. Report only survivors on changed lines, ≤1 per line; skip logging, time and message-string mutants |
| **Golden replay** | `git checkout <base> -- <__snapshots__ paths>`, run that test without `-u` (`npx vitest run <test>`): it must fail showing the hidden diff. Then `git checkout HEAD -- <paths>` † |
| **Sanitizer / race** | `node --trace-warnings` †. `--unhandled-rejections=strict` † |
| **Interleaving replay** | Race tools stay silent on a check-then-act across an `await`. Force the order instead: `fc.scheduler()` / `fc.schedulerFor` with the counterexample's order, then assert the invariant. A seeded simulation runs twice with the same seed; both runs must print the same trace † |
| **Type checker as oracle** | `tsc --noEmit -p tsconfig.json` † |
| **SAST** | semgrep V. `eslint-plugin-security` †. CodeQL † |
| **API break** | `api-extractor` †. Schemas (base file from `git show <base>:<path>`): `oasdiff breaking <base-file> <head-file> --fail-on ERR`; `buf breaking --against '.git#ref=<base>'`; `npx graphql-inspector diff <base-file> <head-file>` † |
| **Benchmark** | `bench('name', () => ...)` with `vitest bench` V (S43). tinybench † |
| **e2e** | `npx playwright test file.spec.ts` † |
| Type gate | `npx tsc --noEmit -p .` (when `tsconfig.json` exists) |
| Lint gate | `npx eslint -f unix <files>` (when an eslint config exists) |
| Test gate | the package `test` script / `vitest run <files>` / `jest <files>` / `node --test` |
| Analyzers | `semgrep --config p/typescript` |
