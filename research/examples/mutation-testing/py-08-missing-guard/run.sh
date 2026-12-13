#!/usr/bin/env bash
# Limit check: diff-scoped cosmic-ray on eval/seeded/python/08-refund-after-ship, whose refund() has NO guard.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export PATH=/tmp/mutation-testing-venv/bin:$PATH
"$here/../prepare.sh" python 08-refund-after-ship /tmp/mu-cr08
cd /tmp/mu-cr08
cp "$here/../py-cosmic-ray/cosmic-ray.toml" .
{ echo "## change.patch (src)"; git show HEAD -- shop/order.py | sed -n '/^@@/,$p'; } > "$here/run.out"
cosmic-ray init cosmic-ray.toml diff.sqlite
cr-filter-git --config cosmic-ray.toml diff.sqlite
cosmic-ray exec cosmic-ray.toml diff.sqlite
{ echo "## mutants on changed lines"; cosmic-ray dump diff.sqlite | python -c '
import json, sys
for row in sys.stdin:
    job, res = json.loads(row)
    m = job["mutations"][0]
    out = (res or {}).get("test_outcome") or (res or {}).get("worker_outcome")
    if out != "skipped": print(m["operator_name"], "line", m["start_pos"][0], out)
'; cr-report diff.sqlite | tail -3; } >> "$here/run.out"
