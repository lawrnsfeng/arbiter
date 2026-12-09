"""R36: a module constant read by exactly one class, a class constant named with a leading underscore, or a module
imported by exactly one other module (merge it there)."""

import ast
import re
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from rulekit import Hit, Module, classes

RULE = "R36"
CONSTANT = re.compile(r"^_?[A-Z][A-Z0-9_]*$")
HUB = 2  # an importer that is the only importer of more modules than this is a registry, not a merge target


def _assigned(stmt: ast.stmt) -> str | None:
    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
        target = stmt.targets[0]
    elif isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
        target = stmt.target
    else:
        return None
    return target.id if isinstance(target, ast.Name) and CONSTANT.match(target.id) else None


def _reads(nodes: Sequence[ast.AST]) -> set[str]:
    return {n.id for node in nodes for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}


def _exported(m: Module) -> set[str]:
    """Names this module imports from elsewhere or accesses as attributes."""
    out: set[str] = set()
    for n in ast.walk(m.tree):
        if isinstance(n, ast.ImportFrom):
            out.update(a.name for a in n.names)
        elif isinstance(n, ast.Attribute):
            out.add(n.attr)
    return out


def check(modules: list[Module]) -> list[Hit]:
    seen = [_exported(m) for m in modules]
    reach = Counter(name for names in seen for name in names)
    hits: list[Hit] = []
    for m, own in zip(modules, seen, strict=True):
        constants = {name: stmt for stmt in m.tree.body if (name := _assigned(stmt))}
        users: dict[str, set[str | None]] = {name: set() for name in constants}
        for stmt in m.tree.body:
            if isinstance(stmt, ast.ClassDef):
                inner, outer = stmt.body, [*stmt.bases, *stmt.keywords, *stmt.decorator_list]
                for name in _reads(inner) & users.keys():
                    users[name].add(stmt.name)
            else:
                outer = [stmt]
            for name in _reads(outer) & users.keys():
                users[name].add(None)
        # another module imports or accesses the name: it is not this class's alone
        candidates = {
            name
            for name, owners in users.items()
            if len(owners) == 1 and None not in owners and reach[name] == (name in own)
        }
        for name in candidates:
            (owner,) = users[name]
            if owner in _reads([constants[name]]):
                continue  # built from the class itself (e.g. a cached adapter of it): cannot live inside it
            msg = f"R36 `{name}` is used only by `{owner}`; make it a class attribute without underscore"
            hits.append(Hit(m.path, constants[name].lineno, msg))
        for cls in classes(m.tree):
            for stmt in cls.body:
                if (name := _assigned(stmt)) and name.startswith("_"):
                    msg = f"R36 class constant `{cls.name}.{name}` carries a leading underscore"
                    hits.append(Hit(m.path, stmt.lineno, msg))
    return hits + _single_importer_modules(modules)


def _parts(path: str) -> tuple[str, ...]:
    """Dotted-name parts of a module path: `a/b/c.py` -> (a, b, c); `a/b/__init__.py` -> (a, b)."""
    p = Path(path)
    parts = p.with_suffix("").parts
    return parts[:-1] if p.name == "__init__.py" else parts


def _is_test(path: str) -> bool:
    p = Path(path)
    return bool({"tests", "test", "testutils"} & set(p.parts)) or p.name.startswith(("test_", "conftest"))


def _exempt(m: Module) -> bool:
    """Package inits, entry scripts, tests, migrations and generated code are never merged."""
    p = Path(m.path)
    head = "\n".join(m.source.splitlines()[:5]).lower()
    return (
        p.name in {"__init__.py", "__main__.py", "setup.py", "conftest.py"}
        or _is_test(m.path)
        or "migrations" in p.parts
        or p.stem.endswith(("_pb2", "_pb2_grpc"))
        or "generated" in head
        or "do not edit" in head
    )


def _dotted(path: Path, packages: set[Path]) -> tuple[str, ...]:
    """Import name of a module, counted from its top-level package (the outermost scanned dir with an `__init__.py`)."""
    names = [] if path.name == "__init__.py" else [path.stem]
    folder = path.parent
    while folder in packages:
        names.insert(0, folder.name)
        folder = folder.parent
    return tuple(names)


def _single_importer_modules(modules: list[Module]) -> list[Hit]:
    by_path: dict[tuple[str, ...], Module] = {}
    packages = {Path(m.path).resolve().parent for m in modules if Path(m.path).name == "__init__.py"}
    dotted_of: dict[str, tuple[str, ...]] = {}
    by_dotted: dict[tuple[str, ...], list[Module]] = {}
    for m in modules:
        resolved = Path(m.path).resolve()
        by_path[_parts(str(resolved))] = m
        dotted_of[m.path] = _dotted(resolved, packages)
        by_dotted.setdefault(dotted_of[m.path], []).append(m)
    # top-level names of the project; a stdlib name never resolves to a project module (`import calendar`)
    tops = {d[0] for d in by_dotted if d} - set(sys.stdlib_module_names)

    def absolute(dotted: str) -> Module | None:
        key = tuple(dotted.split("."))
        found = by_dotted.get(key, []) if key[0] in tops else []
        return found[0] if len(found) == 1 else None

    def relative(importer: Module, level: int, dotted: str | None) -> Module | None:
        base = Path(importer.path).resolve().parent
        for _ in range(level - 1):
            base = base.parent
        return by_path.get((*base.parts, *(dotted.split(".") if dotted else ())))

    importers: dict[str, set[str]] = {}
    referenced: set[str] = set()  # dotted names written in strings: dynamic imports, entry points, settings
    for m in modules:
        for n in ast.walk(m.tree):
            targets: list[Module | None] = []
            if isinstance(n, ast.Import):
                targets = [absolute(a.name) for a in n.names]
            elif isinstance(n, ast.ImportFrom):
                for a in n.names:
                    sub = f"{n.module}.{a.name}" if n.module else a.name
                    if n.level:
                        targets.append(relative(m, n.level, sub) or relative(m, n.level, n.module))
                    else:
                        targets.append(absolute(sub) or (absolute(n.module) if n.module else None))
            elif isinstance(n, ast.Constant) and isinstance(n.value, str) and "." in n.value and len(n.value) < 200:
                words = n.value.replace(":", ".").split(".")
                referenced.update(".".join(words[:i]) for i in range(2, len(words) + 1))
            for t in targets:
                if t is not None and t is not m and not _is_test(m.path):
                    importers.setdefault(t.path, set()).add(m.path)
    single = {m.path: next(iter(importers[m.path])) for m in modules if len(importers.get(m.path, ())) == 1}
    fan_in = Counter(single.values())
    hits: list[Hit] = []
    for m in modules:
        user = single.get(m.path)
        if user is None or _exempt(m):
            continue
        rel = _parts(m.path)
        if Path(user).name == "__init__.py" or any(".".join(rel[i:]) in referenced for i in range(len(rel) - 1)):
            continue  # re-exported as the package's public API, or loaded by its dotted name
        if fan_in[user] > HUB:
            continue  # a registry (URL map, settings, plugin table) gathering many modules: merging builds a god-module
        msg = f"R36 module `{Path(m.path).name}` is imported only by `{user}`; merge it into that module"
        hits.append(Hit(m.path, 1, msg))
    return hits
