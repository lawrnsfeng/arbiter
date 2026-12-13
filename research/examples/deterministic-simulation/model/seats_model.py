"""The Seats.book race as an arbiter state-gate Machine (two in-flight calls a and b), enumerated by arbiter.

Run from the arbiter repo root: uv run python research/examples/deterministic-simulation/model/seats_model.py
"""

import json

from arbiter import statecheck

C = "seats.ts:15"


def caller(x: str) -> list[statecheck.Action]:
    return [
        {"name": f"{x}_check", "code": C, "call": "Seats.book", "branches": [], "guard_enforced": True,
         "guard": [{"var": x, "in": ["idle"]}, {"var": "left", "in": ["1"]}],
         "effect": [{"var": x, "to": "checked"}]},
        {"name": f"{x}_commit1", "code": "seats.ts:17", "call": "Seats.book", "branches": [], "guard_enforced": True,
         "guard": [{"var": x, "in": ["checked"]}, {"var": "left", "in": ["1"]}],
         "effect": [{"var": "left", "to": "0"}, {"var": x, "to": "done"}]},
        {"name": f"{x}_commit0", "code": "seats.ts:17", "call": "Seats.book", "branches": [], "guard_enforced": True,
         "guard": [{"var": x, "in": ["checked"]}, {"var": "left", "in": ["0"]}],
         "effect": [{"var": "left", "to": "-1"}, {"var": x, "to": "done"}]},
    ]


m: statecheck.Machine = {
    "name": "Seats",
    "variables": [
        {"name": "left", "domain": ["1", "0", "-1"], "init": ["1"], "code": "seats.ts:8"},
        {"name": "a", "domain": ["idle", "checked", "done"], "init": ["idle"], "code": C},
        {"name": "b", "domain": ["idle", "checked", "done"], "init": ["idle"], "code": C},
    ],
    "actions": caller("a") + caller("b"),
    "invariants": [{"name": "NeverOversold", "forbid": [{"var": "left", "in": ["-1"]}],
                    "source": "a seat is never sold twice"}],
}

e = statecheck.enumerate_(m)
print(json.dumps(e["violations"], indent=1))
