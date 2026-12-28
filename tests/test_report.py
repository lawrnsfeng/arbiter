import json
from pathlib import Path
from typing import Unpack, cast

from pytest import MonkeyPatch

from arbiter import findings as F
from arbiter import report
from arbiter.agents import axis_owners
from arbiter.model import Axis, Finding, Group, Placement, Proof, ProofResult, Rung, Severity
from arbiter.plan import Plan


def _f(fid: str, severity: str, placement: str, /, **kw: Unpack[Finding]) -> Finding:
    base: Finding = {
        "id": fid,
        "axis": Axis.LOGIC,
        "group": Group.FUNCTIONAL,
        "severity": Severity(severity),
        "file": "a.py",
        "line": 3,
        "claim": f"claim {fid}",
        "placement": Placement(placement),
    }
    return base | kw


def test_report_tiers_requirements_and_patches(tmp_path: Path) -> None:
    # a partial plan: report reads only these keys
    plan = cast(Plan, {"repo": str(tmp_path), "base": "a" * 40, "head": "b" * 40, "effort": "standard"})
    reqs = [
        {"id": "R1", "text": "pages hold size items", "source": "none"},
        {"id": "R2", "text": "x", "source": "none"},
        {"id": "D1", "text": "back off exponentially", "source": "specs/1.md:4 D1"},
    ]
    docs = [{"path": "specs/1.md", "kind": "binding", "mentions": 0}, {"path": "docs/designs/c.md", "kind": "design"}]
    (tmp_path / "intent.json").write_text(json.dumps({"claims": [], "requirements": reqs, "design_docs": docs}))
    proof: Proof = {
        "rung": Rung.E4,
        "result": ProofResult.CONFIRMED,
        "before": {"exec_id": "x01", "cmd": "pytest", "exit_code": 1},
    }
    patch: dict[str, object] = {"title": "minimal", "start_line": 5, "end_line": 5, "code": "x = 1"}
    allf = [
        _f("f001", "block", "main", proof=proof, addresses="R1"),
        _f("f002", "should-fix", "main", line=5, patches=[patch, patch | {"title": "cleaner"}]),
        _f("f003", "should-fix", "suspected", line=9),
        *(_f(f"n{i:02d}", "nit", "main", axis=Axis.IDIOM, line=20 + i, rule="E501") for i in range(12)),
    ]
    report.write(tmp_path, plan, allf, "block")
    md = (tmp_path / "report.md").read_text()
    assert "🔴 BLOCK: 1 must fix · 1 should · 1 verify · 12 optional" in md
    assert "| R1 | pages hold size items (none) | ⚠ #1 |" in md
    assert "| R2 | x (none) | ✓ no finding |" in md
    assert "| D1 | back off exponentially (specs/1.md:4 D1) | ✓ no finding |" in md
    assert "Design documents checked: `specs/1.md` (binding), `docs/designs/c.md` (design)" in md
    assert md.count("```suggestion") == 2
    assert "+2 more" in md
    out = json.loads((tmp_path / "report.json").read_text())
    assert out["refactor"]["needed"] is False  # idiom nits alone do not call the refactorer
    assert "## Refactor needed" not in md
    assert {(f["id"], f["tier"], f["sarif_level"]) for f in out["findings"][:3]} == {
        ("f001", "must-fix", "error"),
        ("f002", "should-fix", "warning"),
        ("f003", "verify", "warning"),
    }


def test_report_hands_clean_code_findings_to_refactorer(tmp_path: Path) -> None:
    plan = cast(Plan, {"repo": str(tmp_path), "base": "c" * 40, "head": "d" * 40, "effort": "standard"})
    allf = [
        _f("f001", "should-fix", "main"),
        _f("f002", "should-fix", "main", axis=Axis.DESIGN, group=Group.EVOLVABILITY, line=7),
        _f("f003", "should-fix", "suspected", axis=Axis.MAINTAINABILITY, group=Group.EVOLVABILITY, file="ui.ts"),
    ]
    report.write(tmp_path, plan, allf, "pass")
    md = (tmp_path / "report.md").read_text()
    assert "1 clean-code finding(s) (#2): hand off to the refactorer" in md
    assert f"--scope branch --base {'c' * 12}" in md
    out = json.loads((tmp_path / "report.json").read_text())
    assert out["refactor"] == {"needed": True, "findings": ["f002"], "scope": "branch", "base": "c" * 40}


