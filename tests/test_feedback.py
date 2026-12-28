"""arbiter feedback (I5): verdicts stored per repo, near-duplicate suppression of dismissed findings, acted-on rates.
git runs for real on a one-commit fixture repo; the store lives under a tmp XDG_STATE_HOME."""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from arbiter import ArbiterExit, cli, feedback
from arbiter.model import Finding

SRC = "def total(xs):\n    s = 0\n    for x in xs:\n        s += x\n    return s / len(xs)\n"
NULL = "total() divides by len(xs) and raises ZeroDivisionError when the list of values is empty"


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    d = tmp_path / "app"
    (d / "pkg").mkdir(parents=True)
    (d / "pkg/calc.py").write_text(SRC)
    for cmd in (
        ["init", "-q", "-b", "master"],
        ["config", "user.email", "t@example.com"],
        ["config", "user.name", "t"],
        ["remote", "add", "origin", "git@github.com:acme/calc.git"],
        ["add", "-A"],
        ["-c", "commit.gpgsign=false", "commit", "-q", "-m", "init"],
    ):
        subprocess.run(["git", "-C", str(d), *cmd], check=True, capture_output=True)
    return d


def _f(id_: str, **kw: Any) -> Finding:  # noqa: ANN401
    base: dict[str, Any] = {
        "id": id_, "agent": "A1", "agents": ["A1"], "axis": "logic", "axes": ["logic"], "severity": "should-fix",
        "file": "pkg/calc.py", "line": 5, "end_line": 5, "claim": NULL, "source": "agent",
    }  # fmt: skip
    return Finding(**(base | kw))  # type: ignore[typeddict-item]


def _run(tmp_path: Path, repo: Path, name: str, findings: list[Finding]) -> Path:
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    d = tmp_path / name
    d.mkdir()
    rep = {"repo": str(repo), "base": head, "head": head, "findings": findings}
    (d / "report.json").write_text(json.dumps(rep))
    return d


def test_round_trip_stores_both_verdicts_with_code_and_tool_flag(tmp_path: Path, repo: Path) -> None:
    gate = _f("g01", source="gate", agents=["ruff"], agent="", line=2, end_line=4, rule="F841")
    run = _run(tmp_path, repo, "run1", [_f("f1"), gate])
    feedback.record(run, ["f1"], "accepted", "")
    feedback.record(run, ["g01"], "dismissed", "style only")
    recs = {r["id"]: r for r in feedback.load("acme__calc")}
    assert feedback.path("acme__calc") == tmp_path / "state/arbiter/feedback/acme__calc.jsonl"
    assert recs["f1"]["verdict"] == "accepted" and recs["f1"]["tool"] is False
    assert recs["f1"]["code"] == "    return s / len(xs)"
    assert recs["g01"] | {"at": ""} == recs["g01"] | {
        "at": "", "verdict": "dismissed", "reason": "style only", "tool": True, "rule": "F841",
        "code": "    s = 0\n    for x in xs:\n        s += x", "run": "run1", "agents": ["ruff"],
    }  # fmt: skip


def test_last_verdict_wins_per_run_and_id(tmp_path: Path, repo: Path) -> None:
    run = _run(tmp_path, repo, "run1", [_f("f1")])
    feedback.record(run, ["f1"], "dismissed", "noise")
    feedback.record(run, ["f1"], "accepted", "changed my mind")
    recs = feedback.load("acme__calc")
    assert [(r["id"], r["verdict"]) for r in recs] == [("f1", "accepted")]
    assert feedback.near_dismissed("acme__calc", _f("x")) is None


def test_when_both_carry_a_rule_the_rule_decides_not_the_axis(tmp_path: Path, repo: Path) -> None:
    run = _run(tmp_path, repo, "run1", [_f("f1", rule="B008")])
    feedback.record(run, ["f1"], "dismissed", "intended")
    assert feedback.near_dismissed("acme__calc", _f("n1", rule="B008")) is not None
    assert feedback.near_dismissed("acme__calc", _f("n2", rule="E501")) is None  # same axis, other rule
    assert feedback.near_dismissed("acme__calc", _f("n3", rule="B008", axis="style", axes=["style"])) is not None


