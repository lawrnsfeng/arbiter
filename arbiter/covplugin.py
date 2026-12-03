"""pytest plugin: record executed lines of the files in ARBITER_COV_FILES, and the observed runs of the objects the
JSON file at ARBITER_OBSERVE names, into ARBITER_COV_OUT.

Output: {"lines": {file: [line]}, "traces": {target: [[observation]]}}."""

# shortcut: traces only the pytest process and its threads, not subprocesses or xdist workers; upgrade to
# coverage.py with subprocess support when a reviewed repo needs it.
from __future__ import annotations

import ast
import contextlib
import dis
import enum
import inspect
import json
import os
import sys
import threading
import weakref
from collections.abc import Callable, Sized
from pathlib import Path
from types import FrameType
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # this file runs in the reviewed project's Python, which may predate the `type` statement
    from typing import TypeAlias

    import pytest

    Tracer: TypeAlias = Callable[[FrameType, str, object], "Tracer | None"]

OBSERVE: list[dict[str, Any]] = json.loads(Path(p).read_text()) if (p := os.environ.get("ARBITER_OBSERVE")) else []
FILES = frozenset(json.loads(os.environ.get("ARBITER_COV_FILES", "[]"))) | {e["file"] for e in OBSERVE}
# (file, qualname) -> [(entry, action name or None)]: the calls whose return is one step of the model
WATCH: dict[tuple[str, str], list[tuple[dict[str, Any], str | None]]] = {}
for _e in OBSERVE:
    _e["parsed"] = [(v["name"], ast.parse(v["expr"], mode="eval").body, v["map"]) for v in _e["vars"]]
    for _q, _a in _e["calls"].items():
        WATCH.setdefault((_e["file"], _q), []).append((_e, _a))
HIT: dict[str, set[int]] = {}
# target -> id(subject) -> observations of a live object; a run moves to CLOSED when its object is collected
TRACES: dict[str, dict[int, list[dict[str, Any]]]] = {}
CLOSED: dict[str, list[list[dict[str, Any]]]] = {}
RAISED: set[int] = set()
STARTED: set[int] = set()  # coroutine and generator frames between their first call and their final return
BUSY = threading.local()
# frames that return at each await or yield and resume later
RESUMABLE = inspect.CO_COROUTINE | inspect.CO_GENERATOR | inspect.CO_ASYNC_GENERATOR | inspect.CO_ITERABLE_COROUTINE


def _ev(n: ast.expr, self_: object, globals_: dict[str, Any]) -> object:
    """Interpreter for the validated observe grammar: attribute chains, len(chain), chain is None."""
    if isinstance(n, ast.Name):
        return self_ if n.id == "self" else globals_[n.id]
    if isinstance(n, ast.Attribute):
        return getattr(_ev(n.value, self_, globals_), n.attr)
    if isinstance(n, ast.Call):
        if not isinstance(sized := _ev(n.args[0], self_, globals_), Sized):
            raise TypeError(f"len() of {type(sized).__name__}")
        return len(sized)
    if isinstance(n, ast.Compare):
        return _ev(n.left, self_, globals_) is None
    raise ValueError(ast.dump(n))


def _value(n: ast.expr, mp: dict[str, str], self_: object, globals_: dict[str, Any]) -> str:
    try:
        v = _ev(n, self_, globals_)
    except Exception:  # a failed read is recorded, never raised into the test
        return "__unmapped__ error"
    key = f"{type(v).__name__}.{v.name}" if isinstance(v, enum.Enum) else repr(v)
    if isinstance(n, ast.Call) and isinstance(v, int):  # len(): an exact count, else the largest "N+" bucket below
        key = str(v)
        if key not in mp:
            plus = [int(k[:-1]) for k in mp if k.endswith("+") and k[:-1].isdigit() and int(k[:-1]) <= v]
            key = f"{max(plus)}+" if plus else key
    return mp.get(key, f"__unmapped__ {key}")


def _close(target: str, key: int) -> None:
    """The subject died: its run is over, and a new object that reuses its id() starts a new one."""
    if obs := TRACES.get(target, {}).pop(key, None):
        CLOSED.setdefault(target, []).append(obs)


