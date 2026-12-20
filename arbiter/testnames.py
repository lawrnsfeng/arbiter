"""Test-name reader for `arbiter behaviours` (ledger PL-08). It runs with the cache venv's Python
(~/.cache/arbiter/bin/testnames, see tools.prefetch) as a subprocess and imports nothing from arbiter, so arbiter
itself stays stdlib-only (ledger A-02).

Every test is read as feature, rule and case: the feature is what is tested, the rule the condition it is tested
under (`when_…`, `with_…`, `without_…`, `given_…`; null when the name has no such level), the case the outcome.

stdin: [{"path": repo-relative path, "file": absolute path}]. stdout: one object per input, in input order:
{"path", "error": null | "syntax" | "unreadable", "cases": [{"line", "end_line", "lang", "feature", "rule", "case",
"dynamic"}]}; behaviours.py reads it. Lines are 1-based. `dynamic` marks a Go subtest whose name is not a string
literal: its case is "<dynamic>" and its line the `t.Run` call's."""

import ast
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path, PurePosixPath
from typing import Any

import tree_sitter
import tree_sitter_go
import tree_sitter_rust
import tree_sitter_typescript

RUST = tree_sitter.Language(tree_sitter_rust.language())
GO = tree_sitter.Language(tree_sitter_go.language())
TS = tree_sitter.Language(tree_sitter_typescript.language_typescript())
TSX = tree_sitter.Language(tree_sitter_typescript.language_tsx())
TS_GRAMMAR = {".ts": TS, ".mts": TS, ".cts": TS, ".tsx": TSX, ".jsx": TSX, ".js": TSX, ".mjs": TSX, ".cjs": TSX}
# copied from arbiter.tools: this script imports nothing from arbiter
PY_TEST_FILE = re.compile(r"(^|/)(test_[^/]*|[^/]*_test)\.py$")
TS_TEST_FILE = re.compile(r"(^|/)(__tests__/.*|[^/]*\.(test|spec)\.[cm]?[jt]sx?)$")
RUST_MARKERS = (b"#[test]", b"#[rstest]", b"::test")  # ::test also catches #[tokio::test(flavor = …)]
GO_TEST = re.compile(r"^Test(?![a-z])")  # go test's rule: TestXxx, never Testdata
TS_MODIFIERS = frozenset({"only", "skip", "concurrent", "sequential"})
SNAKE_RULE = ("when_", "with_", "without_", "given_")
TITLE_RULE = ("when ", "with ", "without ", "given ")
PY_RULE = ("TestWhen", "TestWith", "TestWithout", "TestGiven")
TS_CALLS = frozenset({"describe", "it", "test"})
STRINGS = frozenset({"interpreted_string_literal", "raw_string_literal"})
SEP = " \N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK} "  # between the levels of a test path

type Node = tree_sitter.Node
type Case = dict[str, Any]


def _text(n: Node) -> str:
    return (n.text or b"").decode("utf-8", "replace")


def _line(n: Node) -> int:
    return n.start_point.row + 1


def _end(n: Node) -> int:
    return n.end_point.row + 1


def _walk(n: Node) -> Iterator[Node]:
    stack = [n]
    while stack:
        x = stack.pop()
        yield x
        stack.extend(reversed(x.children))


def _case(
    lang: str, feature: str, rule: str | None, case: str, lines: tuple[int, int], *, dynamic: bool = False
) -> Case:
    return {
        "line": lines[0],
        "end_line": lines[1],
        "lang": lang,
        "feature": feature,
        "rule": rule,
        "case": case,
        "dynamic": dynamic,
    }


def _split(names: list[str], prefixes: tuple[str, ...]) -> tuple[list[str], str | None]:
    """Ancestor names -> (the non-rule ones, the innermost one starting with a rule prefix)."""
    idx = next((i for i in range(len(names) - 1, -1, -1) if names[i].startswith(prefixes)), None)
    if idx is None:
        return names, None
    return names[:idx] + names[idx + 1 :], names[idx]


