import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any, cast

import pytest

from arbiter import ArbiterExit, agents, pipeline, sandbox, statecheck, tools
from arbiter import findings as F
from arbiter import lang as langmod
from arbiter.model import DiffFile, Effort, Hunk, Lang, Rung, ToolKind, ToolSpec
from arbiter.plan import Plan
from arbiter.rundir import RunDir

P = "shop/order.py"
TARGET: statecheck.Target = {
    "id": "s01",
    "path": P,
    "paths": [P],
    "scope": "Order",
    "functions": [{"qualname": "Order.refund", "path": P, "lo": 19, "hi": 20}],
    "branches": [
        {"id": "b1", "path": P, "line": 10, "body_line": 11, "kind": "If"},
        {"id": "b2", "path": P, "line": 15, "body_line": 16, "kind": "If"},
    ],
    "methods": ["Order.__init__", "Order.pay", "Order.ship", "Order.refund"],
    "concurrent": False,
    "awaits": [],
    "distinctions": [],
}
NOWT = Path("/nonexistent")
BOOL: dict[str, str] = {"False": "false", "True": "true"}
JS_BOOL: dict[str, str] = {"false": "false", "true": "true"}  # tsobserve.mjs keys are JSON.stringify of the value
HAS_ES = statecheck.CHECKER.exists()
HAS_Z3 = statecheck.Z3.exists()


def order(refund_guard: list[statecheck.Cond] | None = None, ship_enforced: bool = True) -> statecheck.Machine:
    """The seeded case 08 machine; refund_guard makes it case 09."""
    return {
        "name": "Order",
        "variables": [
            {
                "name": "paid",
                "domain": ["false", "true"],
                "init": ["false"],
                "code": f"{P}:6",
                "observe": {"expr": "self.paid", "map": BOOL},
            },
            {
                "name": "shipped",
                "domain": ["false", "true"],
                "init": ["false"],
                "code": f"{P}:7",
                "observe": {"expr": "self.shipped", "map": BOOL},
            },
        ],
        "actions": [
            {
                "name": "pay",
                "code": f"{P}:12",
                "call": "Order.pay",
                "guard": [{"var": "shipped", "in": ["false"]}],
                "guard_enforced": True,
                "effect": [{"var": "paid", "to": "true"}],
                "branches": ["b1"],
            },
            {
                "name": "ship",
                "code": f"{P}:17",
                "call": "Order.ship",
                "guard": [{"var": "paid", "in": ["true"]}],
                "guard_enforced": ship_enforced,
                "effect": [{"var": "shipped", "to": "true"}],
                "branches": ["b2"],
            },
            {
                "name": "refund",
                "code": f"{P}:20",
                "call": "Order.refund",
                "guard": refund_guard or [],
                "guard_enforced": True,
                "effect": [{"var": "paid", "to": "false"}],
                "branches": [],
            },
        ],
        "invariants": [
            {
                "name": "ShippedPaid",
                "forbid": [{"var": "shipped", "in": ["true"]}, {"var": "paid", "in": ["false"]}],
                "source": "a shipped order is always paid",
            }
        ],
    }


GUARDED: list[statecheck.Cond] = [{"var": "shipped", "in": ["false"]}]


def extraction(m: statecheck.Machine | None = None) -> statecheck.Extraction:
    return {"target": "s01", "stateless": False, "stateless_reason": "", "machine": m or order(), "branch_map": []}


def _machine_of(x: statecheck.Extraction) -> statecheck.Machine:
    m = x["machine"]
    assert m is not None
    return m


def _diff(
    path: str, added: Iterable[int], new_start: int = 0, new_count: int = 0, lang: Lang = Lang.PYTHON
) -> DiffFile:
    """A changed file with one hunk adding `added` (empty text)."""
    hunk: Hunk = {
        "old_start": 0,
        "old_count": 0,
        "new_start": new_start,
        "new_count": new_count,
        "added": [(n, "") for n in added],
        "removed": [],
    }
    return {
        "path": path,
        "old_path": None,
        "lang": lang,
        "added": 0,
        "deleted": 0,
        "churn": 0,
        "binary": False,
        "hunks": [hunk],
        "excluded": None,
    }


SRC = """class Box:
    def __init__(self):
        self.state = "new"

    def go(self, x):
        if x:
            self.state = "on"
        match x:
            case 1:
                pass
        return 1
"""


def test_targets_one_class_two_branches(tmp_path: Path) -> None:
    (tmp_path / "m.py").write_text(SRC)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_m.py").write_text(SRC)
    files = [_diff(p, range(5, 12)) for p in ("m.py", "tests/test_m.py")]
    ts = statecheck.targets(tmp_path, files)
    assert len(ts) == 1
    t = ts[0]
    assert (t["id"], t["path"], t["scope"]) == ("s01", "m.py", "Box")
    assert [f["qualname"] for f in t["functions"]] == ["Box.go"]
    assert [(b["id"], b["kind"], b["line"], b["body_line"]) for b in t["branches"]] == [
        ("b1", "If", 6, 7),
        ("b2", "match_case", 9, 10),
    ]


def test_validate_extraction_accepts_order() -> None:
    assert _machine_of(statecheck.validate_extraction(extraction(), TARGET, wt=NOWT))["name"] == "Order"


def _bad_unmapped(x: statecheck.Extraction) -> None:
    _machine_of(x)["actions"][1]["branches"] = []


def _bad_twice(x: statecheck.Extraction) -> None:
    _machine_of(x)["actions"][2]["branches"] = ["b1"]


def _bad_to(x: statecheck.Extraction) -> None:
    _machine_of(x)["actions"][0]["effect"][0]["to"] = "maybe"


def _bad_ident(x: statecheck.Extraction) -> None:
    _machine_of(x)["variables"][0]["name"] = "is paid"


def _bad_stateless(x: statecheck.Extraction) -> None:
    x["stateless"], x["stateless_reason"] = True, "no state"


@pytest.mark.parametrize(
    ("mutate", "msg"),
    [
        (_bad_unmapped, "not mapped"),
        (_bad_twice, "mapped twice"),
        (_bad_to, "effect to"),
        (_bad_ident, "bad identifier"),
        (_bad_stateless, "takes no machine"),
    ],
)
def test_validate_extraction_rejects(mutate: Callable[[statecheck.Extraction], None], msg: str) -> None:
    x = copy.deepcopy(extraction())
    mutate(x)
    with pytest.raises(F.Invalid, match=msg):
        statecheck.validate_extraction(x, TARGET, wt=NOWT)


def test_enumerate_finds_refund_after_ship() -> None:
    e = statecheck.enumerate_(order())
    assert e["states"] == 4
    [v] = e["violations"]
    assert (v["kind"], v["name"]) == ("invariant", "ShippedPaid")
    assert [s["action"] for s in v["trace"]] == [None, "pay", "ship", "refund"]
    assert v["trace"][-1]["state"] == {"paid": "false", "shipped": "true"}


def test_enumerate_guarded_refund_is_clean() -> None:
    e = statecheck.enumerate_(order(GUARDED))
    assert (e["states"], e["violations"], e["dead_values"], e["vacuous"]) == (3, [], [], [])


def test_enumerate_unguarded_precondition() -> None:
    e = statecheck.enumerate_(order(GUARDED, ship_enforced=False))
    [v] = e["violations"]
    assert (v["kind"], v["name"], len(v["trace"])) == ("unguarded", "ship", 1)


def test_render_tla_exact() -> None:
    tla, cfg = statecheck.render_tla(order())
    assert tla == (
        "---- MODULE Order ----\n"
        "VARIABLES paid, shipped\n"
        "vars == <<paid, shipped>>\n"
        'Init == paid \\in {"false"} /\\ shipped \\in {"false"}\n'
        'pay == shipped \\in {"false"} /\\ paid\' = "true" /\\ UNCHANGED <<shipped>>\n'
        'ship == paid \\in {"true"} /\\ shipped\' = "true" /\\ UNCHANGED <<paid>>\n'
        'refund == TRUE /\\ paid\' = "false" /\\ UNCHANGED <<shipped>>\n'
        "Next == pay \\/ ship \\/ refund\n"
        "Spec == Init /\\ [][Next]_vars\n"
        'TypeOK == paid \\in {"false", "true"} /\\ shipped \\in {"false", "true"}\n'
        'Inv_ShippedPaid == ~(shipped \\in {"true"} /\\ paid \\in {"false"})\n'
        "====\n"
    )
    assert cfg == "SPECIFICATION Spec\nINVARIANT TypeOK\nINVARIANT Inv_ShippedPaid\nCHECK_DEADLOCK FALSE\n"


@pytest.mark.skipif(not HAS_ES, reason="everystate not installed")
@pytest.mark.parametrize("m", [order(), order(GUARDED), order(GUARDED, ship_enforced=False)])
def test_crosscheck_agrees(tmp_path: Path, m: statecheck.Machine) -> None:
    assert statecheck.crosscheck(tmp_path, m, statecheck.enumerate_(m)) is None
    assert (tmp_path / "Order.tla").exists() and (tmp_path / "Order.checker.out").exists()


@pytest.mark.skipif(not HAS_ES, reason="everystate not installed")
def test_crosscheck_reports_disagreement(tmp_path: Path) -> None:
    e = statecheck.enumerate_(order())
    e["violations"] = []  # arbiter claims clean; the checker finds Inv_ShippedPaid
    msg = statecheck.crosscheck(tmp_path, order(), e)
    assert msg is not None and msg.startswith("checker disagreement: invariant")


@pytest.mark.parametrize(("effort", "rung"), [(Effort.STANDARD, "E4"), (Effort.QUICK, "E3")])
def test_candidates_validate(effort: Effort, rung: str) -> None:
    m = order()
    [c] = statecheck.candidates(TARGET, m, statecheck.enumerate_(m), effort, {P: [(19, 20)]})
    f = F.validate_candidate(c)
    assert (f["severity"], f["line"], f["proof_plan"]["rung"]) == ("block", 20, rung)
    assert f["evidence_lines"] == [f"{P}:12", f"{P}:17", f"{P}:20"]
    assert "pay → ship → refund" in f["trigger"]


def test_needed_lines() -> None:
    lines = statecheck.needed_lines([TARGET], {"s01": extraction()})
    assert lines == {P: {11, 16, 12, 17, 20}}


PRICING = '''"""Order pricing. Contract: a total is never negative."""

from openfeature import api

FLAG = "new-coupon-rules"  # release flag: off = legacy rules, on = new rules


def total_cents(subtotal: int, coupon: int, member: bool) -> int:
    client = api.get_client()
    if client.get_boolean_value(FLAG, False):
        # new rules: coupon first, then a 10% member discount
        net = subtotal - coupon
        return net * 9 // 10 if member else net
    return max(subtotal - coupon, 0)
'''


def test_needed_lines_includes_flag_off_side(tmp_path: Path) -> None:
    ts = statecheck.targets(tmp_path, _files(tmp_path, {"pricing.py": PRICING}))
    assert statecheck.needed_lines(ts, {}) == {"pricing.py": {12, 13, 14}}


def test_needed_lines_ignores_plain_if_off_side(tmp_path: Path) -> None:
    src = PRICING.replace("client.get_boolean_value(FLAG, False)", "coupon > 0")
    ts = statecheck.targets(tmp_path, _files(tmp_path, {"pricing.py": src}))
    assert statecheck.needed_lines(ts, {}) == {"pricing.py": {12, 13}}


ORDER_SRC = """class Order:
    def __init__(self):
        self.paid = False
        self.shipped = False

    def pay(self):
        self.paid = True

    def ship(self):
        if not self.paid:
            raise ValueError("unpaid")
        self.shipped = True
"""
ORDER_TEST = """from order import Order


def test_flow():
    o = Order()
    o.pay()
    o.ship()
"""


