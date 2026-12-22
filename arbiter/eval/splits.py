"""Frozen eval splits (eval/splits.json): feedback (the evolve proposer may see it), dev (the gate scores it) and
held-out (scored once per accepted candidate). Members are PR URLs (aacr) or <lang>/<NN-slug> case dirs (seeded)."""

import json
from functools import cache
from typing import Any

from .. import HOME, ArbiterExit

PATH = HOME / "eval" / "splits.json"


@cache
def load() -> dict[str, Any]:
    return json.loads(PATH.read_text())


def members(split: str, suite: str) -> list[str]:
    """The split's members for one suite; a split with no entry for that suite is a usage error."""
    entry = load().get(split, {})
    if suite not in entry:
        raise ArbiterExit(2, f"arbiter: split {split} has no {suite} entry ({PATH.relative_to(HOME)})")
    return list(entry[suite])
