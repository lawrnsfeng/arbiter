"""The state gate's deterministic half (ledger T-39, T-42..T-46): targets, the Machine contract, enumeration, TLA+ and
SMT rendering, the external checkers, conformance to the test run, and the candidates a violation becomes. No model
calls; the pipeline drives the agents.

The model never writes TLA+: it fills the Machine JSON contract. arbiter splits the machine into independent
components and enumerates each itself, and the Rust checker everystate must agree on the rendered module. A
component too large to enumerate goes to everystate plus a z3 bounded check to its depth, else z3 k-induction,
else a depth-limited search that never counts as complete.
"""

import ast
import itertools
import json
import math
import re
import subprocess
import sys
from collections import deque
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import Any, Literal, NotRequired, TypedDict, cast

from . import lang as langmod
from .findings import LOC, Invalid
from .maintain import BRANCHES
from .model import DiffFile, Effort, Lang
from .tools import BIN, PY_TEST_FILE, TS_TEST_FILE
from .triggers import FLAG_CALL

MAX_GROUP = 3  # collaborating classes merged into one target
MODULE = "<module>"  # the scope of a file's top-level functions
LOC_HEAD = re.compile(r"[^\s:`]+:\d+")  # the path:line a citation starts with
PY_MAX_STATES = 200_000  # per component, for arbiter's own breadth-first search
IDENT = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,39}$")
VALUE = re.compile(r'^[^"\\\n]{1,60}$')
CHECKER = BIN / "everystate"
CHECKER_TIMEOUT_S = 120
ES_TIMEOUT_S = 600
CONFORM_TIMEOUT_S = 120
Z3 = BIN / "z3"
Z3_TIMEOUT_S = 60
K_MAX = 8
BOUNDED_DEPTH = 20
SIM_RUNS, SIM_DEPTH = 10_000, 100
MAX_OBS_TRACES, MAX_OBS_STEPS = 200, 500  # the tracer's caps, passed to it with the observe spec
MAX_OBS_KEYS, MAX_OBS_KEY = 64, 100  # observe.map size: keeps the tracer's spec and prompts small
MAX_ACTIONS = 30
DEFECT_KINDS = (
    "missing_variable",
    "missing_action",
    "wrong_guard",
    "wrong_effect",
    "wrong_invariant",
    "wrong_stateless",
    "over_abstraction",
    "missing_interleaving",
    "wrong_step",
)
# component methods that settle a component; "bounded" and "incomplete" do not
COMPLETE = frozenset({"enumerated", "checker+bmc", "checker+replay", "induction", "induction-bmc"})
# everystate statuses that carry a counterexample ("invariant-init": an initial state breaks it, 0.4.5+)
FAILED = frozenset({"invariant", "invariant-init", "liveness", "action-property"})
CONCURRENCY = ("threading", "asyncio", "concurrent.futures", "multiprocessing")
# method names too common to tie two classes together: builtin container methods and HTTP handler verbs
# (martian sentry: a dict.get merged an endpoint's get() with an unrelated span buffer)
COMMON_METHODS = frozenset(
    {n for t in (dict, list, set, str, bytes, tuple, object) for n in dir(t)}
    | {"get", "post", "put", "patch", "delete", "head", "options"}
)
# names the rendered module defines itself, and TLA+ keywords: a model name equal to one breaks the module
RESERVED = frozenset({
    "vars", "Init", "Next", "Spec", "TypeOK", "TRUE", "FALSE", "BOOLEAN", "IF", "THEN", "ELSE", "CASE", "OTHER",
    "LET", "IN", "EXCEPT", "CHOOSE", "DOMAIN", "SUBSET", "UNION", "UNCHANGED", "ENABLED", "VARIABLE", "VARIABLES",
    "CONSTANT", "CONSTANTS", "MODULE", "EXTENDS", "INSTANCE", "ASSUME", "THEOREM", "LOCAL",
})  # fmt: skip

type State = tuple[str, ...]
type FnNode = ast.FunctionDef | ast.AsyncFunctionDef
# the node types of maintain.BRANCHES
type BranchNode = ast.If | ast.For | ast.AsyncFor | ast.While | ast.ExceptHandler | ast.IfExp | ast.match_case


class Branch(TypedDict):
    id: str
    path: str
    line: int
    body_line: int
    kind: str
    off_line: NotRequired[int]  # the line that runs only when a flag branch's condition is false (T-63b)


class Fn(TypedDict):
    qualname: str
    path: str
    lo: int
    hi: int


class Distinction(TypedDict):
    expr: str
    key: str
    line: int
    path: str


class Target(TypedDict):
    id: str
    path: str
    paths: list[str]
    scope: str
    functions: list[Fn]
    branches: list[Branch]
    methods: list[str]
    concurrent: bool
    awaits: list[str]  # path:line of every suspension or lock boundary in the target's functions
    distinctions: list[Distinction]


Cond = TypedDict("Cond", {"var": str, "in": list[str]})


class Effect(TypedDict):
    var: str
    to: str


class Observe(TypedDict):
    expr: str
    map: dict[str, str]


class Variable(TypedDict):
    name: str
    domain: list[str]
    init: list[str]
    code: str
    observe: NotRequired[Observe]


class Action(TypedDict):
    name: str
    code: str
    call: str
    guard: list[Cond]
    guard_enforced: bool
    effect: list[Effect]
    branches: list[str]


class Invariant(TypedDict):
    name: str
    forbid: list[Cond]
    source: str


class Liveness(TypedDict):
    name: str
    when: list[Cond]
    then: list[Cond]
    fair: list[str]
    source: str


class ActionProp(TypedDict):
    """A forbidden transition (T-56 TBD-1): no action may go from a state where `when` holds to one where `then`
    holds; TLA+ `[][(when) => ~(then)']_vars`."""

    name: str
    when: list[Cond]
    then: list[Cond]
    source: str


class Machine(TypedDict):
    name: str
    variables: list[Variable]
    actions: list[Action]
    invariants: list[Invariant]
    liveness: NotRequired[list[Liveness]]
    steps: NotRequired[list[ActionProp]]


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
    kind: Literal["invariant", "unguarded", "liveness", "step"]
    name: str
    trace: list[Step]
    loop_from: NotRequired[int]  # liveness: after the last state the run returns to trace[loop_from], forever


class DeadValue(TypedDict):
    var: str
    value: str


class Component(TypedDict):
    name: str
    variables: list[str]
    states: int | None
    depth: int | None
    method: str
    reason: NotRequired[str]


class Enumeration(TypedDict):
    states: int | None
    violations: list[Violation]
    dead_values: list[DeadValue]
    dead_actions: list[str]
    vacuous: list[str]
    components: list[Component]
    unenumerated: list[str]  # components whose dead values, dead actions and vacuity are unknown
    notes: NotRequired[list[str]]


# ---------------------------------------------------------------- targets


def _span(node: BranchNode) -> tuple[int, int]:
    if isinstance(node, ast.match_case):
        return node.pattern.lineno, node.body[-1].end_lineno or node.pattern.lineno
    return node.lineno, node.end_lineno or node.lineno


def _off_line(fn: ast.AST, b: ast.If) -> int | None:
    """The line that runs only when b's condition is false: its else, or the statement after it."""
    if b.orelse:
        return b.orelse[0].lineno
    for node in ast.walk(fn):
        for field in ("body", "orelse", "finalbody"):
            lst = getattr(node, field, None)
            if isinstance(lst, list) and (i := next((i for i, x in enumerate(lst) if x is b), None)) is not None:
                return lst[i + 1].lineno if i + 1 < len(lst) else None
    return None


def _defs(body: list[ast.stmt], prefix: str) -> list[tuple[str, FnNode]]:
    """Outermost functions of a module or class body, with qualnames; nested classes are walked, functions not."""
    out: list[tuple[str, FnNode]] = []
    for node in body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            out.append((f"{prefix}{node.name}", node))
        elif isinstance(node, ast.ClassDef):
            out += _defs(node.body, f"{prefix}{node.name}.")
    return out