def _run_plugin(
    tmp_path: Path,
    files: dict[str, str],
    observe: Callable[[Path], list[dict[str, Any]]] | None = None,
    pytest_cmd: tuple[str, ...] = (sys.executable, "-m", "pytest"),
) -> tuple[Path, dict[str, Any]]:
    proj, plug = tmp_path / "proj", tmp_path / "plug"
    proj.mkdir()
    plug.mkdir()
    shutil.copy(pipeline.COVPLUGIN, plug / "arbiter_covplugin.py")
    for name, text in files.items():
        (proj / name).write_text(text)
    out, spec = tmp_path / "cov.json", tmp_path / "observe.json"
    spec.write_text(json.dumps(observe(proj) if observe else []))
    env = {
        **os.environ,
        "PYTHONPATH": str(plug),
        "ARBITER_COV_FILES": json.dumps([str((proj / n).resolve()) for n in files if not n.startswith("test_")]),
        "ARBITER_COV_OUT": str(out),
        "ARBITER_OBSERVE": str(spec),
    }
    p = subprocess.run(
        [*pytest_cmd, "-q", "-p", "arbiter_covplugin", "-p", "no:cacheprovider"],
        cwd=proj,
        env=env,
        capture_output=True,
        text=True,
    )
    assert p.returncode == 0, p.stdout + p.stderr
    return proj, cast(dict[str, Any], json.loads(out.read_text()))


def test_covplugin_records_executed_lines(tmp_path: Path) -> None:
    files = {
        "mod.py": "def f(x):\n    if x:\n        return 1\n    return 2\n",
        "test_mod.py": "from mod import f\n\n\ndef test_f():\n    assert f(0) == 2\n",
    }
    proj, got = _run_plugin(tmp_path, files)
    hit = got["lines"][str((proj / "mod.py").resolve())]
    assert 4 in hit and 2 in hit
    assert 3 not in hit


def _order_observe(proj: Path) -> list[dict[str, Any]]:
    t: statecheck.Target = {**TARGET, "paths": ["order.py"]}
    return statecheck.observe_spec(proj, t, order())


def test_covplugin_records_observed_run(tmp_path: Path) -> None:
    _, got = _run_plugin(tmp_path, {"order.py": ORDER_SRC, "test_order.py": ORDER_TEST}, _order_observe)
    assert got["traces"] == {
        "s01": [
            [
                {"state": {"paid": "false", "shipped": "false"}},
                {"action": "pay", "state": {"paid": "true", "shipped": "false"}},
                {"action": "ship", "state": {"paid": "true", "shipped": "true"}},
            ]
        ]
    }


ASYNC_PAY = {
    "await first": "    async def pay(self):\n        await asyncio.sleep(0)\n        self.paid = True\n",
    "mutate first": "    async def pay(self):\n        self.paid = True\n        await asyncio.sleep(0)\n",
}


@pytest.mark.skipif(shutil.which("uvx") is None, reason="uvx not installed")
def test_covplugin_runs_on_python_3_9(tmp_path: Path) -> None:
    """The tracer runs in the reviewed project's Python: no `type` statement, no co_qualname before 3.11."""
    cmd = ("uvx", "--python", "3.9", "--with", "pytest", "pytest")
    _, got = _run_plugin(tmp_path, {"order.py": ORDER_SRC, "test_order.py": ORDER_TEST}, _order_observe, cmd)
    assert [[o.get("action") for o in run] for run in got["traces"]["s01"]] == [[None, "pay", "ship"]]


@pytest.mark.parametrize("body", ASYNC_PAY.values(), ids=ASYNC_PAY.keys())
def test_covplugin_records_async_call_once(tmp_path: Path, body: str) -> None:
    src = ORDER_SRC.replace("    def pay(self):\n        self.paid = True\n", body)
    assert src != ORDER_SRC
    test = ORDER_TEST.replace("o.pay()", "asyncio.run(o.pay())").replace("from order", "import asyncio\nfrom order")
    _, got = _run_plugin(tmp_path, {"order.py": "import asyncio\n" + src, "test_order.py": test}, _order_observe)
    [run] = got["traces"]["s01"]
    assert [o.get("action") for o in run] == [None, "pay", "ship"]
    assert run[1]["state"] == {"paid": "true", "shipped": "false"}
    if HAS_ES:
        assert statecheck.conform(tmp_path, order(), [run]) == "conforms (1 traces)"


@pytest.mark.skipif(not HAS_ES, reason="everystate not installed")
def test_conform(tmp_path: Path) -> None:
    run: list[dict[str, Any]] = [
        {"state": {"paid": "false", "shipped": "false"}},
        {"action": "pay", "state": {"paid": "true", "shipped": "false"}},
        {"action": "ship", "state": {"paid": "true", "shipped": "true"}},
    ]
    assert statecheck.conform(tmp_path, order(), [run]) == "conforms (1 traces)"
    bad = [run[0], {"action": "ship", "state": {"paid": "false", "shipped": "true"}}]
    assert statecheck.conform(tmp_path, order(), [bad]).startswith("fails:")
    assert statecheck.conform(tmp_path, order(), []) == "no traces"


REFUNDED: list[dict[str, Any]] = [
    {"state": {"paid": "false", "shipped": "false"}},
    {"action": "pay", "state": {"paid": "true", "shipped": "false"}},
    {"action": "ship", "state": {"paid": "true", "shipped": "true"}},
    {"action": "refund", "state": {"paid": "false", "shipped": "true"}},
]


@pytest.mark.skipif(not HAS_ES, reason="everystate not installed")
def test_conform_reports_invariant_violation(tmp_path: Path) -> None:
    assert statecheck.conform(tmp_path, order(), [REFUNDED]) == "violated: ShippedPaid by trace 1"


def test_observed_marks_candidate() -> None:
    m = order()
    other = {"claim": "state machine Order: refund() does not check its precondition"}
    raw = [*statecheck.candidates(TARGET, m, statecheck.enumerate_(m), Effort.STANDARD, {P: [(1, 100)]}), other]
    before = copy.deepcopy(raw)
    out = statecheck.observed(raw, m, "violated: ShippedPaid by trace 1", REFUNDED)
    [hit] = [c for c in out if c["claim"].startswith("state machine Order: ShippedPaid (")]
    assert hit["claim"].endswith("; a traced test run reached it (calls: pay → ship → refund)")
    assert [c for c in out if c is not hit] == [
        c for c in before if not c["claim"].startswith("state machine Order: ShippedPaid (")
    ]


def test_withhold_on_incomplete_state(tmp_path: Path) -> None:
    run = RunDir(tmp_path)
    state = {"mode": "enforce", "incomplete": ["s01 a.py: judge failed"]}
    run.save("coverage.json", {"agents_run": ["A0"], "state": state})
    msg = pipeline._withhold(run)
    assert msg is not None and msg.startswith("state step incomplete")
    run.save("coverage.json", {"agents_run": ["A0"], "state": {**state, "mode": "report"}})
    assert pipeline._withhold(run) is None


def _counter(
    name: str, n_values: int, coupled_to: str | None = None, init: str = "0"
) -> tuple[statecheck.Variable, list[statecheck.Action]]:
    """Variable `name` with values "0".."n-1" and one inc action per value; coupled_to adds a guard that unions."""
    vals = [str(i) for i in range(n_values)]
    coupled: list[statecheck.Cond] = [{"var": coupled_to, "in": vals}] if coupled_to else []
    acts: list[statecheck.Action] = [
        {
            "name": f"{name}{i}",
            "code": f"{P}:12",
            "call": "Order.pay",
            "guard": [{"var": name, "in": [str(i)]}, *coupled],
            "guard_enforced": True,
            "effect": [{"var": name, "to": str(i + 1)}],
            "branches": [],
        }
        for i in range(n_values - 1)
    ]
    return {"name": name, "domain": vals, "init": [init], "code": f"{P}:6"}, acts


def _machine(
    parts: list[tuple[statecheck.Variable, list[statecheck.Action]]], invariants: Iterable[statecheck.Invariant] = ()
) -> statecheck.Machine:
    return {
        "name": "M",
        "variables": [v for v, _ in parts],
        "actions": [a for _, acts in parts for a in acts],
        "invariants": list(invariants),
    }


def test_split_independent_counters() -> None:
    m = _machine([_counter(f"v{i}", 12) for i in range(8)])
    assert len(statecheck.components(m)) == 8
    t = time.monotonic()
    e = statecheck.enumerate_(m)
    assert time.monotonic() - t < 2
    assert e["states"] == 12**8
    assert {c["method"] for c in e["components"]} == {"enumerated"}


def test_split_lifts_violation_to_all_variables() -> None:
    a, acts_a = _counter("a", 3, coupled_to="b")
    b, acts_b = _counter("b", 3)
    c: statecheck.Variable = {"name": "c", "domain": ["x", "y"], "init": ["x"], "code": f"{P}:7"}
    flip: statecheck.Action = {**acts_b[0], "name": "flip", "guard": [], "effect": [{"var": "c", "to": "y"}]}
    inv: statecheck.Invariant = {
        "name": "NotTop",
        "forbid": [{"var": "a", "in": ["2"]}, {"var": "b", "in": ["2"]}],
        "source": "s",
    }
    m = _machine([(a, acts_a), (b, acts_b), (c, [flip])], [inv])
    assert [x["name"] for x in statecheck.components(m)] == ["M_1", "M_2"]
    [v] = statecheck.enumerate_(m)["violations"]
    assert all(s["state"]["c"] == "x" for s in v["trace"])
    assert v["trace"][-1]["state"] == {"a": "2", "b": "2", "c": "x"}


def _grid(broken: bool) -> statecheck.Machine:
    """Three coupled 6-value counters (216 states, depth 16); broken adds an invariant 4 steps deep."""
    parts = [_counter(x, 6, coupled_to=nxt) for x, nxt in (("a", "b"), ("b", "c"), ("c", "a"))]
    inv: statecheck.Invariant = {
        "name": "NotTwoTwo",
        "forbid": [{"var": "a", "in": ["2"]}, {"var": "b", "in": ["2"]}],
        "source": "s",
    }
    return _machine(parts, [inv] if broken else [])


@pytest.mark.skipif(not (HAS_ES and HAS_Z3), reason="everystate or z3 not installed")
@pytest.mark.parametrize("broken", [True, False])
def test_ladder_above_cap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, broken: bool) -> None:
    full = statecheck.enumerate_(_grid(broken))
    monkeypatch.setattr(statecheck, "PY_MAX_STATES", 50)
    e, err = statecheck.check(tmp_path, _grid(broken))
    assert err is None
    [c] = e["components"]
    if broken:
        assert c["method"] == "checker+replay"
        [v] = e["violations"]
        assert len([s for s in v["trace"] if s["action"]]) == len(full["violations"][0]["trace"]) - 1 == 4
    else:
        assert (c["method"], c["states"], c["depth"]) == ("checker+bmc", 216, full["components"][0]["depth"])
    assert statecheck.gap(e) is None


@pytest.mark.skipif(not HAS_Z3, reason="z3 not installed")
def test_induction_and_bmc(tmp_path: Path) -> None:
    k = statecheck.induct(tmp_path, order(GUARDED))
    assert k is not None and k <= statecheck.K_MAX
    [v] = statecheck.bmc(tmp_path, order(), 3)
    assert [s["action"] for s in v["trace"] if s["action"]] == ["pay", "ship", "refund"]
    assert statecheck.replay(order(), v["trace"])
    # the unguarded refund breaks ShippedPaid at depth 3: induction must not prove it, and its base case finds it
    assert statecheck.induct(tmp_path, order()) is None
    k, [found] = statecheck._induct(tmp_path, order(), [])
    assert k is None and [s["action"] for s in found["trace"] if s["action"]] == ["pay", "ship", "refund"]


