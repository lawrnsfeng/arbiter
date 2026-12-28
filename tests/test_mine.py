import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from arbiter import evolve, mine

PROJECTS_CLASSIC = (
    "GraphQL: Projects (classic) is being deprecated in favor of the new Projects experience. "
    "(repository.issue.projectCards)"
)
NOT_FOUND = "error: command not found: rules-tool"
SLACKISH = "xox" + "b-" + "1234567890-abcdefghij"  # built, so no scanner flags a token in this file
_SEQ = [0]


def _session(
    d: Path, stem: str, calls: list[tuple[str, int, str]], agent: str | None = None, days_ago: float = 1
) -> None:
    """Write bash toolCall/toolResult lines as omp records them; agent=None is the main session file."""
    f = d / f"{stem}.jsonl" if agent is None else d / stem / f"{agent}.jsonl"
    f.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for cmd, code, text in calls:
        _SEQ[0] += 1
        at = (datetime.now(UTC) - timedelta(days=days_ago) + timedelta(seconds=_SEQ[0])).isoformat()
        tid = f"t{_SEQ[0]}"
        content = [{"type": "toolCall", "id": tid, "name": "bash", "arguments": {"command": cmd}}]
        lines.append(
            {
                "type": "message",
                "timestamp": at,
                "message": {"role": "assistant", "model": "claude-opus-5-5", "content": content},
            }
        )
        result = {
            "role": "toolResult",
            "toolCallId": tid,
            "toolName": "bash",
            "isError": code != 0,
            "details": {"trace": {"status": code}},
            "content": [{"type": "text", "text": text}],
        }
        lines.append({"type": "message", "timestamp": at, "message": result})
    with f.open("a") as out:
        out.writelines(json.dumps(x) + "\n" for x in lines)


def _since(days: int = 30) -> datetime:
    return datetime.now(UTC) - timedelta(days=days)


def _missing_tool_fixture(d: Path) -> None:
    for s in ("s1", "s2", "s3"):
        _session(d, s, [("rules-tool --repo x", 127, NOT_FOUND), ("~/bin/rules-tool --repo x", 0, "rules")])


def test_load_calls_reads_main_and_subagents(tmp_path: Path) -> None:
    _session(tmp_path, "s1", [("ls", 0, "a")])
    _session(tmp_path, "s1", [("git status", 2, "boom")], agent="Scout")
    _session(tmp_path, "s1", [("old", 0, "x")], days_ago=90)
    calls = mine.load_calls(tmp_path, _since())
    assert [(c.agent, c.command, c.exit) for c in calls] == [("Scout", "git status", 2), ("main", "ls", 0)]
    assert {c.session for c in calls} == {"s1"}


def test_cluster_gate_and_fix_chain(tmp_path: Path) -> None:
    for s in ("a1", "a2", "a3"):
        _session(tmp_path, s, [("gh issue view 5 --comments", 1, PROJECTS_CLASSIC)])
    [c] = mine.cluster(mine.load_calls(tmp_path, _since()), min_sessions=3, min_calls=3)
    assert (c["class"], len(c["sessions"]), c["signature"]) == ("other", 3, "gh issue")

    d = tmp_path / "chain"
    _missing_tool_fixture(d)
    _session(d, "one", [("weird-tool", 1, "error: weird failure only here")] * 3)
    for s in ("r1", "r2", "r3"):
        _session(d, s, [("make test", 1, "test result: FAILED. 3 passed; 1 failed")])
        _session(d, s, [("grep -n nomatch f.txt", 1, "\n[exit code 1]")])
    [c] = mine.cluster(mine.load_calls(d, _since()), min_sessions=3, min_calls=3)
    assert (c["class"], len(c["sessions"])) == ("not-found", 3)
    assert any("rules-tool --repo x" in f for f in c["fixes"])


def test_failure_class_order() -> None:
    assert mine.failure_class("Blocked: read-only agent: redirect") == "policy-block"
    assert mine.failure_class("ModuleNotFoundError: No module named 'PIL'") == "missing-module"
    assert mine.failure_class("ls: cannot access 'x': No such file or directory") == "missing-path"


def test_redact() -> None:
    gh_token = "ghp_" + "a" * 30
    out = mine.redact(f"token=abc123 and {gh_token}")
    assert "abc123" not in out
    assert gh_token not in out
    secret = mine.Call("s", "main", "t", "m", "cat configs/a/" + ".e" + "nv", 1, "x")
    assert mine._example(secret) is None
    assert mine._example(mine.Call("s", "main", "t", "m", "cat configs/a/x" + ".e" + "nv.example", 1, "x")) is not None


