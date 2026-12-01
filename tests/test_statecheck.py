import copy
import json
import os
import shutil
import subprocess
import sys

import pytest

from arbiter import findings as F
from arbiter import pipeline, statecheck
from arbiter.model import Effort
from arbiter.rundir import RunDir

P = "shop/order.py"
TARGET = {
    "id": "s01",
    "path": P,
    "scope": "Order",
    "functions": [{"qualname": "Order.refund", "lo": 19, "hi": 20}],
    "branches": [
        {"id": "b1", "path": P, "line": 10, "body_line": 11, "kind": "If"},
        {"id": "b2", "path": P, "line": 15, "body_line": 16, "kind": "If"},
    ],
}


def order(refund_guard=None, ship_enforced=True):
    """The seeded case 08 machine; refund_guard makes it case 09."""
    return {
        "name": "Order",
        "variables": [
            {"name": "paid", "domain": ["false", "true"], "init": ["false"], "code": f"{P}:6"},
            {"name": "shipped", "domain": ["false", "true"], "init": ["false"], "code": f"{P}:7"},
        ],
        "actions": [
            {
                "name": "pay",
                "code": f"{P}:12",
                "guard": [{"var": "shipped", "in": ["false"]}],
                "guard_enforced": True,
                "effect": [{"var": "paid", "to": "true"}],
                "branches": ["b1"],
            },
            {
                "name": "ship",
                "code": f"{P}:17",
                "guard": [{"var": "paid", "in": ["true"]}],
                "guard_enforced": ship_enforced,
                "effect": [{"var": "shipped", "to": "true"}],
                "branches": ["b2"],
            },
            {
                "name": "refund",
                "code": f"{P}:20",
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
    assert statecheck.validate_extraction(extraction(), TARGET)["machine"]["name"] == "Order"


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
        statecheck.validate_extraction(x, TARGET)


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


@pytest.mark.skipif(not statecheck.CHECKER.exists(), reason="everystate not installed")
@pytest.mark.parametrize("m", [order(), order(GUARDED), order(GUARDED, ship_enforced=False)])
def test_crosscheck_agrees(tmp_path, m):
    assert statecheck.crosscheck(tmp_path, m, statecheck.enumerate_(m)) is None
    assert (tmp_path / "Order.tla").exists() and (tmp_path / "checker.out").exists()


@pytest.mark.skipif(not statecheck.CHECKER.exists(), reason="everystate not installed")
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


def test_covplugin_records_executed_lines(tmp_path):
    proj, plug = tmp_path / "proj", tmp_path / "plug"
    proj.mkdir()
    plug.mkdir()
    shutil.copy(pipeline.COVPLUGIN, plug / "arbiter_covplugin.py")
    (proj / "mod.py").write_text("def f(x):\n    if x:\n        return 1\n    return 2\n")
    (proj / "test_mod.py").write_text("from mod import f\n\n\ndef test_f():\n    assert f(0) == 2\n")
    mod, out = str((proj / "mod.py").resolve()), tmp_path / "cov.json"
    env = {
        **os.environ,
        "PYTHONPATH": str(plug),
        "ARBITER_COV_FILES": json.dumps([mod]),
        "ARBITER_COV_OUT": str(out),
    }
    p = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "arbiter_covplugin", "-p", "no:cacheprovider"],
        cwd=proj,
        env=env,
        capture_output=True,
        text=True,
    )
    assert p.returncode == 0, p.stdout + p.stderr
    hit = json.loads(out.read_text())[mod]
    assert 4 in hit and 2 in hit
    assert 3 not in hit


def test_withhold_on_incomplete_state(tmp_path):
    run = RunDir(tmp_path)
    state = {"mode": "enforce", "incomplete": ["s01 a.py: judge failed"]}
    run.save("coverage.json", {"agents_run": ["A0"], "state": state})
    assert pipeline._withhold(run).startswith("state step incomplete")
    run.save("coverage.json", {"agents_run": ["A0"], "state": {**state, "mode": "report"}})
    assert pipeline._withhold(run) is None
