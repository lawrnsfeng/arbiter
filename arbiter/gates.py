"""Stage 3: the project's own build, lint, type and test commands, plus analyzers kept as oracles.

Diagnostics on added lines become E1 findings. A failing build or test counts only if base passes (E1/E4).
Analyzer output is never shown to finders (SAST in prompts cut precision to 2.8%, research-decompose-verify.md §3a);
it is attached later as E2 supporting evidence.
"""

import os
import re
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypedDict

from . import ArbiterExit, sandbox, testdiff, tools
from .model import (
    Axis,
    ExecRecord,
    Finding,
    Placement,
    Proof,
    ProofResult,
    ProofRun,
    Rung,
    Severity,
    Status,
    ToolKind,
    ToolSpec,
)
from .plan import Plan
from .rundir import RunDir

# may run on the host when the sandbox is unavailable: their configs are data, never repo code
# (eslint is excluded: eslint.config.js is JavaScript from the reviewed repo)
STATIC_OK = frozenset({"ruff", "bandit", "gosec", "actionlint", "zizmor"})
FAILING_KINDS = frozenset({ToolKind.BUILD, ToolKind.TYPE, ToolKind.TEST})
PYTEST_NO_TESTS = 5
# a tool that never started: the shell cannot find it, npx refuses to fetch it offline, python has no such module
NO_TOOL = re.compile(
    r"npx canceled due to missing packages|ENOTCACHED|(?m:^\S*sh: (?:\d+: )?[\w./@+-]+: not found$)"
    r"|(?m:^\S*python[\d.]*: No module named \S+$)"
)
GATES_MODES = ("enforce", "report")
ERROR_WORD = re.compile(r"\berror\b", re.IGNORECASE)
UNSAFE_NAME = re.compile(r"\W+")
EXCERPT_LINES = 15
HOST_TAIL = 20_000


class GateResult(TypedDict, total=False):
    name: str
    status: str
    exit_code: int
    cmd: str
    timed_out: bool
    exec_id: str
    kind: str


class PreExisting(TypedDict):
    name: str
    cmd: str
    exit_code: int
    base_exit_code: int


class AnalyzerHit(tools.Diagnostic):
    tool: str


class Gates(TypedDict):
    findings: list[Finding]
    preexisting: list[PreExisting]
    results: list[GateResult]
    analyzer_hits: list[AnalyzerHit]


def no_result(r: ExecRecord | dict[str, Any]) -> str | None:
    """Why a run gave no result about the code (the tool never started), or None when it did."""
    if r["exit_code"] == 127:
        return "no result: command not found (exit 127)"
    if r["exit_code"] != 0 and (m := NO_TOOL.search(f"{r['stdout_tail']}\n{r['stderr_tail']}")):
        return f"no result: tool missing ({m.group(0).strip()[:80]})"
    return None


