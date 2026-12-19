"""Run with the griffe venv's python (tools.EPHEMERAL["griffe"]), never imported by arbiter: the breaking changes
between two checkouts of the same Python packages, as a JSON list on stdout.

Usage: griffe_api.py OLD_DIR NEW_DIR PACKAGE... Loading is static (inspection off), so no repo code runs.
"""

import json
import re
import sys
from pathlib import Path

import griffe  # ty: ignore[import-not-found]  # only in the griffe venv

ANSI = re.compile(r"\x1b\[[0-9;]*m")


def main(old: Path, new: Path, pkgs: list[str]) -> None:
    out: list[dict[str, object]] = []
    for pkg in pkgs:
        try:
            a = griffe.load(pkg, search_paths=[str(old)], allow_inspection=False, try_relative_path=False)
            b = griffe.load(pkg, search_paths=[str(new)], allow_inspection=False, try_relative_path=False)
            for br in griffe.find_breaking_changes(a, b):
                fp = Path(str(br.obj.filepath)).resolve()
                on_new = fp.is_relative_to(new)
                out.append(
                    {
                        "path": br.obj.path,
                        "file": fp.relative_to(new if on_new else old).as_posix(),
                        "line": br.obj.lineno if on_new else None,  # a removed object only has an old line
                        "kind": br.kind.value,
                        # drop the "file:line: " location and the terminal colours
                        "text": ANSI.sub("", br.explain()).split(": ", 1)[-1],
                    }
                )
        except Exception as e:  # one unloadable package must not hide the others
            out.append({"error": f"{pkg}: {e}"[:200]})
    print(json.dumps(out))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3:])
