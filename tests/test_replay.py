import argparse
import json
from pathlib import Path
from typing import Any

import pytest

from arbiter import HOME, harness
from arbiter.eval import common, seeded

FIXTURES = HOME / "tests" / "fixtures" / "replay"


def _without_timing(row: dict[str, Any]) -> dict[str, Any]:
    row = {k: v for k, v in row.items() if k != "wall_s"}
    row["state"] = {k: v for k, v in row.get("state", {}).items() if k != "seconds"}
    return row


@pytest.mark.parametrize("fixture", sorted(p.name for p in FIXTURES.iterdir() if p.is_dir()))
def test_replay_reproduces_recorded_score(fixture: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A recorded case replays offline, at other paths than it was recorded at, to the same score row."""
    rec = FIXTURES / fixture
    expected = json.loads((rec / "expected_score.json").read_text())
    lang, slug = expected["case"].split("-", 1)
    case = seeded.CORPUS / lang / slug
    monkeypatch.setattr(seeded, "REPOS", tmp_path / "repos")
    monkeypatch.setattr(seeded, "RESULTS", tmp_path)
    monkeypatch.setattr(common, "RESULTS", tmp_path)
    monkeypatch.setenv("ARBITER_REPLAY_DIR", str(rec))
    monkeypatch.delenv("ARBITER_RECORD_DIR", raising=False)
    seeded.build([case])
    a = argparse.Namespace(effort="standard", parallel=1, harness="replay")
    summary = seeded.run([case], a)
    assert _without_timing(summary["rows"][0]) == expected


def test_replay_miss_fails_and_never_calls_a_model(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARBITER_HARNESS", "replay")
    monkeypatch.setenv("ARBITER_REPLAY_DIR", str(tmp_path))
    monkeypatch.setattr(harness, "_run", lambda *a: pytest.fail("model called"))
    with pytest.raises(harness.HarnessError, match="replay miss A1a "):
        harness.call("A1a", "prompt", cwd=tmp_path)


def test_record_then_replay_from_another_run_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The key drops the run's own paths: a prompt naming run 1's worktree replays in run 2's."""
    rec, run1, run2 = tmp_path / "rec", tmp_path / "r1" / "wt", tmp_path / "r2" / "wt"
    monkeypatch.setenv("ARBITER_HARNESS", "fake")
    monkeypatch.setenv("ARBITER_FAKE_DIR", str(tmp_path / "fake"))
    monkeypatch.setenv("ARBITER_RECORD_DIR", str(rec))
    recorded = harness.call("A1a", f"read {run1}/a.py and {run1.parent}/plan.json", cwd=run1)
    assert json.loads(next(rec.iterdir()).read_text()) == {"role": "A1a", "reply": recorded}
    monkeypatch.setenv("ARBITER_HARNESS", "replay")
    monkeypatch.setenv("ARBITER_REPLAY_DIR", str(rec))
    monkeypatch.delenv("ARBITER_RECORD_DIR")
    assert harness.call("A1a", f"read {run2}/a.py and {run2.parent}/plan.json", cwd=run2) == recorded
    with pytest.raises(harness.HarnessError):
        harness.call("V", f"read {run2}/a.py and {run2.parent}/plan.json", cwd=run2)  # the role is in the key
