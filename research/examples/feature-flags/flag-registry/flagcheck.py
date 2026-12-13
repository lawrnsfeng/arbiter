"""Check flag keys in code against a flag registry (stdlib only).

Usage: python flagcheck.py <registry.json> <src dir> <today YYYY-MM-DD>
Exit 1 when a finding is printed.
"""

import datetime
import json
import re
import sys
from pathlib import Path

# OpenFeature evaluation calls in Python (snake_case) and TypeScript (camelCase) with a literal key.
CALL = re.compile(r"\b(?:get|Get)_?(?:boolean|string|integer|float|number|object)_?(?:value|details)(?:_async)?\(\s*[\"']([^\"']+)[\"']", re.I)
PERMANENT = {"kill-switch", "permission"}  # long-lived by design (Hodgson; Unleash flag types)


def main(registry: str, src: str, today: str) -> int:
    flags = {f["key"]: f for f in json.loads(Path(registry).read_text())}
    day = datetime.date.fromisoformat(today)
    used: dict[str, list[str]] = {}
    for path in sorted(Path(src).rglob("*")):
        if path.suffix in {".py", ".ts", ".tsx", ".js"}:
            for n, line in enumerate(path.read_text().splitlines(), 1):
                for key in CALL.findall(line):
                    used.setdefault(key, []).append(f"{path}:{n}")
    out = []
    for key, where in used.items():
        if key not in flags:
            out.append(f"{where[0]}: unknown flag {key!r}: not in the registry, so it always evaluates to the default")
    for key, f in flags.items():
        temporary = f["kind"] not in PERMANENT
        if not f["owner"]:
            out.append(f"{registry}: flag {key!r} has no owner")
        if temporary and not f["expires"]:
            out.append(f"{registry}: {f['kind']} flag {key!r} has no expiry date")
        if temporary and f["expires"] and datetime.date.fromisoformat(f["expires"]) < day and key in used:
            out.append(f"{used[key][0]}: {f['kind']} flag {key!r} expired {f['expires']} and is still read")
    print("\n".join(out) or "ok")
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
