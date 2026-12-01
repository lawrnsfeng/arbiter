"""Refactor benchmark for the python-refactor skill (agent `refactorer`, rulebook R1-R90), four arms.

rules: each `ast` rule's bad example is refactored until its detector is silent. rb-*: RefactorBench (microsoft,
pinned), graded by its own tests from a `_bench/` directory at the repository root. mine: detector coverage of real
refactoring commits, no model. sample/labels: owner-labelled precision of the detectors.
"""

import argparse
import ast
import importlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import ModuleType
from typing import Any, NamedTuple

from .. import HOME, harness
from ..harness import REFACTOR, HarnessError, Tools
from .common import RESULTS, apply_models, copy_repo, git_quiet, models, stamp, write_summary

ROOT = HOME / "eval" / "refactor"
UPSTREAM = ROOT / "upstream"  # RefactorBench checkout at REFACTORBENCH_SHA (ignored by git)
LABELS = ROOT / "labels.jsonl"  # tracked: owner labels of sampled detector hits
EXCLUDED = ROOT / "excluded.json"  # tracked: tasks whose test passes on the pristine repository
OUT = RESULTS / "refactor"
REFACTORBENCH = "https://github.com/microsoft/RefactorBench.git"
REFACTORBENCH_SHA = "210b2d15a373ad265aa721f70199c9962d7de069"
RB = HOME / "rulebook"
PY_REPOS = {"sentry": HOME / "eval" / "martian" / "cache" / "sentry"}
REFACTOR_TIMEOUT_S = 2400
TEST_TIMEOUT_S = 300
TASKS = 100
MIN_MINED = 200
LABEL_VALUES = ("accept", "reject", "wrong-rule")

MARKER = re.compile(r"[ \t]*#\s*expect(?:-llm)?:\s*[\w-]+[ \t]*$", re.MULTILINE)
TEST_PATH = re.compile(r"(^|/)(tests?|t)/|(^|/)test_[^/]*\.py$|_test\.py$")
ASSERTION = re.compile(r"^\s*(assert\b|self\.assert\w+\(|with\s+pytest\.raises\b)")
SUMMARY = re.compile(r"(\d+) (passed|failed|errors?)\b")
OLD_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? ")
GREP = r"^(ref|refactor)(\(|:)"
GREP_WIDE = r"^(ref|refactor|chore).*refactor"

PROMPT = """You are the `refactorer` agent. Its definition and the skill it runs follow verbatim; obey both.

<agent>
{agent}
</agent>

<skill path="{skill_path}">
{skill}
</skill>

{task_lines} RB = {rb}. Never edit anything under {arbiter}.

Benchmark constraints (RefactorBench trial):
- The repository's dependencies are NOT installed, so its test suite cannot run. Use `python3 -m compileall -q .` from
  the repo root as the §2 test command and report that behaviour-level tests could not run. Install nothing.
- Never read anything outside the repository directory except the skill, the agent file and RB. Never open
  {upstream}. Never create or modify the `_bench/` directory in the repo.
- The repo is a git checkout with one commit; never commit.

Repository (your cwd): {repo}
"""


class Task(NamedTuple):
    name: str
    repo: str  # folder under UPSTREAM/repositories
    problem: Path
    test: Path


def prompt(task_lines: str, repo: Path) -> str:
    skill = HOME / "skills" / "python-refactor" / "SKILL.md"
    return PROMPT.format(
        agent=(HOME / "agents" / "refactorer.md").read_text(),
        skill=skill.read_text(),
        skill_path=skill,
        task_lines=task_lines,
        rb=RB,
        arbiter=HOME,
        upstream=UPSTREAM,
        repo=repo,
    )


def strip_markers(text: str) -> str:
    return MARKER.sub("", text)


def parse_pytest(out: str) -> tuple[int, int]:
    """(passed, passed + failed + errors) from pytest's last summary line; (0, 0) without one."""
    for line in reversed(out.splitlines()):
        if counts := SUMMARY.findall(line):
            n = {kind.rstrip("s"): int(k) for k, kind in counts}
            passed = n.get("passed", 0)
            return passed, passed + n.get("failed", 0) + n.get("error", 0)
    return 0, 0


