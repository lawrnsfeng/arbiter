"""Slop checks from pinned upstream tools (docs/upstream.json): deslop-please structural findings new in the PR
(ledger MA-10) and unslop-anything's wiring record of changed TS/JS UI files (ledger T-76); `arbiter slop` runs
deslop and the unslop detector directly on a working tree."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from . import ArbiterExit, options, tools
from .gates import gate_finding
from .model import Axis, DiffFile, Lang, Rung, Severity, ToolKind, ToolSpec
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


TS_EXT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")


def _unslop(repo: Path, files: list[str]) -> list[dict[str, Any]] | str:
    """unslop-anything detector findings on files (repo-relative), or a note why there are none."""
    try:
        p = subprocess.run(
            [str(tools.BIN / "unslop-anything"), "--json", *files],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=600,
            stdin=subprocess.DEVNULL,
        )
        if p.returncode in (0, 2):
            return json.loads(p.stdout)["findings"]
        why = (p.stderr.strip().splitlines() or [f"exit {p.returncode}"])[0]
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, KeyError) as e:
        why = str(e)
    return f"unslop: {why[:200]}"


def scan(repo: Path, paths: list[str]) -> tuple[list[dict[str, Any]], list[str]]:
    """deslop-please and the unslop-anything detector on the tracked files under paths, each finding with its
    proposed fix; plus notes on what could not run."""
    ls = subprocess.run(["git", "ls-files", "-z", "--", *paths], cwd=repo, capture_output=True, text=True)
    if ls.returncode:
        raise ArbiterExit(2, f"arbiter: git ls-files in {repo}: {ls.stderr.strip()[:200]}")
    files = set(filter(None, ls.stdout.split("\0")))  # -z: paths verbatim, never C-quoted (core.quotePath)
    out: list[dict[str, Any]] = []
    notes: list[str] = []
    for lang, ext in (("python", (".py",)), ("typescript", TS_EXT)):
        if not any(f.endswith(ext) for f in files):
            continue
        diags = _deslop(repo, lang)
        if isinstance(diags, str):
            notes.append(diags)
            continue
        for d, path, line in new_findings(diags, [], files, ""):
            out.append(
                {
                    "tool": "deslop",
                    "rule": d["lint"],
                    "severity": "should-fix",
                    "path": path,
                    "line": line,
                    "message": d["message"],
                    "fix": HINT[d["lint"]],
                }
            )
    if ui := sorted(f for f in files if f.endswith(TS_EXT) and not tools.TS_TEST_FILE.search(f)):
        found = _unslop(repo, ui)
        if isinstance(found, str):
            notes.append(found)
        else:
            keys = ("rule", "severity", "line", "message", "fix")
            out += [{"tool": "unslop", "path": f["file"], **{k: f[k] for k in keys}} for f in found]
    rank = {"critical": 0, "should-fix": 1, "noticeable": 1, "minor": 2}
    out.sort(key=lambda f: (rank.get(f["severity"], 3), f["path"], f["line"]))
    return out, notes


def main(argv: list[str]) -> int:
    """`arbiter slop [PATH...]`: run the slop checks directly on a working tree and print each finding with a
    proposed fix. Exit 0 clean, 1 findings, 2 error."""
    ap = argparse.ArgumentParser(prog="arbiter slop", description=main.__doc__)
    ap.add_argument("paths", nargs="*", help="files or directories, relative to --repo (default: the whole repo)")
    ap.add_argument("--repo", type=Path, default=Path())
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    tools.prefetch(lambda m: print(m, file=sys.stderr), only=frozenset({"deslop-please", "unslop-anything"}))
    found, notes = scan(a.repo.resolve(), a.paths)
    if a.json:
        print(json.dumps({"findings": found, "notes": notes}, indent=2))
    else:
        for f in found:
            print(f"{f['path']}:{f['line']}  {f['severity']}  {f['tool']}/{f['rule']}  {f['message']}")
            print(f"    proposal: {f['fix']}")
        for n in notes:
            print(f"not run: {n}", file=sys.stderr)
        by = {t: sum(f["tool"] == t for f in found) for t in ("deslop", "unslop")}
        print(f"{len(found)} findings (deslop {by['deslop']}, unslop {by['unslop']})")
    return 1 if found else 0


def wiring_anchor(files: list[DiffFile], was: str, root: str) -> tuple[str, int] | None:
    """Where a removed wiring entry lands in the PR: `was` is `<root-relative path>:<base line>`; the result is the
    file's HEAD path and the new start of the hunk covering that base line (else of its first hunk)."""
    rel, _, line = was.rpartition(":")
    path, n = f"{root}/{rel}" if root else rel, int(line)
    if (f := next((f for f in files if (f["old_path"] or f["path"]) == path), None)) is None:
        return None
    for h in f["hunks"]:
        if h["old_start"] <= n < h["old_start"] + max(h["old_count"], 1):
            return f["path"], max(h["new_start"], 1)
    return f["path"], f["hunks"][0]["new_start"] if f["hunks"] else 1


