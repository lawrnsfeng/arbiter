"""TypeScript/JavaScript reader for the state gate (ledger T-48). It runs with the cache venv's Python
(~/.cache/arbiter/bin/tsparse, see tools.prefetch) as a subprocess and imports nothing from arbiter, so arbiter itself
stays stdlib-only (ledger A-02).

stdin: [{"path": repo-relative path, "file": absolute path}]. stdout: one TsFile per input, in input order:
{"path", "error": null | "syntax" | "unreadable", "imports", "scopes": [{"name", "functions", "branches",
"distinctions"}], "globals"}; statecheck.ts_parse reads it. Lines are 1-based."""

import json
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import tree_sitter
import tree_sitter_typescript

TS = tree_sitter.Language(tree_sitter_typescript.language_typescript())
TSX = tree_sitter.Language(tree_sitter_typescript.language_tsx())
# JSX fails on the TS grammar and plain JS parses with both; `<T>x` casts fail on tsx but only occur in .ts files
GRAMMAR = {".ts": TS, ".mts": TS, ".cts": TS, ".tsx": TSX, ".jsx": TSX, ".js": TSX, ".mjs": TSX, ".cjs": TSX}
BRANCHES = frozenset({
    "if_statement", "switch_case", "switch_default", "ternary_expression", "catch_clause", "for_statement",
    "for_in_statement", "while_statement", "do_statement",
})  # fmt: skip
CLASSES = frozenset({"class_declaration", "abstract_class_declaration"})
FUNCTION_VALUES = frozenset({"arrow_function", "function_expression"})
DECLARATIONS = frozenset({"lexical_declaration", "variable_declaration"})
EQUALITY = frozenset({"===", "==", "!==", "!="})
LITERALS = frozenset({"string", "number", "true", "false", "null", "undefined"})

type Node = tree_sitter.Node


def _text(n: Node) -> str:
    return (n.text or b"").decode("utf-8", "replace")


def _line(n: Node) -> int:
    return n.start_point.row + 1


def _walk(n: Node) -> Iterator[Node]:
    """n and every descendant, in source order."""
    stack = [n]
    while stack:
        x = stack.pop()
        yield x
        stack.extend(reversed(x.children))


def _top(root: Node) -> Iterator[Node]:
    """Top-level statements, unwrapped from `export`."""
    for c in root.named_children:
        if c.type == "export_statement":
            yield from c.named_children
        else:
            yield c


def _string(n: Node) -> str:
    return "".join(_text(c) for c in n.named_children if c.type == "string_fragment")


def _imports(root: Node) -> list[str]:
    out = []
    for n in _walk(root):
        if n.type in ("import_statement", "export_statement") and (src := n.child_by_field_name("source")):
            out.append(_string(src))
        elif n.type == "call_expression":
            fn, args = n.child_by_field_name("function"), n.child_by_field_name("arguments")
            if fn is not None and fn.type == "identifier" and _text(fn) == "require" and args is not None:
                first = args.named_children[:1]
                if first and first[0].type == "string":
                    out.append(_string(first[0]))
    return out


def _declarators(stmt: Node) -> Iterator[tuple[str, Node]]:
    """(name, declarator) of a top-level let/var/const statement with a plain identifier name."""
    if stmt.type in DECLARATIONS:
        for d in stmt.named_children:
            name = d.child_by_field_name("name") if d.type == "variable_declarator" else None
            if name is not None and name.type == "identifier":
                yield _text(name), d


def _first(n: Node) -> int:
    """A block's first statement line, else the node's own line."""
    if n.type == "statement_block":
        stmts = [c for c in n.named_children if c.type != "comment"]
        if stmts:
            return _line(stmts[0])
    return _line(n)


def _body_line(b: Node) -> int:
    match b.type:
        case "if_statement":
            cons = b.child_by_field_name("consequence")
            return _first(cons) if cons is not None else _line(b)
        case "switch_case" | "switch_default":
            body = b.child_by_field_name("body")
            return _line(body) if body is not None else _line(b)
        case "ternary_expression":
            cons = b.child_by_field_name("consequence")
            return _line(cons) if cons is not None else _line(b)
        case _:
            body = b.child_by_field_name("body")
            return _first(body) if body is not None else _line(b)


def _function(qualname: str, span: Node, fn: Node) -> dict[str, Any]:
    """span: the node whose lines the function covers; fn: the function node itself (its `async` token)."""
    awaits, calls = [], []
    for n in _walk(span):
        if n.type == "await_expression" or (
            n.type == "for_in_statement" and any(c.type == "await" for c in n.children)
        ):
            awaits.append(_line(n))
        elif n.type == "call_expression":
            f = n.child_by_field_name("function")
            obj = f.child_by_field_name("object") if f is not None and f.type == "member_expression" else None
            prop = f.child_by_field_name("property") if f is not None and obj is not None else None
            if obj is not None and prop is not None and obj.type != "this":
                calls.append(_text(prop))
    return {
        "qualname": qualname,
        "lo": _line(span),
        "hi": span.end_point.row + 1,
        "async": any(c.type == "async" for c in fn.children),
        "awaits": sorted(set(awaits)),
        "calls": list(dict.fromkeys(calls)),
    }


