"""Time to first violation per property, from the verbatim run outputs (*.out)."""

import re
import sys
from pathlib import Path

VIOLATED = re.compile(r"^(\w+) was violated:")
AT = re.compile(r"however at (\d\d):(\d\d\.\d\d\d)")
ACTION = re.compile(r"^\d\d:\d\d\.\d\d\d ", re.M)


def first_violations(text: str) -> dict[str, tuple[float, int]]:
    seen: dict[str, tuple[float, int]] = {}
    prop = None
    for line in text.splitlines():
        if m := VIOLATED.match(line):
            prop = m[1]
        elif prop and (m := AT.search(line)):
            t = int(m[1]) * 60 + float(m[2])
            first, n = seen.get(prop, (t, 0))
            seen[prop] = (min(first, t), n + 1)
            prop = None
    return seen


def main() -> None:
    for path in sorted(Path(sys.argv[1] if len(sys.argv) > 1 else ".").glob("*.out")):
        text = path.read_text()
        exit_line = text.rstrip().splitlines()[-1]
        found = first_violations(text)
        cells = ", ".join(f"{p} first at {t:.3f}s ({n} reports)" for p, (t, n) in sorted(found.items())) or "none"
        actions = len(ACTION.findall(text))
        print(f"{path.name}: {exit_line}; {actions} actions logged; {cells}")


if __name__ == "__main__":
    main()
