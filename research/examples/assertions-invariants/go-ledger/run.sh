#!/usr/bin/env bash
# Regenerates every *.out in this folder with the local Go toolchain (go 1.26).
set -u
cd "$(dirname "$0")"
run() { out=$1; shift; { echo "\$ $*"; "$@" 2>&1 | sed -E 's/[0-9]+\.[0-9]+s/<time>/; s#^(\s+)/.*/go-ledger/#\1#'; echo "exit=${PIPESTATUS[0]}"; } > "$out"; }
run buggy_off.out go test -count=1 -v ./buggy
run buggy_on.out go test -count=1 -v -tags invariants ./buggy
run fixed_on.out go test -count=1 -v -tags invariants ./fixed
