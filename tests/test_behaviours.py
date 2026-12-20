import json
import subprocess
import sys
from pathlib import Path

import pytest

from arbiter import behaviours

pytest.importorskip("tree_sitter_rust")


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    _git(tmp_path, "init", "-q", "-b", "master")
    _git(tmp_path, "config", "user.email", "t@t")
    _git(tmp_path, "config", "user.name", "t")
    _git(tmp_path, "config", "commit.gpgsign", "false")
    (tmp_path / "crates/x/src").mkdir(parents=True)
    (tmp_path / "crates/x/src/old_tests.rs").write_text("#[test]\nfn ac2_old() {}\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "base")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(behaviours, "_launcher", lambda: Path(sys.executable))
    return tmp_path


def _commit(repo: Path, path: str, src: str) -> None:
    (repo / path).write_text(src)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "change")


def test_id_named_test_without_rule_fails_with_both_problems(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _commit(repo, "crates/x/src/a_tests.rs", "#[test]\nfn ac1_sends() {}\n")
    assert behaviours.main(["lint", "--base", "HEAD~1"]) == 1
    out = capsys.readouterr().out
    assert 'crates/x/src/a_tests.rs:2: test-name/id: test name carries the id "ac1"' in out
    assert "crates/x/src/a_tests.rs:2: test-name/rule: no rule level" in out
    assert "old_tests.rs" not in out  # the unchanged ac2_old is outside the diff
    assert out.rstrip().endswith("test names: 1 changed tests checked, 2 problems")


def test_grammar_named_test_passes(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _commit(repo, "crates/x/src/a_tests.rs", "mod when_x {\n    #[test]\n    fn sends() {}\n}\n")
    assert behaviours.main(["lint", "--base", "HEAD~1"]) == 0
    assert "test names: 1 changed tests checked, 0 problems" in capsys.readouterr().out


def test_github_format_emits_error_annotations(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _commit(repo, "crates/x/src/a_tests.rs", "mod when_x {\n    #[test]\n    fn should_send() {}\n}\n")
    assert behaviours.main(["lint", "--base", "HEAD~1", "--format", "github"]) == 1
    out = capsys.readouterr().out
    assert '::error file=crates/x/src/a_tests.rs,line=3,title=test-name/should::state the outcome, not "should"' in out


def test_go_and_ts_ids_next_to_punctuation_are_flagged_and_python_is_not_linted(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / "p").mkdir()
    (repo / "p/a_test.go").write_text(
        'package p\n\nfunc TestA(t *testing.T) {\n\tt.Run("when x", func(t *testing.T) {\n'
        '\t\tt.Run("(AC2) sends", func(t *testing.T) {})\n\t})\n}\n'
    )
    (repo / "web").mkdir()
    (repo / "web/a.test.ts").write_text("describe('when x', () => {\n  it('O7+O8: returns 402', () => {})\n})\n")
    _commit(repo, "tests_test.py", "def test_ac3_without_rule() -> None: ...\n")
    assert behaviours.main(["lint", "--base", "HEAD~1"]) == 1
    out = capsys.readouterr().out
    assert 'p/a_test.go:5: test-name/id: test name carries the id "AC2"' in out
    assert 'web/a.test.ts:2: test-name/id: test name carries the id "O7"' in out
    assert "tests_test.py" not in out
    assert out.rstrip().endswith("test names: 2 changed tests checked, 2 problems")


def test_empty_diff_reports_no_changes(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert behaviours.main(["lint", "--base", "HEAD"]) == 0
    assert capsys.readouterr().out == "test names: no changes\n"


def test_list_json_gives_test_paths(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _commit(repo, "crates/x/src/a_tests.rs", "mod when_x {\n    #[test]\n    fn sends() {}\n}\n")
    assert behaviours.main(["list", "crates/x/src/a_tests.rs", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert [r["test_path"] for r in rows] == [behaviours.SEP.join(["x::a_tests", "when_x", "sends"])]
