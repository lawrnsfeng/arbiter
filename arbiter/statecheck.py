"""The state gate's deterministic half (ledger T-39): targets, the Machine contract, enumeration, TLA+ rendering,
the external cross-check, and the candidates a violation becomes. No model calls; the pipeline drives the agents.

The model never writes TLA+: it fills the Machine JSON contract, arbiter enumerates every reachable state itself,
and the Rust checker everystate must agree on the rendered module.
"""

import ast
import itertools
import json
import re
import subprocess
from collections import deque
from pathlib import Path
from typing import Any, Literal, NotRequired, TypedDict

from .findings import LOC, Invalid
from .maintain import BRANCHES
from .model import DiffFile, Effort
from .tools import BIN, PY_TEST_FILE

MAX_TARGETS = 20
MAX_STATES = 100_000
IDENT = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,39}$")
VALUE = re.compile(r'^[^"\\\n]{1,60}$')
CHECKER = BIN / "everystate"
CHECKER_TIMEOUT_S = 120
DEFECT_KINDS = (
    "missing_variable",
    "missing_action",
    "wrong_guard",
    "wrong_effect",
    "wrong_invariant",
    "wrong_stateless",
    "over_abstraction",
)
# names the rendered module defines itself, and TLA+ keywords: a model name equal to one breaks the module
RESERVED = frozenset({
    "vars", "Init", "Next", "Spec", "TypeOK", "TRUE", "FALSE", "BOOLEAN", "IF", "THEN", "ELSE", "CASE", "OTHER",
    "LET", "IN", "EXCEPT", "CHOOSE", "DOMAIN", "SUBSET", "UNION", "UNCHANGED", "ENABLED", "VARIABLE", "VARIABLES",
    "CONSTANT", "CONSTANTS", "MODULE", "EXTENDS", "INSTANCE", "ASSUME", "THEOREM", "LOCAL",
})  # fmt: skip

type State = tuple[str, ...]


class Branch(TypedDict):
    id: str
    path: str
    line: int
    body_line: int
    kind: str


class Fn(TypedDict):
    qualname: str
    lo: int
    hi: int


class Target(TypedDict):
    id: str
    path: str
    scope: str
    functions: list[Fn]
    branches: list[Branch]


Cond = TypedDict("Cond", {"var": str, "in": list[str]})


class Effect(TypedDict):
    var: str
    to: str


class Variable(TypedDict):
    name: str
    domain: list[str]
    init: list[str]
    code: str


class Action(TypedDict):
    name: str
    code: str
    guard: list[Cond]
    guard_enforced: bool
    effect: list[Effect]
    branches: list[str]


class Invariant(TypedDict):
    name: str
    forbid: list[Cond]
    source: str


class Machine(TypedDict):
    name: str
    variables: list[Variable]
    actions: list[Action]
    invariants: list[Invariant]


class BranchMap(TypedDict):
    branch: str
    stateless: str


class Extraction(TypedDict):
    target: str
    stateless: bool
    stateless_reason: str
    machine: NotRequired[Machine | None]
    branch_map: list[BranchMap]


class Step(TypedDict):
    action: str | None
    state: dict[str, str]


class Violation(TypedDict):
    kind: Literal["invariant", "unguarded"]
    name: str
    trace: list[Step]


class DeadValue(TypedDict):
    var: str
    value: str


class Enumeration(TypedDict):
    states: int
    violations: list[Violation]
    dead_values: list[DeadValue]
    dead_actions: list[str]
    vacuous: list[str]


# ---------------------------------------------------------------- targets


def _span(node: ast.AST) -> tuple[int, int]:
    if isinstance(node, ast.match_case):
        return node.pattern.lineno, node.body[-1].end_lineno or node.pattern.lineno
    return node.lineno, node.end_lineno or node.lineno  # type: ignore[attr-defined]


def _defs(body: list[ast.stmt], prefix: str) -> list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]]:
    """Outermost functions of a module or class body, with qualnames; nested classes are walked, functions not."""
    out: list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]] = []
    for node in body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            out.append((f"{prefix}{node.name}", node))
        elif isinstance(node, ast.ClassDef):
            out += _defs(node.body, f"{prefix}{node.name}.")
    return out


