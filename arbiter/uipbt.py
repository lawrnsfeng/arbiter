"""T-77 P3 (ARBITER_UIPBT=1): each `e2e/bombadil/*.spec.ts` of the repo, run once against the HEAD build in the sandbox.

A violation counts only when its trace replays to the same property: E4 strength (it fails on HEAD; base replays the
trace without it), so it becomes a blocking gate finding, or a pre-existing one when base violates it too. A trace that
diverges on replay is report-only (suspected), and a clean bounded run proves nothing and adds nothing. How to serve the
app comes from the repo, never a guess: `[uipbt] serve` (a shell command run from the repo root) and `origin` (the URL
it serves) in HEAD's .arbiter.toml.
"""

import re
import shlex
import tomllib
from pathlib import Path, PurePosixPath
from typing import Any, NamedTuple

from . import options, sandbox, tools
from .gates import PreExisting, gate_finding
from .model import (
    Axis,
    DiffFile,
    ExecRecord,
    Finding,
    Placement,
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

SPECS = "e2e/bombadil"
UI_EXT = frozenset({".html", ".htm", ".css", ".js", ".jsx", ".mjs", ".ts", ".tsx", ".vue", ".svelte"})
TIME_LIMIT = "2m"
TIMEOUT = 240  # the 2-minute exploration plus server and Chromium start-up and teardown
WAIT_TRIES = 60  # half-second polls of the origin before the run gives up on the server
NO_ANSWER = 3  # exit code of the sandboxed script when the app never answered at its origin
TOOLS = frozenset({"bombadil", "chromium"})
VIOLATED = re.compile(r"^(\w+) was violated:", re.MULTILINE)
DIVERGED = "reproduction and original test diverged"  # bombadil's error (exit 1) when a replay leaves the trace
STACK = re.compile(r"\bat \(?https?://[^/\s)]+(/[^\s:)]*)?:(\d+):\d+")
BLOCK_LINES = 15


class Serve(NamedTuple):
    serve: str
    origin: str


def config(wt: Path) -> Serve | None:
    """`[uipbt]` serve and origin from HEAD's .arbiter.toml, or None when either is missing."""
    try:
        t = tomllib.loads((wt / options.REPO_FILE).read_text()).get("uipbt")
    except (FileNotFoundError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    if not isinstance(t, dict):
        return None
    serve, origin = t.get("serve"), t.get("origin")
    if isinstance(serve, str) and serve.strip() and isinstance(origin, str) and re.match(r"https?://\S+$", origin):
        return Serve(serve, origin)
    return None


def ui_changes(files: list[DiffFile]) -> list[DiffFile]:
    """Changed UI source files with lines on HEAD (tests and specs are not UI)."""
    return [
        f
        for f in files
        if not f["excluded"]
        and PurePosixPath(f["path"]).suffix in UI_EXT
        and not tools.TS_TEST_FILE.search(f["path"])
        and any(h["new_count"] for h in f["hunks"])
    ]


def anchor(block: str, ui: list[DiffFile]) -> tuple[str, int]:
    """Where a violation lands in the PR: the changed file and line of the first stack frame that names one (`/` is
    index.html; DevTools lines are 0-based), else the first changed line of the first changed UI file."""
    for m in STACK.finditer(block):
        url = (m[1] or "/").split("?")[0].lstrip("/")
        url = url + "index.html" if not url or url.endswith("/") else url
        if f := next((f for f in ui if f["path"] == url or f["path"].endswith(f"/{url}")), None):
            return f["path"], int(m[2]) + 1
    f = ui[0]
    return f["path"], max(next(h["new_start"] for h in f["hunks"] if h["new_count"]), 1)


def violated(r: ExecRecord, prop: str | None = None) -> list[str]:
    """Properties the run reports violated (exit 2), or [] when it did not violate `prop`."""
    props = VIOLATED.findall(r["stdout_tail"]) if r["exit_code"] == 2 else []
    return props if prop is None or prop in props else []


def _block(text: str, prop: str) -> str:
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.startswith(f"{prop} was violated:")), 0)
    return "\n".join(lines[start : start + BLOCK_LINES])


