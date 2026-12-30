"""Stage 3: the project's own build, lint, type and test commands, plus analyzers kept as oracles.

Diagnostics on added lines become E1 findings. A failing build or test counts only if base passes (E1/E4).
Analyzer output is never shown to finders (SAST in prompts cut precision to 2.8%, research-decompose-verify.md §3a);
it is attached later as E2 supporting evidence.
"""

import ast
import datetime
import re
import secrets
import shlex
import shutil
import subprocess
import tempfile
import time
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import Any, TypedDict

from . import ArbiterExit, escapes, flagcheck, options, proofcheck, sandbox, tools
from .model import (
    Axis,
    DiffFile,
    ExecRecord,
    Finding,
    Lang,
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
from .triggers import FLAG_CALL

# may run on the host when the sandbox is unavailable: their configs are data, never repo code
# (eslint is excluded: eslint.config.js is JavaScript from the reviewed repo)
STATIC_OK = frozenset({"ruff", "bandit", "gosec", "unslop-anything"})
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
PROM_ALERT = re.compile(r"^\s*(?:-\s*)?alert:\s*['\"]?([\w:.-]+)")
LEAN_ROOT = ("lakefile.lean", "lakefile.toml", "lean-toolchain")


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


type Add = Callable[..., None]


def _record(cmd: str, exit_code: int, text: str) -> dict[str, Any]:
    """An exec-shaped record for a gate arbiter computes itself (no sandboxed command, so no exec_id)."""
    return {"exec_id": "", "cmd": cmd, "exit_code": exit_code, "stdout_tail": text[-HOST_TAIL:], "stderr_tail": ""}


def _hits(lines: set[int], lo: int, hi: int) -> bool:
    return any(lo <= n <= hi for n in lines)


def _flag_gate(wt: Path, tracked: list[str], added: dict[str, set[int]], add: Add) -> GateResult | None:
    """T-63e: flags read on changed lines, and changed registry entries, against the registry's four rules."""
    if (reg := flagcheck.discover(wt, tracked)) is None:
        return None
    rel = str(reg.relative_to(wt))
    code = [
        f
        for f in added
        if Path(f).suffix in flagcheck.CODE
        and (wt / f).is_file()
        and FLAG_CALL.search((wt / f).read_text(errors="replace"))
    ]
    if not code and rel not in added:
        return None
    day = subprocess.run(["git", "-C", str(wt), "log", "-1", "--format=%cs"], capture_output=True, text=True).stdout
    today = datetime.date.fromisoformat(day.strip())  # the HEAD commit date, so a rerun gives the same result
    diags = flagcheck.check(reg, [wt / f for f in code], today)
    for d in diags:
        d["path"] = str(Path(d["path"]).relative_to(wt))
    s = ToolSpec(name="flag-registry", kind=ToolKind.LINT, cmd=["arbiter-flagcheck", rel, today.isoformat()])
    r = _record(" ".join(s["cmd"]), 1 if diags else 0, "\n".join(map(flagcheck.render, diags)) or "ok")
    # registry diagnostics land on their entry: from the line naming the key to the line before the next entry
    reg_lines = reg.read_text(errors="replace").splitlines()
    starts = {
        f["key"]: next((n for n, ln in enumerate(reg_lines, 1) if f'"{f["key"]}"' in ln), 1)
        for f in flagcheck.load(reg) or []
    }
    bounds = sorted({*starts.values(), len(reg_lines) + 1})
    for d in diags:
        if d["line"]:
            if d["line"] not in added.get(d["path"], set()):
                continue
            path, line = d["path"], d["line"]
        else:
            line = starts[d["key"]]
            end = next(b for b in bounds if b > line) - 1
            if not _hits(added.get(rel, set()), line, end):
                continue
            path = rel
        add(
            s,
            r,
            path=path,
            line=line,
            claim=f"flag registry: {d['msg']}",
            axis=Axis.OPS,
            sev=Severity.SHOULD_FIX,
            rung=Rung.E1,
            rule="arbiter-flag-registry",
        )
    return GateResult(name=s["name"], status="ran", exit_code=r["exit_code"], cmd=r["cmd"], kind=str(s["kind"]))


def _escape_gate(wt: Path, files: list[DiffFile], add: Add) -> GateResult | None:
    """TP1 (T-80): escape hatches and loosened checker config added on changed lines."""
    if not files:
        return None

    def read(p: str) -> str | None:
        return (wt / p).read_text(errors="replace") if (wt / p).is_file() else None

    hits = escapes.scan(files, read)
    s = ToolSpec(name="escape-hatch", kind=ToolKind.LINT, cmd=["arbiter-escapes"])
    r = _record(
        "arbiter-escapes", 1 if hits else 0, "\n".join(f"{e['path']}:{e['line']}: {e['what']}" for e in hits) or "ok"
    )
    for e in hits:
        claim = (
            f"checker config loosened: {e['what']}"
            if e["config"]
            else f"escape hatch: {e['what']} added; it switches a checker off here"
        )
        add(
            s,
            r,
            path=e["path"],
            line=e["line"],
            claim=claim + (" (reason given)" if e["reasoned"] else ""),
            axis=Axis.IDIOM,
            sev=Severity.NIT if e["reasoned"] or e["test"] else Severity.SHOULD_FIX,
            rung=Rung.E1,
            rule="arbiter-escape-hatch",
        )
    return GateResult(name=s["name"], status="ran", exit_code=r["exit_code"], cmd=r["cmd"], kind=str(s["kind"]))


def _annotated(path: Path) -> bool:
    try:
        tree = ast.parse(path.read_text(errors="replace"))
    except (SyntaxError, ValueError):
        return False
    return any(
        isinstance(n, ast.AnnAssign)
        or (
            isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)
            and (
                n.returns is not None
                or any(a.annotation for a in [*n.args.posonlyargs, *n.args.args, *n.args.kwonlyargs])
                or any(a and a.annotation for a in (n.args.vararg, n.args.kwarg))
            )
        )
        for n in ast.walk(tree)
    )