def targets(wt: Path, files: list[DiffFile]) -> list[Target]:
    """One target per (changed Python file, top-level class or module scope) holding a function the diff touched."""
    found: dict[tuple[str, str], tuple[list[Fn], list[tuple[int, int, ast.AST]]]] = {}
    for f in files:
        path = f["path"]
        if f["excluded"] or not path.endswith(".py") or PY_TEST_FILE.search(path):
            continue
        added = {n for h in f["hunks"] for n, _ in h["added"]}
        try:
            tree = ast.parse((wt / path).read_text())
        except (SyntaxError, OSError):
            continue
        for node in tree.body:
            scope = node.name if isinstance(node, ast.ClassDef) else "<module>"
            body = node.body if isinstance(node, ast.ClassDef) else [node]
            prefix = f"{node.name}." if isinstance(node, ast.ClassDef) else ""
            for qualname, fn in _defs(body, prefix):
                lo, hi = fn.lineno, fn.end_lineno or fn.lineno
                if not any(lo <= n <= hi for n in added):
                    continue
                fns, brs = found.setdefault((path, scope), ([], []))
                fns.append(Fn(qualname=qualname, lo=lo, hi=hi))
                for b in ast.walk(fn):
                    if isinstance(b, BRANCHES) and any(a <= n <= z for a, z in [_span(b)] for n in added):
                        line = b.pattern.lineno if isinstance(b, ast.match_case) else b.lineno
                        col = b.pattern.col_offset if isinstance(b, ast.match_case) else b.col_offset
                        brs.append((line, col, b))
    out: list[Target] = []
    for n, ((path, scope), (fns, brs)) in enumerate(sorted(found.items()), 1):
        branches = []
        for i, (line, _, b) in enumerate(sorted(brs, key=lambda x: (x[0], x[1])), 1):
            body_line = b.body.lineno if isinstance(b, ast.IfExp) else b.body[0].lineno  # type: ignore[attr-defined]
            branches.append(Branch(id=f"b{i}", path=path, line=line, body_line=body_line, kind=type(b).__name__))
        out.append(Target(id=f"s{n:02d}", path=path, scope=scope, functions=fns, branches=branches))
    return out


# ---------------------------------------------------------------- validation


def _need(cond: object, msg: str) -> None:
    if not cond:
        raise Invalid(msg)


def _str(v: object) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _code(v: object, target: Target, where: str) -> None:
    _need(isinstance(v, str) and LOC.match(v), f"{where}: code must be path:line")
    _need(str(v).rpartition(":")[0] == target["path"], f"{where}: code must cite {target['path']}")


def _conds(v: object, doms: dict[str, list[str]], where: str) -> None:
    _need(isinstance(v, list), f"{where} must be a list")
    for c in v:  # type: ignore[attr-defined]
        _need(isinstance(c, dict) and c.get("var") in doms, f"{where}: var must name a variable")
        vals = c.get("in")
        _need(
            isinstance(vals, list) and vals and all(x in doms[c["var"]] for x in vals),
            f"{where}: in must be a non-empty subset of {c['var']}'s domain",
        )


def _machine(m: object, target: Target) -> None:
    _need(isinstance(m, dict), "machine must be an object")
    assert isinstance(m, dict)
    names: list[str] = []

    def ident(n: object) -> None:
        _need(isinstance(n, str) and IDENT.match(n) and n not in RESERVED, f"bad identifier {n!r}")
        names.append(str(n))

    ident(m.get("name"))
    vs, acts, invs = m.get("variables"), m.get("actions"), m.get("invariants", [])
    _need(isinstance(vs, list) and 1 <= len(vs) <= 8, "machine needs 1-8 variables")
    _need(isinstance(acts, list) and 1 <= len(acts) <= 30, "machine needs 1-30 actions")
    _need(isinstance(invs, list) and len(invs) <= 20, "machine allows 0-20 invariants")
    m["invariants"] = invs
    doms: dict[str, list[str]] = {}
    for v in vs:  # type: ignore[union-attr]
        _need(isinstance(v, dict), "variable must be an object")
        ident(v.get("name"))
        d = v.get("domain")
        _need(
            isinstance(d, list)
            and 2 <= len(d) <= 12
            and len(set(d)) == len(d)
            and all(isinstance(x, str) and VALUE.match(x) for x in d),
            f"variable {v.get('name')}: domain needs 2-12 unique short string values",
        )
        i = v.get("init")
        _need(
            isinstance(i, list) and i and set(i) <= set(d), f"variable {v.get('name')}: init must be a subset of domain"
        )
        _code(v.get("code"), target, f"variable {v.get('name')}")
        doms[str(v.get("name"))] = d
    for a in acts:  # type: ignore[union-attr]
        _need(isinstance(a, dict), "action must be an object")
        where = f"action {a.get('name')}"
        ident(a.get("name"))
        _code(a.get("code"), target, where)
        _conds(a.get("guard"), doms, f"{where} guard")
        _need(isinstance(a.get("guard_enforced"), bool), f"{where}: guard_enforced must be a bool")
        eff = a.get("effect")
        _need(isinstance(eff, list) and eff, f"{where}: needs at least one effect")
        for e in eff:
            _need(isinstance(e, dict) and e.get("var") in doms, f"{where}: effect var must name a variable")
            _need(e.get("to") in doms[e["var"]], f"{where}: effect to must be in {e['var']}'s domain")
        _need(len({e["var"] for e in eff}) == len(eff), f"{where}: at most one effect per variable")
        br = a.setdefault("branches", [])
        _need(isinstance(br, list) and all(isinstance(x, str) for x in br), f"{where}: branches must be a list of ids")
    for inv in invs:
        _need(isinstance(inv, dict), "invariant must be an object")
        ident(inv.get("name"))
        where = f"invariant {inv.get('name')}"
        _conds(inv.get("forbid"), doms, f"{where} forbid")
        _need(inv["forbid"], f"{where}: forbid must be non-empty")
        _need(_str(inv.get("source")), f"{where}: source required (the stated contract it comes from)")
    _need(len(set(names)) == len(names), "machine, variable, action and invariant names must be unique")