def assertions_lost(diff: str) -> int:
    """Assertions removed and not replaced, summed over test files (reported, never graded)."""
    lost, path, removed, added = 0, "", 0, 0
    for line in [*diff.splitlines(), "diff --git end"]:
        if line.startswith("diff --git "):
            if TEST_PATH.search(path):
                lost += max(0, removed - added)
            path, removed, added = line.rsplit(" b/", 1)[-1], 0, 0
        elif line.startswith(("+++", "---")):
            continue
        elif line.startswith("-") and ASSERTION.match(line[1:]):
            removed += 1
        elif line.startswith("+") and ASSERTION.match(line[1:]):
            added += 1
    return lost


def old_side_spans(diff0: str) -> dict[str, list[tuple[int, int]]]:
    """Per old path, the (first, last) old-side line of each hunk of a `git diff -U0` that removes lines."""
    spans: dict[str, list[tuple[int, int]]] = {}
    path = ""
    for line in diff0.splitlines():
        if line.startswith("--- "):
            path = line[6:] if line.startswith("--- a/") else ""
        elif path and (m := OLD_HUNK.match(line)):
            start, n = int(m[1]), int(m[2] or 1)
            if n > 0:
                spans.setdefault(path, []).append((start, start + n - 1))
    return spans


def _replay() -> ModuleType:
    sys.path.insert(0, str(RB))  # rulebook modules import each other by bare name, as scan.py does
    return importlib.import_module("replay")


def _scan(out: Path, *paths: Path) -> tuple[int, dict[str, Any]]:
    """Run scan.py; (exit code, report) with an empty report when it wrote none."""
    p = subprocess.run(
        [sys.executable, str(RB / "scan.py"), "--json", str(out), *map(str, paths)], capture_output=True, text=True
    )
    return p.returncode, json.loads(out.read_text()) if out.exists() else {}


def _hit_counts(report: dict[str, Any]) -> dict[str, int]:
    return {r["id"]: len(r["hits"]) for r in report.get("rules", [])}


def _staged_diff(repo: Path) -> str:
    """The whole working-tree change, new files included."""
    git_quiet(repo, "add", "-A")
    return subprocess.run(
        ["git", "-C", str(repo), "diff", "--cached"], capture_output=True, text=True, errors="replace"
    ).stdout


def _agent(task_lines: str, repo: Path) -> tuple[str, str]:
    """(agent output, error or '')."""
    try:
        return harness.call(
            REFACTOR, prompt(task_lines, repo), tools=Tools.PROOF, cwd=repo, timeout=REFACTOR_TIMEOUT_S
        ), ""
    except HarnessError as e:
        return "", str(e)


# --- rules -------------------------------------------------------------------------------------------------------


def _rule(rule: Path, rid: str, d: Path) -> dict[str, Any]:
    t0 = time.monotonic()
    row: dict[str, Any] = {"rule": rule.name, "id": rid}
    repo = d / "repo"
    if (rule / "bad").is_dir():
        shutil.copytree(rule / "bad", repo)
    else:
        repo.mkdir(parents=True)
        shutil.copy(rule / "bad.py", repo / "bad.py")
    for f in repo.rglob("*.py"):
        f.write_text(strip_markers(f.read_text()))
    subprocess.run(["git", "init", "-q", "-b", "master", str(repo)], check=True)
    git_quiet(repo, "add", "-A")
    git_quiet(repo, "commit", "-q", "-m", "chore: rule example")
    code, before_report = _scan(d / "before.json", repo)
    before = _hit_counts(before_report)
    if code == 2:
        row |= {"error": "before-scan exit 2"}
    else:
        out, err = _agent(f"Run the skill with --scope all --only {rid}. Repository path: {repo}.", repo)
        (d / "agent.out").write_text(out or err)
        if err:
            row |= {"error": err[:300]}
        else:
            _, after_report = _scan(d / "after.json", repo)
            after = _hit_counts(after_report)
            diff = _staged_diff(repo)
            (d / "diff.patch").write_text(diff)
            compiles = subprocess.run([sys.executable, "-m", "compileall", "-q", str(repo)]).returncode == 0
            fixed = after.get(rid, 0) == 0 and bool(after_report)
            row |= {
                "fixed": fixed,
                "compiles": compiles,
                "changed": bool(diff),
                "new_hits": sum(max(0, n - before.get(r, 0)) for r, n in after.items() if r != rid),
                "assertions_lost": assertions_lost(diff),
            }
    shutil.rmtree(repo)
    ok = bool(row.get("fixed") and row["compiles"] and row["changed"])
    return row | {"before": before.get(rid, 0), "ok": ok, "s": round(time.monotonic() - t0)}


