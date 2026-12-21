from pathlib import Path
from typing import Any

import pytest

from arbiter import slop, tools


def _diag(lint: str, key: str, file: str, line: int, notes: list[str] | None = None) -> dict[str, Any]:
    return {"lint": lint, "key": key, "message": f"{lint} {key}", "file": file, "line": line, "notes": notes or []}


def test_deslop_new_findings_keep_only_keys_missing_on_base_at_changed_files() -> None:
    leak = _diag("field-leak", "k1", "u.py", 4)
    head = [leak, _diag("time-in-test", "k2", "t.py", 2)]
    base = [_diag("time-in-test", "k2", "t.py", 7)]
    assert slop.new_findings(head, base, {"pkg/u.py"}, "pkg") == [(leak, "pkg/u.py", 4)]


def test_deslop_new_findings_anchor_through_a_note_or_drop() -> None:
    via_note = _diag("field-leak", "k1", "q.py", 3, ["members: q", "pkg/u.py:9:1: `x`"])
    elsewhere = _diag("module-cycle", "k2", "a.py", 1, ["b.py:2:1: `b` uses `a`"])
    assert slop.new_findings([via_note, elsewhere], [], {"pkg/u.py"}, "") == [(via_note, "pkg/u.py", 9)]


@pytest.mark.skipif(not (tools.BIN / "deslop-please").exists(), reason="deslop-please not installed")
def test_deslop_binary_reports_a_field_leak_the_head_adds(tmp_path: Path) -> None:
    base, head = tmp_path / "base", tmp_path / "head"
    for d in (base, head):
        (d / "pkg").mkdir(parents=True)
        (d / "pyproject.toml").write_text('[project]\nname = "p"\n')
        (d / "pkg" / "__init__.py").write_text("")
        (d / "pkg" / "q.py").write_text(
            "class Q:\n"
            "    def __init__(self) -> None:\n"
            "        self.items: list[int] = []\n"
            "        self._head = 0\n\n"
            "    def push(self, x: int) -> None:\n"
            "        self.items.append(x)\n"
        )
    (head / "pkg" / "u.py").write_text("from pkg.q import Q\n\n\ndef f(q: Q) -> None:\n    q.items.append(1)\n")
    h, b = slop._deslop(head, "python"), slop._deslop(base, "python")
    assert isinstance(h, list)
    assert isinstance(b, list)
    got = slop.new_findings(h, b, {"pkg/u.py"}, "")
    assert [(d["lint"], path, line) for d, path, line in got] == [("field-leak", "pkg/u.py", 5)]
