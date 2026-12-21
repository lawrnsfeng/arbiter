"""Slop checks from pinned upstream tools (docs/upstream.json): deslop-please structural findings new in the PR
(ledger MA-10)."""

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from . import options, tools
from .gates import gate_finding
from .model import Axis, Lang, Rung, Severity, ToolKind, ToolSpec
from .plan import Plan
from .rundir import RunDir

DESLOP_LANG = {Lang.PYTHON: "python", Lang.TYPESCRIPT: "typescript"}
DESLOP_IGNORE = "wide-directory,long-file"  # layout opinions; MA-03 already measures file length
NOTE_PATH = re.compile(r"^(?P<path>[^\s:][^:]*):(?P<line>\d+):\d+:")
HINT = {
    "module-cycle": "decide which module sits at the lower layer and move the items that tie them there",
    "tangle": "find the layer each type belongs to; let the higher one call the lower, never both ways",
    "field-leak": "give the type a method for what callers do with the field and keep the field inside",
    "shallow-module": "hide the helpers callers do not need behind a few deep functions",
    "time-in-test": "wait for the event itself or pass a clock the test controls",
}


def _cmd(lang: str) -> list[str]:
    return [str(tools.BIN / "deslop-please"), "--lang", lang, "--json", "--ignore", DESLOP_IGNORE]


def _deslop(cwd: Path, lang: str) -> list[dict[str, Any]] | str:
    """deslop-please diagnostics for the project at cwd, or a note why there are none. No directory (a project new
    at HEAD has no base side) is no diagnostics."""
    if not cwd.is_dir():
        return []
    try:
        p = subprocess.run(_cmd(lang), cwd=cwd, capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL)
        if p.returncode in (0, 1):
            return json.loads(p.stdout)["diagnostics"]
        why = (p.stderr.strip().splitlines() or [f"exit {p.returncode}"])[0]
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, KeyError) as e:
        why = str(e)
    return f"deslop {lang} {cwd.name}: {why[:200]}"


def new_findings(
    head: list[dict[str, Any]], base: list[dict[str, Any]], changed: set[str], root: str
) -> list[tuple[dict[str, Any], str, int]]:
    """Head diagnostics whose (lint, key) the base lacks, anchored at a changed file: the diagnostic's own file, else
    the first note naming one. A diagnostic touching no changed file is dropped."""
    seen = {(d["lint"], d["key"]) for d in base}

    def rel(path: str) -> str:
        return f"{root}/{path}" if root else path

    out = []
    for d in head:
        if (d["lint"], d["key"]) in seen:
            continue
        if d.get("file") and rel(d["file"]) in changed:
            out.append((d, rel(d["file"]), d.get("line") or 1))
            continue
        for n in d.get("notes", []):
            if (m := NOTE_PATH.match(n)) and rel(m["path"]) in changed:
                out.append((d, rel(m["path"]), int(m["line"])))
                break
    return out


def deslop(run: RunDir, p: Plan) -> None:
    """MA-10 (ARBITER_DESLOP, on by default): deslop-please structural findings the PR adds, as should-fix gate
    findings. Base and head are linted whole; a finding is new when its stable (lint, key) is not on the base."""
    if options.value("deslop") != "1":
        return
    if not (tools.BIN / "deslop-please").exists():
        run.cov(notes=["deslop: not installed (arbiter tools install deslop-please)"])
        return
    wt, wt_base = run / "wt", run / "wt-base"
    if run.worktree is None or not wt_base.is_dir():
        run.cov(notes=["deslop: no base worktree"])
        return
    changed = {f["path"] for f in p["files"] if not f["excluded"]}
    roots = sorted({(s.get("root", ""), s["lang"]) for s in p["tools"] if s.get("lang") in DESLOP_LANG})
    g = run.load("gates.json", {"findings": [], "preexisting": [], "results": [], "analyzer_hits": []})
    n_head = n_new = n_reported = 0
    for root, lang in roots:
        head, base = _deslop(wt / root, DESLOP_LANG[lang]), _deslop(wt_base / root, DESLOP_LANG[lang])
        if isinstance(head, str) or isinstance(base, str):
            run.cov(notes=[x for x in (head, base) if isinstance(x, str)])
            continue
        n_head += len(head)
        n_new += len({(d["lint"], d["key"]) for d in head} - {(d["lint"], d["key"]) for d in base})
        cmd = _cmd(DESLOP_LANG[lang])
        spec = ToolSpec(name="deslop-please", kind=ToolKind.ANALYZER, cmd=cmd)
        for d, path, line in new_findings(head, base, changed, root):
            rec = {
                "exec_id": "",
                "cmd": " ".join(cmd),
                "exit_code": 1,
                "stdout_tail": "\n".join([d["message"], *d.get("notes", [])]),
                "stderr_tail": "",
                "timed_out": False,
            }
            g["findings"].append(
                gate_finding(
                    len(g["findings"]) + 1,
                    spec,
                    rec,
                    path=path,
                    line=line,
                    claim=f"deslop-please {d['lint']}: {d['message']}; fix: {HINT[d['lint']]}",
                    axis=Axis.TESTS if d["lint"] == "time-in-test" else Axis.DESIGN,
                    sev=Severity.SHOULD_FIX,
                    rung=Rung.E1,
                    rule=f"deslop-{d['lint']}",
                )
            )
            n_reported += 1
    run.save("gates.json", g)
    run.cov(deslop={"roots": len(roots), "head": n_head, "new": n_new, "reported": n_reported})
