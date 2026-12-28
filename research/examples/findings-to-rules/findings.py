"""Print the deduped findings of one repo whose claim or fix mentions a word, with agent, axis and PR.

Usage: uv run python findings.py <repo> <word> [ROOT]   (repo normalised as in mine.py)
"""

import json
import sys
from pathlib import Path

from mine import repo_name

repo, word = sys.argv[1], sys.argv[2]
root = Path(sys.argv[3] if len(sys.argv) > 3 else Path.home() / "relic/arbiter/eval/results")
seen = set()
for path in sorted(root.rglob("report.json")):
    report = json.loads(path.read_text())
    if report.get("repo") is None or repo_name(report["repo"]) != repo:
        continue
    for f in report.get("findings") or []:
        claim, fix = f.get("claim") or "", f.get("fix") or ""
        key = (f.get("file"), f.get("line"), claim[:120])
        if key in seen or (word not in claim and word not in fix):
            continue
        seen.add(key)
        print(f"{path.parent.name} {f.get('agent')} {f.get('axis')} {f.get('file')}:{f.get('line')}")
        print(f"  claim: {claim}")
        print(f"  quote: {f.get('quote')}")
        print(f"  fix: {fix}")