def _imports_concurrency(tree: ast.Module) -> bool:
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods = [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            mods = [n.module or ""]
        else:
            continue
        if any(m == c or m.startswith(f"{c}.") for m in mods for c in CONCURRENCY):
            return True
    return False


def _boundaries(fn: FnNode, path: str) -> list[str]:
    """Lines where another call can interleave: await, async with/for, and with-statements on a lock."""
    return [
        f"{path}:{n.lineno}"
        for n in ast.walk(fn)
        if isinstance(n, ast.Await | ast.AsyncWith | ast.AsyncFor)
        or (isinstance(n, ast.With) and any("lock" in ast.unparse(i.context_expr).lower() for i in n.items))
    ]


def _subject(n: ast.expr, globals_: set[str]) -> bool:
    """self.a(.b)* or a module-level name(.b)*: state the comparison reads."""
    root, depth = n, 0
    while isinstance(root, ast.Attribute):
        root, depth = root.value, depth + 1
    return isinstance(root, ast.Name) and ((root.id == "self" and depth > 0) or root.id in globals_)


def _value_key(n: ast.expr) -> str | None:
    """A literal's repr, or an enum-like Name.attr chain ("Status.PAID")."""
    if isinstance(n, ast.Constant):
        return repr(n.value)
    root = n
    while isinstance(root, ast.Attribute):
        root = root.value
    return ast.unparse(n) if isinstance(n, ast.Attribute) and isinstance(root, ast.Name) else None


def _distinctions(fns: list[FnNode], path: str, globals_: set[str]) -> list[Distinction]:
    out: list[Distinction] = []

    def add(subject: ast.expr, key: str | None, line: int) -> None:
        if key is not None:
            out.append(Distinction(expr=ast.unparse(subject), key=key, line=line, path=path))

    for fn in fns:
        for n in ast.walk(fn):
            if isinstance(n, ast.Compare) and len(n.ops) == 1:
                op, left, right = n.ops[0], n.left, n.comparators[0]
                if isinstance(op, ast.Eq | ast.NotEq | ast.Is | ast.IsNot):
                    if _subject(left, globals_):
                        add(left, _value_key(right), n.lineno)
                    elif _subject(right, globals_):
                        add(right, _value_key(left), n.lineno)
                elif (
                    isinstance(op, ast.In)
                    and _subject(left, globals_)
                    and isinstance(right, ast.Tuple | ast.List)
                    and all(isinstance(e, ast.Constant) for e in right.elts)
                ):
                    for e in right.elts:
                        add(left, _value_key(e), n.lineno)
            elif isinstance(n, ast.Match) and _subject(n.subject, globals_):
                for case in n.cases:
                    p = case.pattern
                    if isinstance(p, ast.MatchValue):
                        add(n.subject, _value_key(p.value), p.lineno)
                    elif isinstance(p, ast.MatchSingleton):
                        add(n.subject, repr(p.value), p.lineno)
    return out


class _Group(TypedDict):
    fns: list[Fn]
    nodes: list[FnNode]
    brs: list[tuple[str, int, int, int, str, int | None]]


class _Scope(TypedDict):
    """One (file, class or module scope) holding a changed function, in a language-neutral form for `_build`."""

    path: str
    scope: str
    fns: list[Fn]  # changed functions only
    defined: set[str]  # last qualname part of every function of the scope, minus dunder (Python) names
    called: set[str]  # receiver-not-self method names the changed functions call, minus COMMON_METHODS
    # path, line, col, body_line, kind, off_line (flag branches only) of the changed branches
    brs: list[tuple[str, int, int, int, str, int | None]]
    distinctions: list[Distinction]  # over every function of the scope
    concurrent: bool  # a changed function is async
    awaits: list[str]  # path:line boundaries in the changed functions


# scopes, file -> every function's qualname, file -> the file imports a concurrency module
type _Scopes = tuple[list[_Scope], dict[str, list[str]], dict[str, bool]]

TS_PYTHON = BIN / "tsparse"  # the cache venv's launcher (tools.prefetch)
TS_PARSE_TIMEOUT_S = 120
TS_DECLARATION = (".d.ts", ".d.mts", ".d.cts")
TS_UNAVAILABLE = "TypeScript parser unavailable (prefetch tsparse)"


def _added(f: DiffFile) -> set[int]:
    return {n for h in f["hunks"] for n, _ in h["added"]}


def _ts_files(wt: Path, files: list[DiffFile]) -> list[str]:
    """Changed TypeScript/JavaScript sources the state gate reads: not tests, not declarations, present in wt."""
    return [
        f["path"]
        for f in files
        if not f["excluded"]
        and langmod.of(f["path"]) == Lang.TYPESCRIPT
        and not TS_TEST_FILE.search(f["path"])
        and not f["path"].endswith(TS_DECLARATION)
        and (wt / f["path"]).is_file()
    ]


def ts_parse(wt: Path, files: list[DiffFile], python: Path = TS_PYTHON) -> dict[str, dict[str, Any]] | None:
    """The changed TS/JS files read by tsparse.py in the cache venv: path -> TsFile, or None when the parser is missing
    or fails (unparsed() then reports every such file)."""
    paths = _ts_files(wt, files)
    if not paths:
        return {}
    if not python.exists():
        return None
    stdin = json.dumps([{"path": p, "file": str((wt / p).resolve())} for p in paths])
    try:
        r = subprocess.run(
            [str(python), str(Path(__file__).with_name("tsparse.py"))],
            input=stdin,
            capture_output=True,
            text=True,
            timeout=TS_PARSE_TIMEOUT_S,
        )
        parsed = json.loads(r.stdout) if r.returncode == 0 else None
    except (subprocess.TimeoutExpired, OSError, json.JSONDecodeError):
        return None
    if not isinstance(parsed, list):
        return None
    return {f["path"]: f for f in parsed if isinstance(f, dict) and isinstance(f.get("path"), str)}


def _ts_file(path: str, added: set[int], entry: dict[str, Any]) -> tuple[list[_Scope], list[str], bool]:
    """One parsed TS file's changed scopes, every qualname and whether it imports worker_threads; KeyError, TypeError
    or ValueError on output of the wrong shape (subprocess output over untrusted source)."""
    scopes: list[_Scope] = []
    methods: list[str] = []
    for sc in entry["scopes"]:
        fns = sc["functions"]
        methods += [str(f["qualname"]) for f in fns]
        changed = [f for f in fns if any(int(f["lo"]) <= n <= int(f["hi"]) for n in added)]
        if not changed:
            continue
        names = {f["qualname"] for f in changed}
        scopes.append(
            _Scope(
                path=path,
                scope=str(sc["name"]),
                fns=[Fn(qualname=str(f["qualname"]), path=path, lo=int(f["lo"]), hi=int(f["hi"])) for f in changed],
                defined={str(f["qualname"]).rpartition(".")[2] for f in fns},
                called={str(c) for f in changed for c in f["calls"]} - COMMON_METHODS,
                brs=[
                    (
                        path,
                        int(b["line"]),
                        int(b["col"]),
                        int(b["body_line"]),
                        str(b["kind"]),
                        int(b["off_line"])
                        if isinstance(b.get("off_line"), int) and FLAG_CALL.search(str(b.get("cond", "")))
                        else None,
                    )
                    for b in sc["branches"]
                    if b["fn"] in names and any(int(b["lo"]) <= n <= int(b["hi"]) for n in added)
                ],
                distinctions=[
                    Distinction(expr=str(d["expr"]), key=str(d["key"]), line=int(d["line"]), path=path)
                    for d in sc["distinctions"]
                ],
                concurrent=any(f["async"] is True for f in changed),
                awaits=[f"{path}:{int(n)}" for f in changed for n in f["awaits"]],
            )
        )
    return scopes, methods, any(m in ("worker_threads", "node:worker_threads") for m in entry["imports"])


def _ts_scopes(files: list[DiffFile], parsed: dict[str, dict[str, Any]]) -> _Scopes:
    scopes: list[_Scope] = []
    methods: dict[str, list[str]] = {}
    concurrent: dict[str, bool] = {}
    for f in files:
        entry = parsed.get(f["path"])
        if entry is None or entry.get("error") is not None:
            continue
        try:
            s, methods[f["path"]], concurrent[f["path"]] = _ts_file(f["path"], _added(f), entry)
        except (KeyError, TypeError, ValueError):  # unparsed() reports it
            continue
        scopes += s
    return scopes, methods, concurrent


def unparsed(wt: Path, files: list[DiffFile], ts: dict[str, dict[str, Any]] | None) -> dict[str, str]:
    """Changed source files the state gate cannot read, path -> why: `targets` skips them, so the step must say it did
    not check them. ts: ts_parse's result, None when the TypeScript parser is unavailable."""
    out: dict[str, str] = {}
    for f in files:
        path = f["path"]
        if f["excluded"] or not path.endswith(".py") or PY_TEST_FILE.search(path) or not (wt / path).is_file():
            continue
        try:
            ast.parse((wt / path).read_text())
        except (SyntaxError, ValueError):  # ValueError: source with null bytes
            out[path] = f"Python {sys.version_info.major}.{sys.version_info.minor} cannot parse it"
    by_path = {f["path"]: f for f in files}
    for path in _ts_files(wt, files):
        entry = None if ts is None else ts.get(path)
        if ts is None:
            out[path] = TS_UNAVAILABLE
        elif entry is None:
            out[path] = "the TypeScript parser returned nothing for it"
        elif entry.get("error") == "syntax":
            out[path] = "tree-sitter cannot parse it"
        elif entry.get("error") == "unreadable":
            out[path] = "cannot read it"
        elif entry.get("error") is not None:
            out[path] = "the TypeScript parser returned nothing for it"
        else:
            try:
                _ts_file(path, _added(by_path[path]), entry)
            except (KeyError, TypeError, ValueError):
                out[path] = "the TypeScript parser's output for it is malformed"
    return out


def _py_scopes(wt: Path, files: list[DiffFile]) -> _Scopes:
    found: dict[tuple[str, str], _Group] = {}
    trees: dict[str, ast.Module] = {}
    for f in files:
        path = f["path"]
        if f["excluded"] or not path.endswith(".py") or PY_TEST_FILE.search(path):
            continue
        added = _added(f)
        try:
            tree = ast.parse((wt / path).read_text())
        except (SyntaxError, ValueError, OSError):  # unparsed() reports these
            continue
        trees[path] = tree
        for node in tree.body:
            scope = node.name if isinstance(node, ast.ClassDef) else MODULE
            body = node.body if isinstance(node, ast.ClassDef) else [node]
            prefix = f"{node.name}." if isinstance(node, ast.ClassDef) else ""
            for qualname, fn in _defs(body, prefix):
                lo, hi = fn.lineno, fn.end_lineno or fn.lineno
                if not any(lo <= n <= hi for n in added):
                    continue
                g = found.setdefault((path, scope), _Group(fns=[], nodes=[], brs=[]))
                g["fns"].append(Fn(qualname=qualname, path=path, lo=lo, hi=hi))
                g["nodes"].append(fn)
                for b in ast.walk(fn):
                    if isinstance(b, BRANCHES) and any(a <= n <= z for a, z in [_span(b)] for n in added):
                        line = b.pattern.lineno if isinstance(b, ast.match_case) else b.lineno
                        col = b.pattern.col_offset if isinstance(b, ast.match_case) else b.col_offset
                        body_line = b.body.lineno if isinstance(b, ast.IfExp) else b.body[0].lineno
                        off = (
                            _off_line(fn, b)
                            if isinstance(b, ast.If) and FLAG_CALL.search(ast.unparse(b.test))
                            else None
                        )
                        g["brs"].append((path, line, col, body_line, type(b).__name__, off))
    scopes: list[_Scope] = []
    for path, scope in sorted(found):
        g, tree = found[path, scope], trees[path]
        if scope == MODULE:
            every = _defs([n for n in tree.body if not isinstance(n, ast.ClassDef)], "")
        else:
            cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == scope)
            every = _defs(cls.body, f"{scope}.")
        globals_ = {
            t.id
            for s in tree.body
            if isinstance(s, ast.Assign | ast.AnnAssign | ast.AugAssign)
            for t in (s.targets if isinstance(s, ast.Assign) else [s.target])
            if isinstance(t, ast.Name)
        }
        scopes.append(
            _Scope(
                path=path,
                scope=scope,
                fns=g["fns"],
                defined={q.rpartition(".")[2] for q, _ in every if not q.rpartition(".")[2].startswith("__")},
                called={
                    c.func.attr
                    for fn in g["nodes"]
                    for c in ast.walk(fn)
                    if isinstance(c, ast.Call)
                    and isinstance(c.func, ast.Attribute)
                    and not (isinstance(c.func.value, ast.Name) and c.func.value.id == "self")
                    and c.func.attr not in COMMON_METHODS
                },
                brs=g["brs"],
                distinctions=_distinctions([fn for _, fn in every], path, globals_),
                concurrent=any(isinstance(fn, ast.AsyncFunctionDef) for fn in g["nodes"]),
                awaits=[x for fn in g["nodes"] for x in _boundaries(fn, path)],
            )
        )
    paths = {p for p, _ in found}
    return (
        scopes,
        {p: [q for q, _ in _defs(trees[p].body, "")] for p in paths},
        {p: _imports_concurrency(trees[p]) for p in paths},
    )


def _build(scopes: list[_Scope], file_methods: dict[str, list[str]], file_concurrent: dict[str, bool]) -> list[Target]:
    """Merge scopes that call each other's methods (up to MAX_GROUP per target) and number the targets.

    A module scope merges only within its own file: one module calling another module's function shares no object
    state, and merging them handed ST a whole pipeline to model (#22: cli.py + findings.py + pipeline.py)."""
    found = {(s["path"], s["scope"]): s for s in scopes}
    keys = sorted(found)
    parent = {k: k for k in keys}

    def root(k: tuple[str, str]) -> tuple[str, str]:
        while parent[k] != k:
            k = parent[k]
        return k

    for k in keys:
        for name in sorted(found[k]["called"]):
            # a Python class never calls a TypeScript one: merging across languages would mix test runners
            owners = [
                o
                for o in keys
                if o != k
                and name in found[o]["defined"]
                and langmod.of(o[0]) == langmod.of(k[0])
                and (o[0] == k[0] or MODULE not in (o[1], k[1]))
            ]
            if (
                len(owners) == 1
                and (ra := root(k)) != (rb := root(owners[0]))
                and sum(root(x) in (ra, rb) for x in keys) <= MAX_GROUP
            ):
                parent[max(ra, rb)] = min(ra, rb)
    groups: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for k in keys:
        groups.setdefault(root(k), []).append(k)
    out: list[Target] = []
    for n, members in enumerate(sorted(groups.values()), 1):
        paths = sorted({p for p, _ in members})
        brs = sorted((b for k in members for b in found[k]["brs"]), key=lambda x: (x[0], x[1], x[2]))
        branches: list[Branch] = []
        for i, (path, line, _, body_line, kind, off) in enumerate(brs, 1):
            branches.append(Branch(id=f"b{i}", path=path, line=line, body_line=body_line, kind=kind))
            if off is not None:
                branches[-1]["off_line"] = off
        out.append(
            Target(
                id=f"s{n:02d}",
                path=paths[0],
                paths=paths,
                scope="+".join(s for _, s in members),
                functions=[fn for k in members for fn in found[k]["fns"]],
                branches=branches,
                # every function of the target's files: a worker thread or collaborator in the same file performs
                # actions too (martian sentry: queue workers in FixedQueuePool's module)
                methods=list(dict.fromkeys(q for p in paths for q in file_methods[p])),
                concurrent=any(found[k]["concurrent"] for k in members) or any(file_concurrent[p] for p in paths),
                awaits=sorted({x for k in members for x in found[k]["awaits"]}),
                distinctions=[d for k in members for d in found[k]["distinctions"]],
            )
        )
    return out


def targets(wt: Path, files: list[DiffFile], ts: dict[str, dict[str, Any]] | None = None) -> list[Target]:
    """One target per (changed Python or TS/JS file, top-level class or module scope) holding a function the diff
    touched; targets that call each other's methods are merged, up to MAX_GROUP scopes per target. ts: ts_parse's
    result for the TS/JS files."""
    py, py_methods, py_concurrent = _py_scopes(wt, files)
    tsx, ts_methods, ts_concurrent = _ts_scopes(files, ts or {})
    return _build(py + tsx, py_methods | ts_methods, py_concurrent | ts_concurrent)


# method names that change the object they are called on: on a module-level name they write module state
MUTATORS = frozenset(
    {"append", "extend", "insert", "remove", "pop", "popitem", "clear", "update", "setdefault", "add", "discard"}
    | {"sort", "reverse", "put", "put_nowait", "set"}
)