@pytest.mark.parametrize(
    ("cmd", "ok"),
    [
        ("gh issue view 1 --json title", True),
        ("git merge-base a b", True),
        ("gh api -X DELETE x", False),
        ("jq . a | sh", False),
        ("rm -rf x", False),
        ("find . -delete", False),
        ('uv run --with pymongo python3 -c "import pymongo"', True),
        ("uv run --with x python3 -c \"open('f','w')\"", False),
        ("uv run --with git+https://example.com/pkg python3 -c 'import pkg'", False),
        ("uv run --with /tmp/evil python3 -c 'import evil'", False),
        ("./scripts/deploy.sh --help", False),
        ("node --version", True),
    ],
)
def test_verifiable_allowlist(cmd: str, ok: bool) -> None:
    got = mine.verifiable(cmd)
    assert (got is not None) == ok
    if ok:
        assert got is not None
        assert got[0] == cmd.split(maxsplit=1)[0]


def _git_repo(p: Path) -> Path:
    p.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(p)], check=True)
    return p


def test_verify_runs_in_project(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path / "r")
    assert mine.verify("git rev-parse --is-inside-work-tree", repo) == "verified"
    assert mine.verify("git show nosuchref", repo).startswith("failed: exit")
    assert mine.verify("rm -rf x", repo) == "not-verifiable"


