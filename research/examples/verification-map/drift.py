"""Map drift: areas whose source paths changed since <base> while their area file did not.

Usage (from the repo root): python3 drift.py --map e2e/features --base <rev>
Reads the `## Areas` table (| area | file | source paths |) of <map>/README.md. Source paths are
globs relative to the repo root, in backticks, comma- or space-separated; `*` also crosses `/`.
"""

import argparse
import fnmatch
import re
import subprocess
from pathlib import Path


def areas(readme: Path) -> list[tuple[str, str, list[str]]]:
    rows, in_table = [], False
    for line in readme.read_text().splitlines():
        if line.startswith("## "):
            in_table = line.strip() == "## Areas"
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not in_table or len(cells) != 3 or cells[0] in ("area", "") or set(cells[0]) <= {"-"}:
            continue
        link = re.search(r"\(([^)]+)\)", cells[1])
        rows.append((cells[0], link[1] if link else cells[1].strip("`"), re.findall(r"`([^`]+)`", cells[2])))
    return rows


def changed(base: str) -> list[str]:
    out = subprocess.run(["git", "diff", "--name-only", f"{base}..HEAD"], capture_output=True, text=True, check=True)
    return out.stdout.split()


def drift(map_dir: Path, base: str) -> list[str]:
    files = changed(base)
    lines = []
    for area, file, globs in areas(map_dir / "README.md"):
        area_file = (map_dir / file).as_posix()
        hits = [f for f in files if any(fnmatch.fnmatch(f, g) for g in globs)]
        if hits and area_file not in files:
            lines.append(f"{area}: {area_file} unchanged; source changed: {', '.join(hits)}")
    return lines


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", type=Path, default=Path("e2e/features"))
    ap.add_argument("--base", required=True)
    a = ap.parse_args()
    print("\n".join(drift(a.map, a.base)) or "none")