def test_replay_rejects_reordered_trace() -> None:
    [v] = statecheck.enumerate_(order())["violations"]
    assert statecheck.replay(order(), v["trace"])
    swapped = copy.deepcopy(v["trace"])
    swapped[1]["action"], swapped[2]["action"] = "ship", "pay"
    assert not statecheck.replay(order(), swapped)


def _live(fair: list[str], refund: bool = True) -> statecheck.Machine:
    m = order()
    if not refund:
        m["actions"] = [a for a in m["actions"] if a["name"] != "refund"]
    m["liveness"] = [
        {
            "name": "Ships",
            "when": [{"var": "paid", "in": ["true"]}],
            "then": [{"var": "shipped", "in": ["true"]}],
            "fair": fair,
            "source": "a paid order ships",
        }
    ]
    return m


# with refund, pay/refund forever never ships: ship is enabled only every other state, so weak fairness lets it wait
@pytest.mark.parametrize(
    ("m", "loop"), [(_live(["ship"], refund=False), None), (_live([], refund=False), 1), (_live(["ship"]), 1)]
)
def test_liveness(tmp_path: Path, m: statecheck.Machine, loop: int | None) -> None:
    e = statecheck.enumerate_(m)
    got = [v for v in e["violations"] if v["kind"] == "liveness"]
    if loop is None:
        assert got == []
    else:
        [v] = got
        assert v["loop_from"] == loop
        assert v["trace"][1] == {"action": "pay", "state": {"paid": "true", "shipped": "false"}}
    if HAS_ES:
        assert statecheck.crosscheck(tmp_path, m, e) is None


def test_liveness_without_fairness_stutters_at_the_last_state() -> None:
    [v] = [v for v in statecheck.enumerate_(_live([], refund=False))["violations"] if v["kind"] == "liveness"]
    assert v["loop_from"] == len(v["trace"]) - 1
    c = statecheck.candidates(
        TARGET,
        _live([], refund=False),
        {**statecheck.enumerate_(_live([])), "violations": [v]},
        Effort.STANDARD,
        {P: [(19, 20)]},
    )
    assert F.validate_candidate(c[0])["severity"] == "block"
    assert "forever without reaching" in c[0]["claim"]


def _files(tmp_path: Path, srcs: dict[str, str]) -> list[DiffFile]:
    for name, text in srcs.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    return [_diff(n, range(1, t.count("\n") + 2), lang=langmod.of(n)) for n, t in srcs.items()]


def test_unparsed_reports_python2_sources(tmp_path: Path) -> None:
    files = _files(tmp_path, {"old.py": "def f(x):\n    print x\n", "new.py": "def f(x):\n    print(x)\n"})
    files.append(_diff("gone.py", range(1, 3)))  # deleted in the diff: not in the worktree, not unparsed
    assert statecheck.targets(tmp_path, files)[0]["paths"] == ["new.py"]
    assert statecheck.unparsed(tmp_path, files, None) == {
        "old.py": f"Python {sys.version_info.major}.{sys.version_info.minor} cannot parse it"
    }


TS_ORDER = """export class Order {
  paid = false;
  shipped = false;

  pay(): void {
    if (this.shipped) throw new Error("already shipped");
    this.paid = true;
  }

  ship(): void {
    if (!this.paid) throw new Error("unpaid");
    this.shipped = true;
  }

  refund(): void {
    this.paid = false;
  }
}
"""
TS_LABEL = """
  label(): string {
    switch (this.status) {
      case "new":
        return "N";
      default:
        return "?";
    }
  }
}
"""


def _ts(tmp_path: Path, srcs: dict[str, str]) -> tuple[list[DiffFile], dict[str, dict[str, Any]]]:
    """The changed files and tsparse.py's reading of them, run with the test interpreter (tree-sitter is a dev
    dependency)."""
    files = _files(tmp_path, srcs)
    parsed = statecheck.ts_parse(tmp_path, files, python=Path(sys.executable))
    assert parsed is not None
    return files, parsed


def test_ts_targets_class_branches_and_distinctions(tmp_path: Path) -> None:
    src = TS_ORDER.removesuffix("}\n") + TS_LABEL
    files, parsed = _ts(tmp_path, {"order.ts": src})
    [t] = statecheck.targets(tmp_path, files, parsed)
    assert (t["id"], t["path"], t["scope"]) == ("s01", "order.ts", "Order")
    assert [f["qualname"] for f in t["functions"]] == ["Order.pay", "Order.ship", "Order.refund", "Order.label"]
    assert t["methods"] == ["Order.pay", "Order.ship", "Order.refund", "Order.label"]
    assert [(b["kind"], b["line"], b["body_line"]) for b in t["branches"]] == [
        ("if_statement", 6, 6),
        ("if_statement", 11, 11),
        ("switch_case", 21, 22),
        ("switch_default", 23, 24),
    ]
    assert {"expr": "this.status", "key": '"new"', "line": 21, "path": "order.ts"} in t["distinctions"]
    assert not t["concurrent"]


def test_ts_targets_skip_tests_and_declarations(tmp_path: Path) -> None:
    files, parsed = _ts(
        tmp_path, {"order.test.ts": TS_ORDER, "__tests__/x.ts": TS_ORDER, "types.d.ts": "export type A = 1;\n"}
    )
    assert parsed == {}
    assert statecheck.targets(tmp_path, files, parsed) == []


def test_ts_module_arrow_functions_and_await_boundaries(tmp_path: Path) -> None:
    src = (
        "let left = 1;\nexport const book = async () => {\n"
        '  if (left === 0) throw new Error("sold out");\n  await charge();\n  left -= 1;\n};\n'
    )
    files, parsed = _ts(tmp_path, {"m.ts": src})
    [t] = statecheck.targets(tmp_path, files, parsed)
    assert (t["scope"], t["methods"], t["concurrent"], t["awaits"]) == ("<module>", ["book"], True, ["m.ts:4"])
    assert t["distinctions"] == [{"expr": "left", "key": "0", "line": 3, "path": "m.ts"}]


def test_ts_flag_branch_off_line(tmp_path: Path) -> None:
    src = (
        "export async function total(subtotal: number, coupon: number): Promise<number> {\n"
        '  if (await client.getBooleanValue("new-coupon-rules", false)) {\n'
        "    return subtotal - coupon;\n"
        "  }\n"
        "  return Math.max(subtotal - coupon, 0);\n"
        "}\n"
    )
    files, parsed = _ts(tmp_path, {"total.ts": src})
    assert statecheck.needed_lines(statecheck.targets(tmp_path, files, parsed), {}) == {"total.ts": {3, 5}}


def test_tsx_and_js_parse(tmp_path: Path) -> None:
    tsx = "export const View = ({ on }: { on: boolean }) => <div>{on ? <b>yes</b> : <i>no</i>}</div>;\n"
    js = 'const fs = require("node:fs");\nclass Box {\n  #open = false;\n  toggle() { this.#open = !this.#open; }\n}\n'
    files, parsed = _ts(tmp_path, {"v.tsx": tsx, "b.js": js})
    assert parsed["v.tsx"]["error"] is None and parsed["b.js"]["error"] is None
    assert parsed["b.js"]["imports"] == ["node:fs"]
    [tb, tv] = statecheck.targets(tmp_path, files, parsed)
    assert (tb["path"], tb["scope"], tb["methods"]) == ("b.js", "Box", ["Box.toggle"])
    assert (tv["scope"], [b["kind"] for b in tv["branches"]]) == ("<module>", ["ternary_expression"])


def test_unparsed_typescript_reasons(tmp_path: Path) -> None:
    files, parsed = _ts(tmp_path, {"bad.ts": "export class {{{\n", "ok.ts": TS_ORDER, "ok.test.ts": TS_ORDER})
    assert statecheck.unparsed(tmp_path, files, parsed) == {"bad.ts": "tree-sitter cannot parse it"}
    assert statecheck.unparsed(tmp_path, files, None) == {
        "bad.ts": "TypeScript parser unavailable (prefetch tsparse)",
        "ok.ts": "TypeScript parser unavailable (prefetch tsparse)",
    }
    assert statecheck.unparsed(tmp_path, files, {**parsed, "ok.ts": {"path": "ok.ts", "error": None}}) == {
        "bad.ts": "tree-sitter cannot parse it",
        "ok.ts": "the TypeScript parser's output for it is malformed",
    }


def _ts_order() -> statecheck.Machine:
    """order() for TS_ORDER in order.ts: same model, TS citations, no observe."""
    m = order()
    for v, line in zip(m["variables"], (2, 3), strict=True):
        v["code"] = f"order.ts:{line}"
        del v["observe"]
    for a, line in zip(m["actions"], (7, 12, 16), strict=True):
        a["code"] = f"order.ts:{line}"
    return m


def test_ts_machine_finds_refund_after_ship(tmp_path: Path) -> None:
    files, parsed = _ts(tmp_path, {"order.ts": TS_ORDER})
    [t] = statecheck.targets(tmp_path, files, parsed)
    m = _machine_of(statecheck.validate_extraction(extraction(_ts_order()), t, wt=tmp_path))
    [v] = statecheck.enumerate_(m)["violations"]
    assert (v["name"], [s["action"] for s in v["trace"]]) == ("ShippedPaid", [None, "pay", "ship", "refund"])
    assert v["trace"][-1]["state"] == {"paid": "false", "shipped": "true"}


@pytest.mark.skipif(not HAS_ES, reason="everystate not installed (arbiter prefetch)")
def test_ts_machine_crosscheck_agrees(tmp_path: Path) -> None:
    m = _ts_order()
    assert statecheck.crosscheck(tmp_path, m, statecheck.enumerate_(m)) is None


def test_ts_target_observe_takes_the_ts_grammar(tmp_path: Path) -> None:
    files, parsed = _ts(tmp_path, {"order.ts": TS_ORDER})
    [t] = statecheck.targets(tmp_path, files, parsed)
    m = _ts_order()
    m["variables"][0]["observe"] = {"expr": "self.paid", "map": BOOL}
    with pytest.raises(F.Invalid, match=r"this\.a\.b, this\.a\.length or this\.a === null"):
        statecheck.validate_extraction(extraction(copy.deepcopy(m)), t, wt=tmp_path)
    m["variables"][0]["observe"] = {"expr": "this.paid", "map": JS_BOOL}
    statecheck.validate_extraction(extraction(m), t, wt=tmp_path)
    for ok in ("this.items.length", "this.owner.id === null"):
        assert statecheck.observe_ok(ok, ts=True)
    for bad in ("this", "this.a()", "this.#a", "this.a[0]", "this.a == null", "globalThis.a", "this.a.b +1"):
        assert not statecheck.observe_ok(bad, ts=True)


def test_code_cites_same_language_files(tmp_path: Path) -> None:
    files, parsed = _ts(tmp_path, {"order.ts": TS_ORDER})
    (tmp_path / "store.ts").write_text("export let db = 1;\n")
    (tmp_path / "store.py").write_text("db = 1\n")
    [t] = statecheck.targets(tmp_path, files, parsed)
    statecheck._code("store.ts:1", t, "variable paid", tmp_path)
    with pytest.raises(F.Invalid, match=r"code must cite order\.ts"):
        statecheck._code("store.py:1", t, "variable paid", tmp_path)


def test_lcov_lines(tmp_path: Path) -> None:
    wt = tmp_path / "wt"
    text = (
        f"TN:\nSF:{wt}/web/src/a.ts\nDA:1,0\nDA:2,2\nDA:x,1\nDA:3\nend_of_record\n"
        "SF:src/b.ts\nDA:5,1,abc\nend_of_record\n"
        "SF:/elsewhere/c.ts\nDA:1,1\nend_of_record\n"
        "SF:../../out.ts\nDA:1,1\nend_of_record\n"
        "DA:9,1\n"
    )
    assert statecheck.lcov_lines(text, wt, "web") == {"web/src/a.ts": {2}, "web/src/b.ts": {5}}


