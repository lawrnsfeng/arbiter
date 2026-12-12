#!/usr/bin/env bash
# Runs every step in a scratch copy; writes the verbatim outputs next to this script.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
PY=/tmp/golden-tests-venv/bin/python
W=$(mktemp -d /tmp/golden-py.XXXX)
cp "$HERE"/receipt.py "$HERE"/test_*.py "$W"/
cd "$W"
T() { "$PY" -m pytest -q -p no:cacheprovider --snapshot-no-colors "$@" 2>&1 | sed "s#$W#<scratch>#g"; }

T --snapshot-update test_receipt.py test_naive.py > "$HERE/01-record.out"
cp __snapshots__/test_receipt.ambr "$HERE/test_receipt.ambr"
T test_naive.py > "$HERE/02-naive-rerun.out"
T test_receipt.py > "$HERE/03-normalised-rerun.out"

sed -i 's/ROUND_HALF_UP/ROUND_DOWN/g' receipt.py              # the regression: half-up became truncation
T test_receipt.py > "$HERE/04-regression-caught.out"
cp "$HERE/receipt.py" receipt.py                              # the fix
T test_receipt.py > "$HERE/05-fixed.out"

sed -i 's/ROUND_HALF_UP/ROUND_DOWN/g' receipt.py              # same bug, but the author re-records the golden
cp __snapshots__/test_receipt.ambr before.ambr
T --snapshot-update test_receipt.py > "$HERE/06-bug-approved.out"
diff -u before.ambr __snapshots__/test_receipt.ambr | sed 's/^\(---\|+++\) \([^\t]*\).*/\1 \2/' >> "$HERE/06-bug-approved.out"
T test_receipt.py test_spec.py > "$HERE/07-spec-test-catches.out"
rm -rf "$W"
