"""R77: more than five defaulted parameters forwarded as one request; three or more parameters travelling together."""

import ast

from rulekit import Hit, Module, classes, local_nodes

RULE = "R77"
LIMIT = 5
Function = ast.FunctionDef | ast.AsyncFunctionDef


def defaulted(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    a = fn.args
    positional = [*a.posonlyargs, *a.args]
    with_default = positional[len(positional) - len(a.defaults) :] if a.defaults else []
    kw = [arg for arg, d in zip(a.kwonlyargs, a.kw_defaults, strict=True) if d is not None]
    return {arg.arg for arg in [*with_default, *kw]}


def check(modules: list[Module]) -> list[Hit]:
    hits: list[Hit] = []
    for mod in modules:
        for cls in classes(mod.tree):
            for fn in cls.body:
                if not isinstance(fn, ast.FunctionDef | ast.AsyncFunctionDef):
                    continue
                if fn.name in {"__init__", "__new__"} or fn.name.startswith("create"):
                    continue
                names = defaulted(fn)
                if len(names) <= LIMIT:
                    continue
                # one call or dict naming every defaulted parameter: they all describe the request it forwards
                carriers = [n for n in local_nodes(fn) if isinstance(n, ast.Call | ast.Dict)]
                for node in carriers:
                    used = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
                    if names <= used:
                        hits.append(
                            Hit(
                                mod.path,
                                fn.lineno,
                                f"R77 `{fn.name}` forwards {len(names)} keyword parameters as one request",
                            )
                        )
                        break
        hits += data_clumps(mod)
    return hits


CLUMP = 3
CARRIERS = 3  # signatures sharing the group: the passing pair plus at least one more


def param_names(fn: Function) -> set[str]:
    """Named parameters; `self`/`cls` and `*args`/`**kwargs` are never part of a clump."""
    a = fn.args
    return {p.arg for p in [*a.posonlyargs, *a.args, *a.kwonlyargs]} - {"self", "cls"}


def callee(call: ast.Call, module_fns: dict[str, Function], methods: dict[str, Function]) -> Function | None:
    """A same-module function called by bare name, or a same-class method called on `self`/`cls`."""
    func = call.func
    if isinstance(func, ast.Name):
        return module_fns.get(func.id)
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id in {"self", "cls"}:
        return methods.get(func.attr)
    return None


def passed_through(call: ast.Call, caller: set[str], target: set[str]) -> list[str]:
    """Caller parameters handed on unchanged, under the same name, to a parameter of the callee."""
    values = [*call.args, *(k.value for k in call.keywords if k.arg is None or k.arg == getattr(k.value, "id", None))]
    return sorted({v.id for v in values if isinstance(v, ast.Name) and v.id in caller and v.id in target})


def data_clumps(mod: Module) -> list[Hit]:
    """C7: three or more parameters that travel together from one function's signature into another's."""
    hits: list[Hit] = []
    module_fns = {f.name: f for f in mod.tree.body if isinstance(f, ast.FunctionDef | ast.AsyncFunctionDef)}
    scopes: list[tuple[Function, dict[str, Function]]] = [(f, {}) for f in module_fns.values()]
    for cls in classes(mod.tree):
        methods = {f.name: f for f in cls.body if isinstance(f, ast.FunctionDef | ast.AsyncFunctionDef)}
        scopes += [(f, methods) for f in methods.values()]
    for fn, methods in scopes:
        caller = param_names(fn)
        if len(caller) < CLUMP:
            continue
        for node in local_nodes(fn):
            if not isinstance(node, ast.Call) or (target := callee(node, module_fns, methods)) is None or target is fn:
                continue
            clump = passed_through(node, caller, param_names(target))
            carriers = sum(set(clump) <= param_names(f) for f, _ in scopes)
            if len(clump) >= CLUMP and carriers >= CARRIERS:
                names = ", ".join(clump)
                msg = f"R77 ({names}) travel together from `{fn.name}` to `{target.name}`: make one parameter object"
                hits.append(Hit(mod.path, fn.lineno, msg))
                break
    return hits
