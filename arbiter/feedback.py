"""`arbiter feedback` (roadmap I5): the owner's accepted and dismissed findings per reviewed repo, an append-only
JSONL store under $XDG_STATE_HOME/arbiter/feedback. Later runs suppress near-duplicates of dismissed findings and
report per-agent acted-on rates."""

import argparse
import fcntl
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import ArbiterExit, diff
from .model import Finding, ProofResult, Severity
from .rundir import RunDir

VERDICTS = ("accepted", "dismissed")
# agents that are deterministic producers (scanners, symbolic execution, the state model checker), not models
TOOL_AGENTS = frozenset({"sast", "crosshair", "ST"})
# rewordings of one issue keep most content words; distinct issues in one file share at most the file's identifiers,
# which on the eval corpus stays under a third, so half the union separates them with margin
SIMILAR = 0.5
# a dismissed line drifts with edits above it; farther away it is another place in the file, so another issue
LINE_SLACK = 20
QUOTE_MIN = 12  # `return None` or `}` occurs everywhere; only a distinctive flagged line anchors a match
WORD = re.compile(r"[a-z0-9_]{3,}")
REMOTE = re.compile(r"[:/]([^/:]+)/([^/]+?)(?:\.git)?/?$")

type Record = dict[str, Any]


def state_dir() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "arbiter"


def repo_key(repo: Path) -> str:
    """`owner__name` from origin's URL (https or ssh form), else the directory's name and its root commit, so two
    unrelated checkouts named alike never share a store."""
    url = diff.git(repo, "remote", "get-url", "origin", check=False).strip()
    if m := REMOTE.search(url):
        return f"{m[1]}__{m[2]}"
    root = diff.git(repo, "rev-list", "--max-parents=0", "HEAD", check=False).split()
    return f"{repo.resolve().name}__{root[0][:12]}" if root else repo.resolve().name


def path(key: str) -> Path:
    return state_dir() / "feedback" / f"{key}.jsonl"


def _code(repo: str, head: str, file: str, line: int, end: int) -> str:
    text = diff.git(repo, "show", f"{head}:{file}", check=False)
    return "\n".join(text.splitlines()[line - 1 : end]) if text and line > 0 else ""


def _tool(f: Finding) -> bool:
    agents = f.get("agents") or [f.get("agent", "")]
    return f.get("source") == "gate" or set(agents) <= TOOL_AGENTS


def record(run_dir: Path, ids: list[str], verdict: str, reason: str) -> list[Record]:
    """Append one row per finding id of the run; an unknown id writes nothing."""
    if verdict not in VERDICTS:
        raise ArbiterExit(2, f"arbiter: verdict must be one of {', '.join(VERDICTS)}")
    run = RunDir(run_dir)
    rep = run.load("report.json")
    if rep is None:
        raise ArbiterExit(2, f"arbiter: no report.json in {run_dir}")
    # report.json holds the reported findings; final.json also the dropped ones a reader may want to judge
    by_id: dict[str, Finding] = {f["id"]: f for f in [*run.load("final.json", []), *rep["findings"]]}
    if missing := [i for i in ids if i not in by_id]:
        raise ArbiterExit(2, f"arbiter: unknown finding id {', '.join(missing)} in {run_dir}")
    repo, head = rep["repo"], rep["head"]
    key = repo_key(Path(repo))
    at = datetime.now(UTC).isoformat(timespec="seconds")
    rows = []
    for i in ids:
        f = by_id[i]
        line = int(f.get("line", 0))
        end = int(f.get("end_line") or line)
        agent = f.get("agent", "")
        rows.append({
            "v": 1, "at": at, "repo": key, "run": run_dir.resolve().name, "commit": head, "base": rep["base"],
            "id": i, "verdict": verdict, "reason": reason,
            "agent": agent, "agents": f.get("agents") or ([agent] if agent else []),
            "axis": f.get("axis", ""), "axes": f.get("axes") or ([f["axis"]] if "axis" in f else []),
            "severity": f.get("severity", ""),
            "file": f.get("file", ""), "line": line, "end_line": end, "claim": f.get("claim", ""),
            "fix": f.get("fix", ""), "rule": f.get("rule", ""), "tool": _tool(f),
            "code": _code(repo, head, f.get("file", ""), line, end),
        })  # fmt: skip
    p = path(key)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("ab+") as out:
        fcntl.flock(out, fcntl.LOCK_EX)
        # a writer killed mid-append leaves a line without its newline; start on a fresh line so this row stays whole
        text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        if out.seek(0, os.SEEK_END):
            out.seek(-1, os.SEEK_END)
            if out.read(1) != b"\n":
                text = "\n" + text
        out.write(text.encode())  # append mode: always lands at the end
    return rows