def _unchecked_notes(wt: Path, files: list[DiffFile], specs: list[ToolSpec]) -> list[str]:
    """TP4 (T-80): one note per language whose changed files are typed while no type checker is configured;
    review leaves type errors to a checker (skills/arbiter-review/references/exclusions.md)."""
    # shortcut: per language, not per project root; a monorepo with one typed root hides an untyped one, upgrade to
    # per-root if seen
    typed = {s.get("lang") for s in specs if s["kind"] == ToolKind.TYPE}
    present = [f["path"] for f in files if (wt / f["path"]).is_file()]
    notes = []
    if Lang.PYTHON not in typed and (n := sum(p.endswith(".py") and _annotated(wt / p) for p in present)):
        notes.append(
            f"type checker: {n} changed Python file(s) carry type annotations, but no mypy or pyright config was "
            "found; their types are unchecked and review leaves type errors to a checker"
        )
    if Lang.TYPESCRIPT not in typed and (n := sum(p.endswith((".ts", ".tsx", ".mts", ".cts")) for p in present)):
        notes.append(
            f"type checker: {n} changed TypeScript file(s), but no tsconfig.json was found; their types are "
            "unchecked and review leaves type errors to a checker"
        )
    return notes


def _prom_gate(wt: Path, tracked: list[str], added: dict[str, set[int]], add: Add) -> None:
    """T-62 TBD-6: an alert added or changed in a Prometheus rule file that no `promtool test rules` case fires."""
    tree = set(tracked)

    def read(p: str) -> str | None:
        return (wt / p).read_text(errors="replace") if (wt / p).is_file() else None

    for f, lines in sorted(added.items()):
        if not (tools.YAML.search(f) and tools.prom_rules(text := read(f) or "")):
            continue
        alerts = [(n, m[1]) for n, ln in enumerate(text.splitlines(), 1) if n in lines and (m := PROM_ALERT.match(ln))]
        if not alerts:
            continue
        name = PurePosixPath(f).name
        tests = "\n".join(t for p in tools.prom_tests(tree, read, [f], []) if (t := read(p)) and name in t)
        s = ToolSpec(name="promtool test rules", kind=ToolKind.TEST, cmd=["grep", "-n", "alertname:", f])
        for n, alert in alerts:
            if re.search(rf"alertname:\s*['\"]?{re.escape(alert)}['\"]?\s*$", tests, re.MULTILINE):
                continue
            add(
                s,
                _record(f"grep -n 'alertname: {alert}' <promtool tests of {f}>", 1, f"no test case for {alert}"),
                path=f,
                line=n,
                claim=f"alert {alert} has no `promtool test rules` case (`alert_rule_test` with alertname: {alert})",
                axis=Axis.TESTS,
                sev=Severity.SHOULD_FIX,
                rung=Rung.E1,
                rule="arbiter-promtool-untested-alert",
            )


