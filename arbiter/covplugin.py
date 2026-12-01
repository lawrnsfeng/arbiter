"""pytest plugin: record executed lines of the files in ARBITER_COV_FILES into ARBITER_COV_OUT (JSON)."""

# shortcut: traces only the pytest process and its threads, not subprocesses or xdist workers; upgrade to
# coverage.py with subprocess support when a reviewed repo needs it.
import json
import os
import sys
import threading
from pathlib import Path
from types import FrameType
from typing import Any

FILES = frozenset(json.loads(os.environ.get("ARBITER_COV_FILES", "[]")))
HIT: dict[str, set[int]] = {}


def _trace(frame: FrameType, event: str, arg: Any) -> Any:
    name = frame.f_code.co_filename
    if name not in FILES:
        return None
    if event == "line":
        HIT.setdefault(name, set()).add(frame.f_lineno)
    return _trace


def pytest_configure(config: Any) -> None:
    sys.settrace(_trace)
    threading.settrace(_trace)


def pytest_unconfigure(config: Any) -> None:
    sys.settrace(None)
    with Path(os.environ["ARBITER_COV_OUT"]).open("w") as f:
        json.dump({k: sorted(v) for k, v in HIT.items()}, f)