def _root(node: ast.expr) -> str | None:
    """The name an attribute or subscript chain starts from: `os` for `os.environ["A"]`."""
    while isinstance(node, ast.Attribute | ast.Subscript):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def _module_names(tree: ast.Module) -> set[str]:
    """Names bound at module level, also inside module-level if/try/with/for blocks: assignments, imports, classes
    and functions. Over-approximates (a function nested in such a block adds its locals), which only makes a write
    more likely to count."""
    out: set[str] = set()
    todo: list[ast.stmt] = list(tree.body)
    while todo:
        s = todo.pop()
        if isinstance(s, ast.Import | ast.ImportFrom):
            out |= {a.asname or a.name.split(".")[0] for a in s.names}
        elif isinstance(s, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            out.add(s.name)
        else:
            out |= {n.id for n in ast.walk(s) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
            # imports and defs nested anywhere below, except handlers and match cases included
            todo += [c for c in ast.walk(s) if c is not s and isinstance(c, ast.Import | ast.ImportFrom | ast.ClassDef)]
            out |= {c.name for c in ast.walk(s) if isinstance(c, ast.FunctionDef | ast.AsyncFunctionDef)}
    return out


def _written(n: ast.AST) -> ast.expr | None:
    """The expression a node writes through: a stored or deleted attribute or subscript (any target form: plain,
    tuple, starred, for, with, augmented), the object of a mutating method call, or setattr/delattr's first argument."""
    if isinstance(n, ast.Attribute | ast.Subscript) and isinstance(n.ctx, ast.Store | ast.Del):
        return n
    if not isinstance(n, ast.Call):
        return None
    if isinstance(n.func, ast.Attribute) and n.func.attr in MUTATORS:
        return n.func.value
    if isinstance(n.func, ast.Name) and n.func.id in ("setattr", "delattr") and n.args:
        return n.args[0]
    return None


NAMESPACE = frozenset({"globals", "vars", "__import__"})  # calls that reach a module namespace without naming it
SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)


def _own(fn: FnNode | ast.Lambda) -> list[ast.AST]:
    """The nodes of fn's own scope: nested functions, lambdas and classes are their own scope."""
    out: list[ast.AST] = []
    todo = list(ast.iter_child_nodes(fn))
    while todo:
        n = todo.pop()
        out.append(n)
        if not isinstance(n, SCOPES):
            todo += ast.iter_child_nodes(n)
    return out


def _fn_writes(fn: FnNode | ast.Lambda, module: set[str], path: str) -> list[str]:
    a = fn.args
    own = _own(fn)
    local = {x.arg for x in (*a.posonlyargs, *a.args, *a.kwonlyargs, a.vararg, a.kwarg) if x is not None}
    local |= {n.id for n in own if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    shared = module - local
    out: list[str] = []
    for n in own:
        if isinstance(n, ast.Global | ast.Nonlocal):
            out.append(f"{path}:{n.lineno} {type(n).__name__.lower()} {', '.join(n.names)}")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in NAMESPACE:
            out.append(f"{path}:{n.lineno} {n.func.id}()")  # any use: the namespace itself is reachable
        elif isinstance(n, ast.Attribute) and n.attr == "f_globals":
            out.append(f"{path}:{n.lineno} f_globals")
        elif (x := _written(n)) is not None and _root(x) in shared:
            out.append(f"{path}:{x.lineno} {ast.unparse(x)}")
    # shortcut: a module-level object passed to a function that mutates it (`helper(REG)`) is not seen; a target
    # that does this is wrongly stateless. Upgrade when such a module turns up: follow module names into call arguments.
    return out


def module_writes(wt: Path, t: Target) -> list[str] | None:
    """For a Python target made only of module scopes: every write to module-level state by any function in its
    files, changed or not, class methods included (`global`, `globals()`, an assignment, deletion or mutating call on
    a module-level name, imports included, so `os.environ["A"] = "1"` counts). [] means the module keeps no state
    between calls. None for any other target.

    #22: ST and SJ modelled modules of plain functions (a dict passed from function to function) as state machines
    and the judge rejected the models run after run; such a module has no state machine to check."""
    if any(s != MODULE for s in t["scope"].split("+")) or any(langmod.of(p) != Lang.PYTHON for p in t["paths"]):
        return None
    out: list[str] = []
    for path in t["paths"]:
        tree = ast.parse((wt / path).read_text())
        names = _module_names(tree)
        for fn in ast.walk(tree):
            if isinstance(fn, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda):
                out += _fn_writes(fn, names, path)
    return out


# line-level signs that code keeps state, Python and TS/JS alike: only orders targets under the model cap
STATE_SIGNS = (
    re.compile(r"\b(?:self|this)\.\w+(?:\[[^\]]*\])?\s*(?:[-+*/%|&^]|\*\*|//|<<|>>|\?\?)?=(?!=)"),  # attribute write
    re.compile(r"^\s*(?:global|nonlocal)\b"),
    re.compile(r"\b(?:if|elif|while|match|case|switch)\b.*(?i:state|status|phase|mode|stage)"),  # branch on a state
)


def state_signal(wt: Path, t: Target, writes: list[str] | None) -> int:
    """How strongly a target looks stateful, from its changed functions' lines (attribute writes, global/nonlocal,
    branches and loops on a state-like name) plus its module-level writes (module_writes' result)."""
    files = {path: (wt / path).read_text().splitlines() for path in t["paths"]}
    lines = (line for f in t["functions"] for line in files[f["path"]][f["lo"] - 1 : f["hi"]])
    return sum(bool(r.search(line)) for line in lines for r in STATE_SIGNS) + len(writes or [])


# ---------------------------------------------------------------- validation


def _need(cond: object, msg: str) -> None:
    if not cond:
        raise Invalid(msg)


def _str(v: object) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _code(v: object, target: Target, where: str, wt: Path | None = None) -> None:
    """A path:line citation inside the target; with wt, a variable may also cite another file of the same language in
    the worktree."""
    _need(isinstance(v, str) and LOC.match(v), f"{where}: code must be path:line")
    path = str(v).rpartition(":")[0]
    outside = (
        wt is not None
        and langmod.of(path) == langmod.of(target["path"])
        and not PurePosixPath(path).is_absolute()
        and ".." not in PurePosixPath(path).parts
        and (wt / path).resolve().is_relative_to(wt.resolve())
        and (wt / path).is_file()
    )
    _need(path in target["paths"] or outside, f"{where}: code must cite {' or '.join(target['paths'])}")


def _obj(v: object, msg: str) -> dict[str, Any]:
    """Untrusted JSON narrowed to an object, or Invalid."""
    if not isinstance(v, dict):
        raise Invalid(msg)
    return v


def _list(v: object, msg: str, lo: int = 0, hi: int | None = None) -> list[Any]:
    """Untrusted JSON narrowed to a list of lo..hi items, or Invalid."""
    if not (isinstance(v, list) and lo <= len(v) and (hi is None or len(v) <= hi)):
        raise Invalid(msg)
    return v


def _conds(v: object, doms: dict[str, list[str]], where: str) -> None:
    for c in _list(v, f"{where} must be a list"):
        _need(isinstance(c, dict) and c.get("var") in doms, f"{where}: var must name a variable")
        vals = c.get("in")
        _need(
            isinstance(vals, list) and vals and all(x in doms[c["var"]] for x in vals),
            f"{where}: in must be a non-empty subset of {c['var']}'s domain",
        )


def _chain(n: ast.expr) -> bool:
    depth = 0
    while isinstance(n, ast.Attribute):
        n, depth = n.value, depth + 1
    return isinstance(n, ast.Name) and (n.id != "self" or depth > 0)


def _norm(expr: str, ts: bool = False) -> str:
    """An observe expression in the form distinctions use (ast.unparse; TypeScript without spaces), so spacing or
    parentheses cannot dodge them."""
    return re.sub(r"\s+", "", expr) if ts else ast.unparse(ast.parse(expr, mode="eval"))


# this.a(.b)*, optionally ending in .length or === null: what tsobserve.mjs reads without eval (T-61 P2)
TS_OBSERVE = re.compile(r"^this(\.[A-Za-z_$][\w$]*)+( === null)?$")


def observe_ok(expr: str, ts: bool = False) -> bool:
    """Python: self.a(.b)*, name(.b)*, len(<chain>) or <chain> is None. TypeScript: this.a(.b)*, <chain>.length or
    <chain> === null. Nothing else, so the tracer can evaluate it safely."""
    if ts:
        return bool(TS_OBSERVE.match(expr))
    try:
        n = ast.parse(expr, mode="eval").body
    except SyntaxError:
        return False
    if isinstance(n, ast.Call):
        return (isinstance(n.func, ast.Name) and n.func.id == "len" and len(n.args) == 1 and not n.keywords) and _chain(
            n.args[0]
        )
    if isinstance(n, ast.Compare):
        return (
            len(n.ops) == 1
            and isinstance(n.ops[0], ast.Is)
            and isinstance(n.comparators[0], ast.Constant)
            and n.comparators[0].value is None
            and _chain(n.left)
        )
    return _chain(n)


def _machine(raw: object, target: Target, wt: Path) -> None:
    m = _obj(raw, "machine must be an object")
    names: list[str] = []

    def ident(n: object) -> None:
        _need(isinstance(n, str) and IDENT.match(n) and n not in RESERVED, f"bad identifier {n!r}")
        names.append(str(n))

    ident(m.get("name"))
    ts = langmod.of(target["path"]) == Lang.TYPESCRIPT
    vs = _list(m.get("variables"), "machine needs 1-8 variables", 1, 8)
    acts = _list(m.get("actions"), f"machine needs 1-{MAX_ACTIONS} actions", 1, MAX_ACTIONS)
    invs = _list(m.get("invariants", []), "machine allows 0-20 invariants", 0, 20)
    lvs = _list(m.get("liveness", []), "machine allows 0-10 liveness properties", 0, 10)
    sps = _list(m.get("steps", []), "machine allows 0-10 steps", 0, 10)
    m["invariants"], m["liveness"], m["steps"] = invs, lvs, sps
    doms: dict[str, list[str]] = {}
    for v in vs:
        _need(isinstance(v, dict), "variable must be an object")
        ident(v.get("name"))
        where = f"variable {v.get('name')}"
        d = v.get("domain")
        _need(
            isinstance(d, list)
            and 2 <= len(d) <= 12
            and len(set(d)) == len(d)
            and all(isinstance(x, str) and VALUE.match(x) for x in d),
            f"{where}: domain needs 2-12 unique short string values",
        )
        i = v.get("init")
        _need(isinstance(i, list) and i and set(i) <= set(d), f"{where}: init must be a subset of domain")
        _code(v.get("code"), target, where, wt)
        if "observe" in v:
            o = v["observe"]
            _need(isinstance(o, dict) and _str(o.get("expr")), f"{where}: observe needs expr and map")
            _need(len(o["expr"]) <= MAX_OBS_KEY, f"{where}: observe.expr is over {MAX_OBS_KEY} characters")
            _need(
                observe_ok(o["expr"], ts),
                f"{where}: observe.expr must be "
                + ("this.a.b, this.a.length or this.a === null" if ts else "self.a.b, name.b, len(...) or ... is None"),
            )
            mp = o.get("map")
            _need(
                isinstance(mp, dict) and 0 < len(mp) <= MAX_OBS_KEYS,
                f"{where}: observe.map needs 1-{MAX_OBS_KEYS} keys",
            )
            _need(
                all(_str(k) and len(k) <= MAX_OBS_KEY and x in d for k, x in mp.items()),
                f"{where}: observe.map keys need at most {MAX_OBS_KEY} characters and values must be in the domain",
            )
        doms[str(v.get("name"))] = d
    observed = {_norm(v["observe"]["expr"], ts): v for v in vs if "observe" in v}
    for dd in target["distinctions"]:
        if (ov := observed.get(_norm(dd["expr"], ts) if ts else dd["expr"])) and dd["key"] not in ov["observe"]["map"]:
            raise Invalid(
                f"{dd['path']}:{dd['line']} compares {dd['expr']} to {dd['key']}; "
                f"variable {ov['name']}'s observe.map has no entry for it"
            )
    for a in acts:
        _need(isinstance(a, dict), "action must be an object")
        where = f"action {a.get('name')}"
        ident(a.get("name"))
        _code(a.get("code"), target, where)
        _need(
            a.get("call") in target["methods"],
            f"{where}: call must name a function of the target's files, one of {target['methods'][:40]}",
        )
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
    act_names = {a["name"] for a in acts}
    for p in lvs:
        _need(isinstance(p, dict), "liveness property must be an object")
        ident(p.get("name"))
        where = f"liveness {p.get('name')}"
        for k in ("when", "then"):
            _conds(p.get(k), doms, f"{where} {k}")
            _need(p[k], f"{where}: {k} must be non-empty")
        fair = p.get("fair")
        _need(isinstance(fair, list) and set(fair) <= act_names, f"{where}: fair must list action names")
        _need(_str(p.get("source")), f"{where}: source required (the stated contract it comes from)")
    for sp in sps:
        _need(isinstance(sp, dict), "step must be an object")
        ident(sp.get("name"))
        where = f"step {sp.get('name')}"
        for k in ("when", "then"):
            _conds(sp.get(k), doms, f"{where} {k}")
            _need(sp[k], f"{where}: {k} must be non-empty")
        _need(_str(sp.get("source")), f"{where}: source required (the stated contract it comes from)")
    _need(len(set(names)) == len(names), "machine, variable, action and invariant names must be unique")


def validate_extraction(
    raw: object, target: Target, *, wt: Path, keep_observe: dict[str, Any] | None = None
) -> Extraction:
    v = _obj(raw, "extraction must be an object")
    _need(v.get("target") == target["id"], f"target must be {target['id']}")
    _need(isinstance(v.get("stateless"), bool), "stateless must be a bool")
    bm = _list(v.setdefault("branch_map", []), "branch_map must be a list")
    seen: list[str] = []
    for e in bm:
        _need(isinstance(e, dict) and _str(e.get("stateless")), "branch_map entries need a non-empty stateless reason")
        seen.append(e.get("branch"))
    if v["stateless"]:
        _need(keep_observe is None, "a conformance repair must keep the machine, not declare the target stateless")
        _need(_str(v.get("stateless_reason")), "stateless: true needs stateless_reason")
        _need(v.get("machine") is None, "stateless: true takes no machine")
    else:
        _need(
            not (target["concurrent"] and len(target["awaits"]) > MAX_ACTIONS),
            f"{len(target['awaits'])} suspension or lock boundaries need more than {MAX_ACTIONS} actions: "
            "only stateless: true can pass",
        )
        m: dict[str, Any] = v["machine"] if isinstance(v.get("machine"), dict) else {}
        _machine(v.get("machine"), target, wt)
        v.setdefault("stateless_reason", "")
        seen += [b for a in m["actions"] for b in a["branches"]]
        if target["concurrent"]:
            codes = {a["code"] for a in m["actions"]}
            for loc in target["awaits"]:
                _need(loc in codes, f"{loc} is a suspension or lock boundary but no action cites it")
        got = {x["name"]: x.get("observe") for x in m["variables"]}
        for name, obs in (keep_observe or {}).items():
            _need(got.get(name) == obs, f"variable {name}: keep observe unchanged ({json.dumps(obs)})")
    ids = [b["id"] for b in target["branches"]]
    _need(not (unknown := sorted(set(seen) - set(ids), key=str)), f"unknown branch ids {unknown}")
    _need(not (missing := [b for b in ids if b not in seen]), f"branches not mapped: {missing}")
    _need(not (twice := sorted({b for b in seen if seen.count(b) > 1})), f"branches mapped twice: {twice}")
    return cast("Extraction", v)


def validate_verdict(raw: object, target: Target) -> dict[str, Any]:
    v = _obj(raw, "verdict must be an object")
    _need(v.get("target") == target["id"], f"target must be {target['id']}")
    _need(isinstance(v.get("faithful"), bool), "faithful must be a bool")
    ds = _list(v.get("defects"), "defects must be a list")
    for d in ds:
        _need(isinstance(d, dict) and d.get("kind") in DEFECT_KINDS, f"defect kind must be one of {DEFECT_KINDS}")
        _need(_str(d.get("detail")), "defect detail required")
        # "a.py:12-14" or "`a.py:12`" cite a line well enough: keep its first path:line (#22: SJ failed twice on one)
        if isinstance(code := d.get("code"), str) and (m := LOC_HEAD.match(code.strip(" `"))):
            d["code"] = m[0]
        _need(isinstance(d.get("code"), str) and LOC.match(d["code"]), f"defect code must be path:line, got {code!r}")
    _need(v["faithful"] == (not ds), "faithful must be true exactly when defects is empty")
    return v


# ---------------------------------------------------------------- components


def components(m: Machine) -> list[Machine]:
    """Split the machine into classes of variables no action, invariant or liveness property couples. Exact: actions of
    different classes never read or write each other's variables, so the reachable set is the product of the classes'
    reachable sets, and every property lives in one class."""
    parent = {v["name"]: v["name"] for v in m["variables"]}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = x = parent[parent[x]]
        return x

    def union(xs: list[str]) -> None:
        for x in xs[1:]:
            parent[find(x)] = find(xs[0])

    acts = {a["name"]: a for a in m["actions"]}
    for a in m["actions"]:
        union([c["var"] for c in a["guard"]] + [e["var"] for e in a["effect"]])
    for inv in m["invariants"]:
        union([c["var"] for c in inv["forbid"]])
    for p in m.get("liveness", []):
        fair = [e["var"] for f in p["fair"] for e in acts[f]["effect"]]
        union([c["var"] for c in p["when"] + p["then"]] + fair)
    for sp in m.get("steps", []):
        union([c["var"] for c in sp["when"] + sp["then"]])
    classes: dict[str, set[str]] = {}
    for v in m["variables"]:
        classes.setdefault(find(v["name"]), set()).add(v["name"])
    if len(classes) == 1:
        return [m]
    return [
        Machine(
            name=f"{m['name']}_{i}",
            variables=[v for v in m["variables"] if v["name"] in names],
            actions=[a for a in m["actions"] if a["effect"][0]["var"] in names],
            invariants=[inv for inv in m["invariants"] if inv["forbid"][0]["var"] in names],
            liveness=[p for p in m.get("liveness", []) if p["when"][0]["var"] in names],
            steps=[sp for sp in m.get("steps", []) if sp["when"][0]["var"] in names],
        )
        for i, names in enumerate(classes.values(), 1)
    ]


# ---------------------------------------------------------------- enumeration


def _idx(m: Machine) -> dict[str, int]:
    return {v["name"]: i for i, v in enumerate(m["variables"])}


def _holds(conds: list[Cond], s: State, idx: dict[str, int]) -> bool:
    return all(s[idx[c["var"]]] in c["in"] for c in conds)


def _apply(a: Action, s: State, idx: dict[str, int]) -> State:
    t = list(s)
    for e in a["effect"]:
        t[idx[e["var"]]] = e["to"]
    return tuple(t)


def _bfs(m: Machine, guards: bool) -> tuple[list[State], dict[State, tuple[State, str] | None]]:
    idx = _idx(m)
    init = [tuple(s) for s in itertools.product(*(v["init"] for v in m["variables"]))]
    pred: dict[State, tuple[State, str] | None] = dict.fromkeys(init)
    order, q = list(init), deque(init)
    while q:
        s = q.popleft()
        for a in m["actions"]:
            if guards and not _holds(a["guard"], s, idx):
                continue
            if (nxt := _apply(a, s, idx)) not in pred:
                if len(pred) >= PY_MAX_STATES:
                    raise Invalid(f"state space over {PY_MAX_STATES} in {m['name']}")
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


def _sccs(nodes: list[int], succ: Callable[[int], list[int]]) -> dict[int, int]:
    """Iterative Tarjan: node -> strongly connected component id."""
    index: dict[int, int] = {}
    low: dict[int, int] = {}
    on: set[int] = set()
    stack: list[int] = []
    comp: dict[int, int] = {}
    count = 0
    for r in nodes:
        if r in index:
            continue
        index[r] = low[r] = len(index)
        stack.append(r)
        on.add(r)
        work = [(r, iter(succ(r)))]
        while work:
            v, it = work[-1]
            for w in it:
                if w not in index:
                    index[w] = low[w] = len(index)
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(succ(w))))
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == index[v]:
                    c, count = count, count + 1
                    while True:
                        w = stack.pop()
                        on.discard(w)
                        comp[w] = c
                        if w == v:
                            break
    return comp


