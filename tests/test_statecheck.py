import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pytest

from arbiter import findings as F
from arbiter import pipeline, statecheck, tools
from arbiter.model import Effort
from arbiter.rundir import RunDir

P = "shop/order.py"
TARGET = {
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
BOOL = {"False": "false", "True": "true"}
HAS_ES = statecheck.CHECKER.exists()
HAS_Z3 = statecheck.Z3.exists()


def order(refund_guard=None, ship_enforced=True):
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


GUARDED = [{"var": "shipped", "in": ["false"]}]


def extraction(m=None):
    return {"target": "s01", "stateless": False, "stateless_reason": "", "machine": m or order(), "branch_map": []}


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


def test_targets_one_class_two_branches(tmp_path):
    (tmp_path / "m.py").write_text(SRC)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_m.py").write_text(SRC)
    hunks = [{"added": [(n, "") for n in range(5, 12)]}]
    files = [{"path": p, "excluded": None, "hunks": hunks} for p in ("m.py", "tests/test_m.py")]
    ts = statecheck.targets(tmp_path, files)
    assert len(ts) == 1
    t = ts[0]
    assert (t["id"], t["path"], t["scope"]) == ("s01", "m.py", "Box")
    assert [f["qualname"] for f in t["functions"]] == ["Box.go"]
    assert [(b["id"], b["kind"], b["line"], b["body_line"]) for b in t["branches"]] == [
        ("b1", "If", 6, 7),
        ("b2", "match_case", 9, 10),
    ]


def test_validate_extraction_accepts_order():
    assert statecheck.validate_extraction(extraction(), TARGET, wt=NOWT)["machine"]["name"] == "Order"


def _bad_unmapped(x):
    x["machine"]["actions"][1]["branches"] = []


def _bad_twice(x):
    x["machine"]["actions"][2]["branches"] = ["b1"]


def _bad_to(x):
    x["machine"]["actions"][0]["effect"][0]["to"] = "maybe"


def _bad_ident(x):
    x["machine"]["variables"][0]["name"] = "is paid"


def _bad_stateless(x):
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
def test_validate_extraction_rejects(mutate, msg):
    x = copy.deepcopy(extraction())
    mutate(x)
    with pytest.raises(F.Invalid, match=msg):
        statecheck.validate_extraction(x, TARGET, wt=NOWT)


def test_enumerate_finds_refund_after_ship():
    e = statecheck.enumerate_(order())
    assert e["states"] == 4
    [v] = e["violations"]
    assert (v["kind"], v["name"]) == ("invariant", "ShippedPaid")
    assert [s["action"] for s in v["trace"]] == [None, "pay", "ship", "refund"]
    assert v["trace"][-1]["state"] == {"paid": "false", "shipped": "true"}


def test_enumerate_guarded_refund_is_clean():
    e = statecheck.enumerate_(order(GUARDED))
    assert (e["states"], e["violations"], e["dead_values"], e["vacuous"]) == (3, [], [], [])


def test_enumerate_unguarded_precondition():
    e = statecheck.enumerate_(order(GUARDED, ship_enforced=False))
    [v] = e["violations"]
    assert (v["kind"], v["name"], len(v["trace"])) == ("unguarded", "ship", 1)


def test_render_tla_exact():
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
def test_crosscheck_agrees(tmp_path, m):
    assert statecheck.crosscheck(tmp_path, m, statecheck.enumerate_(m)) is None
    assert (tmp_path / "Order.tla").exists() and (tmp_path / "Order.checker.out").exists()


@pytest.mark.skipif(not HAS_ES, reason="everystate not installed")
def test_crosscheck_reports_disagreement(tmp_path):
    e = statecheck.enumerate_(order())
    e["violations"] = []  # arbiter claims clean; the checker finds Inv_ShippedPaid
    assert statecheck.crosscheck(tmp_path, order(), e).startswith("checker disagreement: invariant")


@pytest.mark.parametrize(("effort", "rung"), [(Effort.STANDARD, "E4"), (Effort.QUICK, "E3")])
def test_candidates_validate(effort, rung):
    m = order()
    [c] = statecheck.candidates(TARGET, m, statecheck.enumerate_(m), effort, {P: [(19, 20)]})
    f = F.validate_candidate(c)
    assert (f["severity"], f["line"], f["proof_plan"]["rung"]) == ("block", 20, rung)
    assert f["evidence_lines"] == [f"{P}:12", f"{P}:17", f"{P}:20"]
    assert "pay → ship → refund" in f["trigger"]


def test_needed_lines():
    lines = statecheck.needed_lines([TARGET], {"s01": extraction()})
    assert lines == {P: {11, 16, 12, 17, 20}}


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


def _run_plugin(tmp_path, files, observe=None):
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
        [sys.executable, "-m", "pytest", "-q", "-p", "arbiter_covplugin", "-p", "no:cacheprovider"],
        cwd=proj,
        env=env,
        capture_output=True,
        text=True,
    )
    assert p.returncode == 0, p.stdout + p.stderr
    return proj, json.loads(out.read_text())