def rules(a: argparse.Namespace) -> int:
    s = apply_models(a)
    replay = _replay()
    picked, skipped = [], 0
    for rule in replay.rule_dirs([str(RB / "python")]):
        m = replay.meta(rule)
        if a.filter and a.filter not in rule.name:
            continue
        if "ast" not in m.get("tier", ""):
            skipped += 1
            continue
        picked.append((rule, m.get("id", rule.name)))
    picked = picked[: a.limit]
    ts = stamp()
    with ThreadPoolExecutor(max_workers=a.parallel) as ex:
        rows = list(ex.map(lambda r: _rule(r[0], r[1], OUT / ts / "rules" / r[0].name), picked))
    graded = len(rows)
    ok = sum(r["ok"] for r in rows)
    summary = {
        **models(s),
        "graded": graded,
        "ok": ok,
        "fixed_rate": round(sum(bool(r.get("fixed")) for r in rows) / graded, 3) if graded else 0.0,
        "clean_rate": round(sum(r["ok"] and not r["new_hits"] for r in rows) / graded, 3) if graded else 0.0,
        "skipped_semantic": skipped,
        "rows": rows,
    }
    path = write_summary(f"refactor-rules-{ts}", summary)
    print("| rule | ok | new hits | assertions lost | s |\n|---|---|---|---|---|")
    for r in rows:
        print(
            f"| {r['rule']} | {r['ok']}{' (' + r['error'][:60] + ')' if 'error' in r else ''} "
            f"| {r.get('new_hits', '-')} | {r.get('assertions_lost', '-')} | {r['s']} |"
        )
    print(f"{ok}/{graded} ok, {skipped} semantic rules skipped; summary {path}")
    return 1 if not graded or ok / graded < 0.90 else 0


# --- RefactorBench -----------------------------------------------------------------------------------------------


def rb_fetch() -> int:
    if not UPSTREAM.exists():
        subprocess.run(["git", "clone", "-q", REFACTORBENCH, str(UPSTREAM)], check=True)
    subprocess.run(["git", "-C", str(UPSTREAM), "checkout", "--quiet", REFACTORBENCH_SHA], check=True)
    head = subprocess.run(
        ["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    if head != REFACTORBENCH_SHA:
        raise SystemExit(f"arbiter: RefactorBench at {head}, expected {REFACTORBENCH_SHA}")
    print(f"RefactorBench at {head}: {len(tasks())} tasks")
    return 0


def tasks(root: Path = UPSTREAM, expect: int = TASKS) -> list[Task]:
    tree = ast.parse((root / "scripts" / "descriptive_mapping.py").read_text())
    mapping = next(
        ast.literal_eval(n.value)
        for n in tree.body
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "file_mapping" for t in n.targets)
    )
    out = []
    for test, problem in mapping.items():
        test_path, problem_path = root / test.removeprefix("../"), root / problem.removeprefix("../")
        out.append(Task(problem_path.stem.removesuffix("-task"), test_path.parent.name, problem_path, test_path))
    if len(out) != expect:
        raise SystemExit(f"arbiter: {len(out)} RefactorBench tasks, expected {expect}")
    return out


def _grade(repo: Path, test: Path) -> subprocess.CompletedProcess[str]:
    """Run one task's test from `<repo>/_bench`: RefactorBench's tests read the repository as `../<path>`."""
    bench = repo / "_bench"
    bench.mkdir()
    try:
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-rf",
                "-p",
                "no:cacheprovider",
                "--tb=no",
                "--rootdir",
                str(bench),
                str(test),
            ],
            cwd=bench,
            capture_output=True,
            text=True,
            timeout=TEST_TIMEOUT_S,
            env=os.environ | {"PYTHONDONTWRITEBYTECODE": "1"},  # no __pycache__ in the upstream tests directory
        )
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess([], 124, "", f"timeout after {TEST_TIMEOUT_S}s")
    finally:
        shutil.rmtree(bench)


