"""`arbiter behaviours`: the test-name catalog (`list`) and the diff-scoped test-name lint (`lint`), ledger
PL-06..PL-08.

Test names read as feature, rule and case (skills/plan-intent/references/ac-grammar.md); arbiter/testnames.py parses
them in the cache venv, since arbiter itself stays stdlib-only."""

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from . import ArbiterExit, diff, tools

ID_SEGMENT = re.compile(r"^(ac|ec|e|o)\d+$", re.IGNORECASE)
SPLIT = re.compile(r"[^A-Za-z0-9]+|(?<=[a-z0-9])(?=[A-Z])")
LINTED = frozenset({"rust", "go", "typescript"})
SEP = " \N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK} "  # as in testnames.SEP, which this module cannot import
ID_MESSAGE = 'test name carries the id "{}"; ids belong in the plan\'s AC → test map, not the name'
RULE_MESSAGE = (
    "no rule level: put the case under mod when_…/with_…/without_…/given_… (Rust), "
    "t.Run(\"when …\") (Go) or describe('when …') (TS)"
)

type Case = dict[str, Any]


def is_test_file(path: str) -> bool:
    if path.endswith(".rs"):
        return True  # the scanner keeps only files with a test attribute
    return path.endswith("_test.go") or bool(tools.TS_TEST_FILE.search(path) or tools.PY_TEST_FILE.search(path))


def _launcher() -> Path:
    exe = tools.BIN / "testnames"
    if not exe.exists():
        tools.BIN.mkdir(parents=True, exist_ok=True)
        if err := tools._install_venv("testnames", tools.EPHEMERAL["testnames"][1], os.environ.copy()):
            raise ArbiterExit(2, f"arbiter: test-name parser unavailable: {err}")
    return exe


def scan(repo: Path, paths: Iterable[str]) -> list[dict[str, Any]]:
    files = [{"path": p, "file": str(repo / p)} for p in paths if is_test_file(p)]
    if not files:
        return []
    p = subprocess.run(
        [str(_launcher()), str(Path(tools.__file__).with_name("testnames.py"))],
        input=json.dumps(files),
        capture_output=True,
        text=True,
        timeout=300,
    )
    if p.returncode:
        raise ArbiterExit(5, f"arbiter: test-name parser failed: {p.stderr.strip()[-300:]}")
    out: list[dict[str, Any]] = json.loads(p.stdout)
    for f in out:
        if f["error"]:
            print(f"{f['path']}: error {f['error']}", file=sys.stderr)
    return out


def test_path(c: Case) -> str:
    return SEP.join(x for x in (c["feature"], c["rule"], c["case"]) if x is not None)


def _repo() -> Path:
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode:
        raise ArbiterExit(2, "arbiter: behaviours needs a git repository")
    return Path(top.stdout.strip())


def _list(paths: list[str], as_json: bool) -> int:
    repo = _repo()
    # ls-files from the current directory takes cwd-relative paths and prints cwd-relative names; ask for full names
    names = diff.git(Path.cwd(), "ls-files", "--full-name", "--", *paths).splitlines()
    files = scan(repo, names)
    if as_json:
        rows = [
            {"path": f["path"], **{k: c[k] for k in ("line", "end_line", "lang", "feature", "rule", "case", "dynamic")}}
            | {"test_path": test_path(c)}
            for f in files
            for c in f["cases"]
        ]
        print(json.dumps(rows, indent=1, ensure_ascii=False))
        return 0
    for f in files:
        if not f["cases"]:
            continue
        print(f["path"])
        groups: dict[str, dict[str, list[Case]]] = {}
        for c in f["cases"]:
            groups.setdefault(c["feature"], {}).setdefault(c["rule"] or "(no rule)", []).append(c)
        for feature, rules in groups.items():
            print(f"  {feature}")
            for rule, cases in rules.items():
                print(f"    {rule}")
                for c in cases:
                    print(f"      {c['case']}  :{c['line']}")
    return 0


def problems(c: Case) -> list[tuple[str, str]]:
    """(rule id, message) per test-name problem in one changed case."""
    out = []
    if not c["dynamic"]:
        feature = c["feature"].split(SEP)[-1].split("::")[-1]
        segments = [s for part in (feature, c["rule"] or "", c["case"]) for s in SPLIT.split(part) if s]
        if seg := next((s for s in segments if ID_SEGMENT.match(s)), None):
            out.append(("id", ID_MESSAGE.format(seg)))
    if c["rule"] is None:
        out.append(("rule", RULE_MESSAGE))
    if not c["dynamic"] and "should" in SPLIT.split(c["case"]):
        out.append(("should", 'state the outcome, not "should"'))
    return out


def _lint(base_ref: str | None, fmt: str) -> int:
    repo = _repo()
    base = diff.resolve_base(repo, base_ref)
    try:
        change = diff.collect(repo, base)
    except ArbiterExit as e:
        if e.code != 3:
            raise
        print("test names: no changes")
        return 0
    for note in change["notes"]:  # lint reads commits: say so when the working tree holds more
        print(f"test names: {note}", file=sys.stderr)
    added = {
        f["path"]: {n for h in f["hunks"] for n, _ in h["added"]}
        for f in change["files"]
        if not f["excluded"] and not f["binary"]
    }
    checked = found = 0
    for f in scan(repo, [p for p, lines in added.items() if lines and (repo / p).is_file()]):
        lines = added[f["path"]]
        for c in f["cases"]:
            if c["lang"] not in LINTED or not any(c["line"] <= n <= c["end_line"] for n in lines):
                continue
            checked += 1
            for rule, msg in problems(c):
                found += 1
                if fmt == "github":
                    print(f"::error file={f['path']},line={c['line']},title=test-name/{rule}::{msg}")
                else:
                    print(f"{f['path']}:{c['line']}: test-name/{rule}: {msg}")
    print(f"test names: {checked} changed tests checked, {found} problems")
    return 1 if found else 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="arbiter behaviours")
    sub = ap.add_subparsers(dest="action", required=True)
    ls = sub.add_parser("list", help="every test as feature, rule and case")
    ls.add_argument("paths", nargs="*")
    ls.add_argument("--json", action="store_true")
    lt = sub.add_parser("lint", help="test-name problems in the tests a diff adds or changes")
    lt.add_argument("--base")
    lt.add_argument("--format", choices=("text", "github"), default="text")
    a = ap.parse_args(argv)
    if a.action == "list":
        return _list(a.paths, a.json)
    return _lint(a.base, a.format)