def script(cfg: Serve, args: list[str], spec: Path) -> list[str]:
    """Serve the app in the background, wait for its origin, then run bombadil against it with the pinned Chromium.
    JavaScript instrumentation is off in every run (a replay needs the original's options): instrumented scripts shift
    the line numbers a stack frame reports."""
    cmd = [str(tools.BIN / "bombadil"), "browser", "test", "--headless", "--instrument-javascript", "", *args]
    bombadil = shlex.join([*cmd, cfg.origin, str(spec)])
    chrome, origin = shlex.quote(str(tools.BIN / "chromium")), shlex.quote(cfg.origin)
    return [
        "bash",
        "-c",
        f"({cfg.serve}) >/dev/null 2>&1 &\n"
        f"for _ in $(seq {WAIT_TRIES}); do\n"
        f"  curl -s --max-time 2 -o /dev/null {origin} && CHROME={chrome} exec {bombadil}\n"
        "  sleep 0.5\ndone\n"
        f"echo arbiter: the app never answered at {origin} >&2; exit {NO_ANSWER}",
    ]


def _finding(
    n: int, rec: ExecRecord, prop: str, spec: str, ui: list[DiffFile], *, replayed: bool, after: ProofRun | None = None
) -> Finding:
    """A blocking E4 finding for a replayed violation (`rec` is the replay), else a report-only one (`rec` is the
    exploration run)."""
    block = _block(rec["stdout_tail"], prop)
    path, line = anchor(block, ui)
    tool = ToolSpec(name="bombadil", kind=ToolKind.TEST, cmd=rec["argv"])
    claim = (
        f"UI property `{prop}` ({spec}) is violated on HEAD: the Bombadil trace replays to the same violation"
        if replayed
        else f"UI property `{prop}` ({spec}) was violated once on HEAD, but its trace diverged on replay"
    )
    f = gate_finding(
        n,
        tool,
        {**rec, "stdout_tail": block, "stderr_tail": ""},
        path=path,
        line=line,
        claim=claim,
        axis=Axis.LOGIC,
        sev=Severity.BLOCK if replayed else Severity.SHOULD_FIX,
        rung=Rung.E4,
        rule=f"bombadil-{prop}",
        after=after,
    )
    if not replayed:
        f["proof"]["result"] = ProofResult.NOT_REPRODUCED
        f["status"], f["placement"] = Status.SUSPECTED, Placement.SUSPECTED
        f["placement_reason"] = "UI property violation whose trace diverged on replay: report-only"
    return f


def _ran(rec: ExecRecord) -> bool:
    """A replay that reached a verdict: clean (0), another property (2) or bombadil's divergence error."""
    return not rec["timed_out"] and (rec["exit_code"] in (0, 2) or DIVERGED in rec["stdout_tail"] + rec["stderr_tail"])


def _error(run: RunDir, rel: str, rec: ExecRecord, what: str) -> None:
    """A coverage note for a bombadil run that ended without a verdict (server, browser, timeout)."""
    tail = (rec["stderr_tail"] or rec["stdout_tail"]).strip().splitlines()[-1:] or [""]
    timed = " (timed out)" if rec["timed_out"] else ""
    run.cov(notes=[f"uipbt {rel}: bombadil {what} exit {rec['exit_code']}{timed}: {tail[0][:200]}"])