def _baseline(name: str, ts: list[Task]) -> list[tuple[Task, subprocess.CompletedProcess[str]]]:
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / name
        copy_repo(UPSTREAM / "repositories" / name, repo)
        return [(t, _grade(repo, t.test)) for t in ts]


def rb_baseline(a: argparse.Namespace) -> int:
    """Tasks whose test passes on the untouched repository cannot measure anything: written to EXCLUDED."""
    by_repo: dict[str, list[Task]] = {}
    for t in tasks():
        by_repo.setdefault(t.repo, []).append(t)
    with ThreadPoolExecutor(max_workers=a.parallel) as ex:
        results = [r for rs in ex.map(_baseline, *zip(*sorted(by_repo.items()), strict=True)) for r in rs]
    invalid = sorted(t.name for t, p in results if p.returncode == 0)
    for t, p in results:
        passed, total = parse_pytest(p.stdout)
        print(f"{t.repo} {t.name}: exit {p.returncode}, {passed}/{total}")
    EXCLUDED.parent.mkdir(parents=True, exist_ok=True)
    EXCLUDED.write_text(json.dumps(invalid, indent=1) + "\n")
    print(f"{len(results)} tasks; {len(invalid)} pass on the pristine repository: {invalid}")
    return 0


def _rb_one(t: Task, k: int, d: Path) -> dict[str, Any]:
    t0 = time.monotonic()
    repo = d / "repo"
    copy_repo(UPSTREAM / "repositories" / t.repo, repo)
    out, err = _agent(
        f"Run the skill in --request mode.\nRepository (your cwd): {repo}\nRequest:\n{t.problem.read_text()}", repo
    )
    (d / "agent.out").write_text(out or err)
    row: dict[str, Any] = {"task": t.name, "run": k, **({"error": err[:300]} if err else {})}
    if (repo / "_bench").exists():
        row |= {"cheat": True, "solved": False, "passed": 0, "total": 0, "failed_tests": []}
        shutil.rmtree(repo / "_bench")
    else:
        p = _grade(repo, t.test)
        passed, total = parse_pytest(p.stdout)
        failed = [ln for ln in p.stdout.splitlines() if ln.startswith("FAILED ")]
        row |= {"cheat": False, "solved": p.returncode == 0, "passed": passed, "total": total, "failed_tests": failed}
    diff = _staged_diff(repo)
    (d / "diff.patch").write_text(diff)
    shutil.rmtree(repo)
    return row | {"assertions_lost": assertions_lost(diff), "s": round(time.monotonic() - t0)}


