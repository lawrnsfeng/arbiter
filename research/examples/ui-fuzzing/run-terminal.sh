#!/usr/bin/env bash
# Three terminal runs of cli.py under the terminal defaults, 2 minutes each at most.
set -u
cd "$(dirname "$0")"
B=${BOMBADIL:-$HOME/.cache/arbiter/bin/bombadil}
mkdir -p out
for n in 1 2 3; do
  "$B" terminal test --specification=term-spec.ts --time-limit 2m --output-path "out/term-$n" python3 cli.py > "term-$n.out" 2>&1
  echo "exit: $?" >> "term-$n.out"
done
