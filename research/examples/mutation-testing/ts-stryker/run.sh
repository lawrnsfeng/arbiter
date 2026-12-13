#!/usr/bin/env bash
# StrykerJS (command runner + node --test) on eval/seeded/ts/09-clean-refund-guarded:
# 1) whole file, 2) only refund() (diff range), 3) refund() against a weak test.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
"$here/../prepare.sh" ts 09-clean-refund-guarded /tmp/mu-ts09s
cd /tmp/mu-ts09s
npm i --silent --no-audit --no-fund -D @stryker-mutator/core@10.1.1 >/dev/null
cp "$here/stryker.config.json" .
npx stryker run 2>&1 > "$here/full.out"
npx stryker run --mutate src/order.ts:16-19 > "$here/refund-range.out" 2>&1
git apply "$here/weak-test.patch"
npx stryker run --mutate src/order.ts:16-19 > "$here/refund-range-weak-test.out" 2>&1
git apply -R "$here/weak-test.patch"
# every mutant of refund() with its status, from the json reporter (case tests)
npx stryker run --mutate src/order.ts:16-19 >/dev/null 2>&1
node -e 'for (const f of Object.values(require("./reports/mutation/mutation.json").files)) for (const m of f.mutants) console.log(`${m.location.start.line}:${m.location.start.column} ${m.mutatorName} ${m.status} -> ${m.replacement}`)' > "$here/refund-range-mutants.out"
# exercise answer: one more test kills the pay() guard survivor and the message survivors
git apply "$here/exercise-test.patch"
npx stryker run > "$here/full-exercise-test.out" 2>&1
git apply -R "$here/exercise-test.patch"
