"""The deck's Subscription answer (history variable everCancelled) through arbiter's own renderer and search,
with and without a later reopen() action. Run from the arbiter-ts root: uv run python <this file>."""

import json

from arbiter import statecheck


def machine(reopen: bool) -> dict:
    act = lambda name, guard, effect: {  # noqa: E731
        "name": name, "call": f"Subscription.{name}", "code": "subscription.ts:1",
        "guard": guard, "guard_enforced": True, "effect": effect, "branches": [],
    }
    actions = [
        act("activate", [{"var": "status", "in": ["trial"]}], [{"var": "status", "to": "active"}]),
        act("cancel", [], [{"var": "status", "to": "cancelled"}, {"var": "everCancelled", "to": "yes"}]),
        act("resume", [{"var": "status", "in": ["trial", "active"]}], [{"var": "status", "to": "active"}]),
    ]
    if reopen:
        actions.append(act("reopen", [{"var": "status", "in": ["cancelled"]}], [{"var": "status", "to": "trial"}]))
    return {
        "name": "Subscription",
        "variables": [
            {"name": "status", "domain": ["trial", "active", "cancelled"], "init": ["trial"], "code": "subscription.ts:3"},
            {"name": "everCancelled", "domain": ["no", "yes"], "init": ["no"], "code": "subscription.ts:11"},
        ],
        "actions": actions,
        "invariants": [{
            "name": "NoReactivation",
            "forbid": [{"var": "everCancelled", "in": ["yes"]}, {"var": "status", "in": ["active"]}],
            "source": "a cancelled subscription never becomes active again",
        }],
    }


for reopen in (False, True):
    m = machine(reopen)
    e = statecheck.enumerate_(m)
    print(f"--- reopen={reopen}")
    print(statecheck.render_tla(m)[0], end="")
    print("states:", e["states"])
    print("violations:", json.dumps([{"name": v["name"], "trace": [s["action"] for s in v["trace"]]} for v in e["violations"]]))
