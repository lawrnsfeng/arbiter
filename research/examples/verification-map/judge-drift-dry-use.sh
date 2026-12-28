#!/usr/bin/env bash
# T-78 step 4b check: e2e-judge step 8b by hand, with the map at e2e/features/ as the skill reads it.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
S=$(mktemp -d)
cd "$S"
git init -q -b main . && git config user.email demo@example.invalid && git config user.name demo && git config commit.gpgsign false
mkdir -p app e2e && cp "$HERE/../ui-fuzzing/app/index.html" app/ && cp -r "$HERE/features" e2e/features
git add -A && git commit -q -m base && BASE=$(git rev-parse HEAD)
sed -i 's|<a id="back" href="#list">Back</a>|<a id="back" href="#detail">Back</a>|' app/index.html
git commit -q -am "app: change the Back link"
echo "\$ git diff --name-only BASE..HEAD"; git diff --name-only "$BASE"..HEAD
echo "### Map drift"; python3 "$HERE/drift.py" --map e2e/features --base "$BASE" | sed 's/^/- /'
printf '\n<!-- reviewed -->\n' >> e2e/features/counter.md
printf '\n<!-- reviewed -->\n' >> e2e/features/list-detail.md
git commit -q -am "map: review both areas"
echo "\$ git diff --name-only BASE..HEAD"; git diff --name-only "$BASE"..HEAD
echo "### Map drift"; python3 "$HERE/drift.py" --map e2e/features --base "$BASE" | sed 's/^/- /'
rm -rf "$S"