def _one(run: RunDir, cfg: Serve, spec: Path, ui: list[DiffFile], g: dict[str, Any]) -> dict[str, Any]:
    rel = spec.relative_to(run / "wt").as_posix()
    out = run / "proofs" / "uipbt"
    out.mkdir(parents=True, exist_ok=True)
    trace = out / f"{spec.name.removesuffix('.spec.ts')}.trace"

    def bombadil(args: list[str], *, base: bool = False) -> ExecRecord:
        return sandbox.exec_(run.path, script(cfg, args, spec), base=base, timeout=TIMEOUT)

    def replay(name: str, *, base: bool = False) -> ExecRecord:
        dst = ["--output-path", str(trace.with_suffix(f".{name}.trace")), "--output-path-overwrite"]
        return bombadil(["--reproduce", str(trace), *dst], base=base)

    head = bombadil(
        ["--exit-on-violation", "--time-limit", TIME_LIMIT, "--output-path", str(trace), "--output-path-overwrite"]
    )
    row: dict[str, Any] = {"spec": rel, "exit_code": head["exit_code"], "duration_s": head["duration_s"]}
    if head["exit_code"] == 0:
        return row | {"result": "clean"}
    if not (props := violated(head)):
        _error(run, rel, head, "run")
        return row | {"result": "error"}
    prop = props[0]
    again = replay("replay")
    row |= {"property": prop, "replay_exit_code": again["exit_code"]}
    if not violated(again, prop):
        if not _ran(again):  # only a replay that ran to its end can diverge
            _error(run, rel, again, "replay")
            return row | {"result": "error"}
        g["findings"].append(_finding(len(g["findings"]) + 1, head, prop, rel, ui, replayed=False))
        return row | {"result": "diverged"}
    base = replay("base", base=True)
    row["base_exit_code"] = base["exit_code"]
    if violated(base, prop):
        g["preexisting"].append(
            PreExisting(name=f"bombadil {rel} {prop}", cmd=again["cmd"], exit_code=2, base_exit_code=2)
        )
        return row | {"result": "pre-existing"}
    # no base verdict while base has the spec: the violation may predate the change, so it cannot block; a spec
    # new in this change means base has no UI to violate it, so HEAD's replay alone stands
    if not _ran(base) and (run / "wt-base" / rel).exists():
        _error(run, rel, base, "base replay")
        f = _finding(len(g["findings"]) + 1, again, prop, rel, ui, replayed=True)
        f["severity"], f["status"], f["placement"] = Severity.SHOULD_FIX, Status.SUSPECTED, Placement.SUSPECTED
        f["placement_reason"] = "UI property violation replays on HEAD; the base replay gave no result: report-only"
        g["findings"].append(f)
        return row | {"result": "base-error"}
    # base replays the trace cleanly: the pass-after half of E4; a base that diverges (new UI) gives no counter-evidence
    after = (
        ProofRun(exec_id=base["exec_id"], cmd=f"{base['cmd']} (on base)", exit_code=0)
        if base["exit_code"] == 0
        else None
    )
    g["findings"].append(_finding(len(g["findings"]) + 1, again, prop, rel, ui, replayed=True, after=after))
    return row | {"result": "confirmed"}


def _ready(run: RunDir, p: Plan) -> tuple[Serve, list[Path], list[DiffFile]] | str:
    """The config, specs and changed UI files to run, or why the stage skips."""
    if run.worktree is None:
        return "no HEAD worktree"
    if not (specs := sorted(run.worktree.glob(f"{SPECS}/*.spec.ts"))):
        return f"no {SPECS}/*.spec.ts at HEAD"
    if not (ui := ui_changes(p["files"])):
        return "the diff changes no UI file"
    if (cfg := config(run.worktree)) is None:
        return f"{options.REPO_FILE} at HEAD has no [uipbt] serve and origin"
    if not sandbox.available(run.path):
        return "sandbox unavailable"
    tools.prefetch(lambda m: run.cov(notes=[f"uipbt: {m}"]), only=TOOLS)  # on the host: the sandbox never downloads
    if missing := sorted(t for t in TOOLS if not (tools.BIN / t).exists()):
        return f"{', '.join(missing)} not installed (arbiter tools install bombadil chromium)"
    return cfg, specs, ui


def run(run: RunDir, p: Plan) -> None:
    if options.value("uipbt") != "1":
        return
    if isinstance(ready := _ready(run, p), str):
        run.cov(notes=[f"uipbt: {ready}; skipped"])
        return
    cfg, specs, ui = ready
    g = run.load("gates.json", {"findings": [], "preexisting": [], "results": [], "analyzer_hits": []})
    rows = [_one(run, cfg, spec, ui, g) for spec in specs]
    run.save("gates.json", g)
    run.cov(uipbt=rows)