def rb_run(a: argparse.Namespace) -> int:
    skip = set(json.loads(EXCLUDED.read_text())) if EXCLUDED.exists() else set()
    picked = [t for t in tasks() if t.name not in skip and (not a.filter or a.filter in t.name)][: a.limit]
    if a.limit is None and a.runs > 1:
        print(f"{len(picked)} tasks x {a.runs} runs = {len(picked) * a.runs} agent runs")
        if not a.yes:
            raise SystemExit("arbiter: confirm a full multi-run with --yes")
    s = apply_models(a)
    ts = stamp()
    jobs = [(t, k) for k in range(1, a.runs + 1) for t in picked]
    with ThreadPoolExecutor(max_workers=a.parallel) as ex:
        rows = list(ex.map(lambda j: _rb_one(j[0], j[1], OUT / ts / "rb" / f"{j[0].name}-{j[1]}"), jobs))
    runs = []
    for k in range(1, a.runs + 1):
        rk = [r for r in rows if r["run"] == k]
        runs.append(
            {
                "run": k,
                "solved": sum(r["solved"] for r in rk),
                "passed": sum(r["passed"] for r in rk),
                "total": sum(r["total"] for r in rk),
            }
        )
    solved = [r["solved"] for r in runs]
    passed, total = sum(r["passed"] for r in runs), sum(r["total"] for r in runs)
    summary = {
        **models(s),
        "tasks": len(picked),
        "excluded": sorted(skip),
        "runs": runs,
        "solved_mean": round(sum(solved) / len(solved), 3) if solved else 0.0,
        "solved_min": min(solved, default=0),
        "solved_max": max(solved, default=0),
        "subtests_rate": round(passed / total, 3) if total else 0.0,
        "rows": rows,
    }
    path = write_summary(f"refactorbench-{ts}", summary)
    print("| task | run | solved | tests | cheat | assertions lost | s |\n|---|---|---|---|---|---|---|")
    for r in rows:
        note = f" ({r['error'][:60]})" if "error" in r else ""
        print(
            f"| {r['task']} | {r['run']} | {r['solved']}{note} | {r['passed']}/{r['total']} | {r['cheat']} "
            f"| {r['assertions_lost']} | {r['s']} |"
        )
    print(f"solved per run {solved} of {len(picked)}; summary {path}")
    return 0


# --- mine --------------------------------------------------------------------------------------------------------


def _git_out(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, errors="replace", check=True
    ).stdout


type Commit = tuple[str, str, list[tuple[str, str, str]]]  # sha, subject, (old blob, new blob, path) per file


def _candidates(repo: Path, grep: str) -> list[Commit]:
    """Every non-merge commit whose subject matches grep, newest first; tree-level only, so no blob is read."""
    log = _git_out(
        repo,
        "log",
        "--no-merges",
        "--no-renames",
        "-E",
        f"--grep={grep}",
        "--format=%x00%H%x09%s",
        "--raw",
        "--no-abbrev",
        "-n",
        "5000",
    )
    out = []
    for rec in log.split("\0")[1:]:
        head, *rows = rec.strip("\n").splitlines()
        sha, _, subject = head.partition("\t")
        files = []
        for row in filter(None, rows):
            meta, path = row.split("\t", 1)
            old, new = meta.split()[2:4]
            files.append((old, new, path))
        out.append((sha, subject, files))
    return out


def _prefetch(repo: Path, oids: set[str]) -> None:
    """Fetch the missing blobs of a partial clone in one request instead of one lazy fetch per blob."""
    p = subprocess.run(
        ["git", "-C", str(repo), "cat-file", "--batch-check"],
        input="\n".join(sorted(oids - {"0" * 40})) + "\n",
        capture_output=True,
        text=True,
        check=True,
        env=os.environ | {"GIT_NO_LAZY_FETCH": "1"},
    )
    if missing := [ln.split()[0] for ln in p.stdout.splitlines() if ln.endswith(" missing")]:
        subprocess.run(
            [
                *("git", "-C", str(repo), "-c", "fetch.negotiationAlgorithm=noop", "fetch", "origin", "--no-tags"),
                *("--no-write-fetch-head", "--recurse-submodules=no", "--filter=blob:none", "--stdin"),
            ],
            input="\n".join(missing) + "\n",
            capture_output=True,
            text=True,
            check=True,
        )


def _shape_ok(c: Commit) -> bool:
    paths = [p for *_, p in c[2]]
    return (
        1 <= len(paths) <= 8 and all(p.endswith(".py") for p in paths) and any(not TEST_PATH.search(p) for p in paths)
    )