def _host_run(s: ToolSpec, cwd: Path) -> dict[str, Any]:
    """Static tools and network-needing analyzers run outside bwrap: none of them executes repo code."""
    cmd = " ".join(s["cmd"])
    t0 = time.monotonic()
    try:
        r = subprocess.run(
            s["cmd"], cwd=cwd, capture_output=True, text=True, errors="replace", timeout=600, stdin=subprocess.DEVNULL
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        # a missing binary or permission error is a failed gate with its cause, not a timeout
        timed_out = isinstance(e, subprocess.TimeoutExpired)
        return {
            "exit_code": -1,
            "stdout": "",
            "stdout_tail": "",
            "stderr_tail": str(e),
            "timed_out": timed_out,
            "cmd": cmd,
            "exec_id": "",
        }
    return {
        "exit_code": r.returncode,
        "stdout": r.stdout,
        "stdout_tail": r.stdout[-HOST_TAIL:],
        "stderr_tail": r.stderr[-HOST_TAIL:],
        "timed_out": False,
        "cmd": cmd,
        "exec_id": "",
        "duration_s": round(time.monotonic() - t0, 2),
    }


def exec_tool(run: RunDir, s: ToolSpec, base: bool = False) -> ExecRecord | dict[str, Any] | None:
    wt = run / ("wt-base" if base else "wt")
    if not wt.exists():
        return None
    ready = sandbox.available(run.path)
    root = s.get("root", "")
    if s.get("net") or (not ready and (s["name"] in STATIC_OK or s["name"].startswith("semgrep"))):
        return _host_run(s, wt / root)
    if not ready:
        return None
    timeout = 900 if s["kind"] in (ToolKind.TEST, ToolKind.ANALYZER) else 600
    return sandbox.exec_(run.path, s["cmd"], base=base, timeout=timeout, sub=root)


def gate_finding(
    n: int,
    s: ToolSpec,
    r: ExecRecord | dict[str, Any],
    *,
    path: str,
    line: int,
    claim: str,
    axis: Axis,
    sev: Severity,
    rung: Rung,
    rule: str,
    after: ProofRun | None = None,
) -> Finding:
    excerpt = "\n".join(f"{r['stdout_tail']}\n{r['stderr_tail']}".strip().splitlines()[-EXCERPT_LINES:])
    proof = Proof(
        rung=rung,
        result=ProofResult.CONFIRMED,
        before=ProofRun(exec_id=r["exec_id"], cmd=r["cmd"], exit_code=r["exit_code"], output_excerpt=excerpt[-1500:]),
    )
    if after:
        proof["after"] = after
    return Finding(
        id=f"g{n:02d}",
        source="gate",
        agents=[s["name"]],
        axis=axis,
        group=axis.group,
        severity=sev,
        file=path,
        line=line,
        end_line=line,
        claim=claim,
        rule=rule,
        status=Status.VERIFIED,
        placement=Placement.MAIN,
        proof=proof,
    )


def _test_anchor(run: RunDir, test_id: str, added: dict[str, set[int]]) -> tuple[str, int]:
    """The line defining a test in the HEAD file, else the file's first added line, else line 1."""
    path = test_id.partition("::")[0]
    f = run / "wt" / path
    text = f.read_text(errors="replace") if f.is_file() else ""
    lo = next((lo for name, lo, _ in testdiff.tests_in(path, text) if testdiff.match(test_id, path, name)), None)
    return path, lo or min(added.get(path) or {1})


def _testdiff_findings(
    run: RunDir, s: ToolSpec, td: testdiff.TestDiff, added: dict[str, set[int]], add: Callable[..., None]
) -> None:
    head = sandbox.exec_record(run.path, td["head_exec"])
    base = sandbox.exec_record(run.path, td["base_exec"])
    if head is None or base is None:
        return
    for t in td["regressions"]:
        path, line = _test_anchor(run, t, added)
        add(
            s,
            head,
            path=path,
            line=line,
            claim=f"test {t} passes on base and fails on HEAD in {testdiff.RERUNS + 1} of {testdiff.RERUNS + 1} runs",
            axis=Axis.LOGIC,
            sev=Severity.BLOCK,
            rung=Rung.E4,
            rule="arbiter-test-regression",
            after=ProofRun(exec_id=base["exec_id"], cmd=f"{base['cmd']} (on base)", exit_code=base["exit_code"]),
        )
    for t in td["vacuous"]:
        path, line = _test_anchor(run, t, added)
        add(
            s,
            base,
            path=path,
            line=line,
            claim=f"test {t} already passes on base: it does not exercise this change",
            axis=Axis.TESTS,
            sev=Severity.NIT,
            rung=Rung.E1,
            rule="arbiter-test-passes-on-base",
        )


def gates(run: RunDir, p: Plan) -> Gates:
    mode = os.environ.get("ARBITER_GATES", "enforce")
    if mode not in GATES_MODES:
        raise ArbiterExit(2, "arbiter: ARBITER_GATES must be enforce or report")
    added = {f["path"]: {n for h in f["hunks"] for n, _ in h["added"]} for f in p["files"] if not f["excluded"]}
    first_line = next(((f, min(ls)) for f, ls in added.items() if ls), ("", 1))
    out = Gates(findings=[], preexisting=[], results=[], analyzer_hits=[])
    # roots whose HEAD or base dependency fetch failed: a HEAD/base gate difference there may be environmental
    fetch_failed = {f["root"] for f in run.load("sandbox.json", {}).get("fetch", []) if f["exit_code"]}
    (run / "tools").mkdir(exist_ok=True)
    wt = str((run / "wt").resolve())
    diffs: dict[str, testdiff.TestDiff] = {}

    def add(
        s: ToolSpec,
        r: ExecRecord | dict[str, Any],
        *,
        path: str,
        line: int,
        claim: str,
        axis: Axis,
        sev: Severity,
        rung: Rung,
        rule: str,
        after: ProofRun | None = None,
    ) -> None:
        out["findings"].append(
            gate_finding(
                len(out["findings"]) + 1,
                s,
                r,
                path=path,
                line=line,
                claim=claim,
                axis=axis,
                sev=sev,
                rung=rung,
                rule=rule,
                after=after,
            )
        )

    for s in p["tools"]:
        name, kind = s["name"], ToolKind(s["kind"])
        if not s.get("available"):
            out["results"].append(GateResult(name=name, status="no result: not installed", kind=str(kind)))
            continue
        if (r := exec_tool(run, s)) is None:
            out["results"].append(GateResult(name=name, status="no result: sandbox unavailable", kind=str(kind)))
            continue
        stdout = str(r.get("stdout", r["stdout_tail"]))
        (run / "tools" / f"{UNSAFE_NAME.sub('_', name)}.out").write_text(
            f"{stdout}\n--- stderr ---\n{r['stderr_tail']}"
        )
        missing = no_result(r)
        out["results"].append(
            GateResult(
                name=name,
                status=missing or "ran",
                exit_code=r["exit_code"],
                cmd=r["cmd"],
                timed_out=r["timed_out"],
                exec_id=r["exec_id"],
                kind=str(kind),
            )
        )
        if missing:
            continue
        match kind:
            case ToolKind.ANALYZER:
                out["analyzer_hits"] += [AnalyzerHit(**h, tool=name) for h in tools.analyzer_hits(s, stdout, wt)]
                continue
            case _ if r["timed_out"]:
                run.cov(notes=[f"gate {name} timed out"])
                continue
            case ToolKind.TEST if name == "pytest" and r["exit_code"] == PYTEST_NO_TESTS:
                continue  # no tests collected
        diags = tools.diagnostics(s, r["stdout_tail"], r["stderr_tail"], wt)
        hits = [dg for dg in diags if dg["line"] in added.get(dg["path"], set())]
        for dg in [] if kind == ToolKind.TEST else hits:
            is_err = kind == ToolKind.BUILD or (kind == ToolKind.TYPE and ERROR_WORD.search(dg["msg"]))
            sev = Severity.BLOCK if is_err else Severity.NIT if name == "rustfmt" else Severity.SHOULD_FIX
            msg = dg["msg"] or "the code differs from the formatter's output here"
            add(
                s,
                r,
                path=dg["path"],
                line=dg["line"],
                claim=f"{name}: {msg}",
                axis=Axis.LOGIC if is_err else Axis.IDIOM,
                sev=sev,
                rung=Rung.E1,
                rule=dg["rule"] or name,
            )
        if (
            kind == ToolKind.TEST
            and os.environ.get("ARBITER_TESTDIFF") == "1"
            and s.get("root", "") not in fetch_failed
        ):
            diffs[f"{name} ({s.get('root') or '.'})"] = td = testdiff.run(run, p, s)
            if td["status"] == "ran":  # per-test outcomes replace the whole-command base comparison below
                _testdiff_findings(run, s, td, added, add)
                continue
        if not r["exit_code"] or kind not in FAILING_KINDS or hits:
            continue
        if s.get("root", "") in fetch_failed:
            run.cov(
                notes=[
                    f"gate {name} fails, but dependency fetch failed in {s.get('root') or '.'}: "
                    "HEAD-vs-base comparison skipped"
                ]
            )
            continue
        if not (rb := exec_tool(run, s, base=True)):
            continue
        if rb["exit_code"] == 0:
            path, line = next(((dg["path"], dg["line"]) for dg in diags if dg["path"] in added), first_line)
            add(
                s,
                r,
                path=path,
                line=line,
                claim=f"`{r['cmd']}` fails on HEAD (exit {r['exit_code']}) and passes on base",
                axis=Axis.LOGIC,
                sev=Severity.BLOCK,
                rung=Rung.E4 if kind == ToolKind.TEST else Rung.E1,
                rule=name,
                after=ProofRun(exec_id=rb["exec_id"], cmd=f"{rb['cmd']} (on base)", exit_code=0),
            )
        else:
            out["preexisting"].append(
                PreExisting(name=name, cmd=r["cmd"], exit_code=r["exit_code"], base_exit_code=rb["exit_code"])
            )
    if os.environ.get("ARBITER_APICHECK") == "1":
        from . import apicheck  # local import: apicheck builds its findings with gate_finding

        for f in apicheck.run(run, p):
            f["id"] = f"g{len(out['findings']) + 1:02d}"
            out["findings"].append(f)
    if diffs:
        run.save("testdiff.json", diffs)
        notes = [x for d in diffs.values() for x in d["notes"]]
        run.cov(testdiff={n: d["status"] for n, d in diffs.items()}, notes=notes)
    run.save("gates.json", out)
    # a build/type/test gate that gave no result withholds a pass under enforce (A-18)
    no_res = [
        f"{g['name']}: {g['status']}"
        for g in out["results"]
        if g["status"].startswith("no result") and g.get("kind") in FAILING_KINDS
    ]
    run.cov(gates={"mode": mode, "no_result": no_res})
    return out
