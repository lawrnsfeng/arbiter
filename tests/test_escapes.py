import re
from pathlib import Path
from typing import Any

import pytest

from arbiter import HOME, escapes, gates
from arbiter.model import DiffFile, Hunk, Lang

R17 = HOME / "rulebook" / "python" / "R17-no-suppression-comments"


def df(path: str, added: list[tuple[int, str]], removed: list[str] | None = None, new_start: int = 1) -> DiffFile:
    hunk = Hunk(old_start=1, old_count=0, new_start=new_start, new_count=0, added=added, removed=removed or [])
    return DiffFile(
        path=path, old_path=None, lang=Lang.PYTHON, added=len(added), deleted=0, churn=0, binary=False,
        hunks=[hunk], excluded=None,
    )  # fmt: skip


def scan(
    path: str, added: list[tuple[int, str]], head: str = "", removed: list[str] | None = None, new_start: int = 1
) -> list[escapes.Escape]:
    return escapes.scan([df(path, added, removed, new_start)], lambda _: head)


def lines(text: str) -> list[tuple[int, str]]:
    return list(enumerate(text.splitlines(), 1))


def test_python_suppressions_match_r17() -> None:
    bad = (R17 / "bad.py").read_text()
    want = {n for n, t in lines(bad) if re.search(r"# expect(-llm)?: R17", t)}
    assert {e["line"] for e in scan("bad.py", lines(bad), bad)} == want
    good = (R17 / "good.py").read_text()
    assert scan("good.py", lines(good), good) == []


@pytest.mark.parametrize(
    ("path", "text", "reasoned"),
    [
        ("a.py", "x = f()  # type: ignore[attr-defined]", False),
        ("a.py", "x = f()  # type: ignore[attr-defined]  # stub lacks attr", True),
        ("a.ts", "// @ts-expect-error -- lib types lag", True),
        ("a.ts", "const a = b as any;", False),
        ("a.go", "defer f.Close() //nolint:errcheck // close error is logged", True),
        ("a.rs", '#[allow(dead_code, reason = "used by macro")]', True),
        ("a.rs", "#[allow(dead_code)]", False),
    ],
)
def test_reason_on_the_line(path: str, text: str, reasoned: bool) -> None:
    [e] = scan(path, [(3, text)])
    assert (e["line"], e["config"], e["reasoned"]) == (3, False, reasoned)


@pytest.mark.parametrize(
    ("path", "head", "n", "kind"),
    [
        ("tsconfig.json", '{\n  "compilerOptions": {\n  "strict": false,\n  }\n}', 3, "tsconfig"),
        ("pyproject.toml", '[tool.ruff.lint]\nignore = [\n  "E501",\n  "ANN401",\n]', 4, "ruff"),
        ("pyproject.toml", '[tool.ruff.lint.per-file-ignores]\n"tests/*" = ["S101"]', 2, "ruff"),
        ("Cargo.toml", '[lints.clippy]\nunwrap_used = "allow"', 2, "clippy"),
        ("eslint.config.js", 'export default [{ rules: {\n  "no-explicit-any": "off",\n} }];', 2, "eslint"),
        (".golangci.yml", "linters:\n  disable:\n    - errcheck", 3, "golangci"),
        ("mypy.ini", "[mypy]\nignore_missing_imports = True", 2, "mypy"),
    ],
)
def test_config_loosening_on_an_added_line(path: str, head: str, n: int, kind: str) -> None:
    [e] = scan(path, [(n, head.splitlines()[n - 1])], head)
    assert (e["line"], e["config"]) == (n, True) and e["what"].startswith(kind)


def test_removed_strict_is_anchored_at_the_hunk_start() -> None:
    [e] = scan("pyproject.toml", [], "[tool.mypy]\n", removed=["strict = true"], new_start=7)
    assert (e["line"], e["config"], e["what"]) == (7, True, "mypy `strict = true` removed")


@pytest.mark.parametrize(
    ("path", "text", "head"),
    [
        ("tsconfig.json", '  "strict": true,', ""),
        ("a.py", 'company = "anyway"', ""),
        ("a.py", "x = 1  # Any value works", "from typing import Any\n"),
        ("a.py", "from typing import Any", "from typing import Any\n"),
        ("a.ts", "const anyThing = 1;", ""),
        ("Cargo.toml", 'serde = "allow"', '[dependencies]\nserde = "allow"'),
        ("pyproject.toml", '  "E501",', '[tool.ruff.lint]\nselect = [\n  "E501",\n]'),
    ],
)
def test_no_false_hit(path: str, text: str, head: str) -> None:
    n = head.splitlines().index(text) + 1 if text in head.splitlines() else 1
    assert scan(path, [(n, text)], head) == []


def test_typing_any_and_cast_need_the_typing_import() -> None:
    assert [e["what"] for e in scan("a.py", [(2, "def f(x: Any) -> int: ...")], "from typing import Any\n")] == [
        "`Any`"
    ]
    assert scan("a.py", [(2, "def f(x: Any) -> int: ...")]) == []
    assert [e["what"] for e in scan("a.py", [(2, "y = typing.cast(int, x)")])] == ["`cast(...)`"]


def test_gate_severity_is_nit_in_tests_and_should_fix_elsewhere(tmp_path: Path) -> None:
    (tmp_path / "tests").mkdir()
    for p in ("a.py", "tests/test_x.py"):
        (tmp_path / p).write_text("x = f()  # type: ignore\n")
    got: list[dict[str, Any]] = []
    res = gates._escape_gate(
        tmp_path,
        [df("a.py", [(1, "x = f()  # type: ignore")]), df("tests/test_x.py", [(1, "x = f()  # type: ignore")])],
        lambda s, r, **kw: got.append(kw),
    )
    assert res is not None and res["exit_code"] == 1
    assert [(k["path"], k["line"], str(k["sev"]), k["rule"]) for k in got] == [
        ("a.py", 1, "should-fix", "arbiter-escape-hatch"),
        ("tests/test_x.py", 1, "nit", "arbiter-escape-hatch"),
    ]
    assert got[0]["claim"] == "escape hatch: `# type: ignore` added; it switches a checker off here"
