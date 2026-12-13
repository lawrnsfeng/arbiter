#!/usr/bin/env bash
# Installs vitest into a scratch dir (never into this repo) and writes verbatim outputs next to this script.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d /tmp/golden-ts.XXXX)
cp "$HERE"/slug.ts "$HERE"/slug.*.test.ts "$W"/
cd "$W"
printf '{"name":"slug","private":true,"type":"module"}\n' > package.json
npm install --silent --no-audit --no-fund vitest@5.1.2 > /dev/null 2>&1
V() { NO_COLOR=1 npx --no-install vitest run "$@" 2>&1 | sed -e "s#$W#<scratch>#g" -e 's/ *Start at .*//' -e 's/ *Duration .*//'; }

npx --no-install vitest --version > "$HERE/00-version.out"
CI=true V slug.snap.test.ts > "$HERE/01-ci-refuses-new-snapshot.out"
CI= V slug.snap.test.ts > "$HERE/02-record-buggy.out"        # local run writes the first snapshot
cp __snapshots__/slug.snap.test.ts.snap "$HERE/slug.snap.before"
CI=true V > "$HERE/03-snapshot-passes-spec-fails.out"

cp "$HERE/slug.fixed.ts" slug.ts                              # the fix
CI=true V > "$HERE/04-fix-trips-frozen-snapshot.out"
CI= V -u slug.snap.test.ts > "$HERE/05-reapprove.out"
diff -u "$HERE/slug.snap.before" __snapshots__/slug.snap.test.ts.snap | sed 's/^\(---\|+++\) \([^\t]*\).*/\1 \2/' | sed "s#$HERE/##" >> "$HERE/05-reapprove.out"
CI=true V >> "$HERE/05-reapprove.out"
rm -rf "$W"
