"""Mine recurring finding classes from arbiter eval reports.

Reads every eval/results/**/report.json under ROOT (default: the main checkout's gitignored
~/relic/arbiter/eval/results). Skips reports whose .repo is null. Normalises the repo to its
basename without a SWE-style "-<digits>" suffix or "<org>__" prefix (pallets__flask-2588 -> flask).
Dedupes findings across runs by (repo, file, line, claim[:120]). A class is (repo, agent, axis);
a PR is the report's parent directory name.

Writes classes.csv (repo,agent,axis,distinct_locations,distinct_prs). A class-location is a (file, line)
in one class; a location flagged under two classes counts twice. Then prints the top 10
classes with distinct_locations >= 3 and distinct_prs >= 2.
Usage: uv run python mine.py [ROOT]
"""

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path.home() / "relic/arbiter/eval/results")
OUT = Path(__file__).resolve().parent


def repo_name(repo: str) -> str:
    name = Path(repo).name
    name = name.split("__", 1)[-1]
    return re.sub(r"-\d+$", "", name)


def main() -> None:
    reports = sorted(ROOT.rglob("report.json"))
    seen: set[tuple[str, str, int, str]] = set()
    locations: dict[tuple[str, str, str], set[tuple[str, int]]] = defaultdict(set)
    prs: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    skipped = findings = 0
    tools: Counter[str] = Counter()
    for path in reports:
        report = json.loads(path.read_text())
        if report.get("repo") is None:
            skipped += 1
            continue
        repo = repo_name(report["repo"])
        for f in report.get("findings") or []:
            findings += 1
            if not f.get("agent"):
                tools[(f.get("claim") or "").split(":", 1)[0]] += 1
            key = (repo, f.get("file") or "", f.get("line") or 0, (f.get("claim") or "")[:120])
            if key in seen:
                continue
            seen.add(key)
            cls = (repo, f.get("agent") or "?", f.get("axis") or "?")
            locations[cls].add((key[1], key[2]))
            prs[cls].add(path.parent.name)
    rows = sorted(
        ((*cls, len(locations[cls]), len(prs[cls])) for cls in locations),
        key=lambda r: (-r[3], -r[4], r[:3]),
    )
    with (OUT / "classes.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["repo", "agent", "axis", "distinct_locations", "distinct_prs"])
        w.writerows(rows)
    print(f"reports {len(reports)} · skipped (repo null) {skipped} · findings {findings} · distinct {len(seen)}"
          f" · classes {len(rows)}")
    qualifying = [r for r in rows if r[3] >= 3 and r[4] >= 2]
    no_agent = [r for r in rows if r[1] == "?"]
    print(f"qualifying classes {len(qualifying)} · classes without an agent (tool-emitted) {len(no_agent)},"
          f" {sum(r[3] for r in no_agent)} of {sum(r[3] for r in rows)} class-locations")
    top_tools = ", ".join(f"{t} {n}" for t, n in tools.most_common(7))
    print("tool-emitted findings by tool (claim prefix, before dedupe), top 7:", top_tools)
    top = qualifying[:10]
    print("top classes (distinct_locations >= 3 and distinct_prs >= 2):")
    print("repo,agent,axis,distinct_locations,distinct_prs")
    for r in top:
        print(",".join(map(str, r)))
    if not top:
        print("none: no class qualifies")


if __name__ == "__main__":
    main()
