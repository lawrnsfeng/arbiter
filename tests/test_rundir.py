import subprocess
from pathlib import Path

import pytest

from arbiter.rundir import RunDir


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "myrepo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    who = ["-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "-C", str(repo), *who, "commit", "-q", "--allow-empty", "-m", "x"], check=True)
    return repo


def test_the_default_run_dir_is_under_the_state_home_not_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    state = tmp_path / "state"
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    run = RunDir.default_for(_repo(tmp_path))
    assert run.path.parent == state / "arbiter" / "runs"
    assert run.path.name.startswith("myrepo-")


def test_without_a_state_home_the_run_dir_is_under_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    run = RunDir.default_for(_repo(tmp_path))
    assert run.path.parent == tmp_path / "home" / ".local/state/arbiter/runs"