def test_covplugin_records_executed_lines(tmp_path):
    files = {
        "mod.py": "def f(x):\n    if x:\n        return 1\n    return 2\n",
        "test_mod.py": "from mod import f\n\n\ndef test_f():\n    assert f(0) == 2\n",
    }
    proj, got = _run_plugin(tmp_path, files)
    hit = got["lines"][str((proj / "mod.py").resolve())]
    assert 4 in hit and 2 in hit
    assert 3 not in hit


def _order_observe(proj):
    t = {**TARGET, "paths": ["order.py"]}
    return statecheck.observe_spec(proj, t, order())


def test_covplugin_records_observed_run(tmp_path):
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


@pytest.mark.parametrize("body", ASYNC_PAY.values(), ids=ASYNC_PAY.keys())
def test_covplugin_records_async_call_once(tmp_path, body):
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
def test_conform(tmp_path):
    run = [
        {"state": {"paid": "false", "shipped": "false"}},
        {"action": "pay", "state": {"paid": "true", "shipped": "false"}},
        {"action": "ship", "state": {"paid": "true", "shipped": "true"}},
    ]
    assert statecheck.conform(tmp_path, order(), [run]) == "conforms (1 traces)"
    bad = [run[0], {"action": "ship", "state": {"paid": "false", "shipped": "true"}}]
    assert statecheck.conform(tmp_path, order(), [bad]).startswith("fails:")
    assert statecheck.conform(tmp_path, order(), []) == "no traces"


def test_withhold_on_incomplete_state(tmp_path):
    run = RunDir(tmp_path)
    state = {"mode": "enforce", "incomplete": ["s01 a.py: judge failed"]}
    run.save("coverage.json", {"agents_run": ["A0"], "state": state})
    assert pipeline._withhold(run).startswith("state step incomplete")
    run.save("coverage.json", {"agents_run": ["A0"], "state": {**state, "mode": "report"}})
    assert pipeline._withhold(run) is None


def _counter(name, n_values, coupled_to=None, init="0"):
    """Variable `name` with values "0".."n-1" and one inc action per value; coupled_to adds a guard that unions."""
    vals = [str(i) for i in range(n_values)]
    acts = [
        {
            "name": f"{name}{i}",
            "code": f"{P}:12",
            "call": "Order.pay",
            "guard": [{"var": name, "in": [str(i)]}] + ([{"var": coupled_to, "in": vals}] if coupled_to else []),
            "guard_enforced": True,
            "effect": [{"var": name, "to": str(i + 1)}],
            "branches": [],
        }
        for i in range(n_values - 1)
    ]
    return {"name": name, "domain": vals, "init": [init], "code": f"{P}:6"}, acts


def _machine(parts, invariants=()):
    return {
        "name": "M",
        "variables": [v for v, _ in parts],
        "actions": [a for _, acts in parts for a in acts],
        "invariants": list(invariants),
    }


def test_split_independent_counters():
    m = _machine([_counter(f"v{i}", 12) for i in range(8)])
    assert len(statecheck.components(m)) == 8
    t = time.monotonic()
    e = statecheck.enumerate_(m)
    assert time.monotonic() - t < 2
    assert e["states"] == 12**8
    assert {c["method"] for c in e["components"]} == {"enumerated"}


def test_split_lifts_violation_to_all_variables():
    a, acts_a = _counter("a", 3, coupled_to="b")
    b, acts_b = _counter("b", 3)
    c = {"name": "c", "domain": ["x", "y"], "init": ["x"], "code": f"{P}:7"}
    flip = {**acts_b[0], "name": "flip", "guard": [], "effect": [{"var": "c", "to": "y"}]}
    inv = {"name": "NotTop", "forbid": [{"var": "a", "in": ["2"]}, {"var": "b", "in": ["2"]}], "source": "s"}
    m = _machine([(a, acts_a), (b, acts_b), (c, [flip])], [inv])
    assert [x["name"] for x in statecheck.components(m)] == ["M_1", "M_2"]
    [v] = statecheck.enumerate_(m)["violations"]
    assert all(s["state"]["c"] == "x" for s in v["trace"])
    assert v["trace"][-1]["state"] == {"a": "2", "b": "2", "c": "x"}