def _path(src: int, succ: Callable[[int], list[tuple[int, str]]], goal: Callable[[int], bool]) -> list[tuple[int, str]]:
    """Shortest (node, action) steps from src to a node meeting goal; [] when src meets it; src must reach one."""
    pred: dict[int, tuple[int, str] | None] = {src: None}
    q = deque([src])
    while q:
        v = q.popleft()
        if goal(v):
            out = []
            while (p := pred[v]) is not None:
                out.append((v, p[1]))
                v = p[0]
            return out[::-1]
        for w, a in succ(v):
            if w not in pred:
                pred[w] = (v, a)
                q.append(w)
    raise AssertionError("goal unreachable")


def _liveness(m: Machine, order: list[State], pred: dict[State, tuple[State, str] | None]) -> list[Violation]:
    """Per property: a reachable state where `when` holds and `then` fails that can reach, through states where
    `then` keeps failing, a strongly connected component a weakly fair run can stay in forever."""
    props = m.get("liveness") or []
    if not props:
        return []
    idx = _idx(m)
    pos = {s: i for i, s in enumerate(order)}
    edges: list[list[tuple[int, str]]] = []
    enabled: list[set[str]] = []
    for s in order:
        # a step that leaves every variable unchanged is a stutter: under WF_vars it neither enables nor takes an action
        moves = [(a["name"], t) for a in m["actions"] if _holds(a["guard"], s, idx) and (t := _apply(a, s, idx)) != s]
        enabled.append({a for a, _ in moves})
        edges.append([(pos[t], a) for a, t in moves])
    return [v for p in props if (v := _live_one(m, p=p, order=order, pred=pred, edges=edges, enabled=enabled))]


def _live_one(
    m: Machine,
    *,
    p: Liveness,
    order: list[State],
    pred: dict[State, tuple[State, str] | None],
    edges: list[list[tuple[int, str]]],
    enabled: list[set[str]],
) -> Violation | None:
    idx, names = _idx(m), [v["name"] for v in m["variables"]]
    bad = [not _holds(p["then"], s, idx) for s in order]
    nodes = [i for i, b in enumerate(bad) if b]

    def inside(i: int) -> list[tuple[int, str]]:
        return [(j, a) for j, a in edges[i] if bad[j]]

    comp = _sccs(nodes, lambda i: [j for j, _ in inside(i)])
    members: dict[int, list[int]] = {}
    for i in nodes:
        members.setdefault(comp[i], []).append(i)

    def fair_in(c: int, cs: list[int]) -> bool:
        # weak fairness lets a run stay in C when each fair action is disabled somewhere in C or taken inside it
        return all(
            any(f not in enabled[i] for i in cs) or any(a == f and comp.get(j) == c for i in cs for j, a in edges[i])
            for f in p["fair"]
        )

    fair_cs = {c for c, cs in members.items() if fair_in(c, cs)}
    reach = {i for i in nodes if comp[i] in fair_cs}
    rev: dict[int, list[int]] = {}
    for i in nodes:
        for j, _ in inside(i):
            rev.setdefault(j, []).append(i)
    q = deque(reach)
    while q:
        for i in rev.get(q.popleft(), []):
            if i not in reach:
                reach.add(i)
                q.append(i)
    s = next((i for i in nodes if i in reach and _holds(p["when"], order[i], idx)), None)
    if s is None:
        return None
    lead = _path(s, inside, lambda i: comp[i] in fair_cs)
    c = lead[-1][0] if lead else s
    cid = comp[c]

    def in_c(i: int) -> list[tuple[int, str]]:
        return [(j, a) for j, a in edges[i] if comp.get(j) == cid]

    cycle: list[tuple[int, str]] = []
    cur = c
    for f in p["fair"]:
        if off := {i for i in members[cid] if f not in enabled[i]}:
            cycle += _path(cur, in_c, off.__contains__)
        else:
            src = next(i for i in members[cid] if any(a == f for _, a in in_c(i)))
            cycle += _path(cur, in_c, src.__eq__)
            cycle.append(next((j, a) for j, a in in_c(src) if a == f))
        cur = cycle[-1][0] if cycle else cur
    if cycle:  # close the loop and drop its last step: it returns to c, which the trace already holds
        cycle = (cycle + _path(cur, in_c, c.__eq__))[:-1] if cur != c else cycle[:-1]
    trace = _trace(m, order[s], pred)
    trace += [Step(action=a, state=dict(zip(names, order[i], strict=True))) for i, a in lead + cycle]
    return Violation(kind="liveness", name=p["name"], trace=trace, loop_from=len(trace) - 1 - len(cycle))


def _enumerate_one(m: Machine) -> Enumeration:
    """Breadth-first search of one component; raises Invalid when it has more than PY_MAX_STATES states."""
    idx = _idx(m)
    order, pred = _bfs(m, guards=True)
    vio: list[Violation] = [
        Violation(kind="invariant", name=inv["name"], trace=_trace(m, bad, pred))
        for inv in m["invariants"]
        if (bad := next((s for s in order if _holds(inv["forbid"], s, idx)), None))
    ]
    vio += [
        Violation(kind="unguarded", name=a["name"], trace=_trace(m, bad, pred))
        for a in _checked_pre(m)
        if (bad := next((s for s in order if not _holds(a["guard"], s, idx)), None))
    ]
    vio += _liveness(m, order, pred)
    vio += _step_violations(m, order, pred)
    seen = [{s[i] for s in order} for i in range(len(idx))]
    violated = {v["name"] for v in vio if v["kind"] == "invariant"}
    # an invariant that no state breaks even with every guard dropped is vacuous: it checks nothing
    try:
        loose: list[State] | None = _bfs(m, guards=False)[0] if len(violated) < len(m["invariants"]) else []
    except Invalid:
        loose = None  # unguarded space over the cap: vacuity unknown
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
        vacuous=[]
        if loose is None
        else [
            inv["name"]
            for inv in m["invariants"]
            if inv["name"] not in violated and not any(_holds(inv["forbid"], s, idx) for s in loose)
        ],
        components=[
            Component(
                name=m["name"],
                variables=list(idx),
                states=len(order),
                # breadth-first order ends at a deepest state; depth counts states, as everystate's does
                depth=len(_trace(m, order[-1], pred)),
                method="enumerated",
            )
        ],
        unenumerated=[],
    )


def _step_violations(m: Machine, order: list[State], pred: dict[State, tuple[State, str] | None]) -> list[Violation]:
    """Per action property, the first reachable edge (breadth-first) from a `when` state to a `then` state; a step
    that changes nothing is a stutter, which [][...]_vars does not constrain."""
    idx, names = _idx(m), [v["name"] for v in m["variables"]]
    out: list[Violation] = []
    for sp in m.get("steps", []):
        edge = next(
            (
                (s, a["name"], t)
                for s in order
                if _holds(sp["when"], s, idx)
                for a in m["actions"]
                if _holds(a["guard"], s, idx) and (t := _apply(a, s, idx)) != s and _holds(sp["then"], t, idx)
            ),
            None,
        )
        if edge:
            s, a, t = edge
            trace = [*_trace(m, s, pred), Step(action=a, state=dict(zip(names, t, strict=True)))]
            out.append(Violation(kind="step", name=sp["name"], trace=trace))
    return out


def _bad_step(m: Machine, sp: ActionProp, trace: list[Step]) -> bool:
    """The trace's last step breaks the action property: from a `when` state to a different `then` state."""
    if len(trace) < 2:
        return False
    idx, names = _idx(m), [v["name"] for v in m["variables"]]
    s, t = (tuple(x["state"][n] for n in names) for x in trace[-2:])
    return s != t and _holds(sp["when"], s, idx) and _holds(sp["then"], t, idx)


def _combine(m: Machine, es: list[Enumeration], notes: list[str] | None = None) -> Enumeration:
    """Per-component results as one enumeration of m: traces lifted to every variable, the others held at init."""
    names = [v["name"] for v in m["variables"]]
    base = {v["name"]: v["init"][0] for v in m["variables"]}
    vio: list[Violation] = []
    for e in es:
        for v in e["violations"]:
            lifted = Violation(
                kind=v["kind"],
                name=v["name"],
                trace=[
                    Step(action=s["action"], state={n: s["state"].get(n, base[n]) for n in names}) for s in v["trace"]
                ],
            )
            if "loop_from" in v:
                lifted["loop_from"] = v["loop_from"]
            vio.append(lifted)
    counts = [c["states"] for e in es for c in e["components"]]
    out = Enumeration(
        states=None if None in counts else math.prod(n for n in counts if n is not None),
        violations=vio,
        dead_values=[x for e in es for x in e["dead_values"]],
        dead_actions=[x for e in es for x in e["dead_actions"]],
        vacuous=[x for e in es for x in e["vacuous"]],
        components=[c for e in es for c in e["components"]],
        unenumerated=[x for e in es for x in e["unenumerated"]],
    )
    if notes:
        out["notes"] = notes
    return out


