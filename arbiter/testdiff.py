"""Per-test outcomes on base vs head (T-71, ARBITER_TESTDIFF=1).

The project's test command runs on HEAD and on base with the PR's test files copied in, each with a per-test report
(pytest junit XML, vitest/jest JSON). A test that passes on base and fails on HEAD is a regression; a test the PR
wrote or changed that already passes on base does not test the change.
"""

import ast
import json
import re
import shlex
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Literal, TypedDict

from . import sandbox, tools
from .model import DiffFile, ToolSpec
from .plan import Plan
from .rundir import RunDir

type Outcome = Literal["pass", "fail", "skip"]
type Fmt = Literal["junit", "jest"]
RERUNS = 2  # extra runs per side before a regression is reported (3 in all)
TS_TEST = re.compile(r"\b(?:it|test)(?:\.\w+)?\s*\(\s*(['\"`])(.+?)\1")
PARAMS = re.compile(r"\[.*\]$")
JEST_STATUS: dict[str, Outcome] = {"passed": "pass", "failed": "fail"}


class TestDiff(TypedDict):
    status: str
    head: dict[str, Outcome]
    base: dict[str, Outcome]
    regressions: list[str]
    vacuous: list[str]
    fixed: list[str]
    exec_ids: list[str]  # head first, then base, then reruns
    head_exec: str
    base_exec: str
    notes: list[str]


def report_cmd(spec: ToolSpec, out: Path, proj: Path | None = None) -> tuple[list[str], Fmt] | None:
    """The spec's test command with a per-test report written to `out`, or None for a runner without one. An
    `npm test` spec runs the runner its package.json test script names (vitest, jest or node --test) in `proj`."""
    cmd = spec["cmd"]
    if spec["name"] == "pytest":
        return [*(c for c in cmd if c != "-x"), "-o", "junit_family=xunit1", f"--junitxml={out}"], "junit"
    if cmd[:4] == ["npx", "--no-install", "vitest", "run"]:
        return [*cmd, "--reporter=json", f"--outputFile={out}"], "jest"
    if cmd[:3] == ["npx", "--no-install", "jest"]:
        return [*cmd, "--json", f"--outputFile={out}"], "jest"
    if cmd != ["npm", "test"] or proj is None:
        return None
    try:
        script = json.loads((proj / "package.json").read_text())["scripts"]["test"]
    except (OSError, json.JSONDecodeError, KeyError, TypeError):
        return None
    match tools.ts_runner(script) if isinstance(script, str) else None:
        case "vitest":
            return ["npx", "--no-install", "vitest", "run", "--reporter=json", f"--outputFile={out}"], "jest"
        case "jest":
            return ["npx", "--no-install", "jest", "--json", f"--outputFile={out}"], "jest"
        case "node":
            # keep the script's own arguments (its test globs) after the reporter flags
            rest = re.sub(r"^\s*node\s", "", script, count=1)
            return [
                "sh",
                "-c",
                f"node --test-reporter=junit --test-reporter-destination={shlex.quote(str(out))} {rest}",
            ], "junit"
    return None


def outcomes(path: Path, fmt: Fmt) -> dict[str, Outcome]:
    """`file::name` -> outcome from a junit XML or jest/vitest JSON report; {} when missing or unparsable. The
    report is written inside the sandbox: an unexpected shape yields nothing, never an exception."""
    try:
        text = path.read_text(errors="replace")
    except OSError:
        return {}
    out: dict[str, Outcome] = {}
    if fmt == "junit":
        try:
            root = ET.fromstring(text)
        except ET.ParseError:
            return {}
        for tc in root.iter("testcase"):
            cls, name = tc.get("classname", ""), tc.get("name", "")
            file = tc.get("file") or cls.replace(".", "/") + ".py"
            # a dotted pytest classname ends in the class of a method; node --test writes classname="test"
            if "." in cls and (last := cls.rpartition(".")[2]) != Path(file).stem:
                name = f"{last}::{name}"  # a method: pytest's node id keeps the class
            kids = {c.tag for c in tc}
            out[f"{file}::{name}"] = "fail" if kids & {"failure", "error"} else "skip" if "skipped" in kids else "pass"
        return out
    try:
        data = json.loads(text)
        for f in data["testResults"]:
            for a in f["assertionResults"]:
                out[f"{f['name']}::{a['fullName']}"] = JEST_STATUS.get(a["status"], "skip")
    except (json.JSONDecodeError, KeyError, TypeError):
        return {}
    return out


def _repo_key(key: str, wt: Path, root: str) -> str:
    """A report key with its file made repo-relative: jest names are absolute, junit files relative to the root."""
    file, sep, name = key.partition("::")
    p = Path(file)
    if p.is_absolute():
        rel = p.resolve().relative_to(wt) if p.resolve().is_relative_to(wt) else p
        return f"{rel.as_posix()}{sep}{name}"
    return f"{root}/{file}{sep}{name}" if root else key


def tests_in(path: str, text: str) -> list[tuple[str, int, int]]:
    """(name, first line, last line) of each test in a test file: Python `Class::test_x` / `test_x` functions, or
    TypeScript it()/test() titles (each runs to the line before the next one)."""
    if path.endswith(".py"):
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return []
        out = []
        for node in tree.body:
            body = node.body if isinstance(node, ast.ClassDef) else [node]
            prefix = f"{node.name}::" if isinstance(node, ast.ClassDef) else ""
            for fn in body:
                if isinstance(fn, ast.FunctionDef | ast.AsyncFunctionDef) and fn.name.startswith("test"):
                    lo = min([fn.lineno, *(d.lineno for d in fn.decorator_list)])
                    out.append((f"{prefix}{fn.name}", lo, fn.end_lineno or fn.lineno))
        return out
    lines = text.splitlines()
    starts = [(m[2], n) for n, ln in enumerate(lines, 1) if (m := TS_TEST.search(ln))]
    return [(t, n, (starts[i + 1][1] - 1) if i + 1 < len(starts) else len(lines)) for i, (t, n) in enumerate(starts)]