# Rust


def _rust_base(path: str) -> str:
    parts = list(PurePosixPath(path).with_suffix("").parts)
    for anchor in ("src", "tests"):
        if anchor in parts:
            i = len(parts) - 1 - parts[::-1].index(anchor)
            crate = parts[i - 1].replace("-", "_") if i else "crate"
            rest = parts[i + 1 :]
            if anchor == "tests":
                return "::".join([crate, "tests", *rest])
            if rest and rest[-1] in ("mod", "lib", "main"):
                rest = rest[:-1]
            return "::".join([crate, *rest])
    return "::".join(parts)


def _attributes(fn: Node) -> list[Node]:
    """The `attribute` nodes of the attribute items directly above fn (comments between them are skipped)."""
    out = []
    sib = fn.prev_named_sibling
    while sib is not None and sib.type in ("attribute_item", "line_comment", "block_comment"):
        if sib.type == "attribute_item":
            out += [c for c in sib.named_children if c.type == "attribute"]
        sib = sib.prev_named_sibling
    return out[::-1]


def _attr_path(attr: Node) -> str:
    head = attr.named_children[0] if attr.named_children else None
    return _text(head) if head is not None else ""


def _rust_fn(fn: Node, mods: list[str], base: str) -> list[Case]:
    attrs = _attributes(fn)
    paths = [_attr_path(a) for a in attrs]
    if not any(p in ("test", "rstest") or p.endswith("::test") for p in paths):
        return []
    name = _text(fn.child_by_field_name("name") or fn)
    cases = [(p.removeprefix("case::"), a) for p, a in zip(paths, attrs, strict=True) if p.startswith("case::")]
    outer, rule = _split([m for m in mods if m != "tests"], SNAKE_RULE)
    feature = [base, *outer]
    if rule is None and cases and name.startswith(SNAKE_RULE):
        rule = name
    elif cases:
        feature.append(name)
    joined = "::".join(feature)
    if not cases:
        return [_case("rust", joined, rule, name, (_line(fn), _end(fn)))]
    return [_case("rust", joined, rule, c, (_line(a), _end(a))) for c, a in cases]


def _rust_items(body: Node, mods: list[str], base: str) -> Iterator[Case]:
    for c in body.named_children:
        if c.type == "function_item":
            yield from _rust_fn(c, mods, base)
        elif c.type == "mod_item" and (b := c.child_by_field_name("body")) is not None:
            yield from _rust_items(b, [*mods, _text(c.child_by_field_name("name") or c)], base)


def rust(path: str, root: Node) -> list[Case]:
    return list(_rust_items(root, [], _rust_base(path)))


# Go


def _go_string(n: Node) -> str | None:
    if n.type not in STRINGS:
        return None
    return _text(n)[1:-1]


def _is_run(n: Node) -> bool:
    fn = n.child_by_field_name("function")
    return fn is not None and fn.type == "selector_expression" and _text(fn.child_by_field_name("field") or fn) == "Run"


def _runs_below(n: Node) -> Iterator[Node]:
    """The outermost `<x>.Run(...)` calls under n."""
    for c in n.named_children:
        if c.type == "call_expression" and _is_run(c):
            yield c
        else:
            yield from _runs_below(c)


def _composite(n: Node) -> Node | None:
    while n.type in ("expression_list", "parenthesized_expression") and n.named_children:
        n = n.named_children[0]
    return n if n.type == "composite_literal" else None