def enumerate_(m: Machine) -> Enumeration:
    """arbiter's own check, component by component; raises Invalid when a component is over PY_MAX_STATES."""
    return _combine(m, [_enumerate_one(c) for c in components(m)])


def replay(m: Machine, trace: list[Step]) -> bool:
    """True when the trace is a run of m under arbiter's semantics: an initial state, then enabled actions only."""
    idx, names = _idx(m), [v["name"] for v in m["variables"]]
    acts = {a["name"]: a for a in m["actions"]}
    try:
        states = [tuple(s["state"][n] for n in names) for s in trace]
    except (KeyError, TypeError):
        return False
    if not states or any(states[0][i] not in v["init"] for i, v in enumerate(m["variables"])):
        return False
    for prev, step, cur in zip(states, trace[1:], states[1:], strict=False):
        a = acts.get(step["action"] or "")
        if a is None or not _holds(a["guard"], prev, idx) or _apply(a, prev, idx) != cur:
            return False
    return True


def _lasso(m: Machine, p: Liveness, trace: list[Step], loop: int) -> bool:
    """arbiter's check of a checker's liveness counterexample: a run, a closing step back to trace[loop], a state
    where `when` holds after which `then` never does, and a loop that a weakly fair run may take forever."""
    if not replay(m, trace) or not 0 <= loop < len(trace):
        return False
    idx, names = _idx(m), [v["name"] for v in m["variables"]]
    states = [tuple(s["state"][n] for n in names) for s in trace]
    last, back = states[-1], states[loop]
    closing = {
        a["name"]
        for a in m["actions"]
        if back != last and _holds(a["guard"], last, idx) and _apply(a, last, idx) == back
    }
    if last != back and not closing:
        return False
    if not any(
        _holds(p["when"], s, idx) and not any(_holds(p["then"], t, idx) for t in states[min(i, loop) :])
        for i, s in enumerate(states)
    ):
        return False
    taken = {s["action"] for s in trace[loop + 1 :]} | closing
    acts = {a["name"]: a for a in m["actions"]}

    def moves(f: str, s: State) -> bool:
        return _holds(acts[f]["guard"], s, idx) and _apply(acts[f], s, idx) != s

    return all(f in taken or not all(moves(f, s) for s in states[loop:]) for f in p["fair"])


# ---------------------------------------------------------------- TLA+


def _set(xs: list[str]) -> str:
    return "{" + ", ".join(map(json.dumps, xs)) + "}"


def cond_text(conds: list[Cond]) -> str:
    return " /\\ ".join(f"{c['var']} \\in {_set(c['in'])}" for c in conds) or "TRUE"


def _checked_pre(m: Machine) -> list[Action]:
    return [a for a in m["actions"] if not a["guard_enforced"] and a["guard"]]


def render_tla(m: Machine) -> tuple[str, str]:
    """(module text, cfg text) for the machine; TypeOK, one Inv_ per invariant, one Pre_ per unenforced guard, one
    Live_ per liveness property under weak fairness of its fair actions, one Step_ per action property."""
    names = [v["name"] for v in m["variables"]]
    props = m.get("liveness") or []
    steps = m.get("steps") or []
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
    fair = [a["name"] for a in m["actions"] if any(a["name"] in p["fair"] for p in props)]
    lines += [
        # a component no action changes (a value fixed at construction) only stutters
        "Next == " + (" \\/ ".join(a["name"] for a in m["actions"]) or "FALSE"),
        "Spec == Init /\\ [][Next]_vars" + "".join(f" /\\ WF_vars({a})" for a in fair),
        "TypeOK == " + " /\\ ".join(f"{v['name']} \\in {_set(v['domain'])}" for v in m["variables"]),
        *(f"Inv_{inv['name']} == ~({cond_text(inv['forbid'])})" for inv in m["invariants"]),
        *(f"Pre_{a['name']} == {cond_text(a['guard'])}" for a in _checked_pre(m)),
        *(f"Live_{p['name']} == [](({cond_text(p['when'])}) => <>({cond_text(p['then'])}))" for p in props),
        *(f"Step_{s['name']} == [][({cond_text(s['when'])}) => ~(({cond_text(s['then'])})')]_vars" for s in steps),
        "====",
    ]
    cfg = [
        "SPECIFICATION Spec",
        "INVARIANT TypeOK",
        *(f"INVARIANT Inv_{inv['name']}" for inv in m["invariants"]),
        *(f"INVARIANT Pre_{a['name']}" for a in _checked_pre(m)),
        *(f"PROPERTY Live_{p['name']}" for p in props),
        *(f"PROPERTY Step_{s['name']}" for s in steps),
        "CHECK_DEADLOCK FALSE",
    ]
    return "\n".join(lines) + "\n", "\n".join(cfg) + "\n"


def _write_module(d: Path, m: Machine) -> None:
    tla, cfg = render_tla(m)
    (d / f"{m['name']}.tla").write_text(tla)
    (d / f"{m['name']}.cfg").write_text(cfg)


def _es(d: Path, name: str, args: list[str], timeout: int, out: str) -> tuple[dict[str, Any] | None, int | None]:
    """Run everystate on d/name.tla; (its last JSON line or None, exit code or None on timeout)."""
    try:
        p = subprocess.run(
            [str(CHECKER), *args, "-config", f"{name}.cfg", f"{name}.tla"],
            cwd=d,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return None, None
    (d / out).write_text(f"{p.stdout}\n--- stderr ---\n{p.stderr}")
    try:
        last = json.loads([x for x in p.stdout.splitlines() if x.strip()][-1])
    except (json.JSONDecodeError, IndexError):
        return None, p.returncode
    return (last if isinstance(last, dict) else None), p.returncode


def crosscheck(d: Path, m: Machine, e: Enumeration) -> str | None:
    """Render the module into d and run everystate on it; None when it agrees with arbiter's enumeration."""
    name = m["name"]
    _write_module(d, m)
    if not CHECKER.exists():
        return "checker everystate not installed"
    prefix = {"invariant": "Inv_", "unguarded": "Pre_", "liveness": "Live_", "step": "Step_"}
    names = {prefix[v["kind"]] + v["name"] for v in e["violations"]}
    last, code = _es(d, name, ["-json"], CHECKER_TIMEOUT_S, f"{name}.checker.out")
    status = "timeout" if code is None else "unparsable" if last is None else str(last.get("status"))
    bad, distinct = str((last or {}).get("name") or ""), (last or {}).get("distinct")
    # everystate (0.4.5+) reports "invariant-init" when an initial state already breaks the invariant
    if (status == "ok" and not names and distinct == e["states"]) or (status in FAILED and bad in names):
        return None
    return f"checker disagreement: {status} {bad}; arbiter found {sorted(names)} in {e['states']} states"


def _es_violation(m: Machine, r: dict[str, Any]) -> Violation | None:
    """everystate's counterexample as a Violation, only when arbiter's own semantics accept it."""
    raw, names = str(r.get("name") or ""), [v["name"] for v in m["variables"]]
    try:  # everystate prints each value JSON-encoded inside a string: "\"false\""
        trace = [Step(action=s.get("action"), state={n: json.loads(s["state"][n]) for n in names}) for s in r["trace"]]
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError):
        return None
    if raw.startswith("Live_"):
        p = next((p for p in m.get("liveness", []) if f"Live_{p['name']}" == raw), None)
        loop = r.get("loopTo")
        if p is None or not isinstance(loop, int) or not _lasso(m, p, trace, loop):
            return None
        return Violation(kind="liveness", name=p["name"], trace=trace, loop_from=loop)
    if not replay(m, trace):
        return None
    if raw.startswith("Step_"):
        sp = next((s for s in m.get("steps", []) if f"Step_{s['name']}" == raw), None)
        return Violation(kind="step", name=sp["name"], trace=trace) if sp and _bad_step(m, sp, trace) else None
    got = _broken(m, trace[-1]["state"])
    return (
        Violation(kind=got[0], name=got[1], trace=trace) if got and raw in (f"Inv_{got[1]}", f"Pre_{got[1]}") else None
    )


def _broken(m: Machine, state: dict[str, str]) -> tuple[Literal["invariant", "unguarded"], str] | None:
    """The first invariant, then unenforced guard, the state breaks."""
    idx = _idx(m)
    s = tuple(state[v["name"]] for v in m["variables"])
    if inv := next((i for i in m["invariants"] if _holds(i["forbid"], s, idx)), None):
        return "invariant", inv["name"]
    if a := next((a for a in _checked_pre(m) if not _holds(a["guard"], s, idx)), None):
        return "unguarded", a["name"]
    return None


# ---------------------------------------------------------------- SMT (z3)


def _all(xs: list[str]) -> str:
    return "true" if not xs else xs[0] if len(xs) == 1 else f"(and {' '.join(xs)})"


def _any(xs: list[str]) -> str:
    return "false" if not xs else xs[0] if len(xs) == 1 else f"(or {' '.join(xs)})"


def render_smt(m: Machine, k: int, query: Literal["base", "step"]) -> str:
    """SMT-LIB for k steps of m: each variable at step t is an Int holding its domain index.

    base: a run from Init of k steps (stuttering allowed) that breaks P at some step, with the values to read it back.
    step: k+1 distinct states on a path, P in the first k, not P in the last (k-induction's step case)."""
    vs = m["variables"]
    ix = {v["name"]: {x: i for i, x in enumerate(v["domain"])} for v in vs}

    def x(n: str, t: int) -> str:
        return f"|{n}@{t}|"

    def holds(cs: list[Cond], t: int) -> str:
        return _all([_any([f"(= {x(c['var'], t)} {ix[c['var']][val]})" for val in c["in"]]) for c in cs])

    def trans(t: int) -> str:
        names = [v["name"] for v in vs]
        acts = [
            _all(
                [
                    holds(a["guard"], t),
                    *(f"(= {x(e['var'], t + 1)} {ix[e['var']][e['to']]})" for e in a["effect"]),
                    *(f"(= {x(n, t + 1)} {x(n, t)})" for n in names if n not in {e["var"] for e in a["effect"]}),
                ]
            )
            for a in m["actions"]
        ]
        return _any([*acts, _all([f"(= {x(n, t + 1)} {x(n, t)})" for n in names])])

    def good(t: int) -> str:
        return _all(
            [
                *(f"(not {holds(inv['forbid'], t)})" for inv in m["invariants"]),
                *(holds(a["guard"], t) for a in _checked_pre(m)),
            ]
        )

    out = ["(set-logic QF_LIA)"]
    for t in range(k + 1):
        for v in vs:
            out += [
                f"(declare-fun {x(v['name'], t)} () Int)",
                f"(assert (and (<= 0 {x(v['name'], t)}) (< {x(v['name'], t)} {len(v['domain'])})))",
            ]
    out += [f"(assert {trans(t)})" for t in range(k)]
    if query == "base":
        out.append(
            f"(assert {_all([_any([f'(= {x(v["name"], 0)} {ix[v["name"]][i]})' for i in v['init']]) for v in vs])})"
        )
        out.append(f"(assert {_any([f'(not {good(t)})' for t in range(k + 1)])})")
        out += ["(check-sat)", f"(get-value ({' '.join(x(v['name'], t) for t in range(k + 1) for v in vs)}))"]
    else:
        out += [f"(assert {good(t)})" for t in range(k)]
        out.append(f"(assert (not {good(k)}))")
        for i, j in itertools.combinations(range(k + 1), 2):
            out.append(f"(assert {_any([f'(not (= {x(v["name"], i)} {x(v["name"], j)}))' for v in vs])})")
        out.append("(check-sat)")
    return "\n".join(out) + "\n"


def _z3(path: Path) -> tuple[str, str]:
    """(sat | unsat | unknown, stdout) of one z3 query."""
    try:
        p = subprocess.run(
            [str(Z3), "-smt2", f"-T:{Z3_TIMEOUT_S}", str(path)],
            capture_output=True,
            text=True,
            timeout=Z3_TIMEOUT_S + 30,
        )
    except subprocess.TimeoutExpired:
        return "unknown", ""
    first = p.stdout.split("\n", 1)[0].strip()
    return (first if first in ("sat", "unsat") else "unknown"), p.stdout