def validate_extraction(v: object, target: Target) -> Extraction:
    _need(isinstance(v, dict), "extraction must be an object")
    assert isinstance(v, dict)
    _need(v.get("target") == target["id"], f"target must be {target['id']}")
    _need(isinstance(v.get("stateless"), bool), "stateless must be a bool")
    bm = v.setdefault("branch_map", [])
    _need(isinstance(bm, list), "branch_map must be a list")
    seen: list[str] = []
    for e in bm:
        _need(isinstance(e, dict) and _str(e.get("stateless")), "branch_map entries need a non-empty stateless reason")
        seen.append(e.get("branch"))
    if v["stateless"]:
        _need(_str(v.get("stateless_reason")), "stateless: true needs stateless_reason")
        _need(v.get("machine") is None, "stateless: true takes no machine")
    else:
        _machine(v.get("machine"), target)
        v.setdefault("stateless_reason", "")
        seen += [b for a in v["machine"]["actions"] for b in a["branches"]]
    ids = [b["id"] for b in target["branches"]]
    _need(not (unknown := sorted(set(seen) - set(ids), key=str)), f"unknown branch ids {unknown}")
    _need(not (missing := [b for b in ids if b not in seen]), f"branches not mapped: {missing}")
    _need(not (twice := sorted({b for b in seen if seen.count(b) > 1})), f"branches mapped twice: {twice}")
    return v  # type: ignore[return-value]


def validate_verdict(v: object, target: Target) -> dict[str, Any]:
    _need(isinstance(v, dict), "verdict must be an object")
    assert isinstance(v, dict)
    _need(v.get("target") == target["id"], f"target must be {target['id']}")
    _need(isinstance(v.get("faithful"), bool), "faithful must be a bool")
    ds = v.get("defects")
    _need(isinstance(ds, list), "defects must be a list")
    for d in ds:  # type: ignore[union-attr]
        _need(isinstance(d, dict) and d.get("kind") in DEFECT_KINDS, f"defect kind must be one of {DEFECT_KINDS}")
        _need(_str(d.get("detail")), "defect detail required")
        _need(isinstance(d.get("code"), str) and LOC.match(d["code"]), "defect code must be path:line")
    _need(v["faithful"] == (not ds), "faithful must be true exactly when defects is empty")
    return v


# ---------------------------------------------------------------- enumeration


def _holds(conds: list[Cond], s: State, idx: dict[str, int]) -> bool:
    return all(s[idx[c["var"]]] in c["in"] for c in conds)


def _bfs(m: Machine, guards: bool) -> tuple[list[State], dict[State, tuple[State, str] | None]]:
    idx = {v["name"]: i for i, v in enumerate(m["variables"])}
    init = [tuple(s) for s in itertools.product(*(v["init"] for v in m["variables"]))]
    pred: dict[State, tuple[State, str] | None] = dict.fromkeys(init)
    order, q = list(init), deque(init)
    while q:
        s = q.popleft()
        for a in m["actions"]:
            if guards and not _holds(a["guard"], s, idx):
                continue
            t = list(s)
            for e in a["effect"]:
                t[idx[e["var"]]] = e["to"]
            if (nxt := tuple(t)) not in pred:
                if len(pred) >= MAX_STATES:
                    raise Invalid(f"state space over {MAX_STATES}")
                pred[nxt] = (s, a["name"])
                order.append(nxt)
                q.append(nxt)
    return order, pred


