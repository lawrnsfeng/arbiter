"""Turn an arbiter state-gate Machine (JSON) into a Hypothesis stateful test.

MACHINE=<machine json>  CODE=<dir holding the package>  pytest machine_test.py

One rule per action. A rule calls the action's method on the real object, then predicts the outcome
from the model: guard holds -> the call succeeds and the effect is applied; guard fails and is enforced
-> the call raises and nothing changes. After every step two invariants run: the observed state (each
variable's `observe` expression, mapped into its domain) must equal the model state, and no machine
invariant's `forbid` conditions may all hold on the observed state.
"""

import importlib
import json
import os
import sys
from typing import Any

from hypothesis import settings
from hypothesis.stateful import RuleBasedStateMachine, invariant, rule

M: dict[str, Any] = json.load(open(os.environ["MACHINE"]))
sys.path.insert(0, os.environ["CODE"])
# machine codes are "shop/order.py:12"; the class is the first part of `call`
MODULE = importlib.import_module(M["actions"][0]["code"].rpartition(":")[0].removesuffix(".py").replace("/", "."))
CLS = getattr(MODULE, M["actions"][0]["call"].split(".")[0])


def holds(conds: list[dict[str, Any]], state: dict[str, str]) -> bool:
    return all(state[c["var"]] in c["in"] for c in conds)


def observe(obj: object) -> dict[str, str]:
    return {v["name"]: v["observe"]["map"][str(eval(v["observe"]["expr"], {}, {"self": obj}))] for v in M["variables"]}


def make_rule(a: dict[str, Any]):
    def step(self: "MachineTest") -> None:
        method = getattr(self.real, a["call"].split(".")[-1])
        if holds(a["guard"], self.model):
            method()
            for e in a["effect"]:
                self.model[e["var"]] = e["to"]
        elif a["guard_enforced"]:
            try:
                method()
            except Exception:
                return
            raise AssertionError(f"{a['name']}() ran although its guard {a['guard']} fails")
        # an unenforced guard that fails: the model does not define the step, so it is not taken

    step.__name__ = a["name"]
    return rule()(step)


class MachineTest(RuleBasedStateMachine):
    def __init__(self) -> None:
        super().__init__()
        self.real = CLS()
        self.model = {v["name"]: v["init"][0] for v in M["variables"]}

    @invariant()
    def code_matches_model(self) -> None:
        assert observe(self.real) == self.model, f"code {observe(self.real)} != model {self.model}"

    @invariant()
    def machine_invariants(self) -> None:
        state = observe(self.real)
        for inv in M["invariants"]:
            assert not holds(inv["forbid"], state), f"{inv['name']} ({inv['source']}) broken in {state}"


for _a in M["actions"]:
    setattr(MachineTest, _a["name"], make_rule(_a))

MachineTest.TestCase.settings = settings(max_examples=200, stateful_step_count=10, derandomize=True, database=None)
TestMachine = MachineTest.TestCase