def load(key: str) -> list[Record]:
    """Effective records: the last verdict per (run, id)."""
    try:
        with path(key).open(errors="replace") as fh:  # a write torn inside a UTF-8 sequence spoils one line only
            fcntl.flock(fh, fcntl.LOCK_SH)
            lines = fh.read().split("\n")  # not splitlines(): a claim may hold U+2028 or \x1c, which it splits on
    except FileNotFoundError:  # no verdict recorded for this repo yet
        return []
    last: dict[tuple[str, str], Record] = {}
    for ln in lines:
        try:
            r = json.loads(ln)
        except json.JSONDecodeError:  # a writer killed mid-append leaves a partial line; the rows around it stand
            continue
        if isinstance(r, dict):
            last.pop((r["run"], r["id"]), None)  # re-insert so order follows the latest verdict
            last[r["run"], r["id"]] = r
    return list(last.values())


def _words(text: str) -> set[str]:
    return set(WORD.findall(text.lower()))


def _norm(code: str) -> str:
    return " ".join(code.split())


def _near(dismissed: list[Record], f: Finding) -> Record | None:
    want = _words(f.get("claim", ""))
    quote = _norm(f.get("quote", ""))
    axes = {f.get("axis"), *f.get("axes", [])}
    line = int(f.get("line") or 0)
    for r in reversed(dismissed):  # newest dismissal first
        if r["file"] != f.get("file"):
            continue
        rule = f.get("rule")
        if not (r["rule"] == rule if r["rule"] and rule else axes & {r["axis"], *r["axes"]}):
            continue
        have = _words(r["claim"])
        if not want | have or len(want & have) / len(want | have) < SIMILAR:
            continue
        same_line = len(quote) >= QUOTE_MIN and quote in {_norm(x) for x in r["code"].splitlines()}
        # template claims ("x() dereferences y without a None check") fit a neighbouring function too: a block
        # is suppressed only on the very line the owner dismissed
        near = abs(line - r["line"]) <= LINE_SLACK and f.get("severity") != Severity.BLOCK
        if same_line or near:
            return r
    return None


def _dismissed(key: str) -> list[Record]:
    return [r for r in load(key) if r["verdict"] == "dismissed"]


def near_dismissed(key: str, f: Finding) -> Record | None:
    """The dismissed record `f` repeats: same file, same rule (when both have one) or a shared axis, a similar claim,
    and either a nearby line or the same distinctive flagged line. Accepted records never match."""
    return _near(_dismissed(key), f)


def suppress(key: str, findings: list[Finding]) -> list[tuple[Finding, Record]]:
    """Findings that repeat a dismissal, with the dismissal; a confirmed proof always outranks the owner's past no."""
    dismissed = _dismissed(key)
    out = []
    for f in findings:
        if (p := f.get("proof")) and p["result"] == ProofResult.CONFIRMED:
            continue
        if r := _near(dismissed, f):
            out.append((f, r))
    return out


def rates(key: str) -> dict[str, dict[str, float]]:
    """Per agent: accepted, dismissed, acted_on = accepted / (accepted + dismissed); tool findings count as `tool`."""
    out: dict[str, dict[str, float]] = {}
    for r in load(key):
        for a in ["tool"] if r["tool"] else dict.fromkeys(r["agents"] or [r["agent"]]):
            c = out.setdefault(a, {"accepted": 0, "dismissed": 0, "acted_on": 0.0})
            c[r["verdict"]] += 1
            c["acted_on"] = c["accepted"] / (c["accepted"] + c["dismissed"])
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="arbiter feedback")
    sub = ap.add_subparsers(dest="action", required=True)
    ac = sub.add_parser("accept", help="RUN ID...: the owner acted on these findings")
    ds = sub.add_parser("dismiss", help="RUN ID... --reason TEXT: the owner rejected these findings")
    for s in (ac, ds):
        s.add_argument("run", type=Path)
        s.add_argument("ids", nargs="+")
    ac.add_argument("--reason", default="")
    ds.add_argument("--reason", required=True)
    for name, text in (("list", "effective records of a repo"), ("rates", "acted-on rate per agent")):
        sub.add_parser(name, help=text).add_argument("--repo", type=Path, default=Path())
    a = ap.parse_args(argv)
    match a.action:
        case "accept" | "dismiss":
            rows = record(a.run, a.ids, "accepted" if a.action == "accept" else "dismissed", a.reason)
            print(f"{len(rows)} {rows[0]['verdict']} · {path(rows[0]['repo'])}")
        case "list":
            for r in load(repo_key(a.repo)):
                why = f" ({r['reason']})" if r["reason"] else ""
                where = f"`{r['file']}:{r['line']}`"
                print(f"{r['run']} {r['id']} {r['verdict']} {where} {r['agent'] or '-'}: {r['claim']}{why}")
        case _:
            rs = rates(repo_key(a.repo))
            width = max((len(x) for x in rs), default=5)
            print(f"{'agent':<{width}}  accepted  dismissed  acted_on")
            for agent, c in sorted(rs.items()):
                print(f"{agent:<{width}}  {c['accepted']:>8}  {c['dismissed']:>9}  {c['acted_on']:>8.0%}")
    return 0