def _bmc(d: Path, m: Machine, depth: int, notes: list[str]) -> tuple[str, list[Violation]]:
    f = d / f"{m['name']}.k{depth}.base.smt2"
    f.write_text(render_smt(m, depth, "base"))
    verdict, out = _z3(f)
    if verdict != "sat":
        return verdict, []
    vals = {(n, int(t)): int(x) for n, t, x in re.findall(r"\(\|([A-Za-z0-9_]+)@(\d+)\| (\d+)\)", out)}
    idx, vs = _idx(m), m["variables"]
    try:
        states = [tuple(v["domain"][vals[v["name"], t]] for v in vs) for t in range(depth + 1)]
    except (KeyError, IndexError):
        notes.append(f"{m['name']}: z3 model unreadable")
        return verdict, []
    trace = [Step(action=None, state=dict(zip(idx, states[0], strict=True)))]
    for prev, cur in itertools.pairwise(states):
        if cur == prev:
            continue  # stuttering
        a = next((a for a in m["actions"] if _holds(a["guard"], prev, idx) and _apply(a, prev, idx) == cur), None)
        trace.append(Step(action=a["name"] if a else None, state=dict(zip(idx, cur, strict=True))))
    end = next((i for i, s in enumerate(trace) if _broken(m, s["state"])), None)
    if end is None or not replay(m, trace := trace[: end + 1]):
        notes.append(f"{m['name']}: z3 trace did not replay")
        return verdict, []
    broken = _broken(m, trace[-1]["state"])
    assert broken is not None  # the trace was cut at the first broken state
    return verdict, [Violation(kind=broken[0], name=broken[1], trace=trace)]


def bmc(d: Path, m: Machine, depth: int, notes: list[str] | None = None) -> list[Violation]:
    """z3 bounded check: a violation of an invariant or unenforced guard within depth steps, replayed by arbiter."""
    return _bmc(d, m, depth, [] if notes is None else notes)[1]


def _induct(d: Path, m: Machine, notes: list[str]) -> tuple[int | None, list[Violation]]:
    for k in range(1, K_MAX + 1):
        verdict, vs = _bmc(d, m, k, notes)
        if verdict != "unsat":
            return None, vs
        f = d / f"{m['name']}.k{k}.step.smt2"
        f.write_text(render_smt(m, k, "step"))
        if _z3(f)[0] == "unsat":
            return k, []
    return None, []


def induct(d: Path, m: Machine) -> int | None:
    """The k (1..K_MAX) at which z3 k-induction proves every invariant and unenforced guard, else None."""
    return _induct(d, m, [])[0]


# ---------------------------------------------------------------- the ladder above the cap


def _bounded(d: Path, m: Machine, notes: list[str]) -> list[Violation]:
    """Depth-limited search: everystate random simulation and z3 BMC to BOUNDED_DEPTH. Finds, never proves."""
    vs: list[Violation] = []
    if CHECKER.exists():
        sim = ["-json", "-simulate", f"num={SIM_RUNS}", "-depth", str(SIM_DEPTH), "-seed", "1"]
        r, _ = _es(d, m["name"], sim, ES_TIMEOUT_S, f"{m['name']}.simulate.out")
        if r and r.get("status") in FAILED and (v := _es_violation(m, r)):
            vs.append(v)
    if Z3.exists():
        vs += [v for v in bmc(d, m, BOUNDED_DEPTH, notes) if v["name"] not in {x["name"] for x in vs}]
    return vs


def _ladder(d: Path, m: Machine, bounded: bool, notes: list[str]) -> tuple[Enumeration, str | None]:
    """Settle a component over PY_MAX_STATES: everystate plus z3 BMC to its depth, else z3 k-induction, else (when
    bounded) a depth-limited search that leaves the component incomplete."""
    # z3 checks neither liveness nor action properties: above the cap only everystate's full search settles them
    name, live = m["name"], bool(m.get("liveness") or m.get("steps"))

    def done(
        method: str,
        states: int | None = None,
        depth: int | None = None,
        vio: list[Violation] | None = None,
        why: str = "",
    ) -> Enumeration:
        c = Component(
            name=name, variables=[v["name"] for v in m["variables"]], states=states, depth=depth, method=method
        )
        if why:
            c["reason"] = why
        return Enumeration(
            states=states,
            violations=vio or [],
            dead_values=[],
            dead_actions=[],
            vacuous=[],
            components=[c],
            unenumerated=[name],
        )

    _write_module(d, m)
    no_live = "liveness and action properties unchecked by arbiter above the cap"
    if CHECKER.exists():
        db = d / f"{name}.db"
        args = ["-json", *([] if live else ["-workers", "auto"]), "-store", f"sqlite:{db}"]
        r, _ = _es(d, name, args, ES_TIMEOUT_S, f"{name}.checker.out")
        db.unlink(missing_ok=True)
        status = (r or {}).get("status")
        if r and status == "ok":
            if live:
                return done("incomplete", r.get("distinct"), r.get("depth"), why=no_live), None
            if Z3.exists() and isinstance(depth := r.get("depth"), int):
                verdict, vs = _bmc(d, m, depth, notes)
                if verdict == "unsat":
                    return done("checker+bmc", r.get("distinct"), depth), None
                if vs:
                    return done("incomplete", why="checkers disagree"), (
                        f"checker disagreement: everystate ok; z3 found {vs[0]['name']} within {depth} steps"
                    )
        elif r and status in FAILED and (v := _es_violation(m, r)):
            return done("checker+replay", vio=[v]), None
    if Z3.exists():
        k, vs = _induct(d, m, notes)
        if vs:
            return done("induction-bmc", vio=vs), None
        if k is not None:
            return (done("incomplete", why=no_live) if live else done("induction", depth=k)), None
    if not bounded:
        return done("incomplete", why=f"over {PY_MAX_STATES} states and not proved symbolically"), None
    if not CHECKER.exists() and not Z3.exists():
        return done("incomplete", why="no checker for a component above the cap"), None
    return done("bounded", vio=_bounded(d, m, notes)), None


def check(d: Path, m: Machine, bounded: bool = True) -> tuple[Enumeration, str | None]:
    """Every component: arbiter's search cross-checked by everystate, or the ladder when over PY_MAX_STATES.
    (combined enumeration, first checker disagreement or None)."""
    es: list[Enumeration] = []
    err: str | None = None
    notes: list[str] = []
    for c in components(m):
        try:
            e = _enumerate_one(c)
        except Invalid:
            e, x = _ladder(d, c, bounded, notes)
        else:
            x = crosscheck(d, c, e)
        err = err or x
        es.append(e)
    return _combine(m, es, notes), err


def gap(e: Enumeration) -> str | None:
    """Why the enumeration does not settle the machine: an incomplete component's reason, or the bounded status."""
    cs = e["components"]
    if c := next((c for c in cs if c["method"] not in COMPLETE and c["method"] != "bounded"), None):
        return f"{c['name']}: {c.get('reason', c['method'])}"
    if any(c["method"] == "bounded" for c in cs):
        return f"bounded (depth {BOUNDED_DEPTH}, simulation {SIM_RUNS}x{SIM_DEPTH})"
    return None


# ---------------------------------------------------------------- conformance to the test run


def conform(d: Path, m: Machine, traces: list[list[dict[str, Any]]]) -> str:
    """Check the recorded test runs against each observed component with `everystate conform`."""
    observed = [c for c in components(m) if any("observe" in v for v in c["variables"])]
    if not observed:
        return "not observable"
    if not traces:
        return "no traces"
    if not CHECKER.exists():
        return "error: checker everystate not installed"
    for c in observed:
        _write_module(d, c)
        names = {v["name"] for v in c["variables"] if "observe" in v}
        acts = {a["name"] for a in c["actions"]}
        for n, tr in enumerate(traces, 1):
            f = d / f"{c['name']}.trace{n}.jsonl"
            steps = []
            for ob in tr:
                step: dict[str, Any] = {"state": {k: x for k, x in ob.get("state", {}).items() if k in names}}
                if ob.get("action") in acts:
                    step = {"action": ob["action"], **step}
                steps.append(step)
            f.write_text("".join(json.dumps(s) + "\n" for s in steps))
            r, code = _es(
                d, c["name"], ["conform", "-json", "-stutter", "-trace", f.name], CONFORM_TIMEOUT_S, f"{f.stem}.out"
            )
            if code == 20:
                failed = (r or {}).get("failed", {}).get("observation", (r or {}).get("message", ""))
                return f"fails: {c['name']} trace {n}: {json.dumps(failed)}"
            if code == 12:  # a recorded run breaks an invariant
                name = str((r or {}).get("name", "")).removeprefix("Inv_")
                return f"violated: {name} by trace {n}"
            if code != 0:
                return f"error: exit {code}"
    return f"conforms ({len(traces)} traces)"


# ---------------------------------------------------------------- findings


def _line(code: str) -> int:
    return int(code.rpartition(":")[2])


def candidates(
    t: Target, m: Machine, e: Enumeration, effort: Effort, ranges: dict[str, list[tuple[int, int]]]
) -> list[dict[str, Any]]:
    """One raw verifier candidate per violation (agent ST), shaped for findings.validate_candidate."""
    codes = {a["name"]: a["code"] for a in m["actions"]}
    inside = sorted(
        (fn["path"], n)
        for fn in t["functions"]
        for lo, hi in ranges.get(fn["path"], [])
        for n in range(max(lo, fn["lo"]), min(hi, fn["hi"]) + 1)
    )
    out = []
    bag = flag_bag(m)
    for v in e["violations"]:
        acts = [s["action"] for s in v["trace"] if s["action"]]
        seq = " → ".join(acts) or "the initial state"
        state = ", ".join(f"{k}={x}" for k, x in v["trace"][-1]["state"].items())
        code = codes[acts[-1]] if acts else m["variables"][0]["code"]
        path, line = code.rpartition(":")[0], _line(code)
        if not any(lo <= line <= hi for lo, hi in ranges.get(path, [])) and inside:
            path, line = inside[0]
        idea = "drive the call sequence through the public methods and assert the contract stated at "
        sev = "block"
        fix = None
        if v["kind"] == "invariant":
            inv = next(i for i in m["invariants"] if i["name"] == v["name"])
            claim = f"state machine {m['name']}: {inv['name']} ({inv['source']}) is violated after {seq}: {state}"
            idea += inv["source"]
            if snippet := invariant_check(t, m, inv):
                fix = f"suggestion (never applied by arbiter), a runtime check of the invariant:\n{snippet}"
        elif v["kind"] == "step":
            sp = next(s for s in m.get("steps", []) if s["name"] == v["name"])
            before = ", ".join(f"{k}={x}" for k, x in v["trace"][-2]["state"].items())
            claim = (
                f"state machine {m['name']}: step {sp['name']} ({sp['source']}) is violated: {acts[-1]}() goes from "
                f"{before} to {state} after {seq}"
            )
            idea += sp["source"]
        elif v["kind"] == "liveness":
            p = next(p for p in m.get("liveness", []) if p["name"] == v["name"])
            claim = (
                f"state machine {m['name']}: {p['name']} ({p['source']}) fails: after {seq} the code can stay in "
                f"{state} forever without reaching {cond_text(p['then'])}"
            )
            idea = (
                f"drive the call sequence, retry the fair actions ({', '.join(p['fair']) or 'none'}), and assert "
                f"that {cond_text(p['then'])} is never reached, against the contract stated at {p['source']}"
            )
        else:
            guard = next(a["guard"] for a in m["actions"] if a["name"] == v["name"])
            claim = (
                f"state machine {m['name']}: {v['name']}() does not check its precondition {cond_text(guard)}; "
                f"reachable state {state} breaks it"
            )
            idea += f"the docstring of {v['name']}"
            sev = "should-fix"
        if bag:
            fix = f"{fix}\n\n{variant_fix(t, bag)}" if fix else variant_fix(t, bag)
        if t["concurrent"]:
            idea += (
                "; replay the counterexample's action order with a controlled scheduler (TS `fc.schedulerFor`, "
                "Python a fake dependency whose futures the test settles in order, Go `testing/synctest` with "
                "distinct fake times, Rust loom/shuttle)"
            )
        c: dict[str, Any] = {
            "axis": "logic",
            "severity": sev,
            "file": path,
            "line": line,
            "claim": claim,
            "trigger": f"call sequence from the initial state: {seq}",
            "evidence_lines": list(dict.fromkeys(codes[a] for a in acts)) or [m["variables"][0]["code"]],
            "proof_plan": {"rung": "E3" if effort == Effort.QUICK else "E4", "idea": idea},
            "agent": "ST",
            "pass": 0,
            "unit": "run",
        }
        if fix:
            c["fix"] = fix
        out.append(c)
    return out


FLAG_DOMAINS = (frozenset({"false", "true"}), frozenset({"no", "yes"}), frozenset({"off", "on"}))
NULLISH = frozenset({"none", "null", "undefined"})


def flag_bag(m: Machine) -> list[str]:
    """TP3 (T-80): the variables holding one state as boolean flags and optional fields, in machine order;
    empty unless at least one flag and two such variables."""
    flags, bag = 0, []
    for v in m["variables"]:
        dom = {x.lower() for x in v["domain"]}
        if dom in FLAG_DOMAINS:
            flags += 1
            bag.append(v["name"])
        elif NULLISH & (dom | {k.lower() for k in v.get("observe", {}).get("map", {})}):
            bag.append(v["name"])
    return bag if flags and len(bag) >= 2 else []


def variant_fix(t: Target, bag: list[str]) -> str:
    """TP3 (T-80): suggest one variant per state for a machine held in flags and optional fields."""
    fix = (
        f"suggestion (never applied by arbiter): {', '.join(bag)} hold one state as boolean flags and optional "
        "fields, so the type admits combinations the code never means, such as the state above. Model one variant "
        "per state: "
    )
    if langmod.of(t["path"]) == Lang.TYPESCRIPT:
        return fix + (
            'a discriminated union (`type State = { kind: "idle" } | { kind: "done"; data: T }`), each variant '
            "holding only its own fields, switched exhaustively with `default: return assertNever(state)`."
        )
    return fix + (
        "a frozen dataclass per state joined in a union (`State = Idle | Loading | Done`), each holding only its own "
        "fields, matched exhaustively with `case _: assert_never(state)`."
    )