def _project(wt: Path, f: str, markers: tuple[str, ...]) -> Path | None:
    """The nearest directory above f (inside wt) holding one of the markers."""
    return next((d for d in (wt / f).parents if d.is_relative_to(wt) and any((d / m).exists() for m in markers)), None)


def _coq_load_path(project: str) -> list[str] | None:
    """The load-path flags of a _CoqProject (-Q/-R dir name, -I dir); it also lists source files and other args.
    None when the file does not tokenize (an unbalanced quote)."""
    try:
        toks = shlex.split(project, comments=True)
    except ValueError:
        return None
    out, i = [], 0
    while i < len(toks):
        n = {"-Q": 3, "-R": 3, "-I": 2}.get(toks[i], 1)
        out += toks[i : i + n] if n > 1 else []
        i += n
    return out


def _inside(wt: Path, f: str) -> bool:
    """A regular file of the worktree: a symlink could point at any host file, which must never reach a probe."""
    p = wt / f
    return not p.is_symlink() and p.is_file() and p.resolve().is_relative_to(wt.resolve())


def _lean_cmd(wt: Path, f: str, note: Callable[[str], None]) -> tuple[Path, list[str]] | None:
    """(project root, checker argv without the file) for a Lean file; None (with a note) when it cannot run."""
    if not (tools.BIN / "lean").exists():
        note(f"proof-integrity {f}: no result, elan install failed")
        return None
    root = _project(wt, f, LEAN_ROOT) or (wt / f).parent
    if (root / "lean-toolchain").is_file() and not (root / "lean-toolchain").is_symlink():
        # host, network on: elan only downloads the toolchain; repo code runs in the sandbox
        tc = (root / "lean-toolchain").read_text(errors="replace").strip()
        cmd = [str(tools.BIN / "elan"), "toolchain", "install", tc]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
            err = p.stderr.strip()[-200:] if p.returncode else None
        except (OSError, subprocess.TimeoutExpired) as e:  # elan vanished, or a hung download
            err = str(e)[-200:]
        if err is not None:
            note(f"proof-integrity {f}: no result, elan toolchain install {tc}: {err}")
            return None
    lake = (root / "lakefile.lean").exists() or (root / "lakefile.toml").exists()
    return root, [*([str(tools.BIN / "lake"), "env"] if lake else []), str(tools.BIN / "lean")]


def _rocq_cmd(wt: Path, f: str, note: Callable[[str], None]) -> tuple[Path, list[str]] | None:
    """(project root, checker argv without the file) for a Rocq file; None (with a note) when it cannot run."""
    if not (rocq := shutil.which("rocq") or shutil.which("coqc")):
        note(f"proof-integrity {f}: Print Assumptions skipped, rocq/coqc not installed (Admitted grep only)")
        return None
    root = _project(wt, f, ("_CoqProject",)) or (wt / f).parent
    proj = root / "_CoqProject"
    load = _coq_load_path(proj.read_text(errors="replace")) if _inside(wt, str(proj.relative_to(wt))) else []
    if load is None:
        note(f"proof-integrity {f}: no result, {proj.relative_to(wt)} does not parse (unbalanced quote)")
        return None
    return root, [rocq, *(["compile"] if Path(rocq).name == "rocq" else []), *load]


def _run_probe(
    run: RunDir, wt: Path, f: str, text: str, lean: bool, *, root: Path, cmd: list[str]
) -> tuple[ExecRecord, list[proofcheck.Failure] | None]:
    """Check a probed copy of f in the sandbox (the probe and its build outputs are removed after); the record and
    proofcheck.failures' verdict on its output."""
    nonce = secrets.token_hex(8)
    src = wt / f
    # a fresh directory arbiter creates (mkdtemp: O_EXCL, mode 0700): no repo symlink can sit at the probe's path
    tmp = Path(tempfile.mkdtemp(prefix=".arbiter-probe-", dir=src.parent))
    probe = tmp / src.name
    try:
        with probe.open("x", encoding="utf-8") as fh:
            fh.write(proofcheck.probe(text, lean, nonce))
        r = sandbox.exec_(
            run.path,
            [*cmd, str(probe.relative_to(root))],
            timeout=900,
            sub=str(root.relative_to(wt)) if root != wt else "",
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)  # the probe and its build outputs
    return r, proofcheck.failures(text, f"{r['stdout_tail']}\n{r['stderr_tail']}", r["exit_code"], lean, nonce)