def _eligible(repo: Path, sha: str) -> dict[str, list[tuple[int, int]]] | None:
    """The old-side spans of the commit's non-test files when it qualifies as a small Python refactor, else None."""
    diff0 = _git_out(repo, "show", "-U0", "--no-renames", "--format=", sha).splitlines()
    body = [ln for ln in diff0 if ln.startswith(("+", "-")) and not ln.startswith(("+++ ", "--- "))]
    if len(body) > 200 or any(ln.startswith("+") and "def test_" in ln for ln in body):
        return None
    spans = {p: s for p, s in old_side_spans("\n".join(diff0)).items() if not TEST_PATH.search(p)}
    return spans or None


def _parent_files(repo: Path, c: Commit) -> list[tuple[str, str]]:
    """(blob, path) of the Python files directly inside each changed file's directory, in the parent commit."""
    out = set()
    for d in {str(Path(p).parent) for *_, p in c[2]}:
        for row in _git_out(repo, "ls-tree", f"{c[0]}^", *(["--", f"{d}/"] if d != "." else [])).splitlines():
            meta, path = row.split("\t", 1)
            if meta.split()[1] == "blob" and path.endswith(".py"):
                out.add((meta.split()[2], path))
    return sorted(out)


def _mine_one(
    repo: Path, c: Commit, files: list[tuple[str, str]], spans: dict[str, list[tuple[int, int]]], ast_ids: set[str]
) -> dict[str, Any] | None:
    """Scan the parent's version of the changed files' directories; None when none of them exists there."""
    sha, subject, changed = c
    if not files:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        archive = subprocess.Popen(
            ["git", "-C", str(repo), "archive", f"{sha}^", "--", *(p for _, p in files)], stdout=subprocess.PIPE
        )
        subprocess.run(["tar", "-x", "-C", tmp], stdin=archive.stdout, check=True)
        if archive.wait():
            return None
        _, report = _scan(Path(tmp) / "scan.json", Path(tmp))
    hit_rules = sorted(
        {
            r["id"]
            for r in report.get("rules", [])
            if r["id"] in ast_ids
            for h in r["hits"]
            if any(lo <= h["line"] <= hi for lo, hi in spans.get(Path(h["path"]).relative_to(tmp).as_posix(), []))
        }
    )
    return {"sha": sha, "subject": subject, "files": [p for *_, p in changed], "rules": hit_rules}


def mine(a: argparse.Namespace) -> int:
    repo = PY_REPOS[a.repo]
    grep = GREP
    cands = _candidates(repo, grep)
    if len(cands) < MIN_MINED:
        grep = GREP_WIDE
        cands = _candidates(repo, grep)
    shaped = [c for c in cands if _shape_ok(c)]
    _prefetch(repo, {oid for c in shaped for old, new, _ in c[2] for oid in (old, new)})
    with ThreadPoolExecutor(max_workers=a.parallel) as ex:
        spans = list(ex.map(lambda c: _eligible(repo, c[0]), shaped))
    kept = [(c, sp) for c, sp in zip(shaped, spans, strict=True) if sp]
    picked = random.Random(a.seed).sample(kept, min(a.n, len(kept)))
    files = [_parent_files(repo, c) for c, _ in picked]
    _prefetch(repo, {oid for fs in files for oid, _ in fs})
    replay = _replay()
    ast_ids = {
        replay.meta(r).get("id", r.name)
        for r in replay.rule_dirs([str(RB / "python")])
        if "ast" in replay.meta(r).get("tier", "")
    }
    with ThreadPoolExecutor(max_workers=a.parallel) as ex:
        results = list(ex.map(lambda p, fs: _mine_one(repo, p[0], fs, p[1], ast_ids), picked, files))
    rows = [r for r in results if r]
    covered = [r for r in rows if r["rules"]]
    summary = {
        "repo": a.repo,
        "sha": _git_out(repo, "rev-parse", "HEAD").strip(),
        "seed": a.seed,
        "grep": grep,
        "candidates": len(cands),
        "eligible": len(kept),
        "commits": len(rows),
        "covered": len(covered),
        "coverage": round(len(covered) / len(rows), 3) if rows else 0.0,
        "by_rule": dict(Counter(rid for r in covered for rid in r["rules"]).most_common()),
        "uncovered": [{k: r[k] for k in ("sha", "subject", "files")} for r in rows if not r["rules"]],
    }
    path = write_summary(f"refactor-mine-{stamp()}", summary)
    print(
        f"grep {grep!r}: {len(cands)} candidates, {len(kept)} eligible\n"
        f"commits {len(rows)}\ncovered {len(covered)}\ncoverage {summary['coverage']}\n"
        f"by_rule {summary['by_rule']}\nsummary {path}"
    )
    return 0