@pytest.mark.parametrize(
    ("script", "want"),
    [("vitest run", "vitest"), ("jest --ci", "jest"), ('node --test "test/*.test.ts"', "node"), ("mocha", None)],
)
def test_ts_runner(script: str, want: str | None) -> None:
    assert tools.ts_runner(script) == want


def test_state_withholds_when_the_ts_parser_is_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run, p = _plan_run(tmp_path)
    (run.path / "wt" / "src").mkdir()
    (run.path / "wt" / "src" / "a.ts").write_text(TS_ORDER)
    p["files"] = [_diff("src/a.ts", range(1, 19), lang=Lang.TYPESCRIPT)]
    monkeypatch.setattr(statecheck, "ts_parse", lambda wt, files: None)
    monkeypatch.delenv("ARBITER_STATE", raising=False)
    pipeline.state(run, p, 1)
    want = ["src/a.ts: not modelled, TypeScript parser unavailable (prefetch tsparse)"]
    assert run.load("state.json")["incomplete"] == want
    assert pipeline._withhold(run) == f"state step incomplete: {want[0]}"


def test_targets_merge_collaborating_classes(tmp_path: Path) -> None:
    files = _files(
        tmp_path,
        {
            "a.py": "class Cart:\n    def __init__(self, inv):\n        self.inv = inv\n\n"
            "    def checkout(self):\n        self.inv.reserve(1)\n",
            "b.py": "class Inventory:\n    def reserve(self, n):\n        self.n = n\n",
        },
    )
    [t] = statecheck.targets(tmp_path, files)
    assert (t["paths"], t["scope"]) == (["a.py", "b.py"], "Cart+Inventory")
    assert {f["path"] for f in t["functions"]} == {"a.py", "b.py"}


def test_targets_do_not_merge_on_common_method_names(tmp_path: Path) -> None:
    files = _files(
        tmp_path,
        {
            "a.py": "class Endpoint:\n    def get(self, request):\n        return request.data.get('x')\n",
            "b.py": "def process(batch):\n    return batch.get('y')\n",
        },
    )
    assert [t["scope"] for t in statecheck.targets(tmp_path, files)] == ["Endpoint", "<module>"]


def test_concurrent_target_needs_actions_at_boundaries(tmp_path: Path) -> None:
    src = "class Pay:\n    async def pay(self):\n        await self.gateway.charge()\n        self.paid = True\n"
    [t] = statecheck.targets(tmp_path, _files(tmp_path, {"m.py": src}))
    assert t["concurrent"] and t["awaits"] == ["m.py:3"]
    m: statecheck.Machine = {
        "name": "Pay",
        "variables": [{"name": "paid", "domain": ["no", "yes"], "init": ["no"], "code": "m.py:4"}],
        "actions": [
            {
                "name": "pay",
                "code": "m.py:4",
                "call": "Pay.pay",
                "guard": [],
                "guard_enforced": True,
                "effect": [{"var": "paid", "to": "yes"}],
                "branches": [],
            }
        ],
        "invariants": [],
    }
    x = {"target": t["id"], "stateless": False, "machine": m, "branch_map": []}
    with pytest.raises(F.Invalid, match="suspension or lock boundary"):
        statecheck.validate_extraction(x, t, wt=tmp_path)


def test_observe_map_must_cover_the_codes_distinctions(tmp_path: Path) -> None:
    src = (
        "class Box:\n    def __init__(self):\n        self.status = 'new'\n\n    def go(self):\n"
        "        if self.status == 'refunded':\n            return 1\n        self.status = 'refunded'\n"
    )
    [t] = statecheck.targets(tmp_path, _files(tmp_path, {"m.py": src}))
    assert {"expr": "self.status", "key": "'refunded'", "line": 6, "path": "m.py"} in t["distinctions"]
    m: statecheck.Machine = {
        "name": "Box",
        "variables": [
            {
                "name": "status",
                "domain": ["new", "refunded"],
                "init": ["new"],
                "code": "m.py:3",
                "observe": {"expr": "self.status", "map": {"'new'": "new"}},
            }
        ],
        "actions": [
            {
                "name": "go",
                "code": "m.py:8",
                "call": "Box.go",
                "guard": [],
                "guard_enforced": True,
                "effect": [{"var": "status", "to": "refunded"}],
                "branches": ["b1"],
            }
        ],
        "invariants": [],
    }
    x = {"target": t["id"], "stateless": False, "machine": m, "branch_map": []}
    with pytest.raises(F.Invalid, match=r"observe\.map has no entry"):
        statecheck.validate_extraction(x, t, wt=tmp_path)
    m["variables"][0]["observe"]["map"]["'refunded'"] = "refunded"
    statecheck.validate_extraction(x, t, wt=tmp_path)


def test_install_zip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tools, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(tools, "BIN", tmp_path / "cache" / "bin")
    tools.BIN.mkdir(parents=True)
    z = tmp_path / "z3.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("pkg/bin/z3", "#!/bin/sh\necho ok\n")
        f.writestr("pkg/bin/libz3.so", "")
    digest = hashlib.sha256(z.read_bytes()).hexdigest()
    msg = tools._install_zip("z3", z.as_uri(), "0" * 64)
    assert msg is not None and msg.startswith("sha256 ")
    assert not (tools.BIN / "z3").exists()
    assert tools._install_zip("z3", z.as_uri(), digest) is None
    assert (tools.BIN / "z3").is_symlink()
    assert subprocess.run([str(tools.BIN / "z3")], capture_output=True, text=True).stdout == "ok\n"


def test_covplugin_separates_objects_that_reuse_an_id(tmp_path: Path) -> None:
    test = (
        "from order import Order\n\n\ndef test_many():\n    for _ in range(50):\n        o = Order()\n        o.pay()\n"
    )
    _, got = _run_plugin(tmp_path, {"order.py": ORDER_SRC, "test_order.py": test}, _order_observe)
    runs = got["traces"]["s01"]
    assert len(runs) == 50
    assert all([o.get("action") for o in run] == [None, "pay"] for run in runs)


def test_observe_spec_skips_merged_targets() -> None:
    assert statecheck.observe_spec(NOWT, TARGET, order())
    assert statecheck.observe_spec(NOWT, {**TARGET, "scope": "Order+Cart"}, order()) == []


@pytest.mark.parametrize(
    "expr", ["self", "self.a()", "self.a[0]", "len(self.a, 1)", "self.a == 1", "self.a is not None", "f(self.a)", "1"]
)
def test_observe_ok_rejects(expr: str) -> None:
    assert not statecheck.observe_ok(expr)


def test_distinction_check_ignores_spelling_of_the_observe_expr() -> None:
    t: statecheck.Target = {**TARGET, "distinctions": [{"expr": "self.paid", "key": "None", "line": 9, "path": P}]}
    x = extraction()
    _machine_of(x)["variables"][0]["observe"]["expr"] = "(self .paid)"
    with pytest.raises(F.Invalid, match=r"observe\.map has no entry"):
        statecheck.validate_extraction(x, t, wt=NOWT)


def test_lasso_accepts_unfair_free_loop_and_rejects_starved_fair_action() -> None:
    m = _live(["ship"])
    pay = {"paid": "true", "shipped": "false"}
    lasso: list[statecheck.Step] = [
        {"action": None, "state": {"paid": "false", "shipped": "false"}},
        {"action": "pay", "state": pay},
        {"action": "refund", "state": {"paid": "false", "shipped": "false"}},
    ]
    assert statecheck._lasso(m, m["liveness"][0], lasso, 1)  # ship is disabled at paid=false: fairness allows it
    stuck = lasso[:2]  # stutter at paid=true forever while ship stays enabled: weak fairness forbids it
    assert not statecheck._lasso(m, m["liveness"][0], stuck, 1)
    assert statecheck._lasso(_live([]), _live([])["liveness"][0], stuck, 1)


def test_gap_and_state_stats() -> None:
    comp: statecheck.Component = {"name": "M", "variables": ["a"], "states": None, "depth": None, "method": ""}
    e: statecheck.Enumeration = {
        "states": None,
        "violations": [],
        "dead_values": [],
        "dead_actions": [],
        "vacuous": [],
        "components": [{**comp, "method": "enumerated", "states": 4}, {**comp, "method": "bounded"}],
        "unenumerated": [],
    }
    msg = statecheck.gap(e)
    assert msg is not None and msg.startswith("bounded (depth 20")
    e["components"].append({**comp, "name": "M_3", "method": "incomplete", "reason": "no checker"})
    assert statecheck.gap(e) == "M_3: no checker"
    from arbiter.eval.common import state_stats, state_totals

    rows = [
        {"status": "modelled", "components": [{"method": "enumerated", "states": 4}], "seconds": 1.25},
        {"status": "stateless", "components": [], "seconds": 0.5},
    ]
    one = state_stats({"state": {"targets": rows, "incomplete": ["x"]}})
    assert one == {
        "targets": 2,
        "status": {"modelled": 1, "stateless": 1},
        "methods": {"enumerated": 1},
        "max_component_states": 4,
        "incomplete": 1,
        "seconds": 1.8,
    }
    assert state_stats(None) == {} and state_stats({"state": None}) == {}
    both = state_totals([one, {}, {**one, "max_component_states": 9}])
    assert (both["targets"], both["incomplete"], both["max_component_states"]) == (4, 2, 9)
    assert both["status"] == {"modelled": 2, "stateless": 2}


def _plan_run(tmp_path: Path) -> tuple[RunDir, Plan]:
    run = RunDir(tmp_path / "run")
    (run.path / "wt" / "shop").mkdir(parents=True)
    (run.path / "wt" / P).write_text("".join(f"line{i}\n" for i in range(1, 30)))
    # shortcut: partial plan, only the keys merge/_model_target/_conform read; build a full Plan if they read more
    p = cast(Plan, {"repo": str(tmp_path), "base": "a" * 12, "head": "b" * 12, "effort": "standard", "files": []})
    return run, p


@pytest.mark.parametrize(
    ("axis", "severity", "want"),
    [
        ("logic", "should-fix", [("logic", "block", ["A1a", "ST"])]),
        ("docs", "nit", [("docs", "nit", ["A1a"]), ("logic", "block", ["ST"])]),
        ("performance", "should-fix", [("performance", "should-fix", ["A1a"]), ("logic", "block", ["ST"])]),
    ],
)
def test_merge_keeps_the_state_violations_severity(
    tmp_path: Path, axis: str, severity: str, want: list[tuple[str, str, list[str]]]
) -> None:
    run, p = _plan_run(tmp_path)
    p |= {
        "units": [
            {
                "id": "u01",
                "lang": Lang.PYTHON,
                "langs": [],
                "files": [],
                "churn": 0,
                "plan_required": False,
                "ranges": {P: [(19, 20)]},
            }
        ],
        "files": [_diff(P, [20], new_start=19, new_count=2)],
    }
    m = order()
    [st] = statecheck.candidates(TARGET, m, statecheck.enumerate_(m), Effort.STANDARD, {P: [(19, 20)]})
    agent = {**st, "axis": axis, "severity": severity, "agent": "A1a", "unit": "u01", "claim": "agent's claim"}
    if axis == "docs":
        agent["rule"] = "R1"  # evolvability findings must name the rule
    run.save("raw.json", [agent])
    run.save("state_raw.json", [st])
    assert [(f["axis"], f["severity"], f["agents"]) for f in pipeline.merge(run, p)] == want


