"""TP1 (ledger T-80): checker escape hatches and loosened checker config on a diff's changed lines."""

import re
from collections.abc import Callable, Sequence
from pathlib import PurePosixPath
from typing import TypedDict

from . import tools
from .model import DiffFile


class Escape(TypedDict):
    path: str
    line: int
    what: str  # e.g. "`as any`", "`#[allow(dead_code)]`", "tsconfig `\"strict\": false`"
    config: bool  # True for a checker-config change, False for a code escape hatch
    reasoned: bool  # a reason is written on the line
    test: bool  # the file is a test file


# copied verbatim from rulebook/python/R17-no-suppression-comments/check.py (not importable); a parity test pins it
PY_SUPPRESS = re.compile(
    r"#\s*(type:\s*ignore|(?:ruff:\s*)?noqa\b|pyright:\s*ignore|pylint:\s*disable|mypy:\s*ignore-errors|nosec\b)",
    re.IGNORECASE,
)
PY_ANY = re.compile(r"\bAny\b")
PY_CAST = re.compile(r"\bcast\(")
PY_IMPORT = re.compile(r"\s*(from|import)\b")
TS_DIRECTIVE = re.compile(r"@ts-(?:ignore|nocheck|expect-error)\b|eslint-disable(?:-next-line|-line)?\b")
TS_ANY = re.compile(r"\bas\s+any\b|:\s*any\b|<any>")
GO_DIRECTIVE = re.compile(r"//\s*nolint\b|//\s*lint:ignore\b")
RS_ALLOW = re.compile(r"#!?\[allow\([^)]*\)?\]?")
LANG = {
    ".py": "py",
    ".pyi": "py",
    **dict.fromkeys((".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs"), "ts"),
    ".go": "go",
    ".rs": "rs",
}
WORDS = re.compile(r"//[^\n]*\w")  # a `//` comment holding words
REASON = {  # language -> a reason written after the directive
    "py": re.compile(r"#[^\n]*\w"),
    "ts": re.compile(r" -- [^\n]*\w|//[^\n]*\w"),
    "go": WORDS,
    "rs": re.compile(r"reason\s*=\s*\""),
}


def _imports(text: str, name: str) -> bool:
    return bool(re.search(rf"from typing(?:_extensions)? import[^\n]*\b{name}\b", text))


def _comment(line: str) -> int:
    """Index of the first `#` outside a string literal, or len(line)."""
    quote = ""
    for i, ch in enumerate(line):
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch == "#":
            return i
    return len(line)


def _is_test(path: str, lang: str) -> bool:
    return bool(
        tools.PY_TEST_FILE.search(path)
        or tools.TS_TEST_FILE.search(path)
        or (lang == "go" and path.endswith("_test.go"))
        or (lang == "rs" and re.search(r"(^|/)tests/", path))
    )


def _code(lang: str, text: str, head: str) -> list[tuple[str, bool]]:
    """(what, reasoned) of each escape hatch on one added line."""
    out: list[tuple[str, bool]] = []
    match lang:
        case "py":
            cut = _comment(text)
            code, comment = text[:cut], text[cut:]
            if m := PY_SUPPRESS.search(comment):
                out.append((f"`{m[0]}`", bool(REASON["py"].search(comment[m.end() :]))))
            said = bool(re.search(r"\w", comment))
            if not PY_IMPORT.match(code):
                if PY_ANY.search(code) and (_imports(head, "Any") or "typing.Any" in code):
                    out.append(("`Any`", said))
                if PY_CAST.search(code) and (_imports(head, "cast") or "typing.cast(" in code):
                    out.append(("`cast(...)`", said))
        case "ts":
            if m := TS_DIRECTIVE.search(text):
                out.append((f"`{m[0]}`", bool(REASON["ts"].search(text[m.end() :]))))
            elif m := TS_ANY.search(text):
                out.append((f"`{m[0].strip()}`", bool(WORDS.search(text[m.end() :]))))
        case "go":
            if m := GO_DIRECTIVE.search(text):
                out.append((f"`{m[0]}`", bool(REASON["go"].search(text[m.end() :]))))
        case "rs":
            if m := RS_ALLOW.search(text):
                out.append((f"`{m[0]}`", bool(REASON["rs"].search(text[m.start() :]))))
    return out