def _observe(frame: FrameType, event: str, watched: list[tuple[dict[str, Any], str | None]]) -> None:
    self_ = frame.f_locals.get("self")
    subject = self_ if self_ is not None and "." in _qualname(frame) else frame.f_globals
    key = id(subject)
    BUSY.on = True
    try:
        for entry, action in watched:
            target = entry["target"]
            runs = TRACES.setdefault(target, {})
            max_runs, max_steps = entry["caps"]
            if key not in runs:
                if event != "call" or len(runs) + len(CLOSED.get(target, [])) >= max_runs:
                    continue
                runs[key] = []
                # shortcut: a subject that takes no weak reference (module globals, __slots__ classes without
                # __weakref__) keeps one run per id() for the session; upgrade when such targets need a run per object
                with contextlib.suppress(TypeError):
                    weakref.finalize(subject, _close, target, key)
            obs = runs[key]
            if len(obs) >= max_steps:
                continue
            if event == "call":
                # the pre-state, and any change made since the last record by code we do not watch (a worker thread,
                # the test itself) as its own unlabelled step, so it is not folded into this call's step
                state = {v: _value(n, mp, self_, frame.f_globals) for v, n, mp in entry["parsed"]}
                if not obs or obs[-1]["state"] != state:
                    obs.append({"state": state})
                continue
            o: dict[str, Any] = {"state": {v: _value(n, mp, self_, frame.f_globals) for v, n, mp in entry["parsed"]}}
            if action is not None and id(frame) not in RAISED:
                o = {"action": action, **o}
            obs.append(o)
    finally:
        BUSY.on = False


def _qualname(frame: FrameType) -> str:
    if (q := getattr(frame.f_code, "co_qualname", None)) is not None:
        return str(q)
    # before Python 3.11: a method's qualname from its self (a subclass's name for an inherited method; shortcut,
    # upgrade by walking the MRO when such repos need it)
    self_ = frame.f_locals.get("self")
    return f"{type(self_).__qualname__}.{frame.f_code.co_name}" if self_ is not None else frame.f_code.co_name


def _suspended(frame: FrameType) -> bool:
    """A coroutine or generator frame that returns at an await or yield, not at its end: not a finished call."""
    if not frame.f_code.co_flags & RESUMABLE or id(frame) in RAISED:
        return False
    return dis.opname[frame.f_code.co_code[frame.f_lasti]] not in ("RETURN_VALUE", "RETURN_CONST")


def _trace(frame: FrameType, event: str, arg: object) -> Tracer | None:
    name = frame.f_code.co_filename
    if name not in FILES or getattr(BUSY, "on", False):
        return None
    if event == "line":
        HIT.setdefault(name, set()).add(frame.f_lineno)
    elif event in ("call", "return") and (w := WATCH.get((name, _qualname(frame)))):
        if event == "return" and _suspended(frame):
            return _trace
        if event == "call" and frame.f_code.co_flags & RESUMABLE:
            if id(frame) in STARTED:  # a resume after an await or yield, not a new call
                return _trace
            STARTED.add(id(frame))
        _observe(frame, event, w)
        if event == "return":
            RAISED.discard(id(frame))
            STARTED.discard(id(frame))
    # resuming after an await raises StopIteration inside the frame; that is not a failed call
    elif (
        event == "exception"
        and (name, _qualname(frame)) in WATCH
        and isinstance(arg, tuple)
        and not (isinstance(arg[0], type) and issubclass(arg[0], (StopIteration, StopAsyncIteration)))
    ):
        RAISED.add(id(frame))
    return _trace


def pytest_configure(config: pytest.Config) -> None:
    sys.settrace(_trace)
    threading.settrace(_trace)


def pytest_unconfigure(config: pytest.Config) -> None:
    sys.settrace(None)
    out = {
        "lines": {k: sorted(v) for k, v in HIT.items()},
        "traces": {t: CLOSED.get(t, []) + list(TRACES.get(t, {}).values()) for t in {*TRACES, *CLOSED}},
    }
    with Path(os.environ["ARBITER_COV_OUT"]).open("w") as f:
        json.dump(out, f)
