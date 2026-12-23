import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest

from arbiter import HOME, harness
from arbiter.eval import common, seeded

FIXTURES = HOME / "tests" / "fixtures" / "replay"


def replay_root(fixture: str) -> Path:
    """The fixed, emptied directory a fixture is recorded and replayed under."""
    root = Path(tempfile.gettempdir()) / "arbiter-replay" / fixture
    shutil.rmtree(root, ignore_errors=True)
    return root


def _without_timing(row: dict[str, Any]) -> dict[str, Any]:
    row = {k: v for k, v in row.items() if k != "wall_s"}
    row["state"] = {k: v for k, v in row.get("state", {}).items() if k != "seconds"}
    return row


@pytest.mark.skipif(
    os.environ.get("GITHUB_ACTIONS") == "true",
    reason="shortcut: GitHub's runner keeps setup-uv's Python under $HOME, which the sandbox hides, so the state "
    "step cannot run the case's tests (incomplete); runs locally in make check. Upgrade: bind the interpreter in.",
)
@pytest.mark.parametrize("fixture", sorted(p.name for p in FIXTURES.iterdir() if p.is_dir()))
def test_replay_reproduces_recorded_score(fixture: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """A recorded case replays offline to the same score row. It runs under the root it was recorded under
    (`replay_root`): agent inputs carry output tails cut to a length, and a longer path shifts the cut."""
    rec = FIXTURES / fixture
    expected = json.loads((rec / "expected_score.json").read_text())
    lang, slug = expected["case"].split("-", 1)
    case = seeded.CORPUS / lang / slug
    root = replay_root(fixture)
    monkeypatch.setattr(seeded, "REPOS", root / "repos")
    monkeypatch.setattr(seeded, "RESULTS", root)
    monkeypatch.setattr(common, "RESULTS", root)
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


def test_reply_key_ignores_brief_text_but_not_inputs(tmp_path: Path) -> None:
    """`arbiter evolve` edits briefs; recorded replies must still replay, while a different case must miss."""
    from arbiter import agents

    prompt, b = agents.build_prompt("A1a", ["python"], {"diff": "+x = 1"})
    edited = prompt.replace(b.body, b.body + "\n\nOne more rule.")
    other_case, _ = agents.build_prompt("A1a", ["python"], {"diff": "+x = 2"})
    assert edited != prompt
    assert harness.reply_key("A1a", edited, tmp_path) == harness.reply_key("A1a", prompt, tmp_path)
    assert harness.reply_key("A1a", other_case, tmp_path) != harness.reply_key("A1a", prompt, tmp_path)
    retry = f"{prompt}{harness.RETRY_NOTE} bad. Reply with only the JSON."
    assert harness.reply_key("A1a", retry, tmp_path) != harness.reply_key("A1a", prompt, tmp_path)


def record(fixture: str, harness_name: str, case: str = "python/01-pagination-off-by-one") -> dict[str, Any]:
    """Re-record a fixture after a prompt-input or pipeline change (`replay.md` §3), under the test's environment:
    `ARBITER_PRESET=none ARBITER_UNSLOP=0 uv run python tests/test_replay.py <fixture> <omp|claude|fake>`."""
    out = FIXTURES / fixture
    for f in out.glob("*.json"):
        f.unlink()
    root = replay_root(fixture)
    for mod, name, value in ((seeded, "REPOS", root / "repos"), (seeded, "RESULTS", root), (common, "RESULTS", root)):
        setattr(mod, name, value)  # as the test's monkeypatch does
    os.environ["ARBITER_RECORD_DIR"] = str(out)
    seeded.build([seeded.CORPUS / case])
    summary = seeded.run(
        [seeded.CORPUS / case], argparse.Namespace(effort="standard", parallel=1, harness=harness_name)
    )
    row = _without_timing(summary["rows"][0])
    (out / "expected_score.json").write_text(json.dumps(row, indent=2) + "\n")
    return row


if __name__ == "__main__":
    print(json.dumps(record(sys.argv[1], sys.argv[2])))