# shortcut: line-based config matching, misses loosening split across lines; upgrade to parsed config if TP1 noise
# shows misses
TS_KEYS = r'"(strict\w*|noImplicit\w+|noUnchecked\w+|exactOptionalPropertyTypes|alwaysStrict)"\s*:\s*'
TS_LOOSE = re.compile(TS_KEYS + "false")
TS_TIGHT = re.compile(TS_KEYS + "true")
MYPY_ALLOW = re.compile(
    r"^\s*(ignore_errors|allow_untyped_\w+|allow_incomplete_defs|allow_any_\w+|ignore_missing_imports)\s*=\s*(true|True)"
)
MYPY_OFF = re.compile(r"^\s*(strict|disallow_\w+|check_untyped_defs|warn_\w+)\s*=\s*(false|False)")
MYPY_ON = re.compile(r"^\s*(strict|disallow_\w+|check_untyped_defs)\s*=\s*(true|True)")
PYRIGHT_LOOSE = re.compile(r'"?typeCheckingMode"?\s*[=:]\s*"(off|basic)"|"?report\w+"?\s*[=:]\s*("none"|false)')
RUFF_IGNORE = re.compile(r"^\s*(extend-)?ignore\s*=")
RULE_CODE = re.compile(r'^\s*"[A-Z]+\d*",?\s*$')
CLIPPY_ALLOW = re.compile(r'=\s*("allow"|\{[^}]*level\s*=\s*"allow")')
GOLANGCI_DISABLE_ALL = re.compile(r"^\s*disable-all:\s*true")
GOLANGCI_ITEM = re.compile(r"^\s*-\s*[\w-]+")
GOLANGCI_DISABLE = re.compile(r"^\s*disable:\s*$")
ESLINT_OFF = re.compile(r""":\s*(["']off["']|0)\s*[,}\]]?\s*$|\[\s*(["']off["']|0)\s*[,\]]""")
HEADER = re.compile(r"^\s*\[")
CONTEXT = re.compile(r"^\s*\[|^\s*[\"\w.-]+\s*[=:]|^\s*[\w-]+:\s*$")


def _context(lines: Sequence[str], n: int, pat: re.Pattern[str] = CONTEXT) -> str:
    """The nearest line above line n (1-based) in the HEAD text that is a table header or key line, or ""."""
    return next((ln for ln in reversed(lines[: n - 1]) if pat.match(ln)), "")


def _kinds(path: str) -> list[str]:
    name = PurePosixPath(path).name
    kinds = []
    if re.search(r"(^|/)tsconfig[^/]*\.json$", path):
        kinds.append("tsconfig")
    if name in ("pyproject.toml", "mypy.ini", ".mypy.ini", "setup.cfg"):
        kinds.append("mypy")
    if name in ("pyrightconfig.json", "pyproject.toml"):
        kinds.append("pyright")
    if name in ("pyproject.toml", "ruff.toml", ".ruff.toml"):
        kinds.append("ruff")
    if name == "Cargo.toml":
        kinds.append("clippy")
    if tools.GOLANGCI_CONFIG.search(path):
        kinds.append("golangci")
    if tools.ESLINT_CONFIG.search(path):
        kinds.append("eslint")
    return kinds


def _loosens(kind: str, text: str, lines: Sequence[str], n: int, added: bool) -> bool:
    match kind:
        case "tsconfig":
            return bool((TS_LOOSE if added else TS_TIGHT).search(text))
        case "mypy":
            return bool(MYPY_ALLOW.search(text) or MYPY_OFF.search(text)) if added else bool(MYPY_ON.search(text))
        case "pyright":
            return added and bool(PYRIGHT_LOOSE.search(text))
        case "ruff":
            if not added:
                return False
            per_file = _context(lines, n, HEADER).rstrip().endswith("per-file-ignores]")
            return bool(
                RUFF_IGNORE.match(text) or per_file or (RULE_CODE.match(text) and RUFF_IGNORE.match(_context(lines, n)))
            )
        case "clippy":
            return added and bool(CLIPPY_ALLOW.search(text)) and "lints" in _context(lines, n, HEADER)
        case "golangci":
            return added and bool(
                GOLANGCI_DISABLE_ALL.match(text)
                or (GOLANGCI_ITEM.match(text) and GOLANGCI_DISABLE.match(_context(lines, n)))
            )
        case "eslint":
            return added and bool(ESLINT_OFF.search(text))
    return False


def scan(files: list[DiffFile], read: Callable[[str], str | None]) -> list[Escape]:
    """Every escape hatch added and every checker-config loosening (added or removed line) in the files' hunks."""
    out: list[Escape] = []
    for f in files:
        path = f["path"]
        lang, kinds = LANG.get(PurePosixPath(path).suffix, ""), _kinds(path)
        if not lang and not kinds:
            continue
        head = read(path) or ""
        lines = head.splitlines()
        test = _is_test(path, lang)
        hits: list[tuple[int, str, bool, bool]] = []  # (line, what, config, reasoned)
        for h in f["hunks"]:
            for n, text in h["added"]:
                if not text.strip():
                    continue
                hits += [(n, what, False, reasoned) for what, reasoned in _code(lang, text, head)]
                if kind := next((k for k in kinds if _loosens(k, text, lines, n, True)), None):
                    hits.append((n, f"{kind} `{text.strip().rstrip(',')[:60]}`", True, False))
            for text in h["removed"]:
                if kind := next((k for k in kinds if _loosens(k, text, lines, 0, False)), None):
                    hits.append(
                        (max(h["new_start"], 1), f"{kind} `{text.strip().rstrip(',')[:60]}` removed", True, False)
                    )
        out += [Escape(path=path, line=n, what=w, config=c, reasoned=r, test=test) for n, w, c, r in hits]
    return out
