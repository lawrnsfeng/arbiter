"""Print the deduped findings of one class (repo, agent, axis) as `PR file:line claim[:140]`.

Usage: uv run python show_class.py <repo> <agent|?> <axis> [limit] [ROOT]
"""

import json
import sys
from pathlib import Path

from mine import repo_name

repo, agent, axis = sys.argv[1:4]
limit = int(sys.argv[4]) if len(sys.argv) > 4 else 1000
root = Path(sys.argv[5] if len(sys.argv) > 5 else Path.home() / "relic/arbiter/eval/results")
seen, shown = set(), 0
for path in sorted(root.rglob("report.json")):
    report = json.loads(path.read_text())
    if report.get("repo") is None or repo_name(report["repo"]) != repo:
        continue
    for f in report.get("findings") or []:
        claim = f.get("claim") or ""
        key = (f.get("file"), f.get("line"), claim[:120])
        if key in seen:
            continue
        seen.add(key)
        if (f.get("agent") or "?", f.get("axis") or "?") == (agent, axis) and shown < limit:
            shown += 1
            print(f"{path.parent.name} {f.get('file')}:{f.get('line')} {claim[:140]}")
