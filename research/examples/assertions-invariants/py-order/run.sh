#!/usr/bin/env bash
# Regenerates every *.out in this folder. PY: a Python 3.13 with icontract==2.7.3, pytest and bandit installed.
set -u
PY=${PY:-/tmp/assertions-invariants-venv/bin/python}
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")"
# order.machine.json and model.out come from arbiter itself; set ARBITER to an arbiter checkout to regenerate them.
if [ -n "${ARBITER:-}" ]; then
  here=$PWD
  (cd "$ARBITER" && uv run --quiet python -c "
import json, sys
sys.path.insert(0, 'tests')
from test_statecheck import order
m = json.loads(json.dumps(order()).replace('shop/order.py', 'order.py'))
json.dump(m, open('$here/order.machine.json', 'w'), indent=2)
")
  (cd "$ARBITER" && uv run --quiet python -c "
import json
from arbiter import statecheck
print(json.dumps(statecheck.enumerate_(json.load(open('$here/order.machine.json')))['violations'], indent=2))
") > model.out
fi
"$PY" emit_invariants.py order.machine.json > order_invariants.py
run() { out=$1; shift; { echo "\$ $*"; "$@"; echo "exit=$?"; } > "$out" 2>&1; }
run replay_buggy.out "$PY" replay.py order_buggy
run replay_buggy_O.out "$PY" -O replay.py order_buggy
run replay_fixed.out "$PY" replay.py order_fixed
run tests.out "$PY" -m pytest -q -p no:cacheprovider test_order.py
run bench.out "$PY" bench.py
run bandit.out "$PY" -m bandit -q order_with_assert.py