def _table_rows(fn_body: Node, run: Node, var: str) -> list[tuple[str, Node]] | None:
    """Rows `{name: "…"}` of the table the enclosing `for _, <var> := range <table>` loops over, when <table> is a
    composite literal in the same function; None otherwise."""
    loop = run.parent
    while loop is not None and loop.type != "for_statement":
        loop = loop.parent
    clause = next((c for c in loop.named_children if c.type == "range_clause"), None) if loop else None
    if clause is None:
        return None
    left, right = clause.child_by_field_name("left"), clause.child_by_field_name("right")
    if left is None or right is None or var not in [_text(x) for x in left.named_children]:
        return None
    table = _composite(right)
    if table is None and right.type == "identifier":
        for d in _walk(fn_body):
            if d.type in ("short_var_declaration", "var_spec", "assignment_statement"):
                names = d.child_by_field_name("left") or d.child_by_field_name("name")
                value = d.child_by_field_name("right") or d.child_by_field_name("value")
                if names is not None and value is not None and _text(right) in _text(names).split(", "):
                    table = _composite(value)
                    break
    body = table.child_by_field_name("body") if table is not None else None
    if body is None:
        return None
    rows: list[tuple[str, Node]] = []
    for el in body.named_children:
        lit = next((c for c in el.named_children if c.type == "literal_value"), None)
        for kv in lit.named_children if lit is not None else []:
            key, value = kv.child_by_field_name("key"), kv.child_by_field_name("value")
            if kv.type == "keyed_element" and key is not None and value is not None and _text(key) == "name":
                s = _go_string(value.named_children[0] if value.named_children else value)
                if s is not None:
                    rows.append((s, el))
    return rows


def _go_runs(fn_body: Node, n: Node, path: list[str], out: list[tuple[list[str], int, int, bool]]) -> None:
    """Leaf subtests under n as (names from depth 1, line, end line, dynamic)."""
    for run in _runs_below(n):
        args = run.child_by_field_name("arguments")
        first = args.named_children[0] if args is not None and args.named_children else None
        if first is None:
            continue
        literal = _go_string(first)
        names: list[tuple[str, int, int, bool]]
        if literal is not None:
            names = [(literal, _line(run), _end(run), False)]
        else:
            rows = None
            op, field = first.child_by_field_name("operand"), first.child_by_field_name("field")
            if first.type == "selector_expression" and op is not None and field is not None and _text(field) == "name":
                rows = _table_rows(fn_body, run, _text(op))
            if rows:
                names = [(s, _line(row), _end(row), False) for s, row in rows]
            else:
                names = [("<dynamic>", _line(run), _end(run), True)]
        before = len(out)
        for s, *_, dyn in names:
            if not dyn:
                _go_runs(fn_body, run, [*path, s], out)
        if len(out) == before:  # no deeper subtests: each name here is a case
            out += [([*path, s], line, end, dyn) for s, line, end, dyn in names]


def go(path: str, root: Node) -> list[Case]:
    if not path.endswith("_test.go"):
        return []
    cases = []
    for fn in root.named_children:
        if fn.type != "function_declaration":
            continue
        name = _text(fn.child_by_field_name("name") or fn)
        body, params = fn.child_by_field_name("body"), fn.child_by_field_name("parameters")
        if not GO_TEST.match(name) or name == "TestMain" or body is None or params is None:
            continue
        if "*testing.T" not in _text(params):
            continue
        leaves: list[tuple[list[str], int, int, bool]] = []
        _go_runs(body, body, [], leaves)
        if not leaves:
            cases.append(_case("go", name, None, name, (_line(fn), _end(fn))))
        for names, line, end, dyn in leaves:
            outer, rule = _split(names[:-1], TITLE_RULE)
            cases.append(_case("go", SEP.join([name, *outer]), rule, names[-1], (line, end), dynamic=dyn))
    return cases


# TypeScript