def _off_line(n: Node) -> int | None:
    """The line that runs only when an if's condition is false: its else, or the statement after it."""
    alt = n.child_by_field_name("alternative")
    if alt is not None:
        stmt = alt.named_children[0] if alt.named_children else alt
        return _first(stmt)
    nxt = n.next_named_sibling
    return _line(nxt) if nxt is not None and nxt.type != "comment" else None


def _branches(qualname: str, span: Node) -> list[dict[str, Any]]:
    out = []
    for n in _walk(span):
        if n.type not in BRANCHES:
            continue
        cond = n.child_by_field_name("condition") if n.type == "if_statement" else None
        out.append(
            {
                "fn": qualname,
                "line": _line(n),
                "col": n.start_point.column,
                "lo": _line(n),
                "hi": n.end_point.row + 1,
                "body_line": _body_line(n),
                "kind": n.type,
                "cond": _text(cond)[:300] if cond is not None else "",
                "off_line": _off_line(n) if n.type == "if_statement" else None,
            }
        )
    return out


def _subject(n: Node, globals_: set[str]) -> bool:
    """this.a(.b)* or a module-level name(.b)*: state the comparison reads."""
    root, depth = n, 0
    while root.type == "member_expression" and (obj := root.child_by_field_name("object")) is not None:
        root, depth = obj, depth + 1
    return (root.type == "this" and depth > 0) or (root.type == "identifier" and _text(root) in globals_)


def _key(n: Node | None) -> str | None:
    """A literal's source text, or an enum-like Name.attr chain ("Status.PAID")."""
    if n is None:
        return None
    if n.type in LITERALS:
        return _text(n)
    root = n
    while root.type == "member_expression" and (obj := root.child_by_field_name("object")) is not None:
        root = obj
    return _text(n) if n.type == "member_expression" and root.type == "identifier" else None


def _unparen(n: Node) -> Node:
    while n.type == "parenthesized_expression" and n.named_children:
        n = n.named_children[0]
    return n


def _distinctions(spans: list[Node], globals_: set[str]) -> list[dict[str, Any]]:
    out = []

    def add(subject: Node, key: str | None, line: int) -> None:
        if key is not None:
            out.append({"expr": "".join(_text(subject).split()), "key": key, "line": line})

    for span in spans:
        for n in _walk(span):
            if n.type == "binary_expression":
                op = n.child_by_field_name("operator")
                left, right = n.child_by_field_name("left"), n.child_by_field_name("right")
                if op is None or op.type not in EQUALITY or left is None or right is None:
                    continue
                if _subject(left, globals_):
                    add(left, _key(right), _line(n))
                elif _subject(right, globals_):
                    add(right, _key(left), _line(n))
            elif n.type == "switch_statement":
                value, body = n.child_by_field_name("value"), n.child_by_field_name("body")
                if value is None or body is None or not _subject(subject := _unparen(value), globals_):
                    continue
                for case in body.named_children:
                    if case.type == "switch_case":
                        add(subject, _key(case.child_by_field_name("value")), _line(case))
    return out


def _class_functions(cls: Node, name: str) -> list[tuple[str, Node, Node]]:
    out = []
    body = cls.child_by_field_name("body")
    for m in body.named_children if body is not None else []:
        member = m.child_by_field_name("name")
        if member is None:
            continue
        if m.type == "method_definition":
            out.append((f"{name}.{_text(member)}", m, m))
        elif (
            m.type == "public_field_definition"
            and (v := m.child_by_field_name("value")) is not None
            and v.type in FUNCTION_VALUES
        ):
            out.append((f"{name}.{_text(member)}", m, v))
    return out


def _scope(name: str, fns: list[tuple[str, Node, Node]], globals_: set[str]) -> dict[str, Any]:
    return {
        "name": name,
        "functions": [_function(q, span, fn) for q, span, fn in fns],
        "branches": [b for q, span, _ in fns for b in _branches(q, span)],
        "distinctions": _distinctions([span for _, span, _ in fns], globals_),
    }


def parse(path: str, file: str) -> dict[str, Any]:
    out: dict[str, Any] = {"path": path, "error": None, "imports": [], "scopes": [], "globals": []}
    try:
        src = Path(file).read_bytes()
    except OSError:
        return out | {"error": "unreadable"}
    root = tree_sitter.Parser(GRAMMAR.get(Path(path).suffix, TSX)).parse(src).root_node
    if root.has_error:
        return out | {"error": "syntax"}
    top = list(_top(root))
    globals_ = [n for s in top for n, _ in _declarators(s)]
    scopes, module = [], []
    gs = set(globals_)
    for s in top:
        if s.type in CLASSES and (name := s.child_by_field_name("name")) is not None:
            scopes.append(_scope(_text(name), _class_functions(s, _text(name)), gs))
        elif s.type in ("function_declaration", "generator_function_declaration"):
            if (name := s.child_by_field_name("name")) is not None:
                module.append((_text(name), s, s))
        else:
            module += [
                (n, d, v)
                for n, d in _declarators(s)
                if (v := d.child_by_field_name("value")) is not None and v.type in FUNCTION_VALUES
            ]
    scopes.append(_scope("<module>", module, gs))
    return out | {"imports": _imports(root), "scopes": scopes, "globals": globals_}


def main() -> None:
    files = json.load(sys.stdin)
    json.dump([parse(f["path"], f["file"]) for f in files], sys.stdout)


if __name__ == "__main__":
    main()