def match(test_id: str, path: str, name: str) -> bool:
    file, _, full = test_id.partition("::")
    if file != path:
        return False
    return full.endswith(name) if not path.endswith(".py") else PARAMS.sub("", full) == name


def _touched(wt: Path, files: list[DiffFile], rx: re.Pattern[str]) -> tuple[list[str], list[tuple[str, str]]]:
    """The PR's test files with added lines, and the (path, test name) pairs the PR added or changed."""
    paths, touched = [], []
    for f in files:
        added = {n for h in f["hunks"] for n, _ in h["added"]}
        if f["excluded"] or not added or not rx.search(f["path"]) or not (wt / f["path"]).is_file():
            continue
        paths.append(f["path"])
        text = (wt / f["path"]).read_text(errors="replace")
        touched += [(f["path"], n) for n, lo, hi in tests_in(f["path"], text) if any(lo <= x <= hi for x in added)]
    return paths, touched


def classify(
    head: dict[str, Outcome], base: dict[str, Outcome], touched: list[tuple[str, str]]
) -> tuple[list[str], list[str], list[str]]:
    """(regressions, vacuous, fixed). A PR-added or PR-changed test failing on base is the change's own test, not a
    regression; one passing on base does not test the change."""
    new = {t for t in head.keys() | base.keys() if any(match(t, p, n) for p, n in touched)}
    regressions = sorted(t for t, o in head.items() if o == "fail" and base.get(t) == "pass" and t not in new)
    vacuous = sorted(t for t in new if base.get(t) == "pass")
    fixed = sorted(t for t, o in head.items() if o == "pass" and base.get(t) == "fail")
    return regressions, vacuous, fixed


def run(run: RunDir, p: Plan, spec: ToolSpec) -> TestDiff:
    td = TestDiff(
        status="ran",
        head={},
        base={},
        regressions=[],
        vacuous=[],
        fixed=[],
        exec_ids=[],
        head_exec="",
        base_exec="",
        notes=[],
    )
    root = spec.get("root", "")
    out_dir = tools.CACHE / "testdiff"  # RUN is read-only in the sandbox; CACHE is writable
    tag = f"{run.path.name}-{re.sub(r'\W+', '_', root) or 'root'}"
    if report_cmd(spec, out_dir / "probe", run / "wt" / root) is None:
        return {**td, "status": "not run: runner unsupported"}
    if not sandbox.available(run.path):
        return {**td, "status": "not run: sandbox unavailable"}
    wt, wtb = (run / "wt").resolve(), (run / "wt-base").resolve()
    if not (wtb / root).is_dir():
        return {**td, "status": "not run: no base project"}
    out_dir.mkdir(parents=True, exist_ok=True)
    rx = tools.PY_TEST_FILE if spec["name"] == "pytest" else tools.TS_TEST_FILE
    copied, touched = _touched(wt, p["files"], rx)

    def side(base: bool, i: int) -> dict[str, Outcome] | None:
        out = out_dir / f"{tag}-{'base' if base else 'head'}-{i}.{'xml' if spec['name'] == 'pytest' else 'json'}"
        out.unlink(missing_ok=True)
        cmd, fmt = report_cmd(spec, out, (wtb if base else wt) / root) or ([], "junit")
        rec = sandbox.exec_(run.path, cmd, base=base, timeout=900, sub=root)
        td["exec_ids"].append(rec["exec_id"])
        td["base_exec" if base else "head_exec"] = td["base_exec" if base else "head_exec"] or rec["exec_id"]
        got = outcomes(out, fmt) if not rec["timed_out"] else {}
        out.unlink(missing_ok=True)
        if not got:
            td["status"] = f"not run: no per-test report on {'base' if base else 'HEAD'} (exit {rec['exit_code']})"
            return None
        return {_repo_key(k, wtb if base else wt, root): v for k, v in got.items()}

    def on_base(n: int) -> list[dict[str, Outcome] | None]:
        """n base runs with the PR's test files copied in; the base worktree is restored after."""
        existed = [c for c in copied if (wtb / c).exists()]
        for c in copied:
            (wtb / c).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(wt / c, wtb / c)
        try:
            return [side(True, i) for i in range(n)]
        finally:
            if existed:
                subprocess.run(["git", "-C", str(wtb), "checkout", "--", *existed], capture_output=True)
            for c in copied:
                if c not in existed:
                    (wtb / c).unlink(missing_ok=True)

    if (head := side(False, 0)) is None or (base := on_base(1)[0]) is None:
        return td
    td["head"], td["base"] = head, base
    regressions, td["vacuous"], td["fixed"] = classify(head, base, touched)
    if regressions:
        heads = [side(False, i) for i in range(1, RERUNS + 1)]
        bases = on_base(RERUNS)
        steady = [
            t
            for t in regressions
            if all(h is not None and h.get(t) == "fail" for h in heads)
            and all(b is not None and b.get(t) == "pass" for b in bases)
        ]
        td["notes"] += [f"flaky: {t}" for t in regressions if t not in steady]
        regressions = steady
        td["status"] = "ran"  # a missing rerun report makes the test unsteady, not the run unusable
    td["regressions"] = regressions
    return td