def _trace(m: Machine, s: State, pred: dict[State, tuple[State, str] | None]) -> list[Step]:
    names = [v["name"] for v in m["variables"]]
    steps: list[Step] = []
    cur: State | None = s
    while cur is not None:
        p = pred[cur]
        steps.append(Step(action=p[1] if p else None, state=dict(zip(names, cur, strict=True))))
        cur = p[0] if p else None
    return steps[::-1]


def enumerate_(m: Machine) -> Enumeration:
    idx = {v["name"]: i for i, v in enumerate(m["variables"])}
    order, pred = _bfs(m, guards=True)
    vio: list[Violation] = [
        Violation(kind="invariant", name=inv["name"], trace=_trace(m, bad, pred))
        for inv in m["invariants"]
        if (bad := next((s for s in order if _holds(inv["forbid"], s, idx)), None))
    ]
    vio += [
        Violation(kind="unguarded", name=a["name"], trace=_trace(m, bad, pred))
        for a in m["actions"]
        if not a["guard_enforced"]
        and a["guard"]
        and (bad := next((s for s in order if not _holds(a["guard"], s, idx)), None))
    ]
    seen = [{s[i] for s in order} for i in range(len(idx))]
    violated = {v["name"] for v in vio if v["kind"] == "invariant"}
    # an invariant that no state breaks even with every guard dropped is vacuous: it checks nothing
    loose = _bfs(m, guards=False)[0] if len(violated) < len(m["invariants"]) else []
    return Enumeration(
        states=len(order),
        violations=vio,
        dead_values=[
            DeadValue(var=v["name"], value=x)
            for i, v in enumerate(m["variables"])
            for x in v["domain"]
            if x not in seen[i]
        ],
        dead_actions=[a["name"] for a in m["actions"] if not any(_holds(a["guard"], s, idx) for s in order)],
        vacuous=[
            inv["name"]
            for inv in m["invariants"]
            if inv["name"] not in violated and not any(_holds(inv["forbid"], s, idx) for s in loose)
        ],
    )


# ---------------------------------------------------------------- TLA+


def _set(xs: list[str]) -> str:
    return "{" + ", ".join(map(json.dumps, xs)) + "}"


def cond_text(conds: list[Cond]) -> str:
    return " /\\ ".join(f"{c['var']} \\in {_set(c['in'])}" for c in conds) or "TRUE"


def _checked_pre(m: Machine) -> list[Action]:
    return [a for a in m["actions"] if not a["guard_enforced"] and a["guard"]]


def render_tla(m: Machine) -> tuple[str, str]:
    """(module text, cfg text) for the machine; TypeOK, one Inv_ per invariant, one Pre_ per unenforced guard."""
    names = [v["name"] for v in m["variables"]]
    lines = [
        f"---- MODULE {m['name']} ----",
        f"VARIABLES {', '.join(names)}",
        f"vars == <<{', '.join(names)}>>",
        "Init == " + " /\\ ".join(f"{v['name']} \\in {_set(v['init'])}" for v in m["variables"]),
    ]
    for a in m["actions"]:
        touched = {e["var"] for e in a["effect"]}
        parts = [cond_text(a["guard"]), *(f"{e['var']}' = {json.dumps(e['to'])}" for e in a["effect"])]
        if rest := [n for n in names if n not in touched]:
            parts.append(f"UNCHANGED <<{', '.join(rest)}>>")
        lines.append(f"{a['name']} == " + " /\\ ".join(parts))
    lines += [
        "Next == " + " \\/ ".join(a["name"] for a in m["actions"]),
        "Spec == Init /\\ [][Next]_vars",
        "TypeOK == " + " /\\ ".join(f"{v['name']} \\in {_set(v['domain'])}" for v in m["variables"]),
        *(f"Inv_{inv['name']} == ~({cond_text(inv['forbid'])})" for inv in m["invariants"]),
        *(f"Pre_{a['name']} == {cond_text(a['guard'])}" for a in _checked_pre(m)),
        "====",
    ]
    cfg = [
        "SPECIFICATION Spec",
        "INVARIANT TypeOK",
        *(f"INVARIANT Inv_{inv['name']}" for inv in m["invariants"]),
        *(f"INVARIANT Pre_{a['name']}" for a in _checked_pre(m)),
        "CHECK_DEADLOCK FALSE",
    ]
    return "\n".join(lines) + "\n", "\n".join(cfg) + "\n"


