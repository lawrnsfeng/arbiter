#!/usr/bin/env bash
# Regenerates every *.out in this folder. Needs node 24 (type stripping) and, for tsc.out, TSC pointing at TypeScript 5.9
# with @types/node 24 installed next to it (scratch: npm i typescript@5 @types/node@24 in /tmp/tscchk).
set -u
TSC=${TSC:-/tmp/tscchk/node_modules/.bin/tsc}
cd "$(dirname "$0")"
run() { out=$1; shift; { echo "\$ $*"; "$@"; echo "exit=$?"; } > "$out" 2>&1; }
run test_buggy.out node --test seats.test.ts
run test_noassert.out env SEATS=./seats_noassert.ts node --test seats.test.ts
run test_fixed.out env SEATS=./seats_fixed.ts node --test seats.test.ts
run tsc.out "$TSC" -p tsconfig.json --typeRoots "$(dirname "$TSC")/../@types"