def _ts_root(path: str, roots: set[str]) -> str:
    return max((r for r in roots if r and path.startswith(f"{r}/")), key=len, default="")


def wiring_check(
    exe: Path, store: Path, base: tuple[Path, list[str]], head: tuple[Path, list[str]]
) -> tuple[list[dict[str, Any]], str, list[str]]:
    """Record the wiring of `base` files (run in base's dir), then check `head` files against it: the missing
    entries, the failure reason ("" when both steps ran) and the check command."""
    record = [str(exe), "--json", "--file", str(store), *base[1]]
    check = [str(exe), "--check", "--json", "--file", str(store), *head[1]]
    try:
        r = subprocess.run(record, cwd=base[0], capture_output=True, text=True, timeout=300)
        if r.returncode == 0:
            r = subprocess.run(check, cwd=head[0], capture_output=True, text=True, timeout=300)
        if r.returncode not in (0, 2):
            return [], (r.stderr.strip().splitlines() or [f"exit {r.returncode}"])[0][:200], check
        return (json.loads(r.stdout)["missing"] if r.returncode == 2 else []), "", check
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, KeyError) as e:
        return [], str(e)[:200] or type(e).__name__, check


def wiring(run: RunDir, p: Plan) -> None:
    """T-76 (ARBITER_UNSLOP=1): unslop-anything records the links, form fields, handlers, test ids, ids and routes of
    the changed TS/JS files on base and checks HEAD still has them; each one gone is a should-fix gate finding."""
    if options.value("unslop") != "1":
        return
    exe = tools.BIN / "unslop-wiring"
    if not exe.exists():
        run.cov(notes=["unslop: not installed (arbiter tools install unslop-anything)"])
        return
    wt, wt_base = run / "wt", run / "wt-base"
    if run.worktree is None or not wt_base.is_dir():
        run.cov(notes=["unslop: no base worktree"])
        return
    roots = {s.get("root", "") for s in p["tools"] if s.get("lang") == Lang.TYPESCRIPT}
    by_root: dict[str, list[DiffFile]] = {}
    for f in p["files"]:
        if not f["excluded"] and f["lang"] == Lang.TYPESCRIPT and not tools.TS_TEST_FILE.search(f["path"]):
            by_root.setdefault(_ts_root(f["path"], roots), []).append(f)
    g = run.load("gates.json", {"findings": [], "preexisting": [], "results": [], "analyzer_hits": []})
    n_missing = 0
    for root, fs in sorted(by_root.items()):

        def rel(path: str, root: str = root) -> str:
            return path.removeprefix(f"{root}/") if root else path

        store = tools.CACHE / "wiring" / f"{run.path.name}-{root.replace('/', '_') or 'root'}.json"
        store.parent.mkdir(parents=True, exist_ok=True)
        base_files = sorted({b for f in fs if (wt_base / root / (b := rel(f["old_path"] or f["path"]))).is_file()})
        head_files = sorted({h for f in fs if (wt / root / (h := rel(f["path"]))).is_file()})
        if not base_files:
            continue
        missing, why, check = wiring_check(exe, store, (wt_base / root, base_files), (wt / root, head_files))
        if why:
            run.cov(notes=[f"unslop wiring {root or '.'}: {why}"])
            continue
        spec = ToolSpec(name="unslop-wiring", kind=ToolKind.ANALYZER, cmd=check)
        for m in missing:
            if m["kind"] == "file" or (at := wiring_anchor(p["files"], m["was"][0], root)) is None:
                continue
            rec = {
                "exec_id": "",
                "cmd": " ".join(check),
                "exit_code": 2,
                "stdout_tail": f"{m['kind']} {m['value']}: {m['before']} on base, {m['after']} on HEAD",
                "stderr_tail": "",
                "timed_out": False,
            }
            g["findings"].append(
                gate_finding(
                    len(g["findings"]) + 1,
                    spec,
                    rec,
                    path=at[0],
                    line=at[1],
                    claim=f"the PR removes {m['kind']} `{m['value']}` (was {', '.join(m['was'])}); "
                    "restore it or confirm the removal",
                    axis=Axis.API,
                    sev=Severity.SHOULD_FIX,
                    rung=Rung.E1,
                    rule=f"unslop-wiring-{m['kind']}",
                )
            )
            n_missing += 1
    run.save("gates.json", g)
    run.cov(unslop_wiring={"roots": len(by_root), "missing": n_missing})
