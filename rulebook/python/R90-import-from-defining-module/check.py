"""R90: a project name imported through a module that only re-imports it (a re-export hop), not from its definer."""

import ast
from pathlib import Path

from rulekit import Hit, Module

RULE = "R90"


def dotted_names(modules: list[Module]) -> dict[str, Module]:
    """Each module under its import path: package directories (those holding a scanned `__init__.py`) are climbed."""
    inits = {Path(m.path).resolve().parent for m in modules if Path(m.path).name == "__init__.py"}
    out: dict[str, Module] = {}
    for mod in modules:
        path = Path(mod.path).resolve()
        parts = [] if path.name == "__init__.py" else [path.stem]
        folder = path.parent
        while folder in inits:
            parts.insert(0, folder.name)
            folder = folder.parent
        if parts:
            out[".".join(parts)] = mod
    return out


def package_of(name: str, mod: Module) -> str:
    return name if Path(mod.path).name == "__init__.py" else name.rpartition(".")[0]


def source_module(node: ast.ImportFrom, name: str, mod: Module) -> str:
    """The absolute module an `ImportFrom` reads, relative imports resolved against the importing module."""
    if not node.level:
        return node.module or ""
    base = package_of(name, mod).split(".")
    base = base[: len(base) - (node.level - 1)] if node.level > 1 else base
    return ".".join([*base, *([node.module] if node.module else [])])


def top_imports(name: str, mod: Module) -> dict[str, tuple[str, str, ast.ImportFrom]]:
    """Local name -> (source module, original name, node) for module-level `from X import Y [as Z]`."""
    out: dict[str, tuple[str, str, ast.ImportFrom]] = {}
    for node in mod.tree.body:
        if isinstance(node, ast.ImportFrom):
            src = source_module(node, name, mod)
            for a in node.names:
                if a.name != "*":
                    out[a.asname or a.name] = (src, a.name, node)
    return out


def definitions(mod: Module) -> set[str]:
    """Names a module binds itself: def, class, assignment targets (imports excluded)."""
    out: set[str] = set()
    for node in mod.tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            out.add(node.name)
        elif isinstance(node, ast.Assign | ast.AnnAssign | ast.AugAssign):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            out |= {n.id for t in targets for n in ast.walk(t) if isinstance(n, ast.Name)}
        elif isinstance(node, ast.TypeAlias) and isinstance(node.name, ast.Name):
            out.add(node.name.id)
    return out


def check(modules: list[Module]) -> list[Hit]:
    by_name = dotted_names(modules)
    imports = {n: top_imports(n, m) for n, m in by_name.items()}
    defined = {n: definitions(m) for n, m in by_name.items()}

    def definer(module: str, name: str, seen: set[str]) -> tuple[str, str] | None:
        """Follow re-imports to the module that defines `name`; None when it leaves the project or loops."""
        if module not in by_name or module in seen:
            return None
        if name in defined[module]:
            return module, name
        if name in imports[module]:
            src, original, _ = imports[module][name]
            return definer(src, original, seen | {module})
        return None

    hits: list[Hit] = []
    for name, mod in by_name.items():
        for src, original, node in imports[name].values():
            hop = by_name.get(src)
            if hop is None or Path(hop.path).name == "__init__.py":  # outside the project, or a package's public API
                continue
            if original in defined[src] or original not in imports[src]:
                continue
            if (found := definer(src, original, {name})) is None:
                continue
            where, real = found
            hits.append(
                Hit(
                    mod.path,
                    node.lineno,
                    f"R90 `{original}` is imported through `{src}`; import `{real}` from `{where}`",
                )
            )
    return hits
