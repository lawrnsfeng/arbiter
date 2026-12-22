"""Helpers shared by every eval suite: model settings, one review run, and the scores."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .. import HOME, harness, options
from . import clef

RESULTS = HOME / "eval" / "results"
PR_URL = re.compile(r"https://github.com/([^/]+)/([^/]+)/pull/(\d+)")
NON_WORD = re.compile(r"\W+")
GIT_TIMEOUT_S = 900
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
    for flag, var in RUN_FLAGS:
        if value := getattr(a, flag, None):
            os.environ[var] = value
    # benchmarks must always reach a verdict; the state step still runs and its findings are scored (E-17)
    os.environ.setdefault("ARBITER_STATE", "report")
    os.environ.setdefault("ARBITER_GATES", "report")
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
    return Review(p.returncode, report, p.stdout, p.stderr, round(time.monotonic() - t0))


def ratio(num: int, den: int) -> float:
    return num / den if den else 0.0


def share(num: int, den: int) -> float | None:
    """A recall over a subset that may be empty: None (no references of that kind), not 0.0 (all missed)."""
    return round(num / den, 3) if den else None


def fbeta(precision: float, recall: float, beta: float) -> float:
    b2 = beta * beta
    den = b2 * precision + recall
    return round((1 + b2) * precision * recall / den, 3) if den else 0.0


def write_summary(name: str, summary: dict[str, Any]) -> Path:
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