def _ts_callee(call: Node) -> str | None:
    """describe / it / test for `x(…)`, `x.only(…)`, `x.skip(…)` and `x.each(…)(…)`; Playwright's `test.describe`
    (with its own `.only` / `.skip`) is a describe."""
    fn = call.child_by_field_name("function")
    if fn is not None and fn.type == "call_expression":  # x.each(table)(title, fn)
        inner = fn.child_by_field_name("function")
        if inner is None or inner.type != "member_expression":
            return None
        if _text(inner.child_by_field_name("property") or inner) != "each":
            return None
        fn = inner.child_by_field_name("object")
    names: list[str] = []
    while fn is not None and fn.type == "member_expression":
        names.insert(0, _text(fn.child_by_field_name("property") or fn))
        fn = fn.child_by_field_name("object")
    if fn is None or fn.type != "identifier":
        return None
    names.insert(0, _text(fn))
    while len(names) > 1 and names[-1] in TS_MODIFIERS:
        names.pop()
    if names == ["test", "describe"]:
        return "describe"
    return names[0] if len(names) == 1 and names[0] in TS_CALLS else None


def _ts_title(n: Node) -> str | None:
    plain = n.type == "template_string" and not any(c.type == "template_substitution" for c in n.children)
    if n.type == "string" or plain:
        return _text(n)[1:-1]
    return None


def _ts_visit(n: Node, stack: list[str], stem: str, out: list[Case]) -> None:
    for c in n.named_children:
        if c.type == "call_expression" and (callee := _ts_callee(c)) is not None:
            args = c.child_by_field_name("arguments")
            first = args.named_children[0] if args is not None and args.named_children else None
            title = _ts_title(first) if first is not None else None
            if title is not None and callee == "describe":
                _ts_visit(c, [*stack, title], stem, out)
                continue
            if title is not None:
                outer, rule = _split(stack, TITLE_RULE)
                out.append(_case("typescript", SEP.join([stem, *outer]), rule, title, (_line(c), _end(c))))
                continue
        _ts_visit(c, stack, stem, out)


def typescript(path: str, root: Node) -> list[Case]:
    out: list[Case] = []
    _ts_visit(root, [], PurePosixPath(path).name.split(".")[0], out)
    return out


# Python


def python(path: str, src: bytes) -> list[Case] | None:
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return None
    module = ".".join(PurePosixPath(path).with_suffix("").parts)
    out = []

    def fns(body: list[ast.stmt], feature: str, rule: str | None) -> None:
        for s in body:
            if isinstance(s, ast.FunctionDef | ast.AsyncFunctionDef) and s.name.startswith("test_"):
                end = s.end_lineno or s.lineno
                out.append(_case("python", feature, rule, s.name.removeprefix("test_"), (s.lineno, end)))

    fns(tree.body, module, None)
    for c in tree.body:
        if isinstance(c, ast.ClassDef) and c.name.startswith("Test"):
            rule = c.name if c.name.startswith(PY_RULE) else None
            fns(c.body, module if rule else f"{module}.{c.name}", rule)
    return sorted(out, key=lambda x: x["line"])


def parse(path: str, file: str) -> dict[str, Any]:
    out: dict[str, Any] = {"path": path, "error": None, "cases": []}
    try:
        src = Path(file).read_bytes()
    except OSError:
        return out | {"error": "unreadable"}
    suffix = PurePosixPath(path).suffix
    if suffix == ".py":
        if not PY_TEST_FILE.search(path):
            return out
        cases = python(path, src)
        return out | ({"error": "syntax"} if cases is None else {"cases": cases})
    if suffix == ".rs":
        if not any(m in src for m in RUST_MARKERS):
            return out
        lang, read = RUST, rust
    elif path.endswith("_test.go"):
        lang, read = GO, go
    elif suffix in TS_GRAMMAR and TS_TEST_FILE.search(path):
        lang, read = TS_GRAMMAR[suffix], typescript
    else:
        return out
    root = tree_sitter.Parser(lang).parse(src).root_node
    if root.has_error:
        return out | {"error": "syntax"}
    return out | {"cases": read(path, root)}


def main() -> None:
    files = json.load(sys.stdin)
    json.dump([parse(f["path"], f["file"]) for f in files], sys.stdout)


if __name__ == "__main__":
    main()
