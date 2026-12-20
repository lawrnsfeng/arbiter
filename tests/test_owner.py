from pathlib import Path

import pytest

from arbiter import ArbiterExit, owner


@pytest.fixture(autouse=True)
def state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))


def _lean(capsys: pytest.CaptureFixture[str], axis: str = "depth") -> str:
    capsys.readouterr()
    assert owner.main(["lean", axis]) == 0
    return capsys.readouterr().out.strip()


def _overrides(n: int) -> None:
    for _ in range(n):
        owner.main(["record", "--plan", "p", "--question", "q", "--axis", "depth", "--recommended", "richer",
                    "--picked", "simpler"])  # fmt: skip


def test_seed_sets_the_lean(capsys: pytest.CaptureFixture[str]) -> None:
    owner.main(["seed", "--depth", "richer"])
    assert _lean(capsys) == "richer (seed)"
    assert _lean(capsys, "breadth") == "unknown"


def test_five_overrides_learn_the_opposite_lean(capsys: pytest.CaptureFixture[str]) -> None:
    owner.main(["seed", "--depth", "richer"])
    _overrides(5)
    assert _lean(capsys) == "simpler (learned 5/5)"


def test_four_overrides_keep_the_seed(capsys: pytest.CaptureFixture[str]) -> None:
    owner.main(["seed", "--depth", "richer"])
    _overrides(4)
    assert _lean(capsys) == "richer (seed)"


def test_bad_axis_is_a_usage_error() -> None:
    with pytest.raises(ArbiterExit) as e:
        owner.main(["lean", "colour"])
    assert e.value.code == 2


def test_show_ranks_the_preference_nearest_the_context_first(capsys: pytest.CaptureFixture[str]) -> None:
    owner.main(["prefer", "--axis", "depth", "--lean", "richer", "--context", "card layout",
                "--text", "let the owner configure what sections show"])  # fmt: skip
    owner.main(["prefer", "--axis", "breadth", "--lean", "simpler", "--context", "backup retention",
                "--text", "one retention setting for every backup"])  # fmt: skip
    capsys.readouterr()
    owner.main(["show", "--context", "configure card sections"])
    prefs = [ln for ln in capsys.readouterr().out.splitlines() if ln.startswith("P")]
    assert prefs[0].startswith("P1 [depth: richer]")
    assert len(prefs) == 2