def _grid(broken):
    """Three coupled 6-value counters (216 states, depth 16); broken adds an invariant 4 steps deep."""
    parts = [_counter(x, 6, coupled_to=nxt) for x, nxt in (("a", "b"), ("b", "c"), ("c", "a"))]
    inv = {"name": "NotTwoTwo", "forbid": [{"var": "a", "in": ["2"]}, {"var": "b", "in": ["2"]}], "source": "s"}
    return _machine(parts, [inv] if broken else [])


@pytest.mark.skipif(not (HAS_ES and HAS_Z3), reason="everystate or z3 not installed")
@pytest.mark.parametrize("broken", [True, False])
def test_ladder_above_cap(tmp_path, monkeypatch, broken):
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
def test_induction_and_bmc(tmp_path):
    k = statecheck.induct(tmp_path, order(GUARDED))
    assert k is not None and k <= statecheck.K_MAX
    [v] = statecheck.bmc(tmp_path, order(), 3)
    assert [s["action"] for s in v["trace"] if s["action"]] == ["pay", "ship", "refund"]
    assert statecheck.replay(order(), v["trace"])
    # the unguarded refund breaks ShippedPaid at depth 3: induction must not prove it, and its base case finds it
    assert statecheck.induct(tmp_path, order()) is None
    k, [found] = statecheck._induct(tmp_path, order(), [])
    assert k is None and [s["action"] for s in found["trace"] if s["action"]] == ["pay", "ship", "refund"]


def test_replay_rejects_reordered_trace():
    [v] = statecheck.enumerate_(order())["violations"]
    assert statecheck.replay(order(), v["trace"])
    swapped = copy.deepcopy(v["trace"])
    swapped[1]["action"], swapped[2]["action"] = "ship", "pay"
    assert not statecheck.replay(order(), swapped)


def _live(fair, refund=True):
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
def test_liveness(tmp_path, m, loop):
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


def test_liveness_without_fairness_stutters_at_the_last_state():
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


def _files(tmp_path, srcs):
    for name, text in srcs.items():
        (tmp_path / name).write_text(text)
    return [
        {"path": n, "excluded": None, "hunks": [{"added": [(i, "") for i in range(1, t.count("\n") + 2)]}]}
        for n, t in srcs.items()
    ]


def test_targets_merge_collaborating_classes(tmp_path):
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


def test_targets_do_not_merge_on_common_method_names(tmp_path):
    files = _files(
        tmp_path,
        {
            "a.py": "class Endpoint:\n    def get(self, request):\n        return request.data.get('x')\n",
            "b.py": "def process(batch):\n    return batch.get('y')\n",
        },
    )
    assert [t["scope"] for t in statecheck.targets(tmp_path, files)] == ["Endpoint", "<module>"]


