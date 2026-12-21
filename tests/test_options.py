import re
import tomllib
from pathlib import Path

import pytest

from arbiter import HOME, ArbiterExit, options


@pytest.fixture
def setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """User default preset `mine` (effort deep) and a repo .arbiter.toml setting effort quick; presets enabled."""
    monkeypatch.delenv("ARBITER_PRESET")
    monkeypatch.delenv("ARBITER_EFFORT", raising=False)
    user = options.user_file()
    user.parent.mkdir(parents=True)
    user.write_text('default = "mine"\n\n[presets.mine]\neffort = "deep"\n')
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".arbiter.toml").write_text('[options]\neffort = "quick"\n')
    return repo


def test_options_precedence_repo_file_beats_the_default_preset(setup: Path) -> None:
    options.apply(None, setup)
    assert options.value("effort") == "quick"
    assert options.applied()["effort"]["source"] == str(setup / ".arbiter.toml")


def test_options_precedence_named_preset_beats_the_repo_file(setup: Path) -> None:
    options.apply("mine", setup)
    assert options.value("effort") == "deep"
    assert options.applied()["effort"] == {"value": "deep", "source": "preset mine"}


def test_options_precedence_environment_beats_every_preset(setup: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARBITER_EFFORT", "standard")
    options.apply("mine", setup)
    assert options.value("effort") == "standard"
    assert "effort" not in options.applied()
    assert next(r for r in options.current() if r["key"] == "effort")["source"] == "env"


def test_options_preset_none_applies_nothing(setup: Path) -> None:
    options.apply("none", setup)
    assert options.value("effort") == "standard"
    assert options.applied() == {}


def test_options_unknown_preset_is_a_usage_error(setup: Path) -> None:
    with pytest.raises(ArbiterExit) as e:
        options.apply("nope", setup)
    assert e.value.code == 2
    assert "unknown preset nope" in e.value.message


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ('effort = "huge"', "must be one of"),
        ('cache = "/x"', "cannot be set in a preset"),
        ("nope = 1", "unknown option"),
    ],
)
def test_options_bad_preset_values_are_usage_errors(setup: Path, body: str, message: str) -> None:
    options.user_file().write_text(f'default = "bad"\n\n[presets.bad]\n{body}\n')
    with pytest.raises(ArbiterExit) as e:
        options.apply(None, setup)
    assert e.value.code == 2
    assert message in e.value.message


def test_options_broken_toml_is_a_usage_error(setup: Path) -> None:
    (setup / ".arbiter.toml").write_text("[options\n")
    with pytest.raises(ArbiterExit) as e:
        options.apply(None, setup)
    assert e.value.code == 2
    assert ".arbiter.toml" in e.value.message


def test_preset_save_from_a_builtin_writes_the_user_file_and_default() -> None:
    assert options.preset_main(["save", "p1", "--default", "--from", "fast", "deslop=0"]) == 0
    data = tomllib.loads(options.user_file().read_text())
    assert data["default"] == "p1"
    assert data["presets"]["p1"] == {
        "effort": "quick",
        "finder_passes": "1",
        "state": "report",
        "gates": "report",
        "deslop": "0",
    }


def test_preset_delete_refuses_a_builtin() -> None:
    with pytest.raises(ArbiterExit) as e:
        options.preset_main(["delete", "fast"])
    assert e.value.code == 2


def test_options_every_arbiter_variable_in_the_code_is_an_option_or_internal() -> None:
    known = {o.env for o in options.OPTIONS.values()} | options.INTERNAL
    found = {m for f in (HOME / "arbiter").rglob("*.py") for m in re.findall(r"ARBITER_[A-Z_]+", f.read_text())}
    assert found - known == set()


def test_options_tables_in_readme_and_review_skill_match_the_registry() -> None:
    assert options.main(["check"]) == 0
