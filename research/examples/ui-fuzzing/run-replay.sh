#!/usr/bin/env bash
# Q2: stop at the first violation, replay that trace three times, then shrink it.
set -u
cd "$(dirname "$0")"
B=${BOMBADIL:-$HOME/.cache/arbiter/bin/bombadil}
export CHROME=${CHROME:-$HOME/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome}
mkdir -p out
"$B" browser test --headless --exit-on-violation --time-limit 2m --output-path out/eov http://localhost:8931 spec.ts > eov.out 2>&1
echo "exit: $?" >> eov.out
for n in 1 2 3; do
  "$B" browser test --headless --reproduce out/eov --output-path "out/replay-$n" http://localhost:8931 spec.ts > "replay-$n.out" 2>&1
  echo "exit: $?" >> "replay-$n.out"
done
"$B" browser shrink --headless --trace out/eov --output-path out/shrunk --time-limit 3m http://localhost:8931 spec.ts > shrink.out 2>&1
echo "exit: $?" >> shrink.out
"$B" trace out/shrunk > shrunk-trace.out 2>&1
echo "exit: $?" >> shrunk-trace.out