def invariant_check(t: Target, m: Machine, inv: Invariant) -> str | None:
    """An icontract class-invariant snippet for one invariant, read through each forbid variable's observe
    expression and its map in reverse (T-59 TBD-2); None for TypeScript, merged targets, or an unobserved variable.
    It goes into a finding's `fix` text only: whether a broken invariant should crash is the owner's policy."""
    if langmod.of(t["path"]) == Lang.TYPESCRIPT or "+" in t["scope"]:
        return None
    vs = {v["name"]: v for v in m["variables"]}
    parts = []
    for c in inv["forbid"]:
        if "observe" not in (v := vs[c["var"]]):
            return None
        o = v["observe"]
        keys = tuple(k for k, x in o["map"].items() if x in c["in"])
        if any(k.endswith("+") or re.fullmatch(r"[A-Za-z_]\w*\.\w+", k) for k in keys):
            return None  # len buckets and enum members need the tracer's _key; a repr test would never fire
        parts.append(f"repr({o['expr']}) in {keys!r}")  # map keys are repr(v), as covplugin records them
    why = json.dumps(f"{inv['name']}: {inv['source']}")
    return f"@icontract.invariant(lambda self: not ({' and '.join(parts)}), {why})"


def observed(raw: list[dict[str, Any]], m: Machine, res: str, trace: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Mark the invariant candidate a traced test run reached (conform's `violated: <inv> by trace <n>`)."""
    if not (mt := re.match(r"violated: (\S+) by trace (\d+)", res)):
        return raw
    seq = " → ".join(ob["action"] for ob in trace if ob.get("action")) or "no calls"
    for c in raw:
        if c["claim"].startswith(f"state machine {m['name']}: {mt[1]} ("):
            c["claim"] += f"; a traced test run reached it (calls: {seq})"
    return raw


def needed_lines(ts: list[Target], exts: dict[str, Extraction]) -> dict[str, set[int]]:
    """Lines a test must execute: every changed branch body, the off side of a flag branch, and every model action's
    cited line, per path."""
    out: dict[str, set[int]] = {}
    for t in ts:
        for b in t["branches"]:
            out.setdefault(b["path"], set()).add(b["body_line"])
            if (off := b.get("off_line")) is not None:
                out[b["path"]].add(off)
        if (x := exts.get(t["id"])) and (m := x.get("machine")):
            for a in m["actions"]:
                out.setdefault(a["code"].rpartition(":")[0], set()).add(_line(a["code"]))
    return out


def observe_spec(wt: Path, t: Target, m: Machine) -> list[dict[str, Any]]:
    """The tracer's ARBITER_OBSERVE entries for one target: per target file, the calls to watch and what to read."""
    # shortcut: tsobserve.mjs wraps class prototypes only; a module scope's exported bindings cannot be rewrapped from
    # outside, so TypeScript module scopes stay unobserved until the recorder rewrites their declarations
    if langmod.of(t["path"]) == Lang.TYPESCRIPT and t["scope"] == MODULE:
        return []
    owner = "" if t["scope"] == MODULE else t["scope"]
    calls: dict[str, str | None] = {}
    for a in m["actions"]:
        # a call on another class (a worker thread in the same file) runs with another self: leave it unwatched, and
        # its effect shows up as an unlabelled step at the next watched return
        if a["call"].rpartition(".")[0] == owner:
            calls[a["call"]] = None if a["call"] in calls else a["name"]  # two actions on one call: action unknown
    obs = [{"name": v["name"], **v["observe"]} for v in m["variables"] if "observe" in v]
    # shortcut: every `self.` expression is read from the self of each watched call, so a merged target (Cart+Inventory)
    # would read Cart's expressions off an Inventory; merged targets go unobserved until variables name their class
    if not obs or "+" in t["scope"]:
        return []
    return [
        {
            "target": t["id"],
            "file": str((wt / p).resolve()),
            "calls": calls,
            "vars": obs,
            "caps": [MAX_OBS_TRACES, MAX_OBS_STEPS],
        }
        for p in t["paths"]
    ]


def pure_functions(wt: Path, f: DiffFile, base_src: str) -> list[tuple[str, int]]:
    """(name, line) of each changed module-level Python function CrossHair can compare base against HEAD (T-57
    TBD-2): defined in both versions, not async, every parameter annotated (CrossHair builds inputs from the types),
    and writing no module-level state."""
    try:
        head, base = ast.parse((wt / f["path"]).read_text()), ast.parse(base_src)
    except (OSError, SyntaxError, ValueError):
        return []
    added = _added(f)
    old = {n.name for n in base.body if isinstance(n, ast.FunctionDef)}
    module = _module_names(head)
    out = []
    for n in head.body:
        if not (isinstance(n, ast.FunctionDef) and n.name in old and n.end_lineno):
            continue
        a = n.args
        params = [*a.posonlyargs, *a.args, *a.kwonlyargs, *(x for x in (a.vararg, a.kwarg) if x)]
        if (
            any(n.lineno <= x <= n.end_lineno for x in added)
            and all(x.annotation is not None for x in params)
            and not _fn_writes(n, module, f["path"])
        ):
            out.append((n.name, n.lineno))
    return out


def ts_traces(out: Path) -> dict[str, list[Any]]:
    """tsobserve.mjs's per-process files (written inside the sandbox: untrusted shape) merged into one traces object
    for clean_traces."""
    merged: dict[str, list[Any]] = {}
    for f in sorted(out.glob("*.json")):
        try:
            got = json.loads(f.read_text())
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        tr = got.get("traces") if isinstance(got, dict) else None
        for k, runs in (tr if isinstance(tr, dict) else {}).items():
            if isinstance(k, str) and isinstance(runs, list):
                merged.setdefault(k, []).extend(runs)
    return merged


def untested_guards(m: Machine, traces: list[list[dict[str, Any]]]) -> list[str]:
    """Actions with a guard that no traced call meets while the guard is false (T-61 P5): no test drives them into
    their refused state. A refused call is the action's own step or an unlabelled step that changed nothing (the
    tracer drops the label of a call that raised). Only guards over observed variables can be judged."""
    observed = {v["name"] for v in m["variables"] if "observe" in v}
    out = []
    for a in m["actions"]:
        if not a["guard"] or not {c["var"] for c in a["guard"]} <= observed:
            continue
        refused = any(
            all(c["var"] in prev["state"] for c in a["guard"])
            and not all(prev["state"][c["var"]] in c["in"] for c in a["guard"])
            and (ob.get("action") == a["name"] or ("action" not in ob and ob["state"] == prev["state"]))
            for run in traces
            for prev, ob in itertools.pairwise(run)
        )
        if not refused:
            out.append(a["name"])
    return out


class TransitionTest(TypedDict):
    calls: list[str]  # the actions that reach `state` from the initial state, then `action`
    state: dict[str, str]
    action: str
    expect: Literal["applies", "refused"]


def transition_tests(m: Machine) -> list[TransitionTest]:
    """All-transitions coverage from the enumerated graph (T-56 TBD-3): one call sequence per reachable state and
    action, expecting the effect where the guard holds and a refusal where an enforced guard fails. An unenforced
    guard that fails leaves the step undefined: no test. Raises Invalid over PY_MAX_STATES."""
    idx, names = _idx(m), [v["name"] for v in m["variables"]]
    order, pred = _bfs(m, guards=True)
    out = []
    for s in order:
        calls = [x["action"] for x in _trace(m, s, pred) if x["action"]]
        st = dict(zip(names, s, strict=True))
        for a in m["actions"]:
            if _holds(a["guard"], s, idx):
                out.append(TransitionTest(calls=[*calls, a["name"]], state=st, action=a["name"], expect="applies"))
            elif a["guard_enforced"]:
                out.append(TransitionTest(calls=[*calls, a["name"]], state=st, action=a["name"], expect="refused"))
    return out


class Mutant(TypedDict):
    path: str
    line: int
    kind: Literal["false", "removed"]
    action: str
    text: str  # the whole mutated file


MAX_MUTANTS = 6  # each mutant is one full test run


def _py_guard_mutants(text: str, line: int) -> list[tuple[Literal["false", "removed"], str]]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    node = next((n for n in ast.walk(tree) if isinstance(n, ast.If) and n.lineno == line), None)
    if node is None or node.test.end_lineno != line or node.test.end_col_offset is None:
        return []
    lines = text.splitlines(keepends=True)
    raw = lines[line - 1].encode()  # ast offsets count UTF-8 bytes
    out: list[tuple[Literal["false", "removed"], str]] = [
        (
            "false",
            "".join(
                [
                    *lines[: line - 1],
                    (raw[: node.test.col_offset] + b"False" + raw[node.test.end_col_offset :]).decode(),
                    *lines[line:],
                ]
            ),
        )
    ]
    if not node.orelse and node.end_lineno and not raw.lstrip().startswith(b"elif"):
        indent = raw[: node.col_offset].decode()
        out.append(("removed", "".join([*lines[: line - 1], f"{indent}pass\n", *lines[node.end_lineno :]])))
    return out


def _match(text: str, i: int, op: str, cl: str) -> int | None:
    """Index of the bracket closing text[i]; shortcut: brackets inside strings and comments count too."""
    depth = 0
    for j in range(i, len(text)):
        depth += (text[j] == op) - (text[j] == cl)
        if depth == 0:
            return j
    return None


def _ts_guard_mutants(text: str, line: int) -> list[tuple[Literal["false", "removed"], str]]:
    start = sum(len(x) for x in text.splitlines(keepends=True)[: line - 1])
    mt = re.compile(r"\bif\s*\(").search(text, start)
    if mt is None or text.count("\n", start, mt.start()) or (close := _match(text, mt.end() - 1, "(", ")")) is None:
        return []
    out: list[tuple[Literal["false", "removed"], str]] = [("false", text[: mt.end()] + "false" + text[close:])]
    k = close + 1
    while k < len(text) and text[k].isspace():
        k += 1
    end = (_match(text, k, "{", "}") if text[k : k + 1] == "{" else text.find(";", k)) if k < len(text) else None
    if end is not None and end >= 0 and not text[end + 1 :].lstrip().startswith("else"):
        out.append(("removed", text[: mt.start()] + text[end + 1 :]))
    return out


def guard_mutants(wt: Path, t: Target, m: Machine, hit: dict[str, set[int]]) -> list[Mutant]:
    """Mutants of each enforced guard (T-55a): the changed `if` that guards an action's function, executed by the
    tests, with its condition made false and with the guard removed. A surviving mutant means no test sees the guard
    refuse. At most MAX_MUTANTS."""
    ts = langmod.of(t["path"]) == Lang.TYPESCRIPT
    kinds = ("if_statement",) if ts else ("If",)
    out: list[Mutant] = []
    seen: set[tuple[str, int]] = set()
    for a in m["actions"]:
        if not (a["guard_enforced"] and a["guard"]):
            continue
        path, line = a["code"].rpartition(":")[0], _line(a["code"])
        fn = next((f for f in t["functions"] if f["path"] == path and f["lo"] <= line <= f["hi"]), None)
        b = fn and next(
            (
                b
                for b in t["branches"]
                if b["path"] == path
                and b["kind"] in kinds
                and fn["lo"] <= b["line"] <= line
                and b["line"] in hit.get(path, set())
            ),
            None,
        )
        if not b or (path, b["line"]) in seen or not (wt / path).is_file():
            continue
        seen.add((path, b["line"]))
        text = (wt / path).read_text()
        for kind, new in (_ts_guard_mutants if ts else _py_guard_mutants)(text, b["line"]):
            out.append(Mutant(path=path, line=b["line"], kind=kind, action=a["name"], text=new))
    return out[:MAX_MUTANTS]


# ---------------------------------------------------------------- generated property tests and proof skeletons


def render_hypothesis(m: Machine, t: Target, root: str = "") -> str | None:
    """A Hypothesis RuleBasedStateMachine for a Python class target (T-52 TBD-1): one rule per action, the guard as
    precondition of an unenforced action, an enforced action that must raise and change nothing when its guard fails,
    an invariant that the code matches the model on observed variables, and one per machine invariant. None for a
    TypeScript, module-scope or merged target, or when a variable an invariant or guard reads is not observed on self.
    shortcut: the first init value only and a no-argument constructor, as the research example."""
    if langmod.of(t["path"]) != Lang.PYTHON or t["scope"] == MODULE or "+" in t["scope"]:
        return None
    vs = {v["name"]: v for v in m["variables"]}
    obs = {
        n: v["observe"] for n, v in vs.items() if "observe" in v and re.match(r"^(len\()?self\.", v["observe"]["expr"])
    }
    used = {c["var"] for a in m["actions"] for c in a["guard"]} | {
        c["var"] for i in m["invariants"] for c in i["forbid"]
    }
    if not obs or not used <= set(obs):
        return None
    rel = PurePosixPath(t["path"]).relative_to(root) if root else PurePosixPath(t["path"])
    module = ".".join(rel.with_suffix("").parts)

    def cond(cs: list[Cond], s: str) -> str:
        return " and ".join(f"{s}[{c['var']!r}] in {c['in']!r}" for c in cs) or "True"

    cls = f"{m['name']}Machine"
    lines = [
        f'"""Generated by arbiter from state machine {m["name"]} (T-52); deleted after the run."""',
        "import enum",
        "",
        "from hypothesis import settings",
        "from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule",
        "",
        f"from {module} import {t['scope']} as Impl",
        "",
        f"INIT = { ({v['name']: v['init'][0] for v in m['variables']})!r}",
        f"MAPS = { ({n: o['map'] for n, o in obs.items()})!r}",
        "",
        "",
        "def _key(v, mp, is_len):",
        "    # covplugin's mapping: repr, an enum member by name, len() exact or the largest N+ bucket below it",
        "    key = f'{type(v).__name__}.{v.name}' if isinstance(v, enum.Enum) else repr(v)",
        "    if is_len and key not in mp:",
        "        plus = [int(k[:-1]) for k in mp if k.endswith('+') and k[:-1].isdigit() and int(k[:-1]) <= v]",
        "        key = f'{max(plus)}+' if plus else key",
        "    return mp.get(key, f'__unmapped__ {key}')",
        "",
        "",
        "def observe(self):",
        "    return {",
        *(f"        {n!r}: _key({o['expr']}, MAPS[{n!r}], {o['expr'].startswith('len(')!r})," for n, o in obs.items()),
        "    }",
        "",
        "",
        "@settings(max_examples=200, stateful_step_count=10, derandomize=True, database=None, deadline=None)",
        f"class {cls}(RuleBasedStateMachine):",
        "    def __init__(self):",
        "        super().__init__()",
        "        self.real = Impl()",
        "        self.model = dict(INIT)",
    ]
    for a in m["actions"]:
        call = a["call"].rpartition(".")[2]
        effect = {e["var"]: e["to"] for e in a["effect"]}
        if a["guard"] and not a["guard_enforced"]:
            lines.append(f"\n    @precondition(lambda self: {cond(a['guard'], 'self.model')})")
        else:
            lines.append("")
        lines += ["    @rule()", f"    def a_{a['name']}(self):"]
        ran = f"{a['name']}() ran although its guard {cond_text(a['guard'])} fails"
        changed = f"rejected {a['name']}() changed the state"
        if a["guard"] and a["guard_enforced"]:
            lines += [
                f"        if not ({cond(a['guard'], 'self.model')}):",
                "            before = observe(self.real)",
                "            try:",
                f"                self.real.{call}()",
                "            except Exception:",
                f"                assert observe(self.real) == before, {changed!r}",
                "                return",
                f"            raise AssertionError({ran!r})",
            ]
        lines += [f"        self.real.{call}()", f"        self.model.update({effect!r})"]
    lines += [
        "",
        "    @invariant()",
        "    def code_matches_model(self):",
        "        got = observe(self.real)",
        "        want = {k: self.model[k] for k in got}",
        "        assert got == want, f'code {got} != model {want}'",
    ]
    for inv in m["invariants"]:
        msg = repr(f"{inv['name']} broken ({inv['source']})")
        lines += [
            "",
            "    @invariant()",
            f"    def inv_{inv['name']}(self):",
            "        s = observe(self.real)",
            f"        assert not ({cond(inv['forbid'], 's')}), {msg} + f' in {{s}}'",
        ]
    lines += ["", "", f"Test{cls} = {cls}.TestCase", ""]
    return "\n".join(lines)


FIELD = re.compile(r"^(?:this|self)\.(\w+)$")


def render_fastcheck(m: Machine, t: Target) -> str | None:
    """A fast-check model-based test for a TypeScript class target (T-52 TBD-1, TS half), shaped like
    research/examples/property-tests/ts-order-model/order.test.ts: one fc.Command per action, a `<Name>Rejected` twin
    per enforced guard that must throw and change nothing, checkInvariants after every step, seed 42. A variable maps
    to `r.<field>` when its observe expression (else its code) is `this.<field>`; None when a guard or forbid reads a
    variable that does not, or for a module-scope or merged target."""
    if t["scope"] == MODULE or "+" in t["scope"]:
        return None
    field: dict[str, str] = {}
    for v in m["variables"]:
        if mt := FIELD.match(v.get("observe", {}).get("expr", "") or v["code"]):
            field[v["name"]] = mt[1]
    used = {c["var"] for a in m["actions"] for c in a["guard"]} | {
        c["var"] for i in m["invariants"] for c in i["forbid"]
    }
    if not used <= set(field):
        return None

    def real(n: str) -> str:
        # the real value as a domain value: the observe map when one exists (JSON.stringify keys), else String()
        mp = vs[n].get("observe", {}).get("map", {})
        return f"val(r.{field[n]}, {json.dumps(mp)})"

    def cond(cs: list[Cond], read: Callable[[str], str]) -> str:
        return " && ".join(f"{json.dumps(c['in'])}.includes({read(c['var'])})" for c in cs) or "true"

    def model(n: str) -> str:
        return f"String(m[{json.dumps(n)}])"

    vs = {v["name"]: v for v in m["variables"]}
    name = t["scope"]
    init = {v["name"]: v["init"][0] for v in m["variables"]}
    lines = [
        f"// Generated by arbiter from state machine {m['name']} (T-52); deleted after the run.",
        'import { test } from "node:test";',
        'import fc from "fast-check";',
        f"import {{ {name} as Impl }} from {json.dumps('./' + PurePosixPath(t['path']).name)};",
        "",
        "type Model = Record<string, string>;",
        "type Real = InstanceType<typeof Impl>;",
        "",
        "function val(v: unknown, map: Record<string, string>): string {",
        '  const k = v === undefined ? "undefined" : (JSON.stringify(v) ?? String(v));',
        "  return k in map ? map[k] : String(v);",
        "}",
        "",
        "function checkInvariants(r: Real): void {",
        *(
            f"  if ({cond(inv['forbid'], real)}) throw new Error({json.dumps(inv['name'] + ' broken')});"
            for inv in m["invariants"]
        ),
        "}",
        "",
        "function snapshot(r: Real): string {",
        f"  return JSON.stringify([{', '.join(f'r.{f}' for f in field.values())}]);",
        "}",
    ]
    cmds = []
    for a in m["actions"]:
        call = a["call"].rpartition(".")[2]
        cls = a["name"][:1].upper() + a["name"][1:]
        effects = " ".join(f"m[{json.dumps(e['var'])}] = {json.dumps(e['to'])};" for e in a["effect"])
        ran = f"{a['name']}() ran although its guard {cond_text(a['guard'])} fails"
        changed = f"rejected {a['name']}() changed the state"
        lines += [
            "",
            f"class {cls} implements fc.Command<Model, Real> {{",
            f"  check = (m: Readonly<Model>) => {cond(a['guard'], model)};",
            "  run(m: Model, r: Real): void {",
            f"    r.{call}();",
            f"    {effects}",
            "    checkInvariants(r);",
            "  }",
            f"  toString = () => {json.dumps(a['name'])};",
            "}",
        ]
        cmds.append(cls)
        if a["guard_enforced"] and a["guard"]:
            lines += [
                "",
                f"class {cls}Rejected implements fc.Command<Model, Real> {{",
                f"  check = (m: Readonly<Model>) => !({cond(a['guard'], model)});",
                "  run(m: Model, r: Real): void {",
                "    const before = snapshot(r);",
                "    let threw = false;",
                "    try {",
                f"      r.{call}();",
                "    } catch {",
                "      threw = true;",
                "    }",
                f"    if (!threw) throw new Error({json.dumps(ran)});",
                f"    if (snapshot(r) !== before) throw new Error({json.dumps(changed)});",
                "  }",
                f"  toString = () => {json.dumps(a['name'] + '(rejected)')};",
                "}",
            ]
            cmds.append(f"{cls}Rejected")
    lines += [
        "",
        f"test({json.dumps(f'arbiter state machine {m["name"]}')}, () => {{",
        f"  const cmds = [{', '.join(f'fc.constant(new {c}())' for c in cmds)}];",
        "  fc.assert(",
        "    fc.property(fc.commands(cmds, { maxCommands: 10 }), (cs) =>",
        f"      fc.modelRun(() => ({{ model: {json.dumps(init)} as Model, real: new Impl() }}), cs),",
        "    ),",
        "    { seed: 42 },",
        "  );",
        "});",
        "",
    ]
    return "\n".join(lines)


def render_lean(m: Machine) -> str:
    """A Lean 4 statement file for the machine (T-58 P6): a State structure with each variable as a Fin over its domain,
    the initial states, one Step constructor per action, Reachable, and one theorem per invariant, unenforced guard
    and action property. The proofs are `sorry`: a proof agent replaces them, and proofcheck's `#print axioms` rejects
    any theorem that still depends on sorryAx."""
    vs = m["variables"]
    ix = {v["name"]: {x: i for i, x in enumerate(v["domain"])} for v in vs}

    def conds(cs: list[Cond], s: str) -> str:
        return (
            " /\\ ".join("(" + " \\/ ".join(f"{s}.{c['var']} = {ix[c['var']][x]}" for x in c["in"]) + ")" for c in cs)
            or "True"
        )

    lines = [
        f"-- Generated by arbiter from state machine {m['name']} (T-58 P6). Values are domain indices:",
        *(f"--   {v['name']}: " + ", ".join(f"{i} = {x}" for i, x in enumerate(v["domain"])) for v in vs),
        f"namespace {m['name']}",
        "",
        "structure State where",
        *(f"  {v['name']} : Fin {len(v['domain'])}" for v in vs),
        "  deriving DecidableEq, Repr",
        "",
        "def Initial (s : State) : Prop :=",
        "  "
        + " /\\ ".join("(" + " \\/ ".join(f"s.{v['name']} = {ix[v['name']][x]}" for x in v["init"]) + ")" for v in vs),
        "",
        "inductive Step : State → State → Prop",
    ]
    for a in m["actions"]:
        upd = ", ".join(f"{e['var']} := {ix[e['var']][e['to']]}" for e in a["effect"])
        lines.append(f"  | {a['name']} (s : State) (h : {conds(a['guard'], 's')}) : Step s {{ s with {upd} }}")
    lines += [
        "",
        "inductive Reachable : State → Prop",
        "  | init (s : State) (h : Initial s) : Reachable s",
        "  | step (s t : State) (hs : Reachable s) (h : Step s t) : Reachable t",
    ]
    for inv in m["invariants"]:
        lines += [
            "",
            f"-- {' '.join(inv['source'].split())}",  # one line: repo text never leaves the comment
            f"theorem inv_{inv['name']} : ∀ s, Reachable s → ¬ ({conds(inv['forbid'], 's')}) := by",
            "  sorry",
        ]
    for a in _checked_pre(m):
        lines += ["", f"theorem pre_{a['name']} : ∀ s, Reachable s → {conds(a['guard'], 's')} := by", "  sorry"]
    for sp in m.get("steps", []):
        lines += [
            "",
            f"-- {' '.join(sp['source'].split())}",
            f"theorem step_{sp['name']} : ∀ s t, Reachable s → Step s t → s ≠ t → "
            f"{conds(sp['when'], 's')} → ¬ ({conds(sp['then'], 't')}) := by",
            "  sorry",
        ]
    lines += ["", f"end {m['name']}", ""]
    return "\n".join(lines)


def lcov_lines(text: str, wt: Path, root: str, *, every: bool = False) -> dict[str, set[int]]:
    """Executed lines per repo-relative path of an lcov report (vitest, jest, node --test); with `every`, all
    instrumented lines, run or not. SF paths are absolute or relative to the project root. The report is written
    inside the sandbox: malformed lines are skipped and files outside wt dropped."""
    wt = wt.resolve()
    out: dict[str, set[int]] = {}
    path: str | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("SF:"):
            sf = Path(line[3:])
            full = (sf if sf.is_absolute() else wt / root / sf).resolve()
            path = full.relative_to(wt).as_posix() if full.is_relative_to(wt) else None
        elif line == "end_of_record":
            path = None
        elif line.startswith("DA:") and path is not None:
            try:
                n, count = (int(x) for x in line[3:].split(",")[:2])
            except ValueError:
                continue
            if count > 0 or every:
                out.setdefault(path, set()).add(n)
    return out


def clean_traces(raw: object) -> dict[str, list[list[dict[str, Any]]]]:
    """The tracer's output is written inside the sandbox by code under review: keep only well-formed observations,
    within the tracer's own caps, before conform() spends a checker run per trace."""
    out: dict[str, list[list[dict[str, Any]]]] = {}
    if not isinstance(raw, dict):
        return out
    for target, runs in raw.items():
        if not isinstance(target, str) or not isinstance(runs, list):
            continue
        kept = []
        for run in runs[:MAX_OBS_TRACES]:
            obs = [
                o
                for o in (run if isinstance(run, list) else [])[:MAX_OBS_STEPS]
                if isinstance(o, dict)
                and isinstance(o.get("state"), dict)
                and all(isinstance(k, str) and isinstance(x, str) for k, x in o["state"].items())
                and isinstance(o.get("action", ""), str)
            ]
            if obs:
                kept.append(obs)
        out[target] = kept
    return out


def clean_lines(raw: object, files: dict[str, str]) -> dict[str, set[int]]:
    """The tracer's executed lines (sandbox output, untrusted shape), keyed by the repo path of each traced file."""
    if not isinstance(raw, dict):
        return {}
    return {
        files[k]: {n for n in v if isinstance(n, int)} for k, v in raw.items() if k in files and isinstance(v, list)
    }
