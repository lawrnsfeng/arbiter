#!/usr/bin/env bash
# Q3: detect a stale map. A scratch repo holds the fixture app and this map; the app changes, then the map.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
S=$(mktemp -d)
cd "$S"
git init -q -b main . && git config user.email demo@example.invalid && git config user.name demo
mkdir -p app && cp "$HERE/../ui-fuzzing/app/index.html" app/ && cp -r "$HERE/features" features
git add -A && git commit -q --no-gpg-sign -m base && BASE=$(git rev-parse HEAD)
echo "\$ python3 drift.py --map features --base BASE    # nothing changed yet"
python3 "$HERE/drift.py" --map features --base "$BASE"
sed -i 's|<a id="back" href="#list">Back</a>|<a id="back" href="#detail">Back</a>|' app/index.html
git commit -q --no-gpg-sign -am "app: change the Back link"
echo "\$ python3 drift.py --map features --base BASE    # after the app change"
python3 "$HERE/drift.py" --map features --base "$BASE"
echo "<!-- reviewed after the Back link change -->" >> features/counter.md
echo "<!-- reviewed after the Back link change -->" >> features/list-detail.md
git commit -q --no-gpg-sign -am "map: review both areas"
echo "\$ python3 drift.py --map features --base BASE    # after both area files are touched"
python3 "$HERE/drift.py" --map features --base "$BASE"
rm -rf "$S"
