"""The deck's exercise answer (Subscription with history variable everCancelled) through arbiter's enumerate_,
with resume() unguarded (the bug) and guarded (the fix). Run from the arbiter-ts root:
uv run --offline python research/examples/tla-plus/06-gate/answer.py"""

import json

from arbiter import statecheck


def act(name: str, guard: list, effect: list) -> dict:
    return {"name": name, "call": f"Subscription.{name}", "code": "subscription.ts:1", "guard": guard,
            "guard_enforced": True, "effect": effect, "branches": []}


def machine(fixed: bool) -> dict:
    return {
        "name": "Subscription",
        "variables": [
            {"name": "status", "domain": ["trial", "active", "cancelled"], "init": ["trial"], "code": "subscription.ts:3"},
            {"name": "everCancelled", "domain": ["no", "yes"], "init": ["no"], "code": "subscription.ts:11"},
        ],
        "actions": [
            act("activate", [{"var": "status", "in": ["trial"]}], [{"var": "status", "to": "active"}]),
            act("cancel", [], [{"var": "status", "to": "cancelled"}, {"var": "everCancelled", "to": "yes"}]),
            act("resume", [{"var": "status", "in": ["trial", "active"]}] if fixed else [], [{"var": "status", "to": "active"}]),
        ],
        "invariants": [{"name": "NoReactivation",
                        "forbid": [{"var": "everCancelled", "in": ["yes"]}, {"var": "status", "in": ["active"]}],
                        "source": "a cancelled subscription never becomes active again"}],
    }


for fixed in (False, True):
    m = machine(fixed)
    e = statecheck.enumerate_(m)
    print(f"=== resume {'guarded' if fixed else 'unguarded'}")
    if not fixed:
        print(statecheck.render_tla(m)[0], end="")
    print("states:", e["states"])
    for v in e["violations"]:
        print("violation:", v["name"])
        for s in v["trace"]:
            print(" ", s["action"], json.dumps(s["state"]))
