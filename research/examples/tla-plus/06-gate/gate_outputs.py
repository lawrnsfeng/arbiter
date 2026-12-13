"""Outputs of arbiter's own renderer, search and checker cross-check, for the deck slides on what a pass means,
Init from storage, deadlock, liveness and suspicious results. Run from the arbiter-ts root:
uv run --offline python research/examples/tla-plus/06-gate/gate_outputs.py"""

import copy
import json
import tempfile
from pathlib import Path

from arbiter import statecheck

GUARDED = [{"var": "shipped", "in": ["false"]}]


def order(refund_guard: list | None = None) -> dict:
    """The seeded case 08 machine (tests/test_statecheck.py order()), without observe maps."""
    act = lambda name, guard, effect, line: {  # noqa: E731
        "name": name, "code": f"src/order.ts:{line}", "call": f"Order.{name}", "guard": guard,
        "guard_enforced": True, "effect": effect, "branches": [],
    }
    return {
        "name": "Order",
        "variables": [
            {"name": "paid", "domain": ["false", "true"], "init": ["false"], "code": "src/order.ts:3"},
            {"name": "shipped", "domain": ["false", "true"], "init": ["false"], "code": "src/order.ts:4"},
        ],
        "actions": [
            act("pay", [{"var": "shipped", "in": ["false"]}], [{"var": "paid", "to": "true"}], 8),
            act("ship", [{"var": "paid", "in": ["true"]}], [{"var": "shipped", "to": "true"}], 13),
            act("refund", refund_guard or [], [{"var": "paid", "to": "false"}], 17),
        ],
        "invariants": [{
            "name": "ShippedPaid",
            "forbid": [{"var": "shipped", "in": ["true"]}, {"var": "paid", "in": ["false"]}],
            "source": "a shipped order is always paid",
        }],
    }


def show(title: str, m: dict, tla: bool = False, cfg: bool = False) -> None:
    e = statecheck.enumerate_(m)
    print(f"=== {title}")
    tla_text, cfg_text = statecheck.render_tla(m)
    if tla:
        print(tla_text, end="")
    if cfg:
        print("--- cfg"); print(cfg_text, end="")
    with tempfile.TemporaryDirectory() as d:
        print("crosscheck:", statecheck.crosscheck(Path(d), m, e) or "agrees")
    print("states:", e["states"], "components:", [(c["name"], c["states"], c["depth"], c["method"]) for c in e["components"]])
    print("violations:", json.dumps([{"kind": v["kind"], "name": v["name"],
                                      "trace": [[s["action"], s["state"]] for s in v["trace"]]} for v in e["violations"]]))
    print("dead_values:", json.dumps(e["dead_values"]), "dead_actions:", e["dead_actions"], "vacuous:", e["vacuous"])
    print()


# 1. the fixed order: a pass, and the cfg arbiter writes (deadlock off)
show("fixed order (case 09)", order(GUARDED), cfg=True)

# 2. Init from storage: an order loaded from a table where older code wrote any combination
stored = order(GUARDED)
for v in stored["variables"]:
    v["init"] = ["false", "true"]
show("fixed order, init = every stored value", stored)

# 3. liveness: "a paid order is eventually shipped", with weak fairness on ship
live = order()
live["invariants"] = []
live["liveness"] = [{"name": "PaidShips", "when": [{"var": "paid", "in": ["true"]}],
                     "then": [{"var": "shipped", "in": ["true"]}], "fair": ["ship"],
                     "source": "a paid order is eventually shipped"}]
show("liveness, refund unguarded", live, tla=True)
live2 = copy.deepcopy(live)
live2["actions"] = [a for a in live2["actions"] if a["name"] != "refund"]
show("liveness, no refund", live2)

# 4. suspicious results: a domain value no action sets, an action that can never run, an invariant nothing can break
odd = order(GUARDED)
odd["variables"][1]["domain"] = ["false", "true", "lost"]
odd["actions"].append({"name": "recover", "code": "src/order.ts:20", "call": "Order.recover",
                       "guard": [{"var": "shipped", "in": ["lost"]}], "guard_enforced": True,
                       "effect": [{"var": "shipped", "to": "false"}], "branches": []})
odd["invariants"].append({"name": "NeverLost", "forbid": [{"var": "shipped", "in": ["lost"]}],
                          "source": "a parcel is never lost"})
show("suspicious model", odd)
