"""Helpers shared by every eval suite: model settings, one review run, and the scores."""

import argparse
import atexit
import hashlib
import inspect
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .. import HOME, harness, options
from . import clef

RESULTS = HOME / "eval" / "results"
PR_URL = re.compile(r"https://github.com/([^/]+)/([^/]+)/pull/(\d+)")
NON_WORD = re.compile(r"\W+")
GIT_TIMEOUT_S = 900
# eval versions N-X (#33 P2): bump N when cases, gold, matching tolerance or judge prompt change (scores across
# different N are not comparable); bump X for anything else
EVAL_VERSIONS = {
    "seeded": "1-0",
    "martian": "1-0",
    "swr": "1-0",
    "aacr": "1-0",
    "refactor": "1-0",
    "evolve": "1-0",
    "slop": "1-0",
    "calibrate": "1-0",
}
# agent calls and tokens of the child reviews since apply_models, summed from their coverage.json
_USAGE_LOCK = threading.Lock()
_CHILD_CALLS: Counter[str] = Counter()
_CHILD_TOKENS: dict[str, dict[str, int]] = {}
_STARTED: list[str] = []
# exported to every child `arbiter run` (and the judge)
RUN_FLAGS = (
    ("harness", "ARBITER_HARNESS"),
    ("model", "ARBITER_MODEL"),
    ("verify_model", "ARBITER_VERIFY_MODEL"),
    ("decompose", "ARBITER_DECOMPOSE"),
    ("review_from", "ARBITER_REVIEW_FROM"),
    ("decide", "ARBITER_DECIDE"),
    ("finder_passes", "ARBITER_FINDER_PASSES"),
    ("judge", "ARBITER_JUDGE"),
    ("state", "ARBITER_STATE"),
)


def gh(*args: str) -> str:
    p = subprocess.run(["gh", "api", *args], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(f"gh api {' '.join(args)}: {p.stderr.strip()[:200]}")
    return p.stdout


def git(repo: Path, *args: str) -> int:
    try:
        return subprocess.run(["git", "-C", str(repo), *args], timeout=GIT_TIMEOUT_S).returncode
    except subprocess.TimeoutExpired:
        return 124


# fixed commit dates: a rebuilt fixture repo gets the same SHAs, so prompts (which name them) replay (#33 P4)
FIXTURE_DATES = {"GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}


def git_quiet(repo: Path, *args: str) -> None:
    # fixture repos are throwaway eval inputs; they are not signed
    subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "commit.gpgsign=false",
            "-c",
            "user.name=arbiter-eval",
            "-c",
            "user.email=arbiter-eval@localhost",
            *args,
        ],
        check=True,
        capture_output=True,
        env=os.environ | FIXTURE_DATES,
    )


def copy_repo(src: Path, dst: Path) -> None:
    """A fresh one-commit git repository at dst holding a copy of src."""
    shutil.copytree(src, dst, symlinks=True)
    subprocess.run(["git", "init", "-q", "-b", "master", str(dst)], check=True)
    git_quiet(dst, "add", "-A")
    git_quiet(dst, "commit", "-q", "-m", "chore: initial project")


def _review_home() -> Path:
    """The arbiter checkout that reviews: --review-from DIR (an A/B arm), else this one."""
    d = options.value("review_from")
    return Path(d).expanduser().resolve() if d else HOME


def apply_models(a: argparse.Namespace) -> harness.Settings:
    """Resolve and preflight the models once, then export them and --decompose to the child `arbiter run`
    processes and the judge."""
    os.environ["ARBITER_PRESET"] = "none"  # benchmark children never load the user's presets
    # nor the owner's feedback store or mined rules: a score must not depend on host state
    os.environ["XDG_STATE_HOME"] = state = tempfile.mkdtemp(prefix="arbiter-eval-state-")
    atexit.register(shutil.rmtree, state, ignore_errors=True)
    for flag, var in RUN_FLAGS:
        if value := getattr(a, flag, None):
            os.environ[var] = value
    # benchmarks must always reach a verdict; the state step still runs and its findings are scored (E-17)
    os.environ.setdefault("ARBITER_STATE", "report")
    os.environ.setdefault("ARBITER_GATES", "report")
    _CHILD_CALLS.clear()
    _CHILD_TOKENS.clear()
    _STARTED[:] = [_now()]
    if (home := _review_home()) != HOME and not (home / ".venv/bin/python").exists():
        raise SystemExit(f"arbiter: --review-from {home}: no .venv/bin/python (run uv sync there)")
    s = harness.settings()
    harness.preflight(s)  # sets ARBITER_PREFLIGHT_OK, so the children skip it
    os.environ |= {"ARBITER_HARNESS": s.harness, "ARBITER_MODEL": s.model, "ARBITER_VERIFY_MODEL": s.verify_model}
    return s


