#!/usr/bin/env bash
# cosmic-ray on eval/seeded/python/09-clean-refund-guarded: whole file, then only the lines the change added.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export PATH=/tmp/mutation-testing-venv/bin:$PATH
"$here/../prepare.sh" python 09-clean-refund-guarded /tmp/mu-cr09
cd /tmp/mu-cr09
cp "$here/cosmic-ray.toml" .
cosmic-ray baseline cosmic-ray.toml > "$here/baseline.out" 2>&1
cosmic-ray init cosmic-ray.toml all.sqlite
cosmic-ray init cosmic-ray.toml diff.sqlite
cr-filter-git --config cosmic-ray.toml diff.sqlite   # marks mutants outside `git diff HEAD~1` as skipped
for s in all diff; do
  cosmic-ray exec cosmic-ray.toml $s.sqlite
  cr-report $s.sqlite > "$here/report-$s.out"
  # one line per mutant: operator, occurrence, line, outcome
  cosmic-ray dump $s.sqlite | python -c '
import json, sys
for row in sys.stdin:
    job, res = json.loads(row)
    m = job["mutations"][0]
    print(m["operator_name"], m["occurrence"], "line", m["start_pos"][0], (res or {}).get("test_outcome") or (res or {}).get("worker_outcome"))
' > "$here/mutants-$s.out"
done