def test_run_end_to_end_fake_harness(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sessions = tmp_path / "sessions"
    _missing_tool_fixture(sessions)
    fp = mine._fingerprint("not-found", "rules-tool", mine.error_key(NOT_FOUND))
    fake = tmp_path / "fake"
    fake.mkdir()
    (fake / "mine-read.json").write_text(json.dumps({"goal": "g", "error": "e", "working_command": "git --version"}))
    recipe = {"goal": "rules", "command": "git --version", "success": "prints a version"}
    good = {"fingerprint": fp, "fix_type": "recipe", "title": "t", "action": "a", "target": None, "recipe": recipe}
    bad = {"fingerprint": fp, "fix_type": "magic", "title": "t", "action": "a", "target": None, "recipe": None}
    (fake / "decide.json").write_text(json.dumps({"findings": [bad, good]}))
    monkeypatch.setenv("ARBITER_HARNESS", "fake")
    monkeypatch.setenv("ARBITER_FAKE_DIR", str(fake))
    monkeypatch.setattr(mine, "SESSIONS", sessions)
    monkeypatch.setattr(mine, "OUT", tmp_path / "out")
    monkeypatch.setattr(mine, "session_dir", lambda _p: sessions)
    proj = _git_repo(tmp_path / "proj")

    assert evolve.main(["mine", "--project", str(proj), "--since", "3650d", "--min-calls", "3"]) == 0

    [run_dir] = (tmp_path / "out" / "proj").iterdir()
    findings = json.loads((run_dir / "findings.json").read_text())
    [c] = findings["clusters"]
    assert c["fingerprint"] == fp
    assert c["decision"]["fix_type"] == "recipe"
    assert c["summary"]["goal"] == "g"
    [card] = json.loads((tmp_path / "out" / "recipes.json").read_text())
    assert (card["fingerprint"], card["status"]) == (fp, "verified")
    rep = (run_dir / "report.md").read_text()
    assert "## Rejected model output" in rep
    assert "magic" in rep.split("## Rejected model output")[1]


def test_decide_rejects_unhashable_fingerprint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = tmp_path / "fake"
    fake.mkdir()
    (fake / "decide.json").write_text(json.dumps({"findings": [{"fingerprint": ["a"], "fix_type": "ignore"}]}))
    monkeypatch.setenv("ARBITER_HARNESS", "fake")
    monkeypatch.setenv("ARBITER_FAKE_DIR", str(fake))
    c = {"fingerprint": "a", "class": "other", "signature": "x", "error_key": "e", "calls": 3}
    decisions, rejected = mine.decide([c | {"sessions": ["s"], "last_seen": "t", "fixes": {}}], tmp_path)
    assert decisions == {}
    assert "unknown fingerprint" in rejected[0]


def test_read_failure_is_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = tmp_path / "fake"
    fake.mkdir()
    (fake / "mine-read.json").write_text("no json here")
    monkeypatch.setenv("ARBITER_HARNESS", "fake")
    monkeypatch.setenv("ARBITER_FAKE_DIR", str(fake))
    problems: list[str] = []
    c = {"fingerprint": "abc", "examples": [{"command": "x", "tail": "y"}], "fixes": {}}
    assert mine.read_cluster(c, tmp_path, problems) is None
    assert problems[0].startswith("abc read failed")


def test_ledger_revives_retired_card(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mine, "OUT", tmp_path)
    old = (datetime.now(UTC) - timedelta(days=90)).isoformat()
    recipe = {"goal": "g", "command": "git --version", "success": "s"}
    card = {"fingerprint": "fp", "project": str(tmp_path), "first_seen": old, "last_used": None, "status": "retired"}
    (tmp_path / "recipes.json").write_text(json.dumps([card | recipe]))
    c = {"fingerprint": "fp", "sessions": ["s1"], "decision": {"fix_type": "recipe", "recipe": recipe}}
    [got] = mine.update_ledger(tmp_path, [c], [])
    assert got["status"] == "verified"
    [gone] = mine.update_ledger(tmp_path, [], [])
    assert gone["status"] == "retired"


def test_compare_rates() -> None:
    old = {"clusters": [{"fingerprint": "gone", "signature": "jq", "error_key": "e", "rate_per_1k": 4.0}]}
    new = {"clusters": [{"fingerprint": "kept", "signature": "gh issue", "error_key": "e", "rate_per_1k": 1.0}]}
    rows = {r["fingerprint"]: r for r in mine.compare(old, new)}
    assert (rows["gone"]["new"], rows["gone"]["delta"]) == (0.0, -4.0)
    assert (rows["kept"]["old"], rows["kept"]["delta"]) == (0.0, 1.0)


@pytest.mark.parametrize(("open_issues", "creates"), [("1", 0), ("0", 1)])
def test_publish_dedupes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, open_issues: str, creates: int) -> None:
    seen: list[list[str]] = []
    published: list[str] = []

    def fake_run(cmd: list[str], cwd: Path = tmp_path) -> str:
        seen.append(cmd)
        if "--body-file" in cmd:
            published.append(Path(cmd[cmd.index("--body-file") + 1]).read_text())
        if cmd[0] == "git":
            return "git@github.com:acme/widget.git\n"
        return open_issues if cmd[:3] == ["gh", "issue", "list"] else "https://github.com/acme/widget/issues/9"

    monkeypatch.setattr(mine, "_run", fake_run)
    cluster = {
        "fingerprint": "abc1234567",
        "class": "not-found",
        "signature": "jq",
        "error_key": "jq: not found",
        "calls": 12,
        "sessions": ["s1", "s2", "s3"],
        "first_seen": "2026-12-01",
        "last_seen": "2026-12-20",
        "examples": [{"command": "jq .", "tail": "jq: not found " + SLACKISH}],
        "decision": {"fix_type": "environment", "title": "install jq", "action": "install", "target": None},
    }
    undecided = cluster | {"fingerprint": "zzz", "decision": {"fix_type": "undecided"}}
    mine.publish(tmp_path, [cluster, undecided], [])
    made = [c for c in seen if c[:3] == ["gh", "issue", "create"]]
    assert len(made) == creates
    assert all("-R" in c and "acme/widget" in c for c in seen if c[0] == "gh")
    if creates:
        assert made[0][made[0].index("--title") + 1] == "mine: install jq"
        assert SLACKISH not in published[0]


class TestWhenTheOldFindingsLackAgentTypesAndBriefLines:
    def test_prints_rates_without_raising(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        sessions = tmp_path / "sessions"
        _missing_tool_fixture(sessions)
        fp = mine._fingerprint("not-found", "rules-tool", mine.error_key(NOT_FOUND))
        old_cluster = {"fingerprint": fp, "signature": "rules-tool", "error_key": "e", "rate_per_1k": 900.0}
        old = tmp_path / "old.json"
        old.write_text(json.dumps({"clusters": [old_cluster]}))  # written before the briefs were recorded
        monkeypatch.setattr(mine, "OUT", tmp_path / "out")
        monkeypatch.setattr(mine, "session_dir", lambda _p: sessions)
        proj = _git_repo(tmp_path / "proj")
        argv = ["mine", "--project", str(proj), "--since", "3650d", "--min-calls", "3", "--no-llm"]

        assert evolve.main([*argv, "--compare", str(old)]) == 0

        rate = json.loads(next((tmp_path / "out" / "proj").glob("*/findings.json")).read_text())["clusters"][0]
        assert f"{fp} rules-tool: 900.0 -> {rate['rate_per_1k']} (-" in capsys.readouterr().out
        assert (rate["agent_types"], rate["brief_lines"]) == ([], {})