def _proof_gate(run: RunDir, wt: Path, added: dict[str, set[int]], add: Add, note: Callable[[str], None]) -> None:
    """T-58 P1: theorems of changed Lean and Rocq files must rest on no `sorry`, custom axiom or `Admitted`."""
    texts = {f: (wt / f).read_text(errors="replace") for f in added if f.endswith((".lean", ".v")) and _inside(wt, f)}
    files = {f: f.endswith(".lean") for f, t in texts.items() if f.endswith(".lean") or proofcheck.is_rocq(t)}
    if not files:
        return
    s = ToolSpec(name="proof-integrity", kind=ToolKind.BUILD, cmd=["grep", "-n", "Admitted"])

    def report(f: str, fails: list[proofcheck.Failure], r: dict[str, Any]) -> None:
        for fl in fails:
            if _hits(added[f], *fl.span):
                add(
                    s,
                    r,
                    path=f,
                    line=fl.line,
                    claim=f"proof integrity: {fl.claim}",
                    axis=Axis.TESTS,
                    sev=Severity.BLOCK,
                    rung=Rung.E1,
                    rule="arbiter-proof-integrity",
                )

    for f, lean in files.items():
        if not lean and (fails := proofcheck.admitted(texts[f])):
            report(f, fails, _record(f"grep -n Admitted {f}", 0, "\n".join(f"{f}:{x.line}: Admitted" for x in fails)))
    if not sandbox.available(run.path):
        note("proof-integrity: no result, sandbox unavailable")
        return
    if any(files.values()) and not (tools.BIN / "lean").exists():
        tools.prefetch(note, only=frozenset({"elan"}))  # lazy: the Lean toolchain is about 3 GB
    for f, lean in files.items():
        if (how := (_lean_cmd if lean else _rocq_cmd)(wt, f, note)) is None:
            continue
        r, found = _run_probe(run, wt, f, texts[f], lean, root=how[0], cmd=how[1])
        if found is None:
            note(f"proof-integrity {f}: no result, the checker could not load the project's dependencies")
            continue
        report(f, found, dict(r))


def gates(run: RunDir, p: Plan) -> Gates:
    mode = options.value("gates")
    if mode not in GATES_MODES:
        raise ArbiterExit(2, "arbiter: ARBITER_GATES must be enforce or report")
    added = {f["path"]: {n for h in f["hunks"] for n, _ in h["added"]} for f in p["files"] if not f["excluded"]}
    first_line = next(((f, min(ls)) for f, ls in added.items() if ls), ("", 1))
    out = Gates(findings=[], preexisting=[], results=[], analyzer_hits=[])
    # roots whose HEAD or base dependency fetch failed: a HEAD/base gate difference there may be environmental
    fetch_failed = {f["root"] for f in run.load("sandbox.json", {}).get("fetch", []) if f["exit_code"]}
    (run / "tools").mkdir(exist_ok=True)
    wt = str((run / "wt").resolve())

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
            status = f"no result: {sandbox.unavailable(run.path)}"
            out["results"].append(GateResult(name=name, status=status, kind=str(kind)))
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
                axis=dg.get("axis") or (Axis.LOGIC if is_err else Axis.IDIOM),
                sev=sev,
                rung=Rung.E1,
                rule=dg["rule"] or name,
            )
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
    if (run / "wt").is_dir():
        wt_path = run / "wt"
        ls = subprocess.run(["git", "-C", str(wt_path), "ls-files"], capture_output=True, text=True)
        tracked = ls.stdout.splitlines()
        if res := _flag_gate(wt_path, tracked, added, add):
            out["results"].append(res)
        changed = [f for f in p["files"] if not f["excluded"]]
        if res := _escape_gate(wt_path, changed, add):
            out["results"].append(res)
        if notes := _unchecked_notes(wt_path, changed, p["tools"]):
            run.cov(notes=notes)
        _prom_gate(wt_path, tracked, added, add)
        _proof_gate(run, wt_path, added, add, lambda m: run.cov(notes=[m]))
    run.save("gates.json", out)
    # a build/type/test gate that gave no result withholds a pass under enforce (A-18)
    no_res = [
        f"{g['name']}: {g['status']}"
        for g in out["results"]
        if g["status"].startswith("no result") and g.get("kind") in FAILING_KINDS
    ]
    run.cov(gates={"mode": mode, "no_result": no_res})
    return out
