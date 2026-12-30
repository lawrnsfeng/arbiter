from pathlib import Path
from typing import Any

import pytest

from arbiter import gates, tools
from arbiter.model import Lang, ToolKind, ToolSpec

SLO = Path(__file__).parent.parent / "research" / "examples" / "metrics-slo" / "promtool-burn-rate"


def _files() -> dict[str, str]:
    return {
        "ops/rules.yml": (SLO / "rules-buggy.yml").read_text(),
        "ops/test.yml": (SLO / "test-buggy.yml").read_text().replace("rules-buggy.yml", "rules.yml"),
        "ops/compose.yml": "services:\n  web:\n    image: x\n",
    }


def test_detect_promtool_on_rules_yaml() -> None:
    files = _files()
    specs = tools.detect(set(files), files.get, {"other": ["ops/rules.yml"]}, [])
    assert [(s["name"], s["kind"], s["cmd"], s["root"]) for s in specs] == [
        ("promtool check rules", "lint", ["promtool", "check", "rules", "ops/rules.yml"], ""),
        ("promtool test rules", "test", ["promtool", "test", "rules", "ops/test.yml"], ""),
    ]
    assert all(s["needs"] == "promtool" and s["source"] == "ephemeral" for s in specs)
    assert tools.detect(set(files), files.get, {"other": ["ops/compose.yml"]}, []) == []


def test_unslop_detector_names_only_files_head_still_has(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARBITER_UNSLOP", "1")
    tree = {"web/package.json", "web/src/a.tsx", "web/src/a.test.tsx"}
    changed = {"typescript": ["web/src/a.tsx", "web/src/gone.tsx", "web/src/a.test.tsx"]}
    specs = [s for s in tools.detect(tree, lambda p: "{}", changed, []) if s["name"] == "unslop-anything"]
    assert [s["cmd"] for s in specs] == [["unslop-anything", "--json", "src/a.tsx"]]


def test_detect_schema_diffs_compare_against_the_base_worktree() -> None:
    tree = {"api/openapi.yaml", "proto/buf.yaml", "proto/v1/user.proto", "top.proto"}
    changed = {"other": ["api/openapi.yaml", "proto/v1/user.proto", "top.proto"]}
    specs = {s["name"]: s for s in tools.detect(tree, lambda p: "", changed, [])}
    assert specs["oasdiff api/openapi.yaml"]["cmd"] == [
        "oasdiff",
        "breaking",
        "../wt-base/api/openapi.yaml",
        "api/openapi.yaml",
        "--format",
        "json",
    ]
    buf = specs["buf breaking proto"]
    assert (buf["root"], buf["cmd"]) == (
        "proto",
        ["buf", "breaking", "--against", "../../wt-base/proto", "--path", "v1/user.proto"],
    )
    assert specs["buf breaking ."]["cmd"][3:] == ["../wt-base", "--path", "top.proto"]


def test_plain_prefetch_never_installs_lazy_tools(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tools, "CACHE", tmp_path)
    monkeypatch.setattr(tools, "BIN", tmp_path / "bin")
    monkeypatch.setattr(tools, "SEMGREP_RULES", tmp_path / "semgrep")
    monkeypatch.setattr(tools, "SEMGREP_PACKS", {})
    monkeypatch.setattr(tools, "INSTALLED", ())
    monkeypatch.setattr(tools, "EPHEMERAL", {"elan": tools.EPHEMERAL["elan"]})
    calls: list[str] = []

    def install(url: str, sha256: str, toolchain: str, env: dict[str, str]) -> str:
        calls.append(toolchain)
        return "offline"

    monkeypatch.setattr(tools, "_install_elan", install)
    logs: list[str] = []
    assert tools.prefetch(logs.append) == {} and calls == []
    tools.prefetch(logs.append, only=frozenset({"elan"}))
    assert calls == ["leanprover/lean4:v4.37.1"] and logs == ["prefetch elan failed: offline"]


def test_prom_gate_flags_an_added_alert_without_a_test_case(tmp_path: Path) -> None:
    files = _files()
    for p, text in files.items():
        (tmp_path / p).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / p).write_text(text)
    alert = next(n for n, ln in enumerate(files["ops/rules.yml"].splitlines(), 1) if "alert:" in ln)
    got: list[dict[str, Any]] = []
    gates._prom_gate(tmp_path, list(files), {"ops/rules.yml": {alert}}, lambda s, r, **k: got.append(k))
    assert got == []  # test.yml has an alert_rule_test for CheckoutErrorBudgetBurn
    (tmp_path / "ops/test.yml").write_text("rule_files:\n  - rules.yml\ntests: []\n")
    gates._prom_gate(tmp_path, list(files), {"ops/rules.yml": {alert}}, lambda s, r, **k: got.append(k))
    assert [(g["path"], g["line"], g["rule"]) for g in got] == [
        ("ops/rules.yml", alert, "arbiter-promtool-untested-alert")
    ]


def _changed(*paths: str) -> list[Any]:
    return [{"path": p, "excluded": None} for p in paths]


def test_unchecked_notes_flag_typed_files_without_a_type_checker(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("def f(x: int) -> int:\n    return x\n")
    (tmp_path / "b.py").write_text("def g(x):\n    return x\n")
    (tmp_path / "c.ts").write_text("export const c: number = 1;\n")
    [note] = gates._unchecked_notes(tmp_path, _changed("a.py", "b.py"), [])
    assert note.startswith("type checker: 1 changed Python file(s)")
    mypy = ToolSpec(name="mypy", kind=ToolKind.TYPE, cmd=[], lang=Lang.PYTHON)
    assert gates._unchecked_notes(tmp_path, _changed("a.py"), [mypy]) == []
    assert gates._unchecked_notes(tmp_path, _changed("b.py"), []) == []
    [note] = gates._unchecked_notes(tmp_path, _changed("c.ts"), [mypy])
    assert note.startswith("type checker: 1 changed TypeScript file(s)")
