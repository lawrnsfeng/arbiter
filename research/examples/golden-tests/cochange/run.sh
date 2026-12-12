#!/usr/bin/env bash
# Builds a scratch git repo from ../py-receipt with two candidate changes, then runs the detector and the replay.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
SRC="$HERE/../py-receipt"
PY=/tmp/golden-tests-venv/bin/python
W=$(mktemp -d /tmp/golden-cc.XXXX)
cp "$SRC"/receipt.py "$SRC"/test_receipt.py "$SRC"/test_spec.py "$W"/
cd "$W"
T() { "$PY" -m pytest -q -p no:cacheprovider --snapshot-no-colors "$@" 2>&1 | grep -E "^  [-+] |^E  |snapshots? (passed|failed)|^[0-9]+ (passed|failed)"; }
printf '__pycache__/\n' > .gitignore
git init -q -b main . && git config user.email x@example.com && git config user.name x && git config commit.gpgsign false
"$PY" -m pytest -q -p no:cacheprovider --snapshot-update test_receipt.py > /dev/null
git add . && git commit -qm base

# Change A: a pure refactor; the golden is untouched and still passes.
git checkout -qb refactor
sed -i 's/amount/line_total/g' receipt.py
git commit -qam "refactor: rename amount"
# Change B: the rounding bug, with the golden re-recorded so the suite stays green.
git checkout -q main && git checkout -qb bug
sed -i 's/ROUND_HALF_UP/ROUND_DOWN/g' receipt.py
"$PY" -m pytest -q -p no:cacheprovider --snapshot-update test_receipt.py > /dev/null
git commit -qam "fix: simplify rounding"
# Change C: the same bug without touching the golden (control for arbiter's unit planning).
git checkout -q main && git checkout -qb bug-nogolden
sed -i 's/ROUND_HALF_UP/ROUND_DOWN/g' receipt.py
git commit -qam "fix: simplify rounding"

{
  echo "## change A (refactor)"; "$PY" "$HERE/golden_cochange.py" . main refactor; echo "exit $?"
  git checkout -q refactor; echo "tests on A:"; T test_receipt.py
  echo; echo "## change B (bug + re-recorded golden)"; "$PY" "$HERE/golden_cochange.py" . main bug; echo "exit $?"
  git checkout -q bug; echo "tests on B as submitted:"; T test_receipt.py
  echo; echo "## replay: B's code against main's golden (git checkout main -- __snapshots__)"
  git checkout -q main -- __snapshots__; T test_receipt.py
  git checkout -q bug -- __snapshots__
  echo; echo "## contract test on B (test_spec.py, written from the module docstring)"; T test_spec.py
} > "$HERE/cochange.out"

# How arbiter plans B and C (plan only: no model calls). Unit language and the per-unit agents it schedules.
ARB=$(git -C "$HERE" rev-parse --show-toplevel)
{
  for br in bug bug-nogolden; do
    git checkout -q "$br"; P=$(mktemp -d /tmp/golden-plan.XXXX)
    (cd "$ARB" && uv run --quiet arbiter plan --repo "$W" --base main --effort standard "$P" > /dev/null 2>&1)
    echo "## arbiter plan, branch $br"
    jq -c '{units: [.units[] | {id, lang, files: [.files[] | {path, churn}]}], agents: ([.schedule.tasks[][1]] | unique), notes}' "$P/plan.json"
    rm -rf "$P"
  done
} > "$HERE/plan.out"
rm -rf "$W"
