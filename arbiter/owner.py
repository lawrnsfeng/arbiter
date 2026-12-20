"""`arbiter owner`: the owner model a planner consults before asking (ledger PL-01). A seed lean per axis, the
answers the owner gave to tagged questions, and the preferences learned from overrides; one JSON file under
$XDG_STATE_HOME/arbiter, shared by every plan."""

import argparse
import fcntl
import json
import os
import re
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Any

from . import ArbiterExit

AXES = ("depth", "breadth", "cost", "reversibility")
SEEDS = ("simpler", "richer", "ask")
TAGS = ("simpler", "richer", "neutral")
PICKED = (*TAGS, "free")
LEANS = ("simpler", "richer")
MAX_ANSWERS = 200
WINDOW = 50
MIN_LEARNED = 5
SHARE = 0.75
WORD = re.compile(r"[a-z]{3,}")

type Model = dict[str, Any]


def path() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "arbiter" / "owner-model.json"


def _empty() -> Model:
    return {"version": 1, "seed": {}, "answers": [], "preferences": []}


def load() -> Model:
    try:
        m = json.loads(path().read_text())
    except (OSError, ValueError):
        return _empty()
    return _empty() | m if isinstance(m, dict) else _empty()


@contextmanager
def _locked() -> Generator[Model]:
    """The model, written back atomically when the block ends without an error."""
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.with_suffix(".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        m = load()
        yield m
        tmp = p.with_suffix(".tmp")
        with tmp.open("w") as f:
            f.write(json.dumps(m, indent=1, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(p)


def _one_of(field: str, value: str, allowed: tuple[str, ...]) -> str:
    if value not in allowed:
        raise ArbiterExit(2, f"arbiter: {field} must be one of {', '.join(allowed)}")
    return value


def lean(m: Model, axis: str) -> str:
    """`<value> (learned k/n)` from recent overrides, else `<seed> (seed)`, else `unknown`."""
    picks = [a["picked"] for a in m["answers"] if a["axis"] == axis and a["override"] and a["picked"] in LEANS]
    picks = picks[-WINDOW:]
    if len(picks) >= MIN_LEARNED:
        top = max(LEANS, key=picks.count)
        if picks.count(top) / len(picks) >= SHARE:
            return f"{top} (learned {picks.count(top)}/{len(picks)})"
    if seed := m["seed"].get(axis):
        return f"{seed} (seed)"
    return "unknown"


def _words(text: str) -> set[str]:
    return set(WORD.findall(text.lower()))


# shortcut: word overlap stands in for CIPHER's embedding retrieval; switch to embeddings past ~200 preferences
def ranked(prefs: list[dict[str, str]], context: str | None) -> list[dict[str, str]]:
    newest = prefs[::-1]
    if not context:
        return newest
    want = _words(context)

    def score(p: dict[str, str]) -> float:
        have = _words(f"{p['context']} {p['text']}")
        return len(want & have) / len(want | have) if want | have else 0.0

    return sorted(newest, key=score, reverse=True)  # stable: newest first on ties


def _show(m: Model, context: str | None, k: int, as_json: bool) -> None:
    prefs = ranked(m["preferences"], context)[:k]
    overrides = {
        axis: {
            v: sum(1 for a in m["answers"] if a["axis"] == axis and a["override"] and a["picked"] == v) for v in LEANS
        }
        for axis in AXES
    }
    if as_json:
        out = {"seed": m["seed"], "axes": {a: {"lean": lean(m, a), "overrides": overrides[a]} for a in AXES}}
        print(json.dumps(out | {"preferences": prefs}, indent=1, ensure_ascii=False))
        return
    print("seed: " + (", ".join(f"{a} {v}" for a, v in m["seed"].items()) or "none"))
    for a in AXES:
        print(f"{a}: {lean(m, a)} (overrides: richer {overrides[a]['richer']}, simpler {overrides[a]['simpler']})")
    for p in prefs:
        print(f"{p['id']} [{p['axis']}: {p['lean']}] {p['text']} ({p['context']})")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="arbiter owner")
    sub = ap.add_subparsers(dest="action", required=True)
    sd = sub.add_parser("seed", help="set the seed lean per axis (none removes one)")
    for axis in AXES:
        sd.add_argument(f"--{axis}")
    rc = sub.add_parser("record", help="record the owner's answer to a tagged question")
    for flag in ("plan", "question", "axis", "recommended", "picked"):
        rc.add_argument(f"--{flag}", required=True)
    pf = sub.add_parser("prefer", help="record a preference learned from an override")
    for flag in ("axis", "lean", "context", "text"):
        pf.add_argument(f"--{flag}", required=True)
    sub.add_parser("lean", help="the lean of one axis").add_argument("axis")
    sh = sub.add_parser("show", help="seed, leans and the preferences nearest a context")
    sh.add_argument("--context")
    sh.add_argument("--k", type=int, default=5)
    sh.add_argument("--json", action="store_true")
    sub.add_parser("path", help="the model file")
    a = ap.parse_args(argv)
    today = date.today().isoformat()
    match a.action:
        case "seed":
            given = {axis: getattr(a, axis) for axis in AXES if getattr(a, axis) is not None}
            for axis, v in given.items():
                _one_of(axis, v, (*SEEDS, "none"))
            with _locked() as m:
                for axis, v in given.items():
                    if v == "none":
                        m["seed"].pop(axis, None)
                    else:
                        m["seed"][axis] = v
                seed = dict(m["seed"])
            print("seed: " + (", ".join(f"{k} {v}" for k, v in seed.items()) or "none"))
        case "record":
            _one_of("axis", a.axis, AXES)
            _one_of("recommended", a.recommended, TAGS)
            _one_of("picked", a.picked, PICKED)
            with _locked() as m:
                m["answers"].append({
                    "date": today, "plan": a.plan, "question": a.question, "axis": a.axis,
                    "recommended": a.recommended, "picked": a.picked, "override": a.picked != a.recommended,
                })  # fmt: skip
                m["answers"] = m["answers"][-MAX_ANSWERS:]
        case "prefer":
            _one_of("axis", a.axis, AXES)
            _one_of("lean", a.lean, LEANS)
            with _locked() as m:
                n = 1 + max((int(p["id"][1:]) for p in m["preferences"]), default=0)
                m["preferences"].append(
                    {"id": f"P{n}", "date": today, "axis": a.axis, "lean": a.lean, "context": a.context, "text": a.text}
                )
            print(f"P{n}")
        case "lean":
            print(lean(load(), _one_of("axis", a.axis, AXES)))
        case "show":
            _show(load(), a.context, a.k, a.json)
        case _:
            print(path())
    return 0
