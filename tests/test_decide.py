import json
from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest

from arbiter import ArbiterExit, harness
from arbiter import findings as F
from arbiter import pipeline as P
from arbiter.harness import Tools
from arbiter.model import Axis, Finding, Group, Hunk, Placement, Severity
from arbiter.plan import Plan
from arbiter.rundir import RunDir

HUNK: Hunk = {"old_start": 1, "old_count": 0, "new_start": 1, "new_count": 20, "added": [], "removed": []}
# a partial plan: decide reads only these keys
PLAN = cast(
    Plan,
    {
        "repo": "/tmp/x",
        "base": "a" * 40,
        "head": "b" * 40,
        "effort": "standard",
        "files": [{"path": "a.py", "excluded": None, "hunks": [HUNK]}],
    },
)


def _f(fid: str, severity: str, placement: str) -> Finding:
    return {
        "id": fid,
        "axis": Axis.LOGIC,
        "group": Group.FUNCTIONAL,
        "severity": Severity(severity),
        "file": "a.py",
        "line": 3,
        "claim": f"claim {fid}",
        "placement": Placement(placement),
    }


@pytest.fixture
def decide_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[RunDir, Path]]:
    fake = tmp_path / "fake"
    fake.mkdir()
    monkeypatch.setenv("ARBITER_HARNESS", "fake")
    monkeypatch.setenv("ARBITER_FAKE_DIR", str(fake))
    for k in ("ARBITER_DECIDE_MODEL", "ARBITER_DECIDE_MAX_USD"):
        monkeypatch.delenv(k, raising=False)
    harness._resolve.cache_clear()
    run = tmp_path / "run"
    run.mkdir()
    yield RunDir(run), fake
    harness._resolve.cache_clear()


def test_decide_runs_once_per_run(decide_run: tuple[RunDir, Path]) -> None:
    run, _ = decide_run
    allf = [_f("f001", "should-fix", "main")]
    P.decide(run, PLAN, {}, allf)
    assert run.load("coverage.json")["decide"]["called"] is True
    again = P.decide(run, PLAN, {}, allf)
    assert again is allf
    assert "decide: already called for this RUN; not called again" in run.load("coverage.json")["notes"]


def test_decide_effects_never_touch_blocks(decide_run: tuple[RunDir, Path]) -> None:
    run, fake = decide_run
    reply = {
        "summary": "s",
        "next_action": "n",
        "links": {"f002": "R1"},
        "dismiss": [{"id": "f001", "reason": "doubt"}, {"id": "f002", "reason": "noise"}],
        "challenge": [{"id": "f001", "reason": "maybe wrong"}],
        "missed": [{"file": "a.py", "line": 5, "axis": "edge", "claim": "empty input", "addresses": "R1"}],
    }
    (fake / "decide.json").write_text(json.dumps(reply))
    must = _f("f001", "block", "main")
    should = _f("f002", "should-fix", "main")
    allf = P.decide(run, PLAN, {}, [must, should])
    assert must["placement"] == "main" and must["challenge"] == "maybe wrong"
    assert should["placement"] == "dropped" and should["addresses"] == "R1"
    missed = allf[-1]
    assert (missed["source"], missed["placement"], missed["severity"]) == ("decide", "suspected", "should-fix")
    assert F.verdict(allf) == "block"
    assert F.verdict([should, missed]) == "pass"


def test_decide_never_dismisses_backed_evolvability(decide_run: tuple[RunDir, Path]) -> None:
    run, fake = decide_run
    reply = {
        "summary": "s",
        "next_action": "n",
        "links": {},
        "dismiss": [{"id": i, "reason": "noise"} for i in ("f001", "f002", "f003")],
        "challenge": [],
        "missed": [],
    }
    (fake / "decide.json").write_text(json.dumps(reply))
    backed = _f("f001", "should-fix", "main") | {
        "axis": Axis.MAINTAINABILITY,
        "group": Group.EVOLVABILITY,
        "rule": "P8",
        "precedent": "a.py:9",
    }
    lint = _f("f002", "nit", "main") | {"axis": Axis.MAINTAINABILITY, "group": Group.EVOLVABILITY, "rule": "E501"}
    functional = _f("f003", "should-fix", "main")
    P.decide(run, PLAN, {}, [backed, lint, functional])
    assert [f["placement"] for f in (backed, lint, functional)] == ["main", "dropped", "dropped"]
    assert run.load("coverage.json")["decide"]["refused"] == 1


@pytest.mark.parametrize("model", ["anthropic/claude-fable-5", "anthropic/claude-sonnet-5-5"])
def test_decide_model_only_opus(monkeypatch: pytest.MonkeyPatch, model: str) -> None:
    monkeypatch.setenv("ARBITER_DECIDE_MODEL", model)
    with pytest.raises(ArbiterExit) as e:
        harness.decide_model()
    assert e.value.code == 2


@pytest.fixture
def omp(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(harness, "omp_roles", dict)
    harness._resolve.cache_clear()
    for k in ("ARBITER_HARNESS", "ARBITER_MODEL", "ARBITER_VERIFY_MODEL", "ARBITER_DECIDE_MODEL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.delenv("ARBITER_DECIDE_MAX_USD", raising=False)
    yield
    harness._resolve.cache_clear()


def test_decide_argv_is_capped_toolless_and_advisor_off(omp: None) -> None:
    cmd = harness.argv("decide", Tools.NONE)
    assert cmd[cmd.index("--max-cost") + 1] == "1.00"
    assert "--no-tools" in cmd
    assert cmd[cmd.index("--config") + 1].endswith("omp-overlay.yml")


def test_mine_locate_argv_is_capped_at_the_fix_cap_without_opus(omp: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARBITER_MINE_FIX_MAX_USD", "0.75")
    cmd = harness.argv(harness.MINE_LOCATE, Tools.NONE)
    assert cmd[cmd.index("--max-cost") + 1] == "0.75"
    assert "--no-tools" in cmd and not any("opus" in x for x in cmd)


def test_finder_argv_has_overlay_and_no_opus(omp: None) -> None:
    cmd = harness.argv("finder", Tools.FINDER)
    assert "--config" in cmd
    assert not any("opus" in x for x in cmd)
