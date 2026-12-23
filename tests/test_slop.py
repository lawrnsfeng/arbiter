import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from arbiter import slop, tools, upstream
from arbiter.model import Axis, DiffFile, Hunk, Lang, ToolKind, ToolSpec
from arbiter.pipeline import absorbs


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


def test_wiring_skips_files_the_pr_deletes_but_follows_renames(tmp_path: Path) -> None:
    base, head = tmp_path / "base", tmp_path / "head"
    for d, names in ((base, ("a.tsx", "gone.tsx", "old.tsx")), (head, ("a.tsx", "new.tsx", "added.tsx"))):
        d.mkdir()
        for n in names:
            (d / n).write_text("x")
    pairs = [("a.tsx", "a.tsx"), ("gone.tsx", "gone.tsx"), ("old.tsx", "new.tsx"), ("added.tsx", "added.tsx")]
    assert slop.wiring_files(pairs, base, head) == (["a.tsx", "old.tsx"], ["a.tsx", "added.tsx", "new.tsx"])


def test_wiring_rebound_handler_is_kept_only_when_the_event_is_still_bound_as_often() -> None:
    base = "<a onDoubleClick={handleDoubleClickFn}/> <b onClick={x}/> <c onClick={y}/>"
    inline = "<a onDoubleClick={() => setEditing(true)}/> <b onClick={x}/> <c onClick={y}/>"
    dropped = "<a onDoubleClick={() => setEditing(true)}/> <b onClick={x}/>"
    assert slop.rebound({"kind": "handler", "value": "onDoubleClick handleDoubleClickFn"}, base, inline)
    assert not slop.rebound({"kind": "handler", "value": "onClick y"}, base, dropped)
    assert not slop.rebound({"kind": "link", "value": "onClick y"}, base, inline)  # only handlers rebind


def test_unslop_wiring_anchor_maps_a_base_line_to_its_hunk_on_head() -> None:
    hunk = Hunk(old_start=10, old_count=3, new_start=12, new_count=1, added=[], removed=[])
    f = DiffFile(
        path="src/a.tsx",
        old_path=None,
        lang=Lang.TYPESCRIPT,
        added=0,
        deleted=2,
        churn=2,
        binary=False,
        hunks=[hunk],
        excluded=None,
    )
    assert slop.wiring_anchor([f], "src/a.tsx:11", "") == ("src/a.tsx", 12)
    assert slop.wiring_anchor([f], "a.tsx:11", "src") == ("src/a.tsx", 12)
    assert slop.wiring_anchor([f], "src/other.tsx:11", "") is None


def test_unslop_detector_keeps_critical_and_noticeable_findings_only() -> None:
    spec = ToolSpec(name="unslop-anything", kind=ToolKind.LINT, cmd=[], parse="unslop", root="web")
    findings = [
        {"rule": "oops-error", "severity": "noticeable", "file": "src/a.tsx", "line": 5, "message": "m.", "fix": "f."},
        {"rule": "tiny", "severity": "minor", "file": "src/a.tsx", "line": 6, "message": "m.", "fix": "f."},
        {"rule": "clickable-div", "family": "accessibility", "severity": "critical", "file": "src/b.tsx", "line": 2}
        | {"message": "m.", "fix": "f."},
    ]
    got = tools.diagnostics(spec, json.dumps({"findings": findings}), "", "/wt")
    assert got == [
        {"path": "web/src/a.tsx", "line": 5, "msg": "m. Fix: f.", "rule": "oops-error", "axis": Axis.DESIGN},
        {"path": "web/src/b.tsx", "line": 2, "msg": "m. Fix: f.", "rule": "clickable-div", "axis": Axis.A11Y},
    ]
    assert tools.diagnostics(spec, "not json", "", "/wt") == []


def test_an_agent_finding_absorbs_a_generic_lint_hit_but_not_an_a11y_rule_on_another_axis() -> None:
    agent: Any = {"file": "src/signup.ts", "line": 15, "axis": Axis.LOGIC}
    assert absorbs(agent, {"file": "src/signup.ts", "line": 14, "axis": Axis.IDIOM})  # ruff-style lint
    assert absorbs(agent, {"file": "src/signup.ts", "line": 15, "axis": Axis.TESTS})  # untested branch at the bug
    assert not absorbs(agent, {"file": "src/signup.ts", "line": 14, "axis": Axis.A11Y})  # clickable-div
    assert absorbs({**agent, "axis": Axis.A11Y}, {"file": "src/signup.ts", "line": 14, "axis": Axis.A11Y})
    assert not absorbs(agent, {"file": "src/signup.ts", "line": 19, "axis": Axis.IDIOM})  # beyond NEAR


