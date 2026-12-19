"""Public API breaks between base and HEAD (T-73, ARBITER_APICHECK=1): griffe for Python packages, the project's own
TypeScript checker for TypeScript entry modules. Each break is an E1 should-fix finding on the contract axis."""

import json
import re
import shutil
import tomllib
from pathlib import Path, PurePosixPath
from typing import Any

from . import sandbox, tools
from .gates import _host_run, gate_finding
from .model import Axis, ExecRecord, Finding, Lang, Rung, Severity, ToolKind, ToolSpec
from .plan import Plan
from .rundir import RunDir

GRIFFE_SCRIPT = Path(__file__).with_name("griffe_api.py")
TS_SCRIPT = Path(__file__).with_name("ts_api.mjs")
RULE = "arbiter-api-break"


def compare(old: dict[str, Any], new: dict[str, Any]) -> list[tuple[str, str]]:
    """(export name, break) for each export of `old` that `new` removes or retypes."""
    out = []
    for name, o in sorted(old.items()):
        if (n := new.get(name)) is None:
            out.append((name, f"export {name} removed"))
        elif n.get("sig") != o.get("sig"):
            out.append((name, f"export {name} type changed: {o.get('sig')} → {n.get('sig')}; verify consumers"))
    return out


def _changed(p: Plan, root: str, rx: re.Pattern[str], test_rx: re.Pattern[str]) -> list[str]:
    """Changed non-test source files under `root`, relative to it."""
    pre = f"{root}/" if root else ""
    return [
        f["path"].removeprefix(pre)
        for f in p["files"]
        if not f["excluded"] and f["path"].startswith(pre) and rx.search(f["path"]) and not test_rx.search(f["path"])
    ]


def _anchor(added: dict[str, set[int]], path: str, line: int | None) -> int:
    return line or min(added.get(path) or {1})


def _python(run: RunDir, p: Plan, root: str, added: dict[str, set[int]], notes: list[str]) -> list[Finding]:
    wt, wtb = (run / "wt").resolve(), (run / "wt-base").resolve()
    try:
        meta = tomllib.loads((wt / root / "pyproject.toml").read_text())
    except (OSError, tomllib.TOMLDecodeError):
        return []
    if "project" not in meta:  # an application, not a published package: no public API to keep
        return []
    by_dir: dict[str, set[str]] = {}  # search dir under root ("" or "src") -> top-level packages
    for rel in _changed(p, root, re.compile(r"\.py$"), tools.PY_TEST_FILE):
        parts = PurePosixPath(rel).parts
        sub = "src" if parts[0] == "src" and len(parts) > 2 else ""
        pkg = parts[1] if sub else parts[0]
        if len(parts) > (2 if sub else 1) and (wt / root / sub / pkg / "__init__.py").is_file():
            by_dir.setdefault(sub, set()).add(pkg)
    if not by_dir:
        return []
    if not (tools.BIN / "griffe").exists():
        notes.append("api check: griffe not installed")
        return []
    out: list[Finding] = []
    for sub, pkgs in sorted(by_dir.items()):
        old, new = wtb / root / sub, wt / root / sub
        spec = ToolSpec(
            name="griffe",
            kind=ToolKind.ANALYZER,
            cmd=[str(tools.BIN / "griffe"), str(GRIFFE_SCRIPT), str(old), str(new), *sorted(pkgs)],
        )
        r = _host_run(spec, wt)  # static loading, inspection off: no repo code runs
        try:
            hits = json.loads(r["stdout"] or "[]")
        except json.JSONDecodeError:
            notes.append(f"api check: griffe exit {r['exit_code']}: {r['stderr_tail'][-200:]}")
            continue
        for h in hits if isinstance(hits, list) else []:
            if not isinstance(h, dict) or "error" in h:
                notes.append(f"api check: {h.get('error') if isinstance(h, dict) else h}")
                continue
            path = str(PurePosixPath(root, sub, str(h["file"])))
            line = _anchor(added, path, h.get("line") if isinstance(h.get("line"), int) else None)
            claim = f"public API break in {h['path']}: {h['text']}; verify consumers"
            out.append(_finding(spec, r, path, line, claim))
    return out


