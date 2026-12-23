import os
from collections.abc import Iterator
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _no_user_presets(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """No test reads the user's presets or runs unslop-anything unless it says so; options.apply writes os.environ
    directly, so the environment is restored after each test."""
    saved = dict(os.environ)
    monkeypatch.setenv("ARBITER_PRESET", "none")
    monkeypatch.setenv("ARBITER_UNSLOP", "0")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    yield
    os.environ.clear()
    os.environ.update(saved)