def crosscheck(d: Path, m: Machine, e: Enumeration) -> str | None:
    """Render the module into d and run everystate on it; None when it agrees with arbiter's enumeration."""
    name = m["name"]
    tla, cfg = render_tla(m)
    (d / f"{name}.tla").write_text(tla)
    (d / f"{name}.cfg").write_text(cfg)
    if not CHECKER.exists():
        return "checker everystate not installed"
    names = {("Inv_" if v["kind"] == "invariant" else "Pre_") + v["name"] for v in e["violations"]}
    status, bad, distinct = "error", "", None
    try:
        p = subprocess.run(
            [str(CHECKER), "-json", "-config", f"{name}.cfg", f"{name}.tla"],
            cwd=d,
            capture_output=True,
            text=True,
            timeout=CHECKER_TIMEOUT_S,
        )
        (d / "checker.out").write_text(f"{p.stdout}\n--- stderr ---\n{p.stderr}")
        last = json.loads([x for x in p.stdout.splitlines() if x.strip()][-1])
        status, bad, distinct = str(last.get("status")), str(last.get("name") or ""), last.get("distinct")
    except subprocess.TimeoutExpired:
        status = "timeout"
    except (json.JSONDecodeError, IndexError, AttributeError):
        status = "unparsable"
    # everystate 0.4.5 reports "invariant-init" when an initial state already breaks the invariant
    if (status == "ok" and not names and distinct == e["states"]) or (
        status in ("invariant", "invariant-init") and bad in names
    ):
        return None
    return f"checker disagreement: {status} {bad}; arbiter found {sorted(names)} in {e['states']} states"


# ---------------------------------------------------------------- findings


def _line(code: str) -> int:
    return int(code.rpartition(":")[2])


def candidates(
    t: Target, m: Machine, e: Enumeration, effort: Effort, ranges: dict[str, list[tuple[int, int]]]
) -> list[dict[str, Any]]:
    """One raw verifier candidate per violation (agent ST), shaped for findings.validate_candidate."""
    path, codes = t["path"], {a["name"]: a["code"] for a in m["actions"]}
    changed = ranges.get(path, [])
    inside = sorted(
        n for lo, hi in changed for n in range(lo, hi + 1) if any(f["lo"] <= n <= f["hi"] for f in t["functions"])
    )
    out = []
    for v in e["violations"]:
        acts = [s["action"] for s in v["trace"] if s["action"]]
        seq = " → ".join(acts) or "the initial state"
        state = ", ".join(f"{k}={x}" for k, x in v["trace"][-1]["state"].items())
        code = codes[acts[-1]] if acts else m["variables"][0]["code"]
        line = _line(code)
        if not any(lo <= line <= hi for lo, hi in changed):
            line = inside[0] if inside else line
        if v["kind"] == "invariant":
            inv = next(i for i in m["invariants"] if i["name"] == v["name"])
            claim = f"state machine {m['name']}: {inv['name']} ({inv['source']}) is violated after {seq}: {state}"
            contract = inv["source"]
        else:
            guard = next(a["guard"] for a in m["actions"] if a["name"] == v["name"])
            claim = (
                f"state machine {m['name']}: {v['name']}() does not check its precondition {cond_text(guard)}; "
                f"reachable state {state} breaks it"
            )
            contract = f"the docstring of {v['name']}"
        out.append(
            {
                "axis": "logic",
                "severity": "block" if v["kind"] == "invariant" else "should-fix",
                "file": path,
                "line": line,
                "claim": claim,
                "trigger": f"call sequence from the initial state: {seq}",
                "evidence_lines": list(dict.fromkeys(codes[a] for a in acts)) or [m["variables"][0]["code"]],
                "proof_plan": {
                    "rung": "E3" if effort == Effort.QUICK else "E4",
                    "idea": "drive the call sequence through the public methods and assert the contract stated at "
                    + contract,
                },
                "agent": "ST",
                "pass": 0,
                "unit": "run",
            }
        )
    return out


def needed_lines(ts: list[Target], exts: dict[str, Extraction]) -> dict[str, set[int]]:
    """Lines a test must execute: every changed branch body and every model action's cited line, per path."""
    out: dict[str, set[int]] = {}
    for t in ts:
        lines = out.setdefault(t["path"], set())
        lines |= {b["body_line"] for b in t["branches"]}
        if (x := exts.get(t["id"])) and (m := x.get("machine")):
            lines |= {_line(a["code"]) for a in m["actions"]}
    return out
