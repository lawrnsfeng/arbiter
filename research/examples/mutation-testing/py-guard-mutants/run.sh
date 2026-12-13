#!/usr/bin/env bash
# Patch-apply guard mutants (the shape a state gate could generate from a model's guard) against
# two suites for eval/seeded/python/09-clean-refund-guarded: the case's own tests and a weak variant.
# Both suites execute every changed line; only mutation tells them apart.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export PATH=/tmp/mutation-testing-venv/bin:$PATH
"$here/../prepare.sh" python 09-clean-refund-guarded /tmp/mu-guard
cd /tmp/mu-guard
suite() {  # $1 = label
  echo "## suite: $1"
  python -m pytest -q -p no:cacheprovider --cov=shop --cov-branch --cov-report=term-missing tests 2>&1 | grep -E "^Name|order.py|passed|failed"
  for m in "$here"/M*.patch; do
    git apply "$m"
    if python -m pytest -q -x -p no:cacheprovider tests >/dev/null 2>&1; then r=SURVIVED; else r=killed; fi
    git apply -R "$m"
    echo "$(basename "$m" .patch): $r"
  done
}
suite "case tests (change.patch)"
git apply "$here/weak-test.patch"
suite "weak test: try/except instead of pytest.raises"
git apply -R "$here/weak-test.patch"