def test_upstream_drift_names_pins_behind_the_latest_release() -> None:
    pins = [{"name": "a", "tag": "v1"}, {"name": "b", "tag": "v3"}]
    assert upstream.drift(pins, {"a": "v2", "b": "v3"}) == ["a"]


@pytest.mark.skipif(not (tools.BIN / "unslop-wiring").exists(), reason="unslop-anything not installed")
def test_unslop_wiring_record_check_reports_removed_link_and_field(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    page = tmp_path / "src" / "a.tsx"
    page.write_text('export const A = () => (<form><input name="email"/><a href="/help">Help</a></form>);\n')
    store = tmp_path / "rec.json"

    def wiring(*args: str) -> subprocess.CompletedProcess[str]:
        cmd = [str(tools.BIN / "unslop-wiring"), *args, "--json", "--file", str(store), "src/a.tsx"]
        return subprocess.run(cmd, cwd=tmp_path, capture_output=True, text=True, check=False)

    assert wiring().returncode == 0
    page.write_text("export const A = () => (<form><p>hi</p></form>);\n")
    r = wiring("--check")
    assert r.returncode == 2
    assert {m["kind"] for m in json.loads(r.stdout)["missing"]} == {"link", "field"}


@pytest.mark.skipif(
    not (tools.BIN / "deslop-please").exists() or not (tools.BIN / "unslop-anything").exists(),
    reason="slop tools not installed",
)
def test_slop_scan_reports_both_tools_only_under_the_given_paths(tmp_path: Path) -> None:
    (tmp_path / "pkg").mkdir()
    (tmp_path / "web").mkdir()
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "p"\n')
    (tmp_path / "package.json").write_text('{"name": "p", "dependencies": {"react": "18"}}\n')
    (tmp_path / "pkg" / "__init__.py").write_text("")
    (tmp_path / "pkg" / "q.py").write_text(
        "class Q:\n    def __init__(self) -> None:\n        self.items: list[int] = []\n        self._n = 0\n\n"
        "    def push(self, x: int) -> None:\n        self.items.append(x)\n"
    )
    (tmp_path / "pkg" / "u.py").write_text("from pkg.q import Q\n\n\ndef f(q: Q) -> None:\n    q.items.append(1)\n")
    (tmp_path / "web" / "A.tsx").write_text("export const A = () => <p>Oops, something went wrong.</p>;\n")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    every, notes = slop.scan(tmp_path, [])
    assert notes == []
    assert {(f["tool"], f["rule"], f["path"]) for f in every} >= {
        ("deslop", "field-leak", "pkg/u.py"),
        ("unslop", "oops-error", "web/A.tsx"),
    }
    assert all(f["fix"] for f in every)
    web, _ = slop.scan(tmp_path, ["web"])
    assert {f["path"] for f in web} == {"web/A.tsx"}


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


def test_slop_scan_keeps_a_non_ascii_path_that_git_would_quote(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "café.py").write_text("x = 1\n")
    subprocess.run(["git", "-C", str(tmp_path), "add", "café.py"], check=True)
    monkeypatch.setattr(slop, "_deslop", lambda repo, lang: [_diag("tangle", "k", "café.py", 1)])
    found, notes = slop.scan(tmp_path, [])
    assert [(f["path"], f["rule"]) for f in found] == [("café.py", "tangle")]
    assert notes == []


def test_unslop_wiring_check_names_the_exit_code_when_stderr_is_empty(tmp_path: Path) -> None:
    exe = tmp_path / "wiring"
    exe.write_text("#!/bin/sh\nexit 1\n")
    exe.chmod(0o755)
    missing, why, _ = slop.wiring_check(exe, tmp_path / "rec.json", (tmp_path, ["a.tsx"]), (tmp_path, ["a.tsx"]))
    assert (missing, why) == ([], "exit 1")
