"""R40: a function returns a tuple of structured project classes (a missing dataclass), or a tuple every caller
uses only one part of (a missing split)."""

import ast
from collections import Counter

from rulekit import Hit, Module, classes, functions, local_nodes

RULE = "R40"
# bases that make a class a scalar value (C5): str/number subclasses and enums
SCALAR_BASES = {"str", "int", "float", "bytes", "bool", "complex", "Enum", "StrEnum", "IntEnum", "Flag", "IntFlag"}

type Function = ast.FunctionDef | ast.AsyncFunctionDef


def _name(node: ast.expr) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value.rsplit(".", 1)[-1]
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _structured(modules: list[Module]) -> set[str]:
    """Classes defined in the scanned modules that are not scalar values, directly or through a scanned base."""
    bases = {c.name: {_name(b) for b in c.bases} for m in modules for c in classes(m.tree)}
    scalar = set(SCALAR_BASES)
    changed = True
    while changed:
        grown = {name for name, bs in bases.items() if bs & scalar}
        changed = not grown <= scalar
        scalar |= grown
    return bases.keys() - scalar


def _tuple_elements(fn: Function) -> list[ast.expr] | None:
    """Fixed elements of an annotated `tuple[A, B, ...]` return (no `...`), else None."""
    ret = fn.returns
    if not (isinstance(ret, ast.Subscript) and _name(ret.value) in {"tuple", "Tuple"}):
        return None
    elts = ret.slice.elts if isinstance(ret.slice, ast.Tuple) else [ret.slice]
    if any(isinstance(e, ast.Constant) and e.value is ... for e in elts):
        return None
    return elts


def _parts_used(call: ast.Call, parents: dict[int, ast.AST], loaded: dict[int, set[str]]) -> int | None:
    """How many tuple parts this call site uses; None when it uses the tuple as a whole."""
    node: ast.expr = call
    parent = parents.get(id(call))
    if isinstance(parent, ast.Await):  # `await f(...)` is used exactly like `f(...)`
        node, parent = parent, parents.get(id(parent))
    if isinstance(parent, ast.Subscript) and parent.value is node:
        return 1 if isinstance(parent.slice, ast.Constant) and isinstance(parent.slice.value, int) else None
    if isinstance(parent, ast.Assign) and len(parent.targets) == 1 and isinstance(parent.targets[0], ast.Tuple):
        targets = parent.targets[0].elts
        if not all(isinstance(t, ast.Name) for t in targets):
            return None
        scope = parents.get(id(parent))
        while scope is not None and not isinstance(scope, ast.FunctionDef | ast.AsyncFunctionDef | ast.Module):
            scope = parents.get(id(scope))
        reads = loaded.get(id(scope), set())
        return sum(1 for t in targets if isinstance(t, ast.Name) and t.id != "_" and t.id in reads)
    return None


def _loaded_names(scope: ast.AST) -> set[str]:
    nodes = local_nodes(scope) if isinstance(scope, ast.FunctionDef | ast.AsyncFunctionDef) else ast.walk(scope)
    return {n.id for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}


def check(modules: list[Module]) -> list[Hit]:
    structured = _structured(modules)
    # module-level functions with a unique name across every def: their calls can be told apart by name
    defined = Counter(f.name for m in modules for f in functions(m.tree))
    candidates = {
        fn.name: (m, fn)
        for m in modules
        for fn in m.tree.body
        if isinstance(fn, ast.FunctionDef | ast.AsyncFunctionDef)
        and defined[fn.name] == 1
        and len(_tuple_elements(fn) or []) >= 2
    }
    uses: dict[str, list[int | None]] = {name: [] for name in candidates}
    for m in modules:
        parents = {id(c): p for p in ast.walk(m.tree) for c in ast.iter_child_nodes(p)}
        loaded: dict[int, set[str]] = {}
        for call in (n for n in ast.walk(m.tree) if isinstance(n, ast.Call)):
            f = call.func
            name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
            if name not in uses or (isinstance(f, ast.Attribute) and not isinstance(f.value, ast.Name)):
                continue
            scope = parents.get(id(call))
            while scope is not None and not isinstance(scope, ast.FunctionDef | ast.AsyncFunctionDef | ast.Module):
                scope = parents.get(id(scope))
            if scope is not None and id(scope) not in loaded:
                loaded[id(scope)] = _loaded_names(scope)
            uses[name].append(_parts_used(call, parents, loaded))
    split = {name for name, used in uses.items() if used and all(u is not None and u <= 1 for u in used)}
    hits: list[Hit] = []
    for name in split:
        m, fn = candidates[name]
        msg = f"R40 every caller of `{name}` uses one part of its tuple; split it into one function per part"
        hits.append(Hit(m.path, fn.lineno, msg))
    for m in modules:
        for fn in functions(m.tree):
            elts = _tuple_elements(fn)
            if elts is None or (fn.name in split and candidates[fn.name][1] is fn):
                continue
            names = [_name(e) for e in elts]
            if len(names) >= 2 and all(n in structured for n in names):
                msg = f"R40 `{fn.name}` returns a tuple of {', '.join(map(str, names))}; return a frozen dataclass"
                hits.append(Hit(m.path, fn.lineno, msg))
    return hits
