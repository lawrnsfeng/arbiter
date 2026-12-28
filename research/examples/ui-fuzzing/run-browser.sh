#!/usr/bin/env bash
# Three default-spec and three custom-spec runs, 2 minutes each, against app/ on :8931.
# Traces go to out/ (gitignored, ~20 MB each); stdout+stderr go verbatim to <name>.out.
set -u
cd "$(dirname "$0")"
B=${BOMBADIL:-$HOME/.cache/arbiter/bin/bombadil}
export CHROME=${CHROME:-$HOME/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome}
mkdir -p out
for n in 1 2 3; do
  "$B" browser test --headless --time-limit 2m --output-path "out/default-$n" http://localhost:8931 > "default-$n.out" 2>&1
  echo "exit: $?" >> "default-$n.out"
done
for n in 1 2 3; do
  "$B" browser test --headless --time-limit 2m --output-path "out/custom-$n" http://localhost:8931 spec.ts > "custom-$n.out" 2>&1
  echo "exit: $?" >> "custom-$n.out"
done