def test_concurrent_target_needs_actions_at_boundaries(tmp_path):
    src = "class Pay:\n    async def pay(self):\n        await self.gateway.charge()\n        self.paid = True\n"
    [t] = statecheck.targets(tmp_path, _files(tmp_path, {"m.py": src}))
    assert t["concurrent"] and t["awaits"] == ["m.py:3"]
    m = {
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


def test_observe_map_must_cover_the_codes_distinctions(tmp_path):
    src = (
        "class Box:\n    def __init__(self):\n        self.status = 'new'\n\n    def go(self):\n"
        "        if self.status == 'refunded':\n            return 1\n        self.status = 'refunded'\n"
    )
    [t] = statecheck.targets(tmp_path, _files(tmp_path, {"m.py": src}))
    assert {"expr": "self.status", "key": "'refunded'", "line": 6, "path": "m.py"} in t["distinctions"]
    m = {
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
    assert statecheck.validate_extraction(x, t, wt=tmp_path)


def test_install_zip(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(tools, "BIN", tmp_path / "cache" / "bin")
    tools.BIN.mkdir(parents=True)
    z = tmp_path / "z3.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("pkg/bin/z3", "#!/bin/sh\necho ok\n")
        f.writestr("pkg/bin/libz3.so", "")
    digest = hashlib.sha256(z.read_bytes()).hexdigest()
    assert tools._install_zip("z3", z.as_uri(), "0" * 64).startswith("sha256 ")
    assert not (tools.BIN / "z3").exists()
    assert tools._install_zip("z3", z.as_uri(), digest) is None
    assert (tools.BIN / "z3").is_symlink()
    assert subprocess.run([str(tools.BIN / "z3")], capture_output=True, text=True).stdout == "ok\n"


def test_covplugin_separates_objects_that_reuse_an_id(tmp_path):
    test = (
        "from order import Order\n\n\ndef test_many():\n    for _ in range(50):\n        o = Order()\n        o.pay()\n"
    )
    _, got = _run_plugin(tmp_path, {"order.py": ORDER_SRC, "test_order.py": test}, _order_observe)
    runs = got["traces"]["s01"]
    assert len(runs) == 50
    assert all([o.get("action") for o in run] == [None, "pay"] for run in runs)


def test_observe_spec_skips_merged_targets():
    assert statecheck.observe_spec(NOWT, TARGET, order())
    assert statecheck.observe_spec(NOWT, {**TARGET, "scope": "Order+Cart"}, order()) == []


@pytest.mark.parametrize(
    "expr", ["self", "self.a()", "self.a[0]", "len(self.a, 1)", "self.a == 1", "self.a is not None", "f(self.a)", "1"]
)
def test_observe_ok_rejects(expr):
    assert not statecheck.observe_ok(expr)


def test_distinction_check_ignores_spelling_of_the_observe_expr():
    t = {**TARGET, "distinctions": [{"expr": "self.paid", "key": "None", "line": 9, "path": P}]}
    x = extraction()
    x["machine"]["variables"][0]["observe"]["expr"] = "(self .paid)"
    with pytest.raises(F.Invalid, match=r"observe\.map has no entry"):
        statecheck.validate_extraction(x, t, wt=NOWT)


def test_lasso_accepts_unfair_free_loop_and_rejects_starved_fair_action():
    m = _live(["ship"])
    pay = {"paid": "true", "shipped": "false"}
    lasso = [
        {"action": None, "state": {"paid": "false", "shipped": "false"}},
        {"action": "pay", "state": pay},
        {"action": "refund", "state": {"paid": "false", "shipped": "false"}},
    ]
    assert statecheck._lasso(m, m["liveness"][0], lasso, 1)  # ship is disabled at paid=false: fairness allows it
    stuck = lasso[:2]  # stutter at paid=true forever while ship stays enabled: weak fairness forbids it
    assert not statecheck._lasso(m, m["liveness"][0], stuck, 1)
    assert statecheck._lasso(_live([]), _live([])["liveness"][0], stuck, 1)


def test_gap_and_state_stats():
    comp = {"name": "M", "variables": ["a"], "states": None, "depth": None}
    e = {"components": [{**comp, "method": "enumerated", "states": 4}, {**comp, "method": "bounded"}]}
    assert statecheck.gap(e).startswith("bounded (depth 20")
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


def _plan_run(tmp_path):
    run = RunDir(tmp_path / "run")
    (run.path / "wt" / "shop").mkdir(parents=True)
    (run.path / "wt" / P).write_text("".join(f"line{i}\n" for i in range(1, 30)))
    p = {"repo": str(tmp_path), "base": "a" * 12, "head": "b" * 12, "effort": "standard", "files": []}
    return run, p


@pytest.mark.parametrize(
    ("axis", "severity", "want"),
    [
        ("logic", "should-fix", [("logic", "block", ["A1a", "ST"])]),
        ("docs", "nit", [("docs", "nit", ["A1a"]), ("logic", "block", ["ST"])]),
        ("performance", "should-fix", [("performance", "should-fix", ["A1a"]), ("logic", "block", ["ST"])]),
    ],
)
def test_merge_keeps_the_state_violations_severity(tmp_path, axis, severity, want):
    run, p = _plan_run(tmp_path)
    p |= {
        "units": [{"id": "u01", "ranges": {P: [(19, 20)]}}],
        "files": [{"path": P, "excluded": None, "hunks": [{"new_start": 19, "new_count": 2, "added": [(20, "")]}]}],
    }
    m = order()
    [st] = statecheck.candidates(TARGET, m, statecheck.enumerate_(m), Effort.STANDARD, {P: [(19, 20)]})
    agent = {**st, "axis": axis, "severity": severity, "agent": "A1a", "unit": "u01", "claim": "agent's claim"}
    if axis == "docs":
        agent["rule"] = "R1"  # evolvability findings must name the rule
    run.save("raw.json", [agent])
    run.save("state_raw.json", [st])
    assert [(f["axis"], f["severity"], f["agents"]) for f in pipeline.merge(run, p)] == want


def test_st_lists_own_functions_and_the_ones_the_change_names(tmp_path, monkeypatch):
    run, p = _plan_run(tmp_path)
    (run.path / "wt" / P).write_text(
        "".join(f"line{i}\n" for i in range(1, 19)) + "    def refund(self):\n        w.run()\n"
    )
    t = {**TARGET, "methods": ["Order.pay", "Order.refund", "Worker.run", "Worker.stop", "helper"]}
    calls = _script(monkeypatch, {"ST": [{"target": "nope"}]})
    pipeline._model_target(run, p, t, "")
    assert calls[0][1]["Functions an action may name in call"] == "Order.pay, Order.refund, Worker.run"


def _script(monkeypatch, replies):
    """Fake agents: each call takes the next scripted reply for its agent and runs arbiter's validator on it."""
    calls = []
    monkeypatch.setattr(pipeline.agents, "build_prompt", lambda agent, langs, inputs: (json.dumps(inputs), None))

    def run(agent, role, prompt, validate, **kw):
        calls.append((agent, json.loads(prompt)))
        try:
            return validate(copy.deepcopy(replies[agent].pop(0))), None
        except F.Invalid as e:
            return None, str(e)

    monkeypatch.setattr(pipeline.agents, "run", run)
    return calls


UNMAPPED = [{"branch": "b1", "stateless": "x"}, {"branch": "b2", "stateless": "x"}]
FAITHFUL = {"target": "s01", "faithful": True, "defects": []}


def test_model_target_repairs_once_each(tmp_path, monkeypatch):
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


def test_conformance_repair(tmp_path, monkeypatch):
    run, p = _plan_run(tmp_path)

    def check(d, m, bounded=True):  # arbiter's own search only; the checker is not under test here
        statecheck._write_module(d, m)
        return statecheck.enumerate_(m), None

    monkeypatch.setattr(statecheck, "check", check)
    verdicts = iter(["fails: Order trace 1: {}", "conforms (1 traces)"])
    monkeypatch.setattr(statecheck, "conform", lambda d, m, tr: next(verdicts))
    first = {"status": "modelled", "ext": extraction(), "enum": None, "calls": ["ST@s01", "SJ@s01"], "failures": []}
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


def test_clean_traces_drops_malformed_and_caps(monkeypatch):
    monkeypatch.setattr(statecheck, "MAX_OBS_TRACES", 2)
    ok = {"action": "pay", "state": {"paid": "true"}}
    raw = {
        "s01": [[ok, {"state": {"paid": 1}}, "x", {"action": 3, "state": {}}], [], [ok], [ok]],
        "s02": "nope",
        3: [[ok]],
    }
    assert statecheck.clean_traces(raw) == {"s01": [[ok]]}
    assert statecheck.clean_traces([1]) == {}


def test_clean_lines_drops_malformed():
    files = {"/wt/a.py": "a.py", "/wt/b.py": "b.py"}
    assert statecheck.clean_lines({"/wt/a.py": [1, "2", 3], "/wt/b.py": 1, "/x.py": [4]}, files) == {"a.py": {1, 3}}
    assert statecheck.clean_lines([], files) == {}


def test_covplugin_keeps_action_after_a_raising_helper(tmp_path):
    # the helper raises out of its own frame, so the old tracer kept its frame id in RAISED for a later pay() to reuse
    src = "def helper():\n    raise KeyError(1)\n\n\n" + ORDER_SRC
    test = "from order import Order, helper\n\n\ndef test_x():\n    for _ in range(50):\n        try:\n"
    test += "            helper()\n        except KeyError:\n            pass\n        o = Order()\n        o.pay()\n"
    _, got = _run_plugin(tmp_path, {"order.py": src, "test_order.py": test}, _order_observe)
    assert all([o.get("action") for o in run] == [None, "pay"] for run in got["traces"]["s01"])


def test_variable_code_cannot_escape_the_worktree_by_symlink(tmp_path):
    wt, outside = tmp_path / "wt", tmp_path / "secret.py"
    wt.mkdir()
    outside.write_text("x = 1\n")
    (wt / "link.py").symlink_to(outside)
    (wt / "real.py").write_text("x = 1\n")
    x = extraction()
    x["machine"]["variables"][0]["code"] = "real.py:1"
    statecheck.validate_extraction(copy.deepcopy(x), TARGET, wt=wt)
    x["machine"]["variables"][0]["code"] = "link.py:1"
    with pytest.raises(F.Invalid, match="code must cite"):
        statecheck.validate_extraction(x, TARGET, wt=wt)


def test_too_many_boundaries_allow_only_stateless():
    t = {**TARGET, "concurrent": True, "awaits": [f"{P}:{n}" for n in range(1, 32)]}
    with pytest.raises(F.Invalid, match="only stateless: true can pass"):
        statecheck.validate_extraction(extraction(), t, wt=NOWT)
    stateless = {"target": "s01", "stateless": True, "stateless_reason": "r", "machine": None, "branch_map": UNMAPPED}
    assert statecheck.validate_extraction(stateless, t, wt=NOWT)["stateless"]


@pytest.mark.skipif(shutil.which("bwrap") is None, reason="bwrap not installed")
def test_sandbox_mounts_tool_dirs_read_only(tmp_path, monkeypatch):
    from arbiter import sandbox

    cache = tmp_path / "cache"
    for sub in ("bin", "z3", "cov"):
        (cache / sub).mkdir(parents=True)
    monkeypatch.setattr(sandbox, "CACHE", cache)
    run = tmp_path / "run"
    run.mkdir()
    argv = sandbox.bwrap_argv(run, run, net=False)

    def writes(path):
        return subprocess.run([*argv, "/bin/sh", "-c", f"touch {path}"], capture_output=True).returncode == 0

    assert not writes(cache / "bin" / "everystate")
    assert not writes(cache / "z3" / "z3")
    assert writes(cache / "cov" / "out.json")


def test_methods_cover_every_function_of_the_target_files(tmp_path):
    src = (
        "class Worker:\n    def run(self):\n        return 1\n\n\n"
        "class Pool:\n    def submit(self):\n        self.n = 1\n\n\ndef helper():\n    return 2\n"
    )
    files = _files(tmp_path, {"m.py": src})
    files[0]["hunks"] = [{"added": [(8, "")]}]  # only Pool.submit changed
    [t] = statecheck.targets(tmp_path, files)
    assert t["scope"] == "Pool"
    assert t["methods"] == ["Worker.run", "Pool.submit", "helper"]


def test_observe_spec_watches_only_the_targets_own_calls():
    m = order()
    m["actions"][2]["call"] = "Worker.run"
    [entry] = statecheck.observe_spec(NOWT, TARGET, m)
    assert entry["calls"] == {"Order.pay": "pay", "Order.ship": "ship"}


def test_observe_spec_module_scope_watches_module_functions_only():
    m = order()
    m["actions"][0]["call"], m["actions"][1]["call"], m["actions"][2]["call"] = "helper", "Worker.run", "helper"
    [entry] = statecheck.observe_spec(NOWT, {**TARGET, "scope": "<module>"}, m)
    assert entry["calls"] == {"helper": None}  # two actions on one call: the action is unknown


def test_unwatched_worker_step_is_its_own_observation(tmp_path):
    src = ORDER_SRC + "\n    def refund(self):\n        self.paid = False\n\n\ndef worker_pay(o):\n    o.paid = True\n"
    test = "from order import Order, worker_pay\n\n\ndef test_x():\n    o = Order()\n    o.refund()\n"
    test += "    worker_pay(o)\n    o.ship()\n"
    m = order()
    m["actions"][0]["call"] = "worker_pay"  # pay runs on a worker outside the class: not watched

    def spec(proj):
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


def test_component_without_actions_renders_and_agrees(tmp_path):
    m = order()
    m["variables"].append({"name": "mode", "domain": ["pipe", "kafka"], "init": ["pipe", "kafka"], "code": f"{P}:8"})
    e = statecheck.enumerate_(m)
    assert e["states"] == 4 * 2
    tla = statecheck.render_tla(statecheck.components(m)[1])[0]
    assert "Next == FALSE\n" in tla
    if HAS_ES:
        assert statecheck.check(tmp_path, m)[1] is None
