from pathlib import Path
from typing import Any

from arbiter.testnames import parse


def _cases(tmp_path: Path, path: str, src: str) -> dict[str, Any]:
    f = tmp_path / Path(path).name
    f.write_text(src)
    return parse(path, str(f))


def test_rust_case_sits_under_its_when_mod(tmp_path: Path) -> None:
    src = "mod tests {\n    mod when_saved_unchanged {\n        #[test]\n        fn sends_reply() {}\n    }\n}\n"
    out = _cases(tmp_path, "crates/app-core/src/x_tests.rs", src)
    assert out["error"] is None
    assert [(c["feature"], c["rule"], c["case"], c["line"]) for c in out["cases"]] == [
        ("app_core::x_tests", "when_saved_unchanged", "sends_reply", 4)
    ]


def test_rstest_fn_named_as_rule_yields_one_case_per_case_attribute(tmp_path: Path) -> None:
    src = "#[rstest]\n#[case::clears_key(1)]\nfn when_empty(#[case] n: i32) {}\n"
    out = _cases(tmp_path, "crates/a/src/lib.rs", src)
    assert [(c["feature"], c["rule"], c["case"], c["line"]) for c in out["cases"]] == [
        ("a", "when_empty", "clears_key", 2)
    ]


def test_go_nested_runs_give_rule_and_case(tmp_path: Path) -> None:
    src = (
        "package x\n\nfunc TestBackup(t *testing.T) {\n"
        '\tt.Run("when retention is 1", func(t *testing.T) {\n'
        '\t\tt.Run("keeps only the newest", func(t *testing.T) {})\n\t})\n}\n'
    )
    out = _cases(tmp_path, "internal/backup/backup_test.go", src)
    assert [(c["feature"], c["rule"], c["case"], c["line"]) for c in out["cases"]] == [
        ("TestBackup", "when retention is 1", "keeps only the newest", 5)
    ]


def test_go_table_range_gives_one_case_per_row_at_its_line(tmp_path: Path) -> None:
    src = (
        "package x\n\nfunc TestParse(t *testing.T) {\n"
        "\ttests := []struct{ name string }{\n"
        '\t\t{name: "rejects empty"},\n'
        '\t\t{name: "trims spaces"},\n\t}\n'
        '\tt.Run("when input is text", func(t *testing.T) {\n'
        "\t\tfor _, tc := range tests {\n"
        "\t\t\tt.Run(tc.name, func(t *testing.T) {})\n\t\t}\n\t})\n}\n"
    )
    out = _cases(tmp_path, "p/parse_test.go", src)
    assert [(c["rule"], c["case"], c["line"], c["dynamic"]) for c in out["cases"]] == [
        ("when input is text", "rejects empty", 5, False),
        ("when input is text", "trims spaces", 6, False),
    ]


def test_go_table_field_other_than_name_is_dynamic(tmp_path: Path) -> None:
    src = (
        "package x\n\nfunc TestParse(t *testing.T) {\n"
        '\tfor _, tc := range []struct{ name, desc string }{{name: "n1", desc: "d1"}} {\n'
        "\t\tt.Run(tc.desc, func(t *testing.T) {})\n\t}\n}\n"
    )
    out = _cases(tmp_path, "p/parse_test.go", src)
    assert [(c["case"], c["dynamic"]) for c in out["cases"]] == [("<dynamic>", True)]


def test_go_test_main_and_helpers_are_not_tests(tmp_path: Path) -> None:
    src = (
        'package x\n\nfunc TestMain(m *testing.M) {}\n\nfunc TestdataPath() string { return "" }\n\n'
        "func Test_ok(t *testing.T) {}\n"
    )
    out = _cases(tmp_path, "p/x_test.go", src)
    assert [c["case"] for c in out["cases"]] == ["Test_ok"]


def test_go_unresolvable_subtest_name_is_dynamic_at_the_run_line(tmp_path: Path) -> None:
    src = "package x\n\nfunc TestX(t *testing.T) {\n\tt.Run(name(), func(t *testing.T) {})\n}\n"
    out = _cases(tmp_path, "p/x_test.go", src)
    assert [(c["case"], c["line"], c["dynamic"]) for c in out["cases"]] == [("<dynamic>", 4, True)]


def test_ts_describe_when_is_the_rule_and_it_the_case(tmp_path: Path) -> None:
    src = "describe('when offline', () => {\n  it('shows the banner', () => {})\n})\n"
    out = _cases(tmp_path, "web/sync.test.ts", src)
    assert [(c["feature"], c["rule"], c["case"]) for c in out["cases"]] == [
        ("sync", "when offline", "shows the banner")
    ]


def test_playwright_test_describe_is_a_describe(tmp_path: Path) -> None:
    src = "test.describe.only('when offline', () => {\n  test('shows the banner', async () => {})\n})\n"
    out = _cases(tmp_path, "e2e/sync.spec.ts", src)
    assert [(c["rule"], c["case"], c["line"]) for c in out["cases"]] == [("when offline", "shows the banner", 2)]


def test_vitest_concurrent_forms_keep_rule_and_cases(tmp_path: Path) -> None:
    src = (
        "describe.concurrent('when y', () => {\n"
        "  it.concurrent('runs a', () => {})\n"
        "  test.concurrent.each([1])('runs %s', () => {})\n})\n"
    )
    out = _cases(tmp_path, "web/y.test.ts", src)
    assert [(c["rule"], c["case"]) for c in out["cases"]] == [("when y", "runs a"), ("when y", "runs %s")]


def test_python_rule_class_is_the_rule(tmp_path: Path) -> None:
    src = "class TestWhenEmpty:\n    def test_returns_none(self) -> None: ...\n"
    out = _cases(tmp_path, "tests/test_a.py", src)
    assert [(c["feature"], c["rule"], c["case"]) for c in out["cases"]] == [
        ("tests.test_a", "TestWhenEmpty", "returns_none")
    ]


def test_syntax_error_reports_syntax_and_no_cases(tmp_path: Path) -> None:
    out = _cases(tmp_path, "crates/a/src/a_tests.rs", "#[test]\nfn broken( {\n")
    assert out == {"path": "crates/a/src/a_tests.rs", "error": "syntax", "cases": []}
