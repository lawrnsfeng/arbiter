"""Feed the OpenTelemetry-derived traces to arbiter's own conformance check and enumeration.

Run from the arbiter checkout's environment:  uv run --project <arbiter> python check.py <traces.json> <model>
model: optimistic (refund guarded, the code is not), faithful (refund unguarded), guarded (fixed code's model)."""

import json
import sys
import tempfile
from pathlib import Path

from arbiter import statecheck

P = "src/order.ts"
BOOL = {"false": "false", "true": "true"}  # the recorder already writes the model's values
GUARDS = {"optimistic": [{"var": "shipped", "in": ["false"]}], "faithful": [], "guarded": [{"var": "shipped", "in": ["false"]}]}


def machine(refund_guard: list) -> dict:
    var = lambda n, line: {"name": n, "domain": ["false", "true"], "init": ["false"], "code": f"{P}:{line}",
                           "observe": {"expr": f"this.{n}", "map": BOOL}}
    act = lambda n, line, guard, eff: {"name": n, "code": f"{P}:{line}", "call": f"Order.{n}", "guard": guard,
                                       "guard_enforced": True, "effect": eff, "branches": []}
    return {
        "name": "Order",
        "variables": [var("paid", 3), var("shipped", 4)],
        "actions": [
            act("pay", 8, [{"var": "shipped", "in": ["false"]}], [{"var": "paid", "to": "true"}]),
            act("ship", 13, [{"var": "paid", "in": ["true"]}], [{"var": "shipped", "to": "true"}]),
            act("refund", 17, refund_guard, [{"var": "paid", "to": "false"}]),
        ],
        "invariants": [{"name": "ShippedPaid", "forbid": [{"var": "shipped", "in": ["true"]}, {"var": "paid", "in": ["false"]}],
                        "source": "src/order.ts:1 a shipped order is always paid"}],
    }


traces, model = json.loads(Path(sys.argv[1]).read_text()), sys.argv[2]
m = machine(GUARDS[model])
with tempfile.TemporaryDirectory() as d:
    print(f"model={model} traces={len(traces)}")
    print("conform:", statecheck.conform(Path(d), m, statecheck.clean_traces({"s01": traces})["s01"]))
for v in statecheck.enumerate_(m)["violations"]:
    seq = " -> ".join(s["action"] for s in v["trace"] if s["action"])
    print(f"violation {v['name']}: {seq}; final {v['trace'][-1]['state']}")
if not statecheck.enumerate_(m)["violations"]:
    print("violations: none")