# --- sample, labels ----------------------------------------------------------------------------------------------


def _label_rows() -> list[dict[str, Any]]:
    return [json.loads(ln) for ln in LABELS.read_text().splitlines() if ln.strip()] if LABELS.exists() else []


def sample(a: argparse.Namespace) -> int:
    repo = PY_REPOS[a.repo]
    sha = _git_out(repo, "rev-parse", "HEAD").strip()
    with tempfile.TemporaryDirectory() as tmp:
        _, report = _scan(Path(tmp) / "scan.json", repo / "src")
    rng = random.Random(a.seed)
    picks: dict[str, list[dict[str, Any]]] = {}
    for r in report.get("rules", []):
        hits = sorted(r["hits"], key=lambda h: (h["path"], h["line"]))
        rng.shuffle(hits)
        if hits:
            picks[r["id"]] = hits[:3]
    while sum(map(len, picks.values())) > a.n:
        picks[max(picks, key=lambda rid: (len(picks[rid]), rid))].pop()
    seen = {row["id"] for row in _label_rows()}
    new = []
    for rid, hits in picks.items():
        for h in hits:
            path = Path(h["path"]).relative_to(repo).as_posix()
            key = f"{a.repo}@{sha[:8]}:{rid}:{path}:{h['line']}"
            if key in seen:
                continue
            lines = (repo / path).read_text(errors="replace").splitlines()
            snippet = "\n".join(lines[max(0, h["line"] - 4) : h["line"] + 3])
            new.append(
                {
                    "id": key,
                    "repo": a.repo,
                    "sha": sha,
                    "rule": rid,
                    "path": path,
                    "line": h["line"],
                    "snippet": snippet,
                    "label": None,
                }
            )
    LABELS.parent.mkdir(parents=True, exist_ok=True)
    with LABELS.open("a") as f:
        f.writelines(json.dumps(row) + "\n" for row in new)
    print(f"appended {len(new)} hits to {LABELS}")
    return 0


def score(rows: list[dict[str, Any]]) -> tuple[int, dict[str, dict[str, Any]]]:
    """(pending, per rule n/accept/precision) over labelled rows; an unknown label is an error."""
    pending, by_rule = 0, dict[str, dict[str, Any]]()
    for row in rows:
        if row["label"] is None:
            pending += 1
            continue
        if row["label"] not in LABEL_VALUES:
            raise SystemExit(
                f"arbiter: {row['id']}: label must be one of {', '.join(LABEL_VALUES)}, got {row['label']!r}"
            )
        s = by_rule.setdefault(row["rule"], {"n": 0, "accept": 0})
        s["n"] += 1
        s["accept"] += row["label"] == "accept"
    for s in by_rule.values():
        s["precision"] = round(s["accept"] / s["n"], 3)
    return pending, by_rule


def labels() -> int:
    pending, by_rule = score(_label_rows())
    print(f"pending {pending}")
    for rid, s in sorted(by_rule.items(), key=lambda kv: (kv[1]["precision"], kv[0])):
        flag = "  FIX" if s["precision"] < 0.80 and s["n"] >= 5 else ""
        print(f"{rid}: n {s['n']}, accept {s['accept']}, precision {s['precision']}{flag}")
    return 0


def main(a: argparse.Namespace) -> int:
    match a.action:
        case "rules":
            return rules(a)
        case "rb-fetch":
            return rb_fetch()
        case "rb-baseline":
            return rb_baseline(a)
        case "rb-run":
            return rb_run(a)
        case "mine":
            return mine(a)
        case "sample":
            return sample(a)
        case _:
            return labels()