def test_st_lists_own_functions_and_the_ones_the_change_names(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run, p = _plan_run(tmp_path)
    (run.path / "wt" / P).write_text(
        "".join(f"line{i}\n" for i in range(1, 19)) + "    def refund(self):\n        w.run()\n"
    )
    t: statecheck.Target = {**TARGET, "methods": ["Order.pay", "Order.refund", "Worker.run", "Worker.stop", "helper"]}
    calls = _script(monkeypatch, {"ST": [{"target": "nope"}]})
    pipeline._model_target(run, p, t, "")
    assert calls[0][1]["Functions an action may name in call"] == "Order.pay, Order.refund, Worker.run"


def _script(monkeypatch: pytest.MonkeyPatch, replies: dict[str, list[Any]]) -> list[tuple[str, dict[str, Any]]]:
    """Fake agents: each call takes the next scripted reply for its agent and runs arbiter's validator on it."""
    calls: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.setattr(agents, "build_prompt", lambda agent, langs, inputs: (json.dumps(inputs), None))

    def run(
        agent: str, role: str, prompt: str, validate: Callable[[Any], object], **kw: object
    ) -> tuple[object, str | None]:
        calls.append((agent, json.loads(prompt)))
        try:
            return validate(copy.deepcopy(replies[agent].pop(0))), None
        except F.Invalid as e:
            return None, str(e)

    monkeypatch.setattr(agents, "run", run)
    return calls


UNMAPPED = [{"branch": "b1", "stateless": "x"}, {"branch": "b2", "stateless": "x"}]
FAITHFUL = {"target": "s01", "faithful": True, "defects": []}


def test_model_target_repairs_once_each(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run, p = _plan_run(tmp_path)
    monkeypatch.setattr(statecheck, "PY_MAX_STATES", 50)
    monkeypatch.setattr(statecheck, "CHECKER", NOWT)
    monkeypatch.setattr(statecheck, "Z3", NOWT)
    grid = {"target": "s01", "stateless": False, "machine": _grid(False), "branch_map": UNMAPPED}
    bad = {"target": "s01", "faithful": False, "defects": [{"kind": "wrong_guard", "detail": "d", "code": f"{P}:12"}]}
    calls = _script(monkeypatch, {"ST": [grid, grid, grid, grid], "SJ": [bad, FAITHFUL, FAITHFUL, FAITHFUL]})
    r = pipeline._model_target(run, p, TARGET, "")
    assert [a for a, _ in calls] == ["ST", "SJ", "ST", "SJ", "ST", "SJ"]
    assert calls[2][1]["Judge defects"] and "State space" not in calls[2][1]
    assert "component M has more than 50" in calls[4][1]["State space"]
    assert r["status"] == "M: no checker for a component above the cap"
    assert r["status"] not in pipeline.STATE_DONE


def test_conformance_repair(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run, p = _plan_run(tmp_path)

    # arbiter's own search only; the checker is not under test here
    def check(d: Path, m: statecheck.Machine, bounded: bool = True) -> tuple[statecheck.Enumeration, str | None]:
        statecheck._write_module(d, m)
        return statecheck.enumerate_(m), None

    monkeypatch.setattr(statecheck, "check", check)
    verdicts = iter(["fails: Order trace 1: {}", "conforms (1 traces)"])
    monkeypatch.setattr(statecheck, "conform", lambda d, m, tr: next(verdicts))
    first: dict[str, Any] = {
        "status": "modelled",
        "ext": extraction(),
        "enum": None,
        "calls": ["ST@s01", "SJ@s01"],
        "failures": [],
    }
    stateless = {"target": "s01", "stateless": True, "stateless_reason": "no", "machine": None, "branch_map": UNMAPPED}
    calls = _script(monkeypatch, {"ST": [stateless], "SJ": []})
    r = pipeline._conform(run, p, TARGET, first, tr=[[{"state": {}}]], reqs="")
    assert r["status"] == "extraction failed" and r["conformance"].startswith("fails:")
    assert "keep the machine" in r["failures"][0]
    verdicts = iter(["fails: Order trace 1: {}", "conforms (1 traces)"])
    calls = _script(monkeypatch, {"ST": [extraction()], "SJ": [FAITHFUL]})
    r = pipeline._conform(run, p, TARGET, first, tr=[[{"state": {}}]], reqs="")
    assert [a for a, _ in calls] == ["ST", "SJ"] and "Conformance failure" in calls[0][1]
    assert (r["status"], r["conformance"]) == ("modelled", "conforms (1 traces)")
    assert r["calls"] == ["ST@s01", "SJ@s01", "ST@s01", "SJ@s01"]
    merged = pipeline._conform(run, p, {**TARGET, "scope": "Order+Cart"}, first, tr=[], reqs="")
    assert merged["conformance"] == "not observable"


def test_clean_traces_drops_malformed_and_caps(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(statecheck, "MAX_OBS_TRACES", 2)
    ok = {"action": "pay", "state": {"paid": "true"}}
    raw: dict[object, object] = {
        "s01": [[ok, {"state": {"paid": 1}}, "x", {"action": 3, "state": {}}], [], [ok], [ok]],
        "s02": "nope",
        3: [[ok]],
    }
    assert statecheck.clean_traces(raw) == {"s01": [[ok]]}
    assert statecheck.clean_traces([1]) == {}


def test_clean_lines_drops_malformed() -> None:
    files = {"/wt/a.py": "a.py", "/wt/b.py": "b.py"}
    assert statecheck.clean_lines({"/wt/a.py": [1, "2", 3], "/wt/b.py": 1, "/x.py": [4]}, files) == {"a.py": {1, 3}}
    assert statecheck.clean_lines([], files) == {}


def test_covplugin_keeps_action_after_a_raising_helper(tmp_path: Path) -> None:
    # the helper raises out of its own frame, so the old tracer kept its frame id in RAISED for a later pay() to reuse
    src = "def helper():\n    raise KeyError(1)\n\n\n" + ORDER_SRC
    test = "from order import Order, helper\n\n\ndef test_x():\n    for _ in range(50):\n        try:\n"
    test += "            helper()\n        except KeyError:\n            pass\n        o = Order()\n        o.pay()\n"
    _, got = _run_plugin(tmp_path, {"order.py": src, "test_order.py": test}, _order_observe)
    assert all([o.get("action") for o in run] == [None, "pay"] for run in got["traces"]["s01"])


def test_variable_code_cannot_escape_the_worktree_by_symlink(tmp_path: Path) -> None:
    wt, outside = tmp_path / "wt", tmp_path / "secret.py"
    wt.mkdir()
    outside.write_text("x = 1\n")
    (wt / "link.py").symlink_to(outside)
    (wt / "real.py").write_text("x = 1\n")
    x = extraction()
    _machine_of(x)["variables"][0]["code"] = "real.py:1"
    statecheck.validate_extraction(copy.deepcopy(x), TARGET, wt=wt)
    _machine_of(x)["variables"][0]["code"] = "link.py:1"
    with pytest.raises(F.Invalid, match="code must cite"):
        statecheck.validate_extraction(x, TARGET, wt=wt)


def test_too_many_boundaries_allow_only_stateless() -> None:
    t: statecheck.Target = {**TARGET, "concurrent": True, "awaits": [f"{P}:{n}" for n in range(1, 32)]}
    with pytest.raises(F.Invalid, match="only stateless: true can pass"):
        statecheck.validate_extraction(extraction(), t, wt=NOWT)
    stateless = {"target": "s01", "stateless": True, "stateless_reason": "r", "machine": None, "branch_map": UNMAPPED}
    assert statecheck.validate_extraction(stateless, t, wt=NOWT)["stateless"]


@pytest.mark.skipif(shutil.which("bwrap") is None, reason="bwrap not installed")
def test_sandbox_mounts_tool_dirs_read_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from arbiter import sandbox

    cache = tmp_path / "cache"
    for sub in ("bin", "z3", "cov"):
        (cache / sub).mkdir(parents=True)
    monkeypatch.setattr(sandbox, "CACHE", cache)
    run = tmp_path / "run"
    run.mkdir()
    argv = sandbox.bwrap_argv(run, run, net=False)

    def writes(path: Path) -> bool:
        return subprocess.run([*argv, "/bin/sh", "-c", f"touch {path}"], capture_output=True).returncode == 0

    assert not writes(cache / "bin" / "everystate")
    assert not writes(cache / "z3" / "z3")
    assert writes(cache / "cov" / "out.json")


def test_methods_cover_every_function_of_the_target_files(tmp_path: Path) -> None:
    src = (
        "class Worker:\n    def run(self):\n        return 1\n\n\n"
        "class Pool:\n    def submit(self):\n        self.n = 1\n\n\ndef helper():\n    return 2\n"
    )
    files = _files(tmp_path, {"m.py": src})
    files[0]["hunks"][0]["added"] = [(8, "")]  # only Pool.submit changed
    [t] = statecheck.targets(tmp_path, files)
    assert t["scope"] == "Pool"
    assert t["methods"] == ["Worker.run", "Pool.submit", "helper"]


def test_observe_spec_watches_only_the_targets_own_calls() -> None:
    m = order()
    m["actions"][2]["call"] = "Worker.run"
    [entry] = statecheck.observe_spec(NOWT, TARGET, m)
    assert entry["calls"] == {"Order.pay": "pay", "Order.ship": "ship"}


def test_observe_spec_module_scope_watches_module_functions_only() -> None:
    m = order()
    m["actions"][0]["call"], m["actions"][1]["call"], m["actions"][2]["call"] = "helper", "Worker.run", "helper"
    [entry] = statecheck.observe_spec(NOWT, {**TARGET, "scope": "<module>"}, m)
    assert entry["calls"] == {"helper": None}  # two actions on one call: the action is unknown


def test_unwatched_worker_step_is_its_own_observation(tmp_path: Path) -> None:
    src = ORDER_SRC + "\n    def refund(self):\n        self.paid = False\n\n\ndef worker_pay(o):\n    o.paid = True\n"
    test = "from order import Order, worker_pay\n\n\ndef test_x():\n    o = Order()\n    o.refund()\n"
    test += "    worker_pay(o)\n    o.ship()\n"
    m = order()
    m["actions"][0]["call"] = "worker_pay"  # pay runs on a worker outside the class: not watched

    def spec(proj: Path) -> list[dict[str, Any]]:
        return statecheck.observe_spec(proj, {**TARGET, "paths": ["order.py"]}, m)

    _, got = _run_plugin(tmp_path, {"order.py": src, "test_order.py": test}, spec)
    [run] = got["traces"]["s01"]
    assert run == [
        {"state": {"paid": "false", "shipped": "false"}},
        {"action": "refund", "state": {"paid": "false", "shipped": "false"}},
        {"state": {"paid": "true", "shipped": "false"}},
        {"action": "ship", "state": {"paid": "true", "shipped": "true"}},
    ]
    if HAS_ES:
        assert statecheck.conform(tmp_path, m, [run]) == "conforms (1 traces)"


def test_component_without_actions_renders_and_agrees(tmp_path: Path) -> None:
    m = order()
    m["variables"].append({"name": "mode", "domain": ["pipe", "kafka"], "init": ["pipe", "kafka"], "code": f"{P}:8"})
    e = statecheck.enumerate_(m)
    assert e["states"] == 4 * 2
    tla = statecheck.render_tla(statecheck.components(m)[1])[0]
    assert "Next == FALSE\n" in tla
    if HAS_ES:
        assert statecheck.check(tmp_path, m)[1] is None


@pytest.mark.parametrize(("rejections", "status"), [(2, "stateless"), (3, "unfaithful model")])
def test_model_target_judge_repairs_twice(
    rejections: int, status: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run, p = _plan_run(tmp_path)
    st = {"target": "s01", "stateless": True, "stateless_reason": "no state outlives a call", "branch_map": UNMAPPED}
    bad = {
        "target": "s01",
        "faithful": False,
        "defects": [{"kind": "wrong_stateless", "detail": "d", "code": f"{P}:12"}],
    }
    calls = _script(monkeypatch, {"ST": [st] * 3, "SJ": [bad] * rejections + [FAITHFUL] * (3 - rejections)})
    r = pipeline._model_target(run, p, TARGET, "")
    assert [a for a, _ in calls] == ["ST", "SJ"] * 3
    assert all(c["Judge defects"] for a, c in calls[2:] if a == "ST")
    assert r["status"] == status


def test_module_scopes_merge_only_within_their_file(tmp_path: Path) -> None:
    files = _files(
        tmp_path,
        {
            "cli.py": "import pipeline\n\ndef main(a):\n    if a:\n        return pipeline.run_all(a)\n",
            "pipeline.py": "def run_all(a):\n    if a > 1:\n        return 2\n",
        },
    )
    assert [(t["paths"], t["scope"]) for t in statecheck.targets(tmp_path, files)] == [
        (["cli.py"], "<module>"),
        (["pipeline.py"], "<module>"),
    ]


def test_verdict_citation_keeps_the_first_line_of_a_range() -> None:
    v = {
        "target": "s01",
        "faithful": False,
        "defects": [{"kind": "wrong_guard", "detail": "d", "code": "`a.py:12-14`"}],
    }
    assert statecheck.validate_verdict(v, TARGET)["defects"][0]["code"] == "a.py:12"
    bad = {"target": "s01", "faithful": False, "defects": [{"kind": "wrong_guard", "detail": "d", "code": "gate()"}]}
    with pytest.raises(F.Invalid, match="got 'gate\\(\\)'"):
        statecheck.validate_verdict(bad, TARGET)


PURE = """LIMIT = 3
CACHE = {}


def pure(f, n):
    d = {}
    d["x"] = n
    f["severity"] = "low"
    if n > LIMIT:
        return d
    return f


def shadow(CACHE):
    if CACHE:
        CACHE["k"] = 1
"""


def _module_target(tmp_path: Path, src: str) -> statecheck.Target:
    (tmp_path / "m.py").write_text(src)
    return {**TARGET, "path": "m.py", "paths": ["m.py"], "scope": "<module>", "functions": []}


@pytest.mark.parametrize(
    ("src", "want"),
    [
        (PURE, []),  # parameters and locals, even one named like a module global, are not module state
        ("import os\n\ndef env(a):\n    os.environ['A'] = a\n", ["m.py:4 os.environ['A']"]),
        ("REG = []\n\ndef reg(x):\n    REG.append(x)\n", ["m.py:4 REG"]),
        ("N = 0\n\ndef bump():\n    global N\n    N += 1\n", ["m.py:4 global N"]),
        (
            "C = {}\n\ndef unpack(v):\n    C['a'], n = v, 1\n    for C[0] in v:\n        pass\n",
            ["m.py:4 C['a']", "m.py:5 C[0]"],
        ),
        # an unchanged helper writes the state: the whole file counts, not only the changed functions
        ("S = set()\n\ndef changed(x):\n    return _helper(x)\n\ndef _helper(x):\n    S.add(x)\n", ["m.py:7 S"]),
        (
            "try:\n    import yaml\nexcept ImportError:\n    yaml = None\n\ndef f():\n    yaml.x = 1\n",
            ["m.py:7 yaml.x"],
        ),
        ("def g(k):\n    globals()[k] = 1\n", ["m.py:2 globals()"]),
        ("import sys\n\ndef s():\n    setattr(sys, 'flag', 1)\n", ["m.py:4 sys"]),
        ("R = {}\n\ndef f():\n    R[0] = 1\n    def g():\n        R = 2\n        return R\n", ["m.py:4 R[0]"]),
        ("try:\n    pass\nexcept Exception:\n    import json\n\ndef f():\n    json.x = 1\n", ["m.py:7 json.x"]),
        ("L = []\nadd = lambda x: L.append(x)\n", ["m.py:2 L"]),
        ("def v(k):\n    vars()[k] = 1\n", ["m.py:2 vars()"]),
    ],
)
def test_module_writes(tmp_path: Path, src: str, want: list[str]) -> None:
    t = _module_target(tmp_path, src)
    assert sorted(statecheck.module_writes(tmp_path, t) or []) == want
    assert statecheck.module_writes(tmp_path, {**t, "scope": "Order"}) is None  # classes are always modelled


QUIET = "class {name}:\n    def get(self, x):\n        y = x + 1\n        return y\n"
BUSY = "class Busy:\n    def step(self):\n        if self.state == 'idle':\n            self.state = 'run'\n"


def _state_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, srcs: dict[str, str], churn: dict[str, int], cap: str
) -> tuple[RunDir, list[str]]:
    """state() over srcs with fake modelling: returns the run and the scopes sent to the agents, in order."""
    run, p = _plan_run(tmp_path)
    p["files"] = [f | {"churn": churn.get(f["path"], 0)} for f in _files(run.path / "wt", srcs)]
    p["tools"] = []
    seen: list[str] = []

    def model(run: RunDir, p: Plan, t: statecheck.Target, reqs: str) -> dict[str, Any]:
        seen.append(t["scope"])
        return {"status": "judge failed", "ext": None, "enum": None}

    monkeypatch.setattr(pipeline, "_model_target", model)
    monkeypatch.setenv("ARBITER_STATE", "enforce")
    monkeypatch.setenv("ARBITER_STATE_MAX_TARGETS", cap)
    pipeline.state(run, p, 1)
    return run, seen


def test_state_models_the_likeliest_stateful_targets_first_and_stateless_modules_free(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    srcs = {
        "a_pure.py": PURE,
        "b_small.py": QUIET.format(name="Small"),
        "c_big.py": QUIET.format(name="Big"),
        "d_busy.py": BUSY,
    }
    run, seen = _state_run(tmp_path, monkeypatch, srcs, {"b_small.py": 5, "c_big.py": 50, "d_busy.py": 1}, "2")
    # signs of state beat churn, churn breaks ties; the stateless module needs no agent and no cap slot
    assert seen == ["Busy", "Big"]
    st = run.load("state.json")
    assert {r["path"]: r["status"] for r in st["targets"]} == {
        "a_pure.py": "stateless",
        "b_small.py": "not modelled (cap 2)",
        "c_big.py": "judge failed",
        "d_busy.py": "judge failed",
    }
    assert [x for x in st["incomplete"] if "a_pure" in x] == []
    assert "b_small.py: not modelled (cap 2)" in "\n".join(st["incomplete"])


def test_state_with_only_stateless_modules_is_complete(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    srcs = {f"m{i}.py": PURE for i in range(3)}
    run, seen = _state_run(tmp_path, monkeypatch, srcs, {}, "1")
    assert seen == []
    st = run.load("state.json")
    assert [r["status"] for r in st["targets"]] == ["stateless"] * 3
    assert not [x for x in st["incomplete"] if "not modelled" in x]


@pytest.mark.parametrize("cap", ["0", "-1", "x", ""])
def test_state_rejects_a_bad_target_cap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cap: str) -> None:
    with pytest.raises(ArbiterExit) as e:
        _state_run(tmp_path, monkeypatch, {"m.py": PURE}, {}, cap)
    assert e.value.code == 2


@pytest.mark.parametrize(
    ("line", "hits"),
    [
        ("        self.state = 'run'", 1),
        ("    this.count += 1;", 1),
        ("        self.items[k] = v", 1),
        ("    this.cache ??= new Map();", 1),
        ("        if self.paid == other.paid:", 0),
        ("        return self.a <= self.b", 0),
        ("    global N", 1),
        ("    } else if (status === 'open') {", 1),
        ("    while phase != DONE:", 1),
        ("        y = x + 1", 0),
    ],
)
def test_state_signal_counts_static_signs_of_state(tmp_path: Path, line: str, hits: int) -> None:
    (tmp_path / "m.py").write_text(f"def f():\n{line}\n")
    fn: statecheck.Fn = {"qualname": "f", "path": "m.py", "lo": 1, "hi": 2}
    t: statecheck.Target = {**TARGET, "path": "m.py", "paths": ["m.py"], "functions": [fn]}
    assert statecheck.state_signal(tmp_path, t, None) == hits
    assert statecheck.state_signal(tmp_path, t, ["m.py:2 N", "m.py:2 M"]) == hits + 2  # module-level writes add


def test_tests_not_run_names_the_sandbox_failure(tmp_path: Path) -> None:
    run, p = _plan_run(tmp_path)
    p["tools"] = [ToolSpec(name="pytest", kind=ToolKind.TEST, cmd=["pytest"], available=True)]
    note = "dependency fetch failed on HEAD: .: cargo fetch --locked -> exit 101"
    run.save("sandbox.json", {"status": "unavailable", "notes": [note], "fetch": []})
    tr = pipeline._trace_tests(run, p, {P: {1}}, [])
    assert tr.status == f"not run: sandbox unavailable ({note})"


# ---------------------------------------------------------------- T-55a, T-56, T-52, T-59, T-60, T-61, T-58 P6

PY_ORDER = """class Order:
    def __init__(self):
        self.paid = False
        self.shipped = False

    def pay(self):
        if self.shipped:
            raise ValueError("already shipped")
        self.paid = True

    def ship(self):
        if not self.paid:
            raise ValueError("unpaid")
        self.shipped = True

    def refund(self):
        if self.shipped:
            raise ValueError("already shipped")
        self.paid = False
"""
PY_ORDER_BUGGY = PY_ORDER.replace(
    '    def refund(self):\n        if self.shipped:\n            raise ValueError("already shipped")\n',
    "    def refund(self):\n",
)
RESEARCH = Path(__file__).parent.parent / "research" / "examples"
FASTCHECK = RESEARCH / "property-tests" / "ts-order-model"
HAS_FASTCHECK = shutil.which("node") is not None and (FASTCHECK / "node_modules" / "fast-check").is_dir()


def _py_order(src: str, refund_guard: list[statecheck.Cond] | None, ship_enforced: bool = True) -> statecheck.Machine:
    """order() citing PY_ORDER's lines in order.py."""
    m = order(refund_guard, ship_enforced)
    for v, line in zip(m["variables"], (3, 4), strict=True):
        v["code"] = f"order.py:{line}"
    lines = src.splitlines()
    for a in m["actions"]:
        n = next(i for i, x in enumerate(lines, 1) if x.strip() == f"def {a['name']}(self):")
        a["code"] = f"order.py:{next(i for i, x in enumerate(lines[n:], n + 1) if x.strip().startswith('self.'))}"
    return m


def test_guard_mutants_targets_enforced_changed_guard(tmp_path: Path) -> None:
    [t] = statecheck.targets(tmp_path, _files(tmp_path, {"order.py": PY_ORDER}))
    m = _py_order(PY_ORDER, GUARDED, ship_enforced=False)
    # the tests ran ship's and refund's guards; pay's guard (line 7) never ran, ship's (line 12) is unenforced
    mutants = statecheck.guard_mutants(tmp_path, t, m, {"order.py": {12, 17}})
    assert [(x["line"], x["kind"], x["action"]) for x in mutants] == [
        (17, "false", "refund"),
        (17, "removed", "refund"),
    ]
    false, removed = (x["text"].splitlines() for x in mutants)
    assert false[16] == "        if False:" and false[17] == lines_of(PY_ORDER)[17]
    assert removed[16] == "        pass" and removed[17] == "        self.paid = False"
    for x in mutants:
        compile(x["text"], "order.py", "exec")  # a mutant that does not parse would be killed by a syntax error


def lines_of(src: str) -> list[str]:
    return src.splitlines()


def test_guard_mutants_typescript(tmp_path: Path) -> None:
    src = TS_ORDER.replace("  refund(): void {\n", '  refund(): void {\n    if (this.shipped) throw new Error("no");\n')
    files, parsed = _ts(tmp_path, {"order.ts": src})
    [t] = statecheck.targets(tmp_path, files, parsed)
    m = _ts_order()
    m["actions"][2]["guard"], m["actions"][2]["code"] = GUARDED, "order.ts:17"
    mutants = statecheck.guard_mutants(tmp_path, t, m, {"order.ts": {16}})
    assert [(x["line"], x["kind"]) for x in mutants] == [(16, "false"), (16, "removed")]
    assert "    if (false) throw" in mutants[0]["text"]
    assert mutants[1]["text"].splitlines()[15:17] == ["    ", "    this.paid = false;"]


SUBSCRIPTION: statecheck.Machine = {
    "name": "Subscription",
    "variables": [{"name": "status", "domain": ["active", "cancelled"], "init": ["active"], "code": f"{P}:6"}],
    "actions": [
        {
            "name": "cancel",
            "code": f"{P}:12",
            "call": "Order.pay",
            "guard": [{"var": "status", "in": ["active"]}],
            "guard_enforced": True,
            "effect": [{"var": "status", "to": "cancelled"}],
            "branches": ["b1"],
        },
        {
            "name": "resume",
            "code": f"{P}:17",
            "call": "Order.ship",
            "guard": [],
            "guard_enforced": True,
            "effect": [{"var": "status", "to": "active"}],
            "branches": ["b2"],
        },
    ],
    "invariants": [],
    "steps": [
        {
            "name": "NoResume",
            "when": [{"var": "status", "in": ["cancelled"]}],
            "then": [{"var": "status", "in": ["active"]}],
            "source": "a cancelled subscription stays cancelled",
        }
    ],
}


def test_enumerate_action_property() -> None:
    [v] = statecheck.enumerate_(SUBSCRIPTION)["violations"]
    assert (v["kind"], v["name"]) == ("step", "NoResume")
    assert [s["action"] for s in v["trace"]] == [None, "cancel", "resume"]
    assert v["trace"][-1]["state"] == {"status": "active"}
    fixed = copy.deepcopy(SUBSCRIPTION)
    fixed["actions"][1]["guard"] = [{"var": "status", "in": ["active"]}]
    assert statecheck.enumerate_(fixed)["violations"] == []
    [c] = statecheck.candidates(
        TARGET, SUBSCRIPTION, statecheck.enumerate_(SUBSCRIPTION), Effort.STANDARD, {P: [(1, 99)]}
    )
    f = F.validate_candidate(c)
    assert f["claim"].startswith("state machine Subscription: step NoResume (a cancelled subscription stays cancelled)")
    assert "resume() goes from status=cancelled to status=active" in f["claim"]


def test_render_tla_steps() -> None:
    tla, cfg = statecheck.render_tla(SUBSCRIPTION)
    assert 'Step_NoResume == [][(status \\in {"cancelled"}) => ~((status \\in {"active"})\')]_vars\n' in tla
    assert cfg.endswith("PROPERTY Step_NoResume\nCHECK_DEADLOCK FALSE\n")


@pytest.mark.skipif(not HAS_ES, reason="everystate not installed")
def test_crosscheck_agrees_on_action_property(tmp_path: Path) -> None:
    assert statecheck.crosscheck(tmp_path, SUBSCRIPTION, statecheck.enumerate_(SUBSCRIPTION)) is None
    e = statecheck.enumerate_(SUBSCRIPTION)
    e["violations"] = []
    assert (statecheck.crosscheck(tmp_path, SUBSCRIPTION, e) or "").startswith("checker disagreement: action-property")


def test_validate_extraction_rejects_bad_steps() -> None:
    m = order()
    m["steps"] = [{"name": "S", "when": [{"var": "nope", "in": ["true"]}], "then": [], "source": "s"}]
    with pytest.raises(F.Invalid, match="step S when: var must name a variable"):
        statecheck.validate_extraction(extraction(m), TARGET, wt=NOWT)
    m["steps"] = [{"name": "S", "when": [{"var": "paid", "in": ["true"]}], "then": [], "source": "s"}]
    with pytest.raises(F.Invalid, match="step S: then must be non-empty"):
        statecheck.validate_extraction(extraction(m), TARGET, wt=NOWT)
    m["steps"] = [{"name": "pay", "when": m["steps"][0]["when"], "then": m["steps"][0]["when"], "source": "s"}]
    with pytest.raises(F.Invalid, match="must be unique"):
        statecheck.validate_extraction(extraction(m), TARGET, wt=NOWT)


def test_transition_tests_cover_every_edge() -> None:
    m = order()
    tests = statecheck.transition_tests(m)
    order_, _ = statecheck._bfs(m, guards=True)
    idx = statecheck._idx(m)
    edges = {(s, a["name"]) for s in order_ for a in m["actions"] if statecheck._holds(a["guard"], s, idx)}
    applies = [x for x in tests if x["expect"] == "applies"]
    assert len(applies) == len(edges) == 8
    # every guard here is enforced: the 4 states x 3 actions not applying are refusals
    assert len(tests) == 4 * 3
    acts = {a["name"]: a for a in m["actions"]}
    for x in tests:
        s = tuple(v["init"][0] for v in m["variables"])
        for name in x["calls"][:-1]:
            s = statecheck._apply(acts[name], s, idx)
        assert dict(zip(idx, s, strict=True)) == x["state"]
        assert statecheck._holds(acts[x["action"]]["guard"], s, idx) == (x["expect"] == "applies")


def _hypothesis_run(tmp_path: Path, src: str, m: statecheck.Machine) -> subprocess.CompletedProcess[str]:
    [t] = statecheck.targets(tmp_path, _files(tmp_path, {"order.py": src}))
    text = statecheck.render_hypothesis(m, t)
    assert text is not None
    (tmp_path / "test_arbiter_state_s01.py").write_text(text)
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_arbiter_state_s01.py"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=300,
    )


def test_render_hypothesis_finds_invariant_violation(tmp_path: Path) -> None:
    bad = _hypothesis_run(tmp_path / "bad", PY_ORDER_BUGGY, _py_order(PY_ORDER_BUGGY, None))
    assert bad.returncode == 1 and "ShippedPaid broken" in bad.stdout
    assert F.RUNG_SIGNAL[Rung.E6].search(bad.stdout)
    good = _hypothesis_run(tmp_path / "good", PY_ORDER, _py_order(PY_ORDER, GUARDED))
    assert good.returncode == 0, good.stdout


def test_render_hypothesis_needs_observed_python_class() -> None:
    m = order()
    del m["variables"][1]["observe"]  # shipped is read by guards and the invariant
    assert statecheck.render_hypothesis(m, TARGET) is None
    assert statecheck.render_hypothesis(order(), {**TARGET, "scope": "Order+Cart"}) is None
    assert statecheck.render_hypothesis(order(), {**TARGET, "path": "order.ts", "paths": ["order.ts"]}) is None


TS_TARGET: statecheck.Target = {**TARGET, "path": "order.ts", "paths": ["order.ts"]}


def test_render_fastcheck_matches_example_shape() -> None:
    text = statecheck.render_fastcheck(order(GUARDED), TS_TARGET)
    assert text is not None
    assert "class Refund implements fc.Command<Model, Real>" in text
    assert "class RefundRejected implements fc.Command<Model, Real>" in text
    assert "function checkInvariants(r: Real)" in text and "checkInvariants(r);" in text
    assert "{ seed: 42 }" in text and "fc.commands(cmds, { maxCommands: 10 })" in text
    assert 'import { Order as Impl } from "./order.ts";' in text
    assert '["false"].includes(String(m["shipped"]))' in text
    m = order()
    del m["variables"][0]["observe"]
    m["variables"][0]["code"] = "getPaid()"
    assert statecheck.render_fastcheck(m, TS_TARGET) is None


def _fastcheck_run(tmp_path: Path, impl: str, m: statecheck.Machine) -> subprocess.CompletedProcess[str]:
    tmp_path.mkdir()
    shutil.copy(FASTCHECK / impl, tmp_path / "order.ts")
    shutil.copy(FASTCHECK / "package.json", tmp_path / "package.json")
    (tmp_path / "node_modules").symlink_to(FASTCHECK / "node_modules")
    text = statecheck.render_fastcheck(m, TS_TARGET)
    assert text is not None
    (tmp_path / "arbiter_state_s01.test.ts").write_text(text)
    return subprocess.run(
        ["node", "--test", "arbiter_state_s01.test.ts"], cwd=tmp_path, capture_output=True, text=True, timeout=300
    )


@pytest.mark.skipif(not HAS_FASTCHECK, reason="node or fast-check missing (npm ci in research/.../ts-order-model)")
def test_render_fastcheck_finds_refund_bug(tmp_path: Path) -> None:
    bad = _fastcheck_run(tmp_path / "bad", "order_buggy.ts", order())
    assert bad.returncode == 1 and "Property failed" in bad.stdout + bad.stderr, bad.stdout
    assert "ShippedPaid broken" in bad.stdout + bad.stderr
    good = _fastcheck_run(tmp_path / "good", "order_fixed.ts", order(GUARDED))
    assert good.returncode == 0, good.stdout + good.stderr


def test_invariant_check_emits_icontract(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib

    import icontract

    m = order()
    snippet = statecheck.invariant_check(TARGET, m, m["invariants"][0])
    assert snippet is not None and "self.shipped" in snippet and "self.paid" in snippet
    # applied the way a developer would: the decorator on the class, in a real file (icontract reads its source)
    (tmp_path / "checked_order.py").write_text("import icontract\n\n\n" + snippet + "\n" + PY_ORDER_BUGGY)
    monkeypatch.syspath_prepend(str(tmp_path))
    o = importlib.import_module("checked_order").Order()
    o.pay()
    o.ship()
    with pytest.raises(icontract.ViolationError, match="ShippedPaid"):
        o.refund()
    [c] = statecheck.candidates(TARGET, m, statecheck.enumerate_(m), Effort.STANDARD, {P: [(19, 20)]})
    assert c["fix"].startswith("suggestion (never applied by arbiter)") and snippet in c["fix"]


def test_invariant_check_matches_string_values_by_repr(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Map keys are repr(v) (covplugin's record), so a string state must be compared as repr, not str."""
    import importlib

    import icontract

    inv: Any = {"name": "NeverLocked", "forbid": [{"var": "state", "in": ["locked"]}], "source": "spec"}
    state: Any = {
        "name": "state",
        "domain": ["open", "locked"],
        "observe": {"expr": "self.state", "map": {"'open'": "open", "'locked'": "locked"}},
    }
    m: Any = {"name": "Door", "variables": [state], "invariants": [inv]}
    snippet = statecheck.invariant_check(TARGET, m, inv)
    assert snippet is not None
    src = (
        "class Door:\n    def __init__(self):\n        self.state = 'open'\n\n"
        "    def lock(self):\n        self.state = 'locked'\n"
    )
    (tmp_path / "door_mod.py").write_text("import icontract\n\n\n" + snippet + "\n" + src)
    monkeypatch.syspath_prepend(str(tmp_path))
    with pytest.raises(icontract.ViolationError, match="NeverLocked"):
        importlib.import_module("door_mod").Door().lock()


def test_invariant_check_skips_unobserved() -> None:
    m = order()
    del m["variables"][0]["observe"]
    assert statecheck.invariant_check(TARGET, m, m["invariants"][0]) is None
    assert statecheck.invariant_check(TS_TARGET, order(), order()["invariants"][0]) is None
    [c] = statecheck.candidates(TARGET, m, statecheck.enumerate_(m), Effort.STANDARD, {P: [(19, 20)]})
    assert "icontract" not in c["fix"] and "one variant per state" in c["fix"]


def test_candidates_suggest_one_variant_per_state_for_a_flag_machine() -> None:
    m = order()
    e = statecheck.enumerate_(m)
    [c] = statecheck.candidates(TARGET, m, e, Effort.STANDARD, {P: [(19, 20)]})
    assert all(s in c["fix"] for s in ("paid, shipped", "one variant per state", "assert_never"))
    [c] = statecheck.candidates(TS_TARGET, m, e, Effort.STANDARD, {"order.ts": [(19, 20)]})
    assert "assertNever" in c["fix"]


def test_flag_bag_needs_a_flag_and_a_second_flag_or_optional_field() -> None:
    m: Any = {
        "variables": [
            {"name": "paid", "domain": ["false", "true"]},
            {
                "name": "state",
                "domain": ["open", "locked"],
                "observe": {"expr": "self.state", "map": {"'open'": "open"}},
            },
        ]
    }
    assert statecheck.flag_bag(m) == []
    m["variables"][1]["domain"].append("None")
    assert statecheck.flag_bag(m) == ["paid", "state"]


def test_candidates_concurrent_idea_names_scheduler() -> None:
    m = order()
    e = statecheck.enumerate_(m)
    [c] = statecheck.candidates({**TARGET, "concurrent": True}, m, e, Effort.STANDARD, {P: [(19, 20)]})
    assert "controlled scheduler" in c["proof_plan"]["idea"]
    [c] = statecheck.candidates(TARGET, m, e, Effort.STANDARD, {P: [(19, 20)]})
    assert "controlled scheduler" not in c["proof_plan"]["idea"]


def _research_traces(name: str) -> list[list[dict[str, Any]]]:
    raw = json.loads((RESEARCH / "observability-rollout-traces" / "ts-conform" / name).read_text())
    return statecheck.clean_traces({"s01": raw})["s01"]


def test_untested_guards_names_refund() -> None:
    # run a: the seeded tests never call refund (or pay) on a shipped order
    assert statecheck.untested_guards(order(GUARDED), _research_traces("traces-seeded.json")) == ["pay", "refund"]


def test_untested_guards_silent_when_refused() -> None:
    # run b: the lifecycle test's refused refund on a shipped order is an unlabelled step that changed nothing
    assert statecheck.untested_guards(order(GUARDED), _research_traces("traces-fixed.json")) == []
    m = order(GUARDED)
    del m["variables"][1]["observe"]  # a guard over an unobserved variable cannot be judged
    assert statecheck.untested_guards(m, []) == ["ship"]


TS_FLOW_TEST = """import { test } from "node:test";
import { Order } from "./order.ts";

test("flow", () => {
  const o = new Order();
  o.pay();
  o.ship();
  try {
    o.refund();
  } catch {}
});
"""


def _ts_conform(tmp_path: Path, src: str, guard: list[statecheck.Cond]) -> str:
    files, parsed = _ts(tmp_path, {"order.ts": src})
    (tmp_path / "order.test.ts").write_text(TS_FLOW_TEST)
    [t] = statecheck.targets(tmp_path, files, parsed)
    m = _ts_order()
    m["actions"][2]["guard"] = guard
    m["actions"][2]["branches"] = [b["id"] for b in t["branches"]][2:]  # the fixed refund's own guard
    for v in m["variables"]:
        v["observe"] = {"expr": f"this.{v['name']}", "map": JS_BOOL}
    m = _machine_of(statecheck.validate_extraction(extraction(m), t, wt=tmp_path))
    (spec := tmp_path / "observe.json").write_text(json.dumps(statecheck.observe_spec(tmp_path, t, m)))
    (out := tmp_path / "out").mkdir()
    env = {**os.environ, "ARBITER_OBSERVE": str(spec), "ARBITER_OBSERVE_OUT": str(out)}
    hook = Path(statecheck.__file__).with_name("tsobserve.mjs")
    p = subprocess.run(
        ["node", "--import", str(hook), "--test", "order.test.ts"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert p.returncode == 0, p.stdout + p.stderr
    traces = statecheck.clean_traces(statecheck.ts_traces(out))["s01"]
    return statecheck.conform(tmp_path / "out", m, traces)


@pytest.mark.skipif(not (HAS_ES and shutil.which("node")), reason="everystate or node not installed")
def test_conform_ts_trace(tmp_path: Path) -> None:
    assert _ts_conform(tmp_path / "08", TS_ORDER, []) == "violated: ShippedPaid by trace 1"
    fixed = TS_ORDER.replace(
        "  refund(): void {\n", '  refund(): void {\n    if (this.shipped) throw new Error("no");\n'
    )
    assert _ts_conform(tmp_path / "09", fixed, GUARDED) == "conforms (1 traces)"


def test_render_lean_states_each_property() -> None:
    m = copy.deepcopy(order(GUARDED, ship_enforced=False))
    m["steps"] = [
        {
            "name": "NoUnship",
            "when": [{"var": "shipped", "in": ["true"]}],
            "then": [{"var": "shipped", "in": ["false"]}],
            "source": "shipping is final",
        }
    ]
    text = statecheck.render_lean(m)
    assert "structure State where\n  paid : Fin 2\n  shipped : Fin 2\n" in text
    assert "def Initial (s : State) : Prop :=\n  (s.paid = 0) /\\ (s.shipped = 0)\n" in text
    assert "  | refund (s : State) (h : (s.shipped = 0)) : Step s { s with paid := 0 }" in text
    assert "theorem inv_ShippedPaid : ∀ s, Reachable s → ¬ ((s.shipped = 1) /\\ (s.paid = 0)) := by" in text
    assert "theorem pre_ship : ∀ s, Reachable s → (s.paid = 1) := by" in text
    assert (
        "theorem step_NoUnship : ∀ s t, Reachable s → Step s t → s ≠ t → (s.shipped = 1) → ¬ ((t.shipped = 0))" in text
    )
    assert text.startswith("-- Generated by arbiter from state machine Order") and text.endswith("end Order\n")


def test_pure_functions_picks_changed_typed_stateless_functions(tmp_path: Path) -> None:
    base = (
        "TOTAL = []\n\n\ndef price(n: int) -> int:\n    return n * 2\n\n\n"
        "def log(n: int) -> None:\n    TOTAL.append(n)\n\n\ndef untyped(n):\n    return n\n"
    )
    head = base.replace("return n * 2", "return n + n").replace("TOTAL.append(n)", "TOTAL.append(n + 1)")
    head = head.replace("return n\n", "return n + 0\n") + "\n\ndef new(n: int) -> int:\n    return n\n"
    [f] = _files(tmp_path, {"m.py": head})
    # price is pure and typed; log writes module state; untyped has no annotations; new has no base version
    assert statecheck.pure_functions(tmp_path, f, base) == [("price", 4)]
    assert statecheck.pure_functions(tmp_path, f, "def (") == []


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("refactor(core): split parser", True),
        ("fix: x\nNo behaviour change intended", True),
        ("behavior-preserving cleanup", True),
        ("fix: refactor the retry so timeouts fire", False),
        ("feat: change pricing", False),
    ],
)
def test_no_change_claim(text: str, said: bool) -> None:
    assert bool(pipeline.NO_CHANGE.search(text)) is said


@pytest.mark.parametrize(
    ("timed_out", "exit_code", "stdout", "want"),
    [
        (True, -9, "", ["m.py:4 price: timed out (exec x1)"]),
        (False, 2, "Traceback (most recent call last):", ["m.py:4 price: exit 2 (exec x1)"]),
        (False, 0, "", []),
    ],
)
def test_behaviour_counts_an_unfinished_crosshair_run_as_not_checked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, timed_out: bool, exit_code: int, stdout: str, want: list[str]
) -> None:
    base = "def price(n: int) -> int:\n    return n * 2\n"
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "m.py").write_text(base)
    for cmd in (["init", "-q"], ["add", "m.py"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "a"]):
        subprocess.run(["git", "-C", str(repo), *cmd], check=True)
    run, p = _plan_run(tmp_path)
    head = "\n\n\n" + base.replace("n * 2", "n + n")
    files = _files(run.path / "wt", {"m.py": head})
    p.update({"repo": str(repo), "base": "HEAD", "files": files, "commits": ["refactor: simpler price"], "tools": []})
    rec = {"exec_id": "x1", "stdout_tail": stdout, "stderr_tail": "", "exit_code": exit_code, "timed_out": timed_out}
    monkeypatch.setattr(sandbox, "available", lambda _run: True)
    monkeypatch.setattr(sandbox, "exec_", lambda *_a, **_k: rec)
    monkeypatch.setattr(pipeline, "CROSSHAIR", repo / "m.py")  # any existing file: the run itself is faked
    pipeline.behaviour(run, p)
    cov = run.load("coverage.json", {})["behaviour"]
    assert (cov["functions"], cov["not_checked"]) == (0 if want else 1, want)
    assert run.load("state_raw.json", []) == []
    assert not (run.path / "wt" / "_arbiter_base_m.py").exists()


def test_behaviour_reports_crosshair_difference(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run, p = _plan_run(tmp_path)
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "m.py").write_text("def price(n: int) -> int:\n    return n * 2\n")
    for cmd in (["init", "-q"], ["add", "m.py"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "a"]):
        subprocess.run(["git", "-C", str(repo), *cmd], check=True)
    files = _files(run.path / "wt", {"m.py": "def price(n: int) -> int:\n    return n + 1\n"})
    p.update(
        {"repo": str(repo), "base": "HEAD", "files": files, "commits": ["fix: x\nno behaviour change"], "tools": []}
    )
    given = "Given: (n=0),\n  m.price : returns 1\n  _arbiter_base_m.price : returns 0"
    rec = {"exec_id": "x2", "stdout_tail": given, "stderr_tail": "", "exit_code": 1, "timed_out": False}
    monkeypatch.setattr(sandbox, "available", lambda _run: True)
    monkeypatch.setattr(sandbox, "exec_", lambda *_a, **_k: rec)
    monkeypatch.setattr(pipeline, "CROSSHAIR", repo / "m.py")
    pipeline.behaviour(run, p)
    [c] = run.load("state_raw.json", [])
    f = F.validate_candidate(c)
    assert (f["axis"], f["file"], f["line"]) == ("spec", "m.py", 1) and "Given: (n=0)," in f["claim"]
    assert run.load("coverage.json", {})["behaviour"] == {"status": "ran", "functions": 1, "not_checked": []}


TS_ASYNC_ORDER = """export class Order {
  paid = false;
  shipped = false;
  async pay(): Promise<void> {
    await new Promise((r) => setTimeout(r, 5));
    this.paid = true;
  }
  ship(): void {
    if (!this.paid) throw new Error("unpaid");
    this.shipped = true;
  }
}
"""
TS_CAPS_TEST = """import { test } from "node:test";
import { Order } from "./order.ts";

test("caps", async () => {
  const a = new Order();
  await Promise.all([a.pay(), a.pay()]);
  a.ship();
  a.ship();
  a.ship();
  const b = new Order();
  await b.pay();
  try {
    new Order().ship();
  } catch {}
});
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_tsobserve_keeps_one_run_per_object_within_its_caps(tmp_path: Path) -> None:
    """Runs are per object (the third object is over the 2-run cap and untraced), steps stop at the step cap, and
    two overlapping async calls on one object record one pre-state and one labelled step per settlement."""
    (tmp_path / "order.ts").write_text(TS_ASYNC_ORDER)
    (tmp_path / "order.test.ts").write_text(TS_CAPS_TEST)
    vars_ = [{"name": n, "expr": f"this.{n}", "map": JS_BOOL} for n in ("paid", "shipped")]
    calls = {"Order.pay": "pay", "Order.ship": "ship"}
    spec = [{"target": "s01", "file": str(tmp_path / "order.ts"), "calls": calls, "vars": vars_, "caps": [2, 4]}]
    (tmp_path / "spec.json").write_text(json.dumps(spec))
    (out := tmp_path / "out").mkdir()
    env = {**os.environ, "ARBITER_OBSERVE": str(tmp_path / "spec.json"), "ARBITER_OBSERVE_OUT": str(out)}
    hook = Path(statecheck.__file__).with_name("tsobserve.mjs")
    p = subprocess.run(
        ["node", "--import", str(hook), "--test", "order.test.ts"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert p.returncode == 0, p.stdout + p.stderr
    runs = statecheck.clean_traces(statecheck.ts_traces(out))["s01"]
    assert [[o.get("action") for o in r] for r in runs] == [[None, "pay", "pay", "ship"], [None, "pay"]]
    assert runs[0][-1]["state"] == {"paid": "true", "shipped": "true"}