def _ts_exports(run: RunDir, root: str, base: bool) -> tuple[dict[str, Any] | None, str, ExecRecord]:
    """The exports of one side, or None and the reason."""
    script = run / "apicheck" / TS_SCRIPT.name  # RUN is read-only in the sandbox: the script cannot be replaced
    script.parent.mkdir(exist_ok=True)
    shutil.copyfile(TS_SCRIPT, script)
    out = tools.CACHE / "apicheck" / f"{run.path.name}-{re.sub(r'\W+', '_', root) or 'root'}-{int(base)}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    proj = (run / ("wt-base" if base else "wt") / root).resolve()
    rec = sandbox.exec_(run.path, ["node", str(script.resolve()), str(proj), str(out)], base=base, sub=root)
    try:
        got = json.loads(out.read_text())  # written inside the sandbox: untrusted shape
    except (OSError, json.JSONDecodeError):
        return None, f"not run: node exit {rec['exit_code']}", rec
    finally:
        out.unlink(missing_ok=True)
    if not isinstance(got, dict) or got.get("status") != "ran" or not isinstance(got.get("exports"), dict):
        return None, str(got.get("status", "not run: bad output") if isinstance(got, dict) else "bad output"), rec
    return got["exports"], "ran", rec


def _typescript(run: RunDir, p: Plan, root: str, added: dict[str, set[int]], notes: list[str]) -> list[Finding]:
    if not _changed(p, root, re.compile(r"\.[cm]?tsx?$"), tools.TS_TEST_FILE):
        return []
    wt = run / "wt"
    try:
        manifest = json.loads((wt / root / "package.json").read_text())
    except (OSError, json.JSONDecodeError):
        return []
    where = root or "."
    if not isinstance(manifest, dict) or manifest.get("private") is True:
        notes.append(f"api check: {where} is private")
        return []
    if not sandbox.available(run.path) or not (run / "wt-base" / root / "package.json").is_file():
        notes.append(f"api check: {where} not run (no sandbox or no base project)")
        return []
    old, why, _ = _ts_exports(run, root, base=True)
    new, why_new, rec = _ts_exports(run, root, base=False)
    if old is None or new is None:
        notes.append(f"api check: {where} {why if old is None else why_new}")
        return []
    spec = ToolSpec(name="ts api", kind=ToolKind.ANALYZER, cmd=rec["argv"])
    out = []
    for name, text in compare(old, new):
        e = new.get(name) or old[name]
        path = str(PurePosixPath(root, str(e.get("file", ""))))
        line = _anchor(added, path, e.get("line") if name in new and isinstance(e.get("line"), int) else None)
        out.append(_finding(spec, rec, path, line, text))
    return out


def _finding(spec: ToolSpec, r: ExecRecord | dict[str, Any], path: str, line: int, claim: str) -> Finding:
    return gate_finding(
        0, spec, r, path=path, line=line, claim=claim, axis=Axis.API, sev=Severity.SHOULD_FIX, rung=Rung.E1, rule=RULE
    )


def run(run: RunDir, p: Plan) -> list[Finding]:
    """API break findings for every Python or TypeScript project root the change touches (ids set by the caller)."""
    if run.worktree is None or not (run / "wt-base").exists():
        run.cov(notes=["api check: no worktrees"])
        return []
    added = {f["path"]: {n for h in f["hunks"] for n, _ in h["added"]} for f in p["files"] if not f["excluded"]}
    notes: list[str] = []
    out: list[Finding] = []
    for root in sorted({s.get("root", "") for s in p["tools"] if s.get("lang") == Lang.PYTHON}):
        out += _python(run, p, root, added, notes)
    for root in sorted({s.get("root", "") for s in p["tools"] if s.get("lang") == Lang.TYPESCRIPT}):
        out += _typescript(run, p, root, added, notes)
    if notes:
        run.cov(notes=notes)
    return out
