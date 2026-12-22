import datetime
import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from arbiter import flagcheck, gates

EXAMPLE = Path(__file__).parent.parent / "research" / "examples" / "feature-flags" / "flag-registry"
TODAY = datetime.date(2026, 12, 12)


def _lines(d: list[flagcheck.Diagnostic]) -> list[str]:
    return [flagcheck.render(x) for x in d]


def test_check_reproduces_the_research_registry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(EXAMPLE)
    want = [ln for ln in (EXAMPLE / "buggy.out").read_text().splitlines() if not ln.startswith(("$", "exit"))]
    assert _lines(flagcheck.check(Path("flags.json"), list(Path("app").rglob("*")), TODAY)) == want
    assert flagcheck.check(Path("flags_fixed.json"), list(Path("app_fixed").rglob("*")), TODAY) == []


def test_flagd_registry_inherits_set_metadata_and_defaults_to_release(tmp_path: Path) -> None:
    reg = tmp_path / "flags.flagd.json"
    flags = {
        "old": {"state": "ENABLED", "metadata": {"expires": "2026-01-01"}},
        "ks": {"state": "ENABLED", "metadata": {"kind": "kill-switch", "owner": None}},
    }
    reg.write_text(json.dumps({"metadata": {"owner": "payments"}, "flags": flags}))
    code = tmp_path / "a.ts"
    code.write_text('if (client.isEnabled("old")) {}\nld.variation(`ks`, ctx, false);\n')
    got = _lines(flagcheck.check(reg, [code], TODAY))
    assert got == [
        f"{code}:1: release flag 'old' expired 2026-01-01 and is still read",
        f"{reg}: flag 'ks' has no owner",
    ]


def test_non_string_expiry_is_malformed_not_a_crash(tmp_path: Path) -> None:
    reg = tmp_path / "flags.flagd.json"
    meta = {"kind": "release", "owner": "a", "expires": 20261201}
    reg.write_text(json.dumps({"flags": {"x": {"metadata": meta}, "y": {"metadata": meta | {"expires": "soon"}}}}))
    code = tmp_path / "a.py"
    code.write_text('client.get_boolean_value("x", False)\nclient.get_boolean_value("y", False)\n')
    # a number is the wrong type and "soon" is no date: both are malformed, neither crashes nor passes silently
    assert _lines(flagcheck.check(reg, [code], TODAY)) == [
        f"{reg}: flag 'x' is malformed: expires must be a string",
        f"{reg}: flag 'y' is malformed: expires must be an ISO date (YYYY-MM-DD)",
    ]


def test_deeply_nested_registry_is_not_a_registry(tmp_path: Path) -> None:
    reg = tmp_path / "flags.json"
    reg.write_text("[" * 100_000 + "]" * 100_000)
    assert flagcheck.load(reg) is None


def test_non_string_key_or_kind_is_a_malformed_entry(tmp_path: Path) -> None:
    reg = tmp_path / "flags.json"
    entries = [
        {"key": ["a"], "kind": "release", "owner": "x", "expires": None},
        {"key": "b", "kind": ["release"], "owner": {"team": "x"}, "expires": None},
    ]
    reg.write_text(json.dumps(entries))
    code = tmp_path / "a.py"
    code.write_text('client.get_boolean_value("b", False)\n')
    assert _lines(flagcheck.check(reg, [code], TODAY)) == [
        f"{reg}: flag '[\"a\"]' is malformed: key must be a string",
        f"{reg}: flag 'b' is malformed: kind must be a string, owner must be a string",
    ]


def test_discover_prefers_named_registries_and_skips_other_json(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text('{"name": "x"}')
    (tmp_path / "conf.json").write_text('{"flags": {"a": {}}}')
    (tmp_path / "flags.json").write_text("[]")  # empty list: not a registry
    assert flagcheck.discover(tmp_path, ["conf.json", "flags.json", "package.json"]) == tmp_path / "conf.json"
    assert flagcheck.discover(tmp_path, ["package.json"]) is None


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def test_flag_gate_reports_only_changed_lines_and_changed_entries(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    for k, v in (("user.email", "t@t"), ("user.name", "t"), ("commit.gpgsign", "false")):
        _git(tmp_path, "config", k, v)
    (tmp_path / "flags.json").write_text((EXAMPLE / "flags.json").read_text())
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "checkout.py").write_text((EXAMPLE / "app" / "checkout.py").read_text())
    _git(tmp_path, "add", "-A")
    subprocess.run(
        ["git", "-C", str(tmp_path), "commit", "-qm", "c"],
        check=True,
        env={**os.environ, "GIT_COMMITTER_DATE": "2026-12-12T00:00:00"},
    )
    got: list[dict[str, Any]] = []
    # line 7 reads the misspelt key; line 13 (the expired read) and the registry are unchanged
    res = gates._flag_gate(
        tmp_path, ["flags.json", "app/checkout.py"], {"app/checkout.py": {7}}, lambda s, r, **k: got.append(k)
    )
    assert res is not None and res["exit_code"] == 1
    assert [(g["path"], g["line"], g["rule"]) for g in got] == [("app/checkout.py", 7, "arbiter-flag-registry")]
    got.clear()
    # the diff touches promo-banner's entry (line 5) only: its two registry rules fire there, nothing else
    gates._flag_gate(tmp_path, ["flags.json", "app/checkout.py"], {"flags.json": {5}}, lambda s, r, **k: got.append(k))
    assert [(g["path"], g["line"]) for g in got] == [("flags.json", 5), ("flags.json", 5)]
    assert "no owner" in got[0]["claim"] and "no expiry" in got[1]["claim"]