def models(s: harness.Settings) -> dict[str, Any]:
    """The settings an eval summary records: the models, the unit decomposition and the judge its runs used."""
    return {
        "harness": s.harness,
        "model": s.model,
        "verify_model": s.verify_model,
        "decompose": options.value("decompose"),
        "review_from": options.value("review_from"),
        "decide": options.value("decide"),
        "finder_passes": options.value("finder_passes"),
        "judge": options.value("judge"),
        "state": os.environ.get("ARBITER_STATE", "report"),
        "gates": os.environ.get("ARBITER_GATES", "report"),
        **({"judge_clef": clef.stats()} if clef.STATS else {}),
    }


def stamp() -> str:
    return time.strftime("%Y%m%d%H%M%S", time.gmtime())


@dataclass(frozen=True, slots=True)
class Review:
    exit_code: int
    report: dict[str, Any] | None  # None when the run did not reach a verdict (exit 2-5)
    stdout: str
    stderr: str
    wall_s: int

    @property
    def main(self) -> list[dict[str, Any]]:
        return [f for f in (self.report or {}).get("findings", []) if f.get("placement") == "main"]


def review(repo: Path, base: str, effort: str, out: Path) -> Review:
    """One `arbiter run` in a child process (stdin closed: it must never wait for input). With --review-from,
    the other checkout's interpreter runs its own code (cwd puts its package first on the path)."""
    t0 = time.monotonic()
    home = _review_home()
    p = subprocess.run(
        [
            str(home / ".venv/bin/python") if home != HOME else sys.executable,
            "-m",
            "arbiter.cli",
            "run",
            "--repo",
            str(repo),
            "--base",
            base,
            "--effort",
            effort,
            "--out",
            str(out),
        ],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        cwd=home,
    )
    if out.exists():
        (out / "arbiter.log").write_text(f"{p.stdout}\n--- stderr ---\n{p.stderr}")
    report = None
    if p.returncode in (0, 1) and (out / "report.json").exists():
        report = json.loads((out / "report.json").read_text())
    if (cov := out / "coverage.json").exists():
        _add_usage(json.loads(cov.read_text()))
    return Review(p.returncode, report, p.stdout, p.stderr, round(time.monotonic() - t0))


def _add_usage(cov: dict[str, Any]) -> None:
    with _USAGE_LOCK:
        _CHILD_CALLS.update(cov.get("calls") or {})
        for role, t in (cov.get("tokens") or {}).items():
            mine = _CHILD_TOKENS.setdefault(role, {"input": 0, "output": 0})
            for k in mine:
                mine[k] += t.get(k, 0)


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _first_line(*cmd: str) -> str | None:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout.strip().splitlines()[0] if p.returncode == 0 and p.stdout.strip() else None


def _judge_prompt_sha(suite: str) -> str | None:
    """sha256 of the source text that builds the suite's judge prompt; None for a suite without a judge."""
    from . import aacr, martian, slopharvest, swr  # they import this module

    judges: dict[str, Callable[..., Any]] = {
        "aacr": aacr._llm_judge,
        "martian": martian._judge,
        "swr": swr.judge,
        "slop": slopharvest.judge_prompt,
    }
    judge = judges.get(suite)
    return hashlib.sha256(inspect.getsource(judge).encode()).hexdigest() if judge else None


def provenance(suite: str) -> dict[str, Any]:
    """What produced a score file (#33 P2/P3): code, harness, eval version, judge, calls and tokens, times."""
    home, s = _review_home(), harness.settings()
    calls = _CHILD_CALLS + harness.CALLS
    tokens: dict[str, dict[str, int]] = {}
    for src in (_CHILD_TOKENS, harness.TOKENS):
        for role, t in src.items():
            mine = tokens.setdefault(role, {"input": 0, "output": 0})
            for k in mine:
                mine[k] += t.get(k, 0)
    status = _first_line("git", "-C", str(home), "status", "--porcelain")
    return {
        "arbiter_commit": _first_line("git", "-C", str(home), "rev-parse", "HEAD"),
        "dirty": status is not None,
        "harness_version": s.harness if s.harness in harness.OFFLINE else _first_line(s.harness, "--version"),
        "eval_version": EVAL_VERSIONS.get(suite),
        "judge_model": s.verify_model,
        "judge_prompt_sha": _judge_prompt_sha(suite),
        "calls": dict(calls),
        "tokens": tokens or None,
        "started": _STARTED[0] if _STARTED else None,
        "finished": _now(),
    }