def test_dismissed_repeat_is_suppressed_listed_and_never_blocks(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    from arbiter import feedback, pipeline
    from arbiter.rundir import RunDir

    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    repo = tmp_path / "repo"
    repo.mkdir()
    store = feedback.path(feedback.repo_key(repo))
    store.parent.mkdir(parents=True)
    dismissed = {
        "v": 1, "at": "2026-12-01T00:00:00+00:00", "repo": "repo", "run": "r1", "commit": "c", "base": "b",
        "id": "f009", "verdict": "dismissed", "reason": "retries are bounded upstream", "agent": "A2",
        "agents": ["A2"], "axis": "logic", "axes": ["logic"], "severity": "block", "file": "a.py", "line": 40,
        "end_line": 40, "claim": "the retry loop never stops when the server keeps failing", "fix": "", "rule": "",
        "tool": False, "code": "    for attempt in itertools.count():",
    }  # fmt: skip
    store.write_text(json.dumps(dismissed) + "\n")
    proof: Proof = {
        "rung": Rung.E4,
        "result": ProofResult.CONFIRMED,
        "before": {"exec_id": "x", "cmd": "t", "exit_code": 1},
    }
    repeat = "the retry loop never stops when the server keeps failing forever"
    allf = [
        _f("f001", "block", "main", line=42, claim=repeat, quote="for attempt in itertools.count():"),
        _f("f002", "block", "main", line=44, claim=repeat, proof=proof),
        _f("f003", "should-fix", "main", file="b.py", claim=repeat),
    ]
    plan = cast(Plan, {"repo": str(repo), "base": "a" * 40, "head": "b" * 40, "effort": "standard", "files": []})
    run = RunDir(tmp_path / "run")
    run.path.mkdir()
    pipeline.feedback_gate(run, plan, allf)
    assert [f["placement"] for f in allf] == [Placement.SUPPRESSED, Placement.MAIN, Placement.MAIN]
    assert F.verdict(allf[:1] + allf[2:]) == "pass"  # the suppressed block no longer blocks
    report.write(run.path, plan, allf, F.verdict(allf))
    md = (run / "report.md").read_text()
    assert "## Suppressed by your past dismissals (1)" in md
    assert "dismissed in r1 f009: retries are bounded upstream" in md
    out = json.loads((run / "report.json").read_text())
    assert [f["id"] for f in out["suppressed"]] == ["f001"]
    assert "f001" not in {f["id"] for f in out["findings"]}


def _dismissal(tmp_path: Path, monkeypatch: MonkeyPatch, row: object) -> Path:
    from arbiter import feedback

    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    repo = tmp_path / "repo"
    repo.mkdir()
    store = feedback.path(feedback.repo_key(repo))
    store.parent.mkdir(parents=True)
    store.write_text(json.dumps(row) + "\n")
    return repo


def test_gate_stage_rerun_keeps_suppressions(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    from arbiter import cli, pipeline

    claim = "the retry loop never stops when the server keeps failing"
    repo = _dismissal(tmp_path, monkeypatch, {
        "v": 1, "at": "2026-12-01T00:00:00+00:00", "repo": "repo", "run": "r1", "commit": "c", "base": "b",
        "id": "f009", "verdict": "dismissed", "reason": "bounded upstream", "agent": "A2", "agents": ["A2"],
        "axis": "logic", "axes": ["logic"], "severity": "should-fix", "file": "a.py", "line": 3, "end_line": 3,
        "claim": claim, "fix": "", "rule": "", "tool": False, "code": "",
    })  # fmt: skip
    run = tmp_path / "run"
    run.mkdir()
    plan = {"repo": str(repo), "base": "a" * 40, "head": "b" * 40, "effort": "standard", "files": []}
    (run / "plan.json").write_text(json.dumps(plan))
    f = _f("f001", "should-fix", "main", claim=claim + " again")
    monkeypatch.setattr(pipeline, "final_gate", lambda *_: [f])
    assert cli.main(["gate", str(run)]) == 0
    assert cli.main(["report", str(run)]) == 0
    assert "## Suppressed by your past dismissals (1)" in (run / "report.md").read_text()


def test_unreadable_store_is_a_coverage_note_and_suppresses_nothing(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    from arbiter import pipeline
    from arbiter.rundir import RunDir

    repo = _dismissal(tmp_path, monkeypatch, {"verdict": "dismissed"})  # hand-edited: no run, id or file
    run = RunDir(tmp_path / "run")
    run.path.mkdir()
    allf = [_f("f001", "block", "main")]
    pipeline.feedback_gate(run, cast(Plan, {"repo": str(repo)}), allf)
    assert allf[0]["placement"] == Placement.MAIN
    assert "error" in run.load("coverage.json")["feedback"]


def test_rule_scan_failure_is_a_coverage_note_not_a_failed_review(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    from arbiter import ArbiterExit, pipeline, rules
    from arbiter.rundir import RunDir

    def boom(*_: object) -> None:
        raise ArbiterExit(2, "arbiter: ast-grep missing")

    monkeypatch.setattr(rules, "scan_diff", boom)
    run = RunDir(tmp_path)
    plan = cast(Plan, {"repo": str(tmp_path), "base": "a", "head": "b", "files": []})
    pipeline.rule_scan(run, plan)
    assert run.load("coverage.json")["rules"] == {"error": "arbiter: ast-grep missing"}
    assert not (tmp_path / "rules.json").exists()


def test_validate_candidate_drops_bad_extras() -> None:
    c = {
        "axis": "logic",
        "severity": "should-fix",
        "file": "a.py",
        "line": 3,
        "claim": "c",
        "trigger": "t",
        "evidence_lines": ["a.py:3"],
        "proof_plan": {"rung": "E4", "idea": "i"},
        "addresses": "requirement 1",
        "patches": [{"title": "t", "start_line": 3, "end_line": 3, "code": "\n".join(["x"] * 12)}],
    }
    out = F.validate_candidate(c)
    assert "addresses" not in out
    assert "patches" not in out


def test_axis_owners_reads_briefs() -> None:
    assert "A3" in axis_owners()[Axis.SECURITY]