def test_partial_line_in_store_is_skipped(tmp_path: Path, repo: Path) -> None:
    run = _run(tmp_path, repo, "run1", [_f("f1")])
    feedback.record(run, ["f1"], "dismissed", "noise")
    with feedback.path("acme__calc").open("a") as fh:
        fh.write('{"v": 1, "at": "2026')  # a writer killed mid-append
    assert [r["id"] for r in feedback.load("acme__calc")] == ["f1"]
    feedback.record(run, ["f1"], "accepted", "")  # the next verdict must not fuse with the torn line
    assert [(r["id"], r["verdict"]) for r in feedback.load("acme__calc")] == [("f1", "accepted")]


def test_load_skips_rows_that_are_not_objects_and_missing_store_is_empty(repo: Path) -> None:
    assert feedback.load("acme__calc") == []
    p = feedback.path("acme__calc")
    p.parent.mkdir(parents=True)
    row = {"run": "r", "id": "f1", "verdict": "dismissed"}
    p.write_text(f"null\n[1]\n\n{json.dumps(row)}\n")
    assert feedback.load("acme__calc") == [row]


def test_cli_accept_with_reason_then_list(tmp_path: Path, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run = _run(tmp_path, repo, "run1", [_f("f1"), _f("g1", source="gate", agents=["ruff"], agent="", line=2)])
    assert cli.main(["feedback", "accept", str(run), "f1", "--reason", "fixed in #12"]) == 0
    assert cli.main(["feedback", "dismiss", str(run), "g1", "--reason", "style"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out == [
        f"1 accepted · {feedback.path('acme__calc')}",
        f"1 dismissed · {feedback.path('acme__calc')}",
    ]
    assert feedback.load("acme__calc")[0]["reason"] == "fixed in #12"
    assert cli.main(["feedback", "list", "--repo", str(repo)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        f"run1 f1 accepted `pkg/calc.py:5` A1: {NULL} (fixed in #12)",
        f"run1 g1 dismissed `pkg/calc.py:2` -: {NULL} (style)",
    ]


def test_cli_list_and_rates_on_a_repo_without_verdicts(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["feedback", "list", "--repo", str(repo)]) == 0
    assert capsys.readouterr().out == ""
    assert cli.main(["feedback", "rates", "--repo", str(repo)]) == 0
    assert capsys.readouterr().out.split() == ["agent", "accepted", "dismissed", "acted_on"]


@pytest.mark.parametrize("argv", [[], ["purge"]])
def test_cli_missing_or_unknown_subcommand_exits_2(argv: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as e:
        cli.main(["feedback", *argv])
    assert e.value.code == 2 and "usage: arbiter feedback" in capsys.readouterr().err


def test_repo_without_origin_keys_by_name_and_root_commit(repo: Path) -> None:
    subprocess.run(["git", "-C", str(repo), "remote", "remove", "origin"], check=True)
    root = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    assert feedback.repo_key(repo) == f"app__{root[:12]}"


def test_unknown_id_exits_2_and_writes_nothing(tmp_path: Path, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run = _run(tmp_path, repo, "run1", [_f("f1")])
    with pytest.raises(ArbiterExit) as e:
        feedback.record(run, ["f1", "zz9"], "dismissed", "x")
    assert e.value.code == 2 and "zz9" in e.value.message
    assert cli.main(["feedback", "accept", str(run), "nope"]) == 2
    assert "nope" in capsys.readouterr().err
    assert not feedback.path("acme__calc").exists()


def test_dismiss_requires_a_reason(tmp_path: Path, repo: Path) -> None:
    run = _run(tmp_path, repo, "run1", [_f("f1")])
    with pytest.raises(SystemExit) as e:
        cli.main(["feedback", "dismiss", str(run), "f1"])
    assert e.value.code == 2 and not feedback.path("acme__calc").exists()


def test_near_duplicate_matches_shift_and_rewording_not_other_file_or_axis(tmp_path: Path, repo: Path) -> None:
    run = _run(tmp_path, repo, "run1", [_f("f1"), _f("f2", file="pkg/other.py", claim="unrelated thing here")])
    feedback.record(run, ["f1"], "dismissed", "callers never pass an empty list")
    feedback.record(run, ["f2"], "accepted", "")
    shifted = _f("n1", line=9, end_line=9, claim="ZeroDivisionError when total() gets an empty values list: len(xs)")
    assert (feedback.near_dismissed("acme__calc", shifted) or {}).get("id") == "f1"
    # the same distinctive flagged line anchors a reworded claim moved far down the file
    moved = _f("n2", line=300, claim=NULL + " again", quote="return s / len(xs)")
    assert (feedback.near_dismissed("acme__calc", moved) or {}).get("id") == "f1"
    # a different bug on the same flagged line, or a similar claim elsewhere in the file, is another issue
    other_bug = _f("n6", claim="float result loses precision for large integers", quote="return s / len(xs)")
    assert feedback.near_dismissed("acme__calc", other_bug) is None
    assert feedback.near_dismissed("acme__calc", _f("n7", line=400, end_line=400)) is None
    assert feedback.near_dismissed("acme__calc", _f("n8", line=400, quote="return None")) is None
    # a block a few lines away is suppressed only on the dismissed line itself
    assert feedback.near_dismissed("acme__calc", _f("n9", severity="block", line=9)) is None
    block_same = _f("n10", severity="block", line=9, quote="return s / len(xs)")
    assert (feedback.near_dismissed("acme__calc", block_same) or {}).get("id") == "f1"
    assert feedback.near_dismissed("acme__calc", _f("n3", file="pkg/util.py")) is None
    assert feedback.near_dismissed("acme__calc", _f("n4", axis="security", axes=["security"])) is None
    assert feedback.near_dismissed("acme__calc", _f("n5", claim="mutable default argument cache leaks")) is None
    # only an accepted record exists for pkg/other.py
    assert feedback.near_dismissed("acme__calc", _f("n6", file="pkg/other.py", claim="unrelated thing here")) is None


def test_suppress_never_hides_a_confirmed_finding(tmp_path: Path, repo: Path) -> None:
    run = _run(tmp_path, repo, "run1", [_f("f1")])
    feedback.record(run, ["f1"], "dismissed", "noise")
    proved = _f("p1", proof={"rung": "E4", "result": "confirmed"})
    unproved = _f("p2", proof={"rung": "E4", "result": "not_reproduced"})
    plain = _f("p3")
    got = feedback.suppress("acme__calc", [proved, unproved, plain])
    assert [(f["id"], r["reason"]) for f, r in got] == [("p2", "noise"), ("p3", "noise")]


def test_rates_count_per_agent_and_tool(tmp_path: Path, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    fs = [
        _f("a", agents=["A1", "A2"]),
        _f("b", agents=["A1"]),
        _f("c", agents=[], agent="A2"),
        _f("g", source="gate", agents=["ruff"], agent=""),
        _f("s", agents=["sast"], agent="sast"),
    ]
    run = _run(tmp_path, repo, "run1", fs)
    feedback.record(run, ["a", "g"], "accepted", "")
    feedback.record(run, ["b", "c", "s"], "dismissed", "no")
    assert feedback.rates("acme__calc") == {
        "A1": {"accepted": 1, "dismissed": 1, "acted_on": 0.5},
        "A2": {"accepted": 1, "dismissed": 1, "acted_on": 0.5},
        "tool": {"accepted": 1, "dismissed": 1, "acted_on": 0.5},
    }
    assert cli.main(["feedback", "rates", "--repo", str(repo)]) == 0
    assert capsys.readouterr().out.splitlines()[1].split() == ["A1", "1", "1", "50%"]


@pytest.mark.parametrize(
    ("url", "key"),
    [
        ("https://github.com/acme/calc.git", "acme__calc"),
        ("https://github.com/acme/calc", "acme__calc"),
        ("git@github.com:acme/calc.git", "acme__calc"),
    ],
)
def test_repo_key_from_origin(repo: Path, url: str, key: str) -> None:
    subprocess.run(["git", "-C", str(repo), "remote", "set-url", "origin", url], check=True)
    assert feedback.repo_key(repo) == key