def comparable(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Two score files may be compared only when their eval versions share N."""

    def n(s: dict[str, Any]) -> str | None:
        v = (s.get("provenance") or {}).get("eval_version")
        return v.split("-")[0] if v else None

    return n(a) is not None and n(a) == n(b)


def per_agent(rows_with_main: Iterable[tuple[list[dict[str, Any]], set[int]]]) -> dict[str, dict[str, Any]]:
    """Main findings, true and false positives per agent: (main findings, indices of the true ones) per case. A
    finding counts for every agent in its `agents` list."""
    counts: dict[str, Counter[str]] = {}
    for main, tp in rows_with_main:
        for i, f in enumerate(main):
            for agent in f.get("agents") or []:
                c = counts.setdefault(agent, Counter())
                c["main"] += 1
                c["tp" if i in tp else "fp"] += 1
    return merge_agents([{a: dict(c) for a, c in counts.items()}])


def merge_agents(tables: Iterable[dict[str, dict[str, Any]]]) -> dict[str, dict[str, Any]]:
    """per_agent tables summed (e.g. one per case), precision recomputed."""
    out: dict[str, dict[str, Any]] = {}
    for t in tables:
        for agent, c in t.items():
            mine = out.setdefault(agent, {"main": 0, "tp": 0, "fp": 0})
            for k in ("main", "tp", "fp"):
                mine[k] += c.get(k, 0)
    return {a: c | {"precision": round(ratio(c["tp"], c["main"]), 3)} for a, c in sorted(out.items())}


def print_agents(table: dict[str, dict[str, Any]]) -> None:
    print("\nagent  main  tp  fp  precision")
    for agent, c in table.items():
        print(f"{agent}  {c['main']}  {c['tp']}  {c['fp']}  {c['precision']}")


def ratio(num: int, den: int) -> float:
    return num / den if den else 0.0


def share(num: int, den: int) -> float | None:
    """A recall over a subset that may be empty: None (no references of that kind), not 0.0 (all missed)."""
    return round(num / den, 3) if den else None


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """Wilson score interval for k successes in n trials (95% at z=1.96); None for n=0."""
    if n <= 0:
        return None
    p, z2 = k / n, z * z
    d = 1 + z2 / n
    c = (p + z2 / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / d
    return round(max(c - h, 0.0), 3), round(min(c + h, 1.0), 3)


def fbeta(precision: float, recall: float, beta: float) -> float:
    b2 = beta * beta
    den = b2 * precision + recall
    return round((1 + b2) * precision * recall / den, 3) if den else 0.0


def write_summary(name: str, summary: dict[str, Any]) -> Path:
    prefix = name.split("-", 1)[0]
    # refactorbench-* belongs to the refactor suite
    summary["provenance"] = provenance(next((s for s in EVAL_VERSIONS if prefix.startswith(s)), prefix))
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / f"{name}.json"
    path.write_text(json.dumps(summary, indent=2))
    return path


def state_stats(report: dict[str, Any] | None) -> dict[str, Any]:
    """The state step of one review (ledger E-19): statuses, component methods, the largest component, time."""
    if not report or not (st := report.get("state")):
        return {}
    rows = st.get("targets", [])
    sizes = [c["states"] for r in rows for c in r.get("components", []) if c.get("states") is not None]
    return {
        "targets": len(rows),
        "status": dict(Counter(r["status"] for r in rows)),
        "methods": dict(Counter(c["method"] for r in rows for c in r.get("components", []))),
        "max_component_states": max(sizes, default=None),
        "incomplete": len(st.get("incomplete", [])),
        "seconds": round(sum(r.get("seconds", 0.0) for r in rows), 1),
    }


def state_totals(stats: list[dict[str, Any]]) -> dict[str, Any]:
    """state_stats summed over the reviews of one eval run."""
    sizes = [s["max_component_states"] for s in stats if s.get("max_component_states") is not None]
    return {
        **{k: sum(s.get(k, 0) for s in stats) for k in ("targets", "incomplete")},
        "seconds": round(sum(s.get("seconds", 0.0) for s in stats), 1),
        "status": dict(sum((Counter(s.get("status", {})) for s in stats), Counter())),
        "methods": dict(sum((Counter(s.get("methods", {})) for s in stats), Counter())),
        "max_component_states": max(sizes, default=None),
    }
