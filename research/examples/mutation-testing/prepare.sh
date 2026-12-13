#!/usr/bin/env bash
# Copy a seeded case's base into /tmp and apply its change.patch as a second commit.
# usage: prepare.sh <python|ts> <case> <dest>
set -euo pipefail
repo=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
lang=$1 case=$2 dest=$3
rm -rf "$dest"; cp -r "$repo/eval/seeded/$lang/$case/base" "$dest"; cd "$dest"
g() { git -c user.email=x@y -c user.name=x "$@"; }
g init -q; g add -A; g commit -qm base
g apply "$repo/eval/seeded/$lang/$case/change.patch"; g add -A; g commit -qm change
