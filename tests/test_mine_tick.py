"""arbiter evolve tick: mined findings to reviewed, signed fix PRs, on the fake harness with git and gh stood in.

Fixture repos are plain `git init` dirs: `app` (the mined project) and `briefs` (a second root). git runs for real
except fetch, push and the signing step; gh never runs."""

import hashlib
import json
import re
import subprocess
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from arbiter import HOME, ArbiterExit, evolve, harness, mine, tick

REAL_RUN = evolve._run
NO_SIGN = ["-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
SETTINGS = ".claude/settings.json"
DENY = '{"deny": ["Bash(git merge*)"]}\n'
FIX = {"edits": [{"path": SETTINGS, "op": "replace", "find": "Bash(git merge*)", "text": "Bash(git merge *)"}]}
CLEAR = {"clear": True, "findings": []}


def _repo(d: Path, files: dict[str, str], remote: str | None) -> Path:
    """A repo with one commit on master, origin/master at it, and `remote` as origin's URL."""
    d.mkdir(parents=True, exist_ok=True)
    for rel, text in files.items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(text)
    for cmd in (
        ["init", "-q", "-b", "master"],
        ["config", "user.email", "t@example.com"],
        ["config", "user.name", "t"],
        ["add", "-A"],
        [*NO_SIGN, "commit", "-q", "-m", "init"],
        ["update-ref", "refs/remotes/origin/master", "HEAD"],
        *([["remote", "add", "origin", remote]] if remote else []),
    ):
        subprocess.run(["git", "-C", str(d), *cmd], check=True, capture_output=True)
    return d


@dataclass
class Gh:
    """Stands in for evolve._run and mine._run: git runs for real but for fetch, push and signing, gh is canned.
    The first command whose first three words are in `fail` raises, once, the way a failing command does."""

    sign: bool = True
    hook_rejects: int = 0  # commits a pre-commit hook rejects, first ones first
    fail: tuple[str, ...] = ()
    open_prs: tuple[str, ...] = ()
    closed_prs: tuple[str, ...] = ()  # branches whose only PR is closed
    cmds: list[list[str]] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)

    def __call__(self, cmd: list[str], cwd: Path = HOME) -> str:
        self.cmds.append(cmd)
        if (key := " ".join(cmd[:3])) in self.fail:
            i = self.fail.index(key)
            self.fail = self.fail[:i] + self.fail[i + 1 :]
            raise ArbiterExit(2, f"arbiter: {key}: failed")
        match cmd:
            case ["git", "fetch" | "push", *_]:
                return ""
            case ["git", "commit", *rest]:
                if not self.sign:
                    out = "error: gpg failed to sign the data\nfatal: failed to write commit object\n"
                    raise evolve.CommandFailed("arbiter: git commit -S -q: gpg failed to sign the data", out)
                if self.hook_rejects:
                    self.hook_rejects -= 1
                    out = "".join(f"hook line {i}\n" for i in range(1, 71))
                    raise evolve.CommandFailed("arbiter: git commit -S -q: hook line 70", out)
                return REAL_RUN(["git", *NO_SIGN, "commit", *(a for a in rest if a != "-S")], cwd)
            case ["git", "log", "-1", "--format=%G?"]:
                return "G\n"
            case ["gh", "pr", "list", *rest]:
                head = rest[rest.index("--head") + 1]
                if "--jq" not in rest:
                    return str(int(head in self.open_prs))
                closed = head in self.closed_prs and rest[rest.index("--state") + 1] == "all"
                return "https://github.com/acme/x/pull/0\n" if closed else ""
            case ["gh", "issue", "list", *_]:
                return "0"
            case ["gh", "pr", "create", *_]:
                return "https://github.com/acme/x/pull/1\n"
            case ["gh", "issue", "create", *_]:
                self.issues.append(Path(cmd[cmd.index("--body-file") + 1]).read_text())
                return "https://github.com/acme/app/issues/2\n"
        return REAL_RUN(cmd, cwd)

    def made(self, *prefix: str) -> list[list[str]]:
        return [c for c in self.cmds if c[: len(prefix)] == list(prefix)]


def _cluster(
    fp: str, fix_type: str = "policy", *, calls: int = 10, target: str | None = SETTINGS, **kw: object
) -> dict[str, Any]:
    return {
        "fingerprint": fp,
        "class": "policy-block",
        "signature": "git merge-base",
        "error_key": "Blocked: read-only agent: merge",
        "calls": calls,
        "sessions": ["s1", "s2", "s3"],
        "agents": 1,
        "first_seen": "2026-12-01T00:00:00+00:00",
        "last_seen": "2026-12-20T00:00:00+00:00",
        "rate_per_1k": 1.0,
        "examples": [{"command": "git merge-base a b", "tail": "Blocked"}],
        "fixes": {},
        "error_line": kw.pop("error_line", "Blocked: read-only agent: merge"),
        "agent_types": kw.pop("agent_types", []),
        "brief_lines": kw.pop("brief_lines", {}),
        "context": "",
        "decision": {"fix_type": fix_type, "title": f"fix {fp}", "action": "relax it", "target": target} | kw,
    }


@dataclass
class Env:
    tmp: Path
    app: Path
    fake: Path
    gh: Gh
    mp: pytest.MonkeyPatch
    clusters: list[dict[str, Any]] = field(default_factory=list)
    mined: int = 0
    prompts: list[tuple[str, str, str]] = field(default_factory=list)  # (role, prompt, tools) of each model call

    def reply(self, role: str, reply: object) -> None:
        (self.fake / f"{role}.json").write_text(reply if isinstance(reply, str) else json.dumps(reply))

    def tick(self, *args: str) -> int:
        return evolve.main(["tick", "--project", str(self.app), *args])

    def state(self) -> dict[str, Any]:
        return json.loads((self.tmp / "out" / "app" / "tick.json").read_text())

    def states(self) -> dict[str, str]:
        return {fp: tick._label(r) for fp, r in self.state()["findings"].items()}

    def report(self) -> str:
        return (self.tmp / "out" / "app" / "run" / "report.md").read_text()


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Env:
    app = _repo(tmp_path / "app", {SETTINGS: DENY, "README.md": "app\n"}, "https://github.com/acme/app.git")
    fake = tmp_path / "fake"
    fake.mkdir()
    e = Env(tmp_path, app, fake, Gh(), monkeypatch)
    for k, v in {
        "ARBITER_HARNESS": "fake",
        "ARBITER_FAKE_DIR": str(fake),
        "ARBITER_DECIDE_MAX_USD": "5",
        "ARBITER_MINE_FIX_MAX_USD": "1",
    }.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(mine, "OUT", tmp_path / "out")
    monkeypatch.setattr(tick, "WORKTREES", tmp_path / "wt")
    monkeypatch.setattr(harness, "CALLS", Counter())
    real_call = harness.call

    def call(
        role: str, prompt: str, *, tools: harness.Tools | str = harness.Tools.NONE, cwd: Path, timeout: int = 600
    ) -> str:
        e.prompts.append((role, prompt, str(tools)))
        return real_call(role, prompt, tools=tools, cwd=cwd, timeout=timeout)

    monkeypatch.setattr(harness, "call", call)
    monkeypatch.setattr(evolve, "_run", e.gh)
    monkeypatch.setattr(mine, "_run", e.gh)

    def collect(a: object) -> tuple[Path, dict[str, Any], list[dict[str, Any]]]:
        e.mined += 1
        out = tmp_path / "out" / "app" / "run"
        out.mkdir(parents=True, exist_ok=True)
        (out / "report.md").write_text("# mined\n")
        return out, {"project": str(app), "clusters": e.clusters}, []

    monkeypatch.setattr(mine, "collect", collect)
    e.reply("mine-fix", FIX)
    e.reply("mine-review", CLEAR)
    return e


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def _commit(repo: Path) -> None:
    """Commit the working tree and move origin/master to it, as if it had landed."""
    _git(repo, "add", "-A")
    _git(repo, *NO_SIGN, "commit", "-q", "-m", "more")
    _git(repo, "update-ref", "refs/remotes/origin/master", "HEAD")


def _fence(body: str) -> list[str]:
    """The lines of the body's last fenced block."""
    return body.split("````")[-2].strip("\n").splitlines()


class TestWhenADecidedPolicyFindingTargetsAFileUnderARoot:
    def test_opens_one_signed_pr_on_mine_fingerprint(self, env: Env) -> None:
        env.clusters = [
            _cluster("aaaaaaaaaa", calls=30, target=f"app/{SETTINGS}"),
            _cluster("bbbbbbbbbb", calls=20),
            _cluster("cccccccccc", calls=12),
        ]
        assert env.tick() == 0
        [pr] = env.gh.made("gh", "pr", "create")
        assert pr[pr.index("--head") + 1] == "mine/aaaaaaaaaa"
        assert pr[pr.index("-R") + 1] == "acme/app"
        assert pr[pr.index("--title") + 1] == "fix(agents): fix aaaaaaaaaa"
        body = pr[pr.index("--body") + 1]
        assert "bbbbbbbbbb" in body and "cccccccccc" in body and "no repo check" in body
        assert len(env.gh.made("git", "commit", "-S")) == 1 and env.gh.made("git", "push")
        assert set(env.states().values()) == {"pr_open"}
        assert _git(env.app, "diff", "--name-only", "master", "mine/aaaaaaaaaa").split() == [SETTINGS]
        assert (env.app / SETTINGS).read_text() == DENY and not _git(env.app, "status", "--porcelain")
        assert not any(c[:3] in (["gh", "pr", "merge"], ["gh", "pr", "close"]) for c in env.gh.cmds)
        assert not (env.tmp / "wt" / "app" / "aaaaaaaaaa").exists()


class TestGivenNoTickConfig:
    def test_searches_only_the_project(self, env: Env) -> None:
        line = "Blocked: read-only agent: merge is not allowed here"
        (env.app / "hooks").mkdir()
        (env.app / "hooks" / "guard.sh").write_text(f'echo "{line}"\n')
        _commit(env.app)
        _repo(env.tmp / "briefs", {"hooks/guard.sh": f'echo "{line}"\n'}, "https://github.com/acme/briefs.git")
        env.clusters = [_cluster("aaaaaaaaaa", target=None, error_line=line)]
        fix = {"edits": [{"path": "hooks/guard.sh", "op": "replace", "find": "is not allowed", "text": "is denied"}]}
        env.reply("mine-fix", fix)
        assert env.tick() == 0
        assert env.state()["findings"]["aaaaaaaaaa"]["targets"] == ["hooks/guard.sh"]
        [pr] = env.gh.made("gh", "pr", "create")
        assert pr[pr.index("-R") + 1] == "acme/app"


class TestWhenTheRootsCheckFails:
    @staticmethod
    def _issue(env: Env, lines: int) -> str:
        env.clusters = [_cluster("aaaaaaaaaa")]
        assert env.tick("--check", f"app=seq 1 {lines}; exit 1") == 0
        assert env.states() == {"aaaaaaaaaa": "issue: check"}
        [body] = env.gh.issues
        return body

    def test_files_an_issue_with_the_diff_and_opens_no_pr(self, env: Env) -> None:
        body = self._issue(env, 60)
        assert '+{"deny": ["Bash(git merge *)"]}' in body
        assert _fence(body) == [str(i) for i in range(1, 61)]
        assert not env.gh.made("gh", "pr", "create") and not env.gh.made("git", "push")

    def test_keeps_only_the_last_60_check_lines(self, env: Env) -> None:
        assert _fence(self._issue(env, 61)) == [str(i) for i in range(2, 62)]


class TestWhenSigningFails:
    def test_stops_before_push_and_leaves_no_unsigned_commit(self, env: Env) -> None:
        env.gh.sign = False
        env.clusters = [_cluster("aaaaaaaaaa", calls=30), _cluster("dddddddddd", calls=5, target="README.md")]
        with pytest.raises(ArbiterExit) as e:
            env.tick()
        assert e.value.code == 3 and "stopped: signing failed for mine/aaaaaaaaaa" in e.value.message
        assert env.states() == {"aaaaaaaaaa": "stopped: signing failed for mine/aaaaaaaaaa"}
        assert not env.gh.made("git", "push") and not env.gh.made("gh", "pr", "create")
        assert not _git(env.app, "branch", "--list", "mine/*").strip()
        assert not (env.tmp / "wt" / "app" / "aaaaaaaaaa").exists()
        assert "dddddddddd | policy | 5 | not reached" in env.report()


class TestWhenACommitHookRejectsTheFix:
    def test_files_issue_check_and_continues(self, env: Env) -> None:
        env.gh.hook_rejects = 1
        (env.app / "f2.txt").write_text("rule\n")
        _commit(env.app)
        env.clusters = [
            _cluster("aaaaaaaaaa", calls=30),
            _cluster("dddddddddd", calls=5, target="f2.txt"),
        ]
        env.reply("mine-fix.1", FIX)
        env.reply("mine-fix.2", {"edits": [{"path": "f2.txt", "op": "add", "find": "rule", "text": "more"}]})
        assert env.tick() == 0
        assert env.states() == {"aaaaaaaaaa": "issue: check", "dddddddddd": "pr_open"}
        assert _fence(env.gh.issues[0]) == [f"hook line {i}" for i in range(11, 71)]
        assert not _git(env.app, "branch", "--list", "mine/aaaaaaaaaa").strip()
        assert not (env.tmp / "wt" / "app" / "aaaaaaaaaa").exists()


class TestGivenAnEnvironmentFinding:
    def test_files_the_mine_issue_and_installs_nothing(self, env: Env) -> None:
        env.clusters = [_cluster("eeeeeeeeee", "environment", target=None)]
        assert env.tick() == 0
        assert env.states() == {"eeeeeeeeee": "issue: environment"}
        [body] = env.gh.issues
        assert "<!-- mine:eeeeeeeeee -->" in body
        [create] = env.gh.made("gh", "issue", "create")
        assert create[create.index("--title") + 1] == "mine: fix eeeeeeeeee"
        assert not env.gh.made("git", "worktree") and not harness.CALLS


class TestWhenTheNextFixAndReviewCapsWouldPassMaxUsd:
    @staticmethod
    def _findings(env: Env, n: int) -> None:
        for i in range(1, n + 1):
            (env.app / f"f{i}.txt").write_text(f"rule {i}\n")
        env.clusters = [_cluster(f"{i}" * 10, calls=100 - i, target=f"f{i}.txt") for i in range(1, n + 1)]
        env.reply("mine-fix", {"refuse": "not needed"})

    def test_lists_it_and_every_later_finding_as_capped(self, env: Env) -> None:
        env.mp.setenv("ARBITER_DECIDE_MAX_USD", "3.20")
        self._findings(env, 5)
        assert env.tick("--max-usd", "10") == 0
        got = env.states()
        assert [got[f"{i}" * 10].split(":")[0] for i in range(1, 6)] == ["refused"] * 3 + ["capped"] * 2
        assert harness.CALLS["mine-fix"] == 3
        assert "reserved $9.20 of $10" in env.report()

    def test_makes_the_call_when_the_total_lands_exactly_on_the_cap(self, env: Env) -> None:
        env.mp.setenv("ARBITER_DECIDE_MAX_USD", "2.00")
        self._findings(env, 4)
        assert env.tick("--max-usd", "10") == 0
        assert harness.CALLS["mine-fix"] == 4
        assert env.state()["reserved_usd"] == 10.0

    def test_skips_the_call_one_cent_past_the_cap(self, env: Env) -> None:
        env.mp.setenv("ARBITER_DECIDE_MAX_USD", "2.01")
        self._findings(env, 4)
        assert env.tick("--max-usd", "10") == 0
        assert env.states()["4444444444"].startswith("capped")
        assert harness.CALLS["mine-fix"] == 3

    def test_reserves_fix_and_review_together_so_no_fix_is_paid_for_and_thrown_away(self, env: Env) -> None:
        env.mp.setenv("ARBITER_DECIDE_MAX_USD", "2.50")
        self._findings(env, 4)
        assert env.tick("--max-usd", "10") == 0
        # $8.50 reserved: a $1 fix alone would fit, but its review would not
        assert env.states()["4444444444"].startswith("capped")
        assert harness.CALLS["mine-fix"] == 3

    def test_still_files_the_issue_of_a_later_environment_finding(self, env: Env) -> None:
        env.mp.setenv("ARBITER_DECIDE_MAX_USD", "3.20")
        self._findings(env, 4)
        env.clusters.append(_cluster("eeeeeeeeee", "environment", calls=1, target=None))
        assert env.tick("--max-usd", "10") == 0
        assert env.states()["4444444444"].startswith("capped")
        assert env.states()["eeeeeeeeee"] == "issue: environment"
        assert any("<!-- mine:eeeeeeeeee -->" in b for b in env.gh.issues)


class TestGivenAnOpenPrForTheFingerprint:
    def test_skips_it_without_a_model_call(self, env: Env) -> None:
        env.gh.open_prs = ("mine/aaaaaaaaaa",)
        env.clusters = [_cluster("aaaaaaaaaa")]
        assert env.tick() == 0
        assert env.states() == {"aaaaaaaaaa": "skipped: PR open"}
        assert not harness.CALLS and not env.gh.made("gh", "pr", "create")


class TestWhenAnEditNamesAPathOutsideTheLocatedTargets:
    def test_files_issue_guard_and_opens_no_pr(self, env: Env) -> None:
        env.clusters = [_cluster("aaaaaaaaaa")]
        env.reply("mine-fix", {"edits": [{"path": "README.md", "op": "add", "find": "app", "text": "x"}]})
        assert env.tick() == 0
        assert env.states() == {"aaaaaaaaaa": "issue: guard"}
        assert not env.gh.made("gh", "pr", "create") and not env.gh.made("git", "commit")


class TestWhenTheFixWriterRefuses:
    def test_files_an_issue_with_the_reason_and_opens_no_pr(self, env: Env) -> None:
        env.clusters = [_cluster("aaaaaaaaaa")]
        env.reply("mine-fix", {"refuse": "widens a safety rule"})
        assert env.tick() == 0
        assert env.states() == {"aaaaaaaaaa": "refused: widens a safety rule"}
        [body] = env.gh.issues
        assert "widens a safety rule" in body
        assert not env.gh.made("gh", "pr", "create")
        assert not _git(env.app, "branch", "--list", "mine/*").strip()


def _two_roots(env: Env, remote: str) -> Path:
    briefs = _repo(env.tmp / "briefs", {"agents/x.md": "# x\n"}, remote)
    (env.app / ".arbiter").mkdir()
    (env.app / ".arbiter" / "tick.toml").write_text('[[roots]]\npath = "."\n[[roots]]\npath = "../briefs"\n')
    env.clusters = [_cluster("aaaaaaaaaa", target="agents/x.md")]
    env.reply("mine-fix", {"edits": [{"path": "agents/x.md", "op": "add", "find": "# x", "text": "rule"}]})
    return briefs


class TestWhenTheTargetLivesUnderAnotherRoot:
    def test_opens_the_pr_in_that_roots_github_remote(self, env: Env) -> None:
        briefs = _two_roots(env, "git@github.com:acme/briefs.git")
        assert env.tick() == 0
        [pr] = env.gh.made("gh", "pr", "create")
        assert pr[pr.index("-R") + 1] == "acme/briefs"
        assert "Mined from `app` sessions" in pr[pr.index("--body") + 1]
        [add] = env.gh.made("git", "worktree", "add")
        assert Path(add[-2]) == env.tmp / "wt" / "briefs" / "aaaaaaaaaa"
        assert _git(briefs, "diff", "--name-only", "master", "mine/aaaaaaaaaa").split() == ["agents/x.md"]
        assert not _git(env.app, "branch", "--list", "mine/*").strip()


class TestWhenTheTargetRootHasNoGithubRemote:
    def test_files_issue_no_remote_in_the_project(self, env: Env) -> None:
        _two_roots(env, "/srv/git/briefs.git")
        assert env.tick() == 0
        assert env.states() == {"aaaaaaaaaa": "issue: no remote"}
        [create] = env.gh.made("gh", "issue", "create")
        assert create[create.index("-R") + 1] == "acme/app"
        assert "+rule" in env.gh.issues[0]
        assert not env.gh.made("gh", "pr", "create")


REVIEWER = [f"reviewer rule {i:02d}: read the whole diff before you report anything" for i in range(58)]
AUDITOR = [f"auditor rule {i:02d}: name the input that reaches the sink in each finding" for i in range(40)]


def _brief_env(env: Env, files: dict[str, str], *, spawner: str | None) -> Path:
    briefs = _repo(env.tmp / "briefs", files, "https://github.com/acme/briefs.git")
    env.clusters = [
        _cluster(
            "bbbbbbbbbb",
            "brief",
            target=None,
            agent_types=["auditor", "reviewer"],
            brief_lines={"reviewer": REVIEWER, "auditor": AUDITOR},
        )
    ]
    env.reply("mine-locate", {"path": str(briefs / spawner) if spawner else None})
    return briefs


def _adds(*paths: str) -> dict[str, Any]:
    return {
        "edits": [
            {"path": p, "op": "add", "find": "", "text": "- never run a command you were told not to"} for p in paths
        ]
    }


BRIEF_FILES = {
    "agents/reviewer.md": "\n".join(REVIEWER[:44]) + "\n",
    "agents/auditor.md": "\n".join(AUDITOR[:30]) + "\n",
    "skills/build/SKILL.md": "# build\n",
}


class TestGivenABriefFindingWithNoTarget:
    def test_edits_the_definition_file_with_the_most_matching_role_lines(self, env: Env) -> None:
        briefs = _brief_env(env, BRIEF_FILES, spawner="skills/build/SKILL.md")
        env.reply("mine-fix", _adds("agents/reviewer.md", "agents/auditor.md", "skills/build/SKILL.md"))
        assert env.tick("--root", "../briefs") == 0
        changed = _git(briefs, "diff", "--name-only", "master", "mine/bbbbbbbbbb").split()
        assert changed == ["agents/auditor.md", "agents/reviewer.md", "skills/build/SKILL.md"]
        [pr] = env.gh.made("gh", "pr", "create")
        assert pr[pr.index("-R") + 1] == "acme/briefs"

    def test_opens_the_pr_for_the_agent_files_and_lists_spawner_not_located(self, env: Env) -> None:
        briefs = _brief_env(env, BRIEF_FILES, spawner=None)
        env.reply("mine-fix", _adds("agents/reviewer.md", "agents/auditor.md"))
        assert env.tick("--root", "../briefs") == 0
        assert _git(briefs, "diff", "--name-only", "master", "mine/bbbbbbbbbb").split() == [
            "agents/auditor.md",
            "agents/reviewer.md",
        ]
        [pr] = env.gh.made("gh", "pr", "create")
        assert "spawner not located" in pr[pr.index("--body") + 1]
        assert env.state()["spawner_not_located"] == 1

    def test_lists_targets_in_another_repository_in_the_pr_body(self, env: Env) -> None:
        _brief_env(env, BRIEF_FILES, spawner=None)
        tools = _repo(env.tmp / "tools", {"skills/run/SKILL.md": "# run\n"}, "https://github.com/acme/tools.git")
        env.reply("mine-locate", {"path": str(tools / "skills/run/SKILL.md")})
        env.reply("mine-fix", _adds("agents/reviewer.md", "agents/auditor.md"))
        assert env.tick("--root", "../briefs", "--root", "../tools") == 0
        [pr] = env.gh.made("gh", "pr", "create")
        assert pr[pr.index("-R") + 1] == "acme/briefs"
        assert f"- `{tools / 'skills/run/SKILL.md'}`" in pr[pr.index("--body") + 1]

    def test_files_issue_no_target_located_when_no_file_matches(self, env: Env) -> None:
        _brief_env(env, {"agents/reviewer.md": "\n".join(REVIEWER[:28]) + "\n"}, spawner=None)
        assert env.tick("--root", "../briefs") == 0
        assert env.states() == {"bbbbbbbbbb": "issue: no target located"}
        assert harness.CALLS["mine-fix"] == 0 and not env.gh.made("gh", "pr", "create")

    @staticmethod
    def _definition(tmp: Path, files: dict[str, str], lines: list[str]) -> Path | None:
        repo = _repo(tmp / "briefs", files, None)
        got = tick.definition(lines, [tick.Root(repo)])
        return got.relative_to(repo) if got else None

    def test_takes_a_file_holding_exactly_half_the_role_lines(self, tmp_path: Path) -> None:
        got = self._definition(tmp_path, {"agents/reviewer.md": "\n".join(REVIEWER[:29])}, REVIEWER)
        assert got == Path("agents/reviewer.md")

    def test_takes_no_file_one_line_under_half(self, tmp_path: Path) -> None:
        assert self._definition(tmp_path, {"agents/reviewer.md": "\n".join(REVIEWER[:28])}, REVIEWER) is None

    def test_counts_a_40_character_role_line(self, tmp_path: Path) -> None:
        line = "x" * 36 + " end"
        assert len(line) == mine.ROLE_LINE_MIN
        assert self._definition(tmp_path, {"a.md": f"{line}\n"}, [line]) == Path("a.md")

    def test_ignores_a_39_character_role_line(self, tmp_path: Path) -> None:
        keep, short = "k" * 36 + " end", "s" * 35 + " end"
        init = {"type": "session_init", "agent": "reviewer", "systemPrompt": [f"⁂ Role\n{keep}\n{short}\n⁂ Context\nc"]}
        call = {"type": "toolCall", "id": "t1", "name": "bash", "arguments": {"command": "ls"}}
        result = {"role": "toolResult", "toolCallId": "t1", "toolName": "bash", "content": [{"type": "text"}]}
        at = "2026-12-20T00:00:00+00:00"
        lines = [
            init,
            {"type": "message", "timestamp": at, "message": {"role": "assistant", "content": [call]}},
            {"type": "message", "timestamp": at, "message": result},
        ]
        (tmp_path / "s1").mkdir()
        (tmp_path / "s1.jsonl").write_text("")
        (tmp_path / "s1" / "Rev.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
        [c] = mine.load_calls(tmp_path, mine._ts("2026-12-01T00:00:00+00:00"))
        assert (c.agent_type, c.role, c.context) == ("reviewer", (keep,), "c")

    def test_takes_no_file_on_a_tie(self, tmp_path: Path) -> None:
        held = "\n".join(REVIEWER[:44])
        files = {"agents/reviewer.md": held, "old/reviewer.md": held}
        assert self._definition(tmp_path, files, REVIEWER) is None


# sha1 of the downstream repo, tool and workspace names D0 keeps out of arbiter, so this file does not spell them
DOWNSTREAM = frozenset(
    {
        "201bd9db24d5342ca938e5ae6438889943f04521",
        "8eb28f38d114804da1d79819da7865a16a19c131",
        "01c31795f9d4615f82e25084c979d63586701ec0",
        "52b7362eed5e398bad39dafb5ad68515e6547a3a",
        "102bfe156a778afa741230b7760bc2779c0d463e",
    }
)


class TestGivenTheShippedPromptsAndConfigTemplate:
    def test_names_no_project_specific_repo(self) -> None:
        text = "\n".join(
            [
                tick.FIX_PROMPT,
                tick.FIX_TEST_NOTE,
                tick.FIX_BRIEF_NOTE,
                tick.REVIEW_PROMPT,
                tick.LOCATE_PROMPT,
                tick.CONFIG_TEMPLATE,
                mine.DECIDE_PROMPT,
                mine.READ_PROMPT,
            ]
        )
        words = {w.lower() for w in re.findall(r"[A-Za-z]+", text)}
        assert not {hashlib.sha1(w.encode()).hexdigest() for w in words} & DOWNSTREAM
        assert "/home/" not in text


class TestWhenABriefEditRewritesAnExistingLine:
    def test_files_issue_guard_and_opens_no_pr(self, env: Env) -> None:
        _brief_env(env, BRIEF_FILES, spawner=None)
        env.clusters[0]["decision"]["target"] = "agents/reviewer.md"
        env.reply(
            "mine-fix",
            {"edits": [{"path": "agents/reviewer.md", "op": "replace", "find": REVIEWER[3], "text": "be kind"}]},
        )
        assert env.tick("--root", "../briefs") == 0
        assert env.states() == {"bbbbbbbbbb": "issue: guard"}
        assert not env.gh.made("gh", "pr", "create")


UNAPPLIABLE = [
    json.dumps({"edits": [{"path": SETTINGS, "op": "replace", "find": '"', "text": "'"}]}),  # find occurs 4 times
    "I would relax the rule, but here is prose, not JSON",
]


class TestWhenMineFixOutputCannotBeApplied:
    @pytest.mark.parametrize("reply", UNAPPLIABLE)
    def test_files_issue_apply(self, env: Env, reply: str) -> None:
        env.clusters = [_cluster("aaaaaaaaaa")]
        env.reply("mine-fix", reply)
        assert env.tick() == 0
        assert env.states() == {"aaaaaaaaaa": "issue: apply"}
        assert reply[-40:] in env.gh.issues[0]

    @pytest.mark.parametrize("reply", UNAPPLIABLE)
    def test_opens_no_pr(self, env: Env, reply: str) -> None:
        env.clusters = [_cluster("aaaaaaaaaa")]
        env.reply("mine-fix", reply)
        assert env.tick() == 0
        assert not env.gh.made("git", "commit") and not env.gh.made("gh", "pr", "create")


class TestWhenTickTomlOrCheckIsInvalid:
    def test_exits_2_naming_the_file_and_key(self, env: Env) -> None:
        (env.app / ".arbiter").mkdir()
        (env.app / ".arbiter" / "tick.toml").write_text('[[roots]]\npath = "."\ncheck = 5\n')
        with pytest.raises(ArbiterExit) as e:
            env.tick()
        assert (e.value.code, e.value.message) == (2, "arbiter: .arbiter/tick.toml: roots[0].check must be a string")
        (env.app / ".arbiter" / "tick.toml").unlink()
        with pytest.raises(ArbiterExit) as e:
            env.tick("--check", "briefs")
        assert (e.value.code, e.value.message) == (2, "arbiter: --check needs ROOT=CMD")
        assert env.mined == 0


class TestWhenPushOrPrCreateFails:
    @pytest.mark.parametrize("step", ["git push --force-with-lease=mine/aaaaaaaaaa", "gh pr create"])
    def test_files_issue_push_naming_the_signed_local_branch(self, env: Env, step: str) -> None:
        env.gh.fail = (step,)
        env.clusters = [_cluster("aaaaaaaaaa")]
        assert env.tick() == 0
        assert env.states() == {"aaaaaaaaaa": "issue: push"}
        assert "`mine/aaaaaaaaaa`" in env.gh.issues[0] and f"{step}: failed" in env.gh.issues[0]
        assert _git(env.app, "branch", "--list", "mine/aaaaaaaaaa").strip()
        assert env.tick() == 0  # resumed: the issue stands, nothing is committed again
        assert len(env.gh.made("git", "commit")) == 1
        assert env.states() == {"aaaaaaaaaa": "issue: push (earlier tick)"}


class TestWhenMineReviewReturnsAFinding:
    def test_files_issue_review_and_pushes_nothing(self, env: Env) -> None:
        env.clusters = [_cluster("aaaaaaaaaa")]
        env.reply("mine-review", {"clear": False, "findings": ["drops a needed deny rule"]})
        assert env.tick() == 0
        assert env.states() == {"aaaaaaaaaa": "issue: review"}
        assert "drops a needed deny rule" in env.gh.issues[0] and "Bash(git merge *)" in env.gh.issues[0]
        assert not env.gh.made("git", "push") and not env.gh.made("gh", "pr", "create")


class TestWhenTheHarnessIsNotOmp:
    def test_exits_2_before_mining_naming_the_omp_requirement(self, env: Env) -> None:
        with pytest.raises(ArbiterExit) as e:
            env.tick("--harness", "claude")
        assert (e.value.code, e.value.message) == (
            2,
            "arbiter: evolve tick needs --harness omp (it enforces a cost cap)",
        )
        assert env.mined == 0 and not harness.CALLS


class TestWhenTheDecideCapMeetsMaxUsd:
    def test_mines_and_caps_every_finding_that_needs_a_fix_when_the_cap_equals_max_usd(self, env: Env) -> None:
        env.clusters = [_cluster("aaaaaaaaaa")]
        assert env.tick("--max-usd", "5") == 0
        assert env.mined == 1
        assert env.states() == {"aaaaaaaaaa": "capped: the fix and review pair would pass $5"}
        assert env.state()["reserved_usd"] == 5.0 and "reserved $5 of $5" in env.report()

    def test_exits_2_before_mining_when_the_cap_exceeds_max_usd(self, env: Env) -> None:
        with pytest.raises(ArbiterExit) as e:
            env.tick("--max-usd", "4.99")
        assert (e.value.code, e.value.message) == (2, "arbiter: --max-usd 4.99 is below the decide cap 5")
        assert env.mined == 0


def _emitters(env: Env, action: str) -> None:
    line = "Blocked: read-only agent: merge is not allowed here"
    for name in ("guard.sh", "old-guard.sh"):
        (env.app / "hooks").mkdir(exist_ok=True)
        (env.app / "hooks" / name).write_text(f'echo "{line}" >&2\nexit 2\n')
    _commit(env.app)
    env.clusters = [_cluster("aaaaaaaaaa", target=None, error_line=f"{line}: git merge origin/master", action=action)]
    env.reply("mine-fix", {"edits": [{"path": "hooks/guard.sh", "op": "replace", "find": "exit 2", "text": "exit 0"}]})


class TestGivenAPolicyFindingWithNoHint:
    def test_takes_the_emitting_file_the_action_names(self, env: Env) -> None:
        _emitters(env, "relax the merge rule in hooks/guard.sh")
        assert env.tick() == 0
        assert env.state()["findings"]["aaaaaaaaaa"]["targets"] == ["hooks/guard.sh"]
        assert env.states() == {"aaaaaaaaaa": "pr_open"}

    def test_files_issue_no_target_located_when_several_files_emit_and_none_is_named(self, env: Env) -> None:
        _emitters(env, "relax the merge rule")
        assert env.tick() == 0
        assert env.states() == {"aaaaaaaaaa": "issue: no target located"}
        assert "hooks/guard.sh" in env.gh.issues[0] and "hooks/old-guard.sh" in env.gh.issues[0]
        assert not harness.CALLS


SECRET = "token=s3cr3tvalue"


class TestWhenTheCheckChangesFiles:
    def test_files_issue_guard_naming_the_changed_paths(self, env: Env) -> None:
        env.clusters = [_cluster("aaaaaaaaaa")]
        assert env.tick("--check", "app=echo x > made.txt; echo y >> README.md") == 0
        assert env.states() == {"aaaaaaaaaa": "issue: guard"}
        assert "changed paths: README.md, made.txt" in env.gh.issues[0]
        assert not env.gh.made("git", "commit") and not env.gh.made("gh", "pr", "create")


class TestWhenAnEditPathIsASymlink:
    def test_files_issue_guard_and_writes_nothing_outside(self, env: Env) -> None:
        outside = env.tmp / "outside.txt"
        outside.write_text("keep\n")
        (env.app / ".claude" / "settings_test.json").symlink_to(outside)
        _commit(env.app)
        env.clusters = [_cluster("aaaaaaaaaa")]
        env.reply("mine-fix", {"edits": [{"path": ".claude/settings_test.json", "op": "add", "find": "", "text": "x"}]})
        assert env.tick() == 0
        assert env.states() == {"aaaaaaaaaa": "issue: guard"}
        assert outside.read_text() == "keep\n"
        assert not env.gh.made("gh", "pr", "create")


class TestWhenTheFixWriterRefusesWithASecret:
    def test_redacts_the_reason_and_the_action(self, env: Env) -> None:
        env.clusters = [_cluster("aaaaaaaaaa", action=f"set {SECRET}")]
        env.reply("mine-fix", {"refuse": f"would leak {SECRET}"})
        assert env.tick() == 0
        assert "s3cr3tvalue" not in env.gh.issues[0] and "s3cr3tvalue" not in json.dumps(env.state())


class TestGivenATargetHoldingASecret:
    def test_files_issue_secret_in_target_without_a_model_call(self, env: Env) -> None:
        (env.app / SETTINGS).write_text(f"{DENY}{SECRET}\n")
        _commit(env.app)
        env.clusters = [_cluster("aaaaaaaaaa")]
        assert env.tick() == 0
        assert env.states() == {"aaaaaaaaaa": "issue: secret in target"}
        assert not env.prompts and env.state()["reserved_usd"] == 5.0
        assert "s3cr3tvalue" not in env.gh.issues[0]


class TestWhenTheDiffHoldsASecret:
    def test_sends_mine_review_the_diff_redacted(self, env: Env) -> None:
        env.clusters = [_cluster("aaaaaaaaaa")]
        env.reply("mine-fix", {"edits": [{"path": SETTINGS, "op": "add", "find": DENY.strip(), "text": SECRET}]})
        assert env.tick() == 0
        [review] = [p for role, p, _ in env.prompts if role == "mine-review"]
        assert "s3cr3tvalue" not in review and "<redacted>" in review


class TestGivenAClosedPrOnTheBranch:
    def test_opens_a_new_pr(self, env: Env) -> None:
        env.gh.closed_prs = ("mine/aaaaaaaaaa",)
        env.clusters = [_cluster("aaaaaaaaaa")]
        assert env.tick() == 0
        assert len(env.gh.made("gh", "pr", "create")) == 1
        assert env.gh.made("git", "fetch", "origin", "+refs/heads/mine/aaaaaaaaaa:refs/remotes/origin/mine/aaaaaaaaaa")
        assert env.gh.made("git", "push", "--force-with-lease=mine/aaaaaaaaaa")
        assert env.state()["findings"]["aaaaaaaaaa"]["url"] == "https://github.com/acme/x/pull/1"


class TestWhenAmountsBecomeCents:
    def test_rounds_the_budget_down_and_caps_up(self) -> None:
        assert (tick.cents(2.01), tick.cents("2.01", up=True)) == (201, 201)
        assert (tick.cents(9.999), tick.cents("0.011", up=True)) == (999, 2)

    def test_rejects_a_cap_under_a_cent(self, env: Env) -> None:
        env.mp.setenv("ARBITER_MINE_FIX_MAX_USD", "0.001")
        with pytest.raises(ArbiterExit) as e:
            env.tick()
        assert (e.value.code, e.value.message) == (2, "arbiter: ARBITER_MINE_FIX_MAX_USD must be a number in [0.01, 5]")
        assert env.mined == 0


class TestWhenARootIsNotAGitWorkTree:
    def test_exits_2_before_mining(self, env: Env) -> None:
        (env.tmp / "plain").mkdir()
        with pytest.raises(ArbiterExit) as e:
            env.tick("--root", "../plain")
        assert (e.value.code, e.value.message) == (2, f"arbiter: root {env.tmp / 'plain'} is not a git work tree")
        assert env.mined == 0


class TestWhenAGitOrGhCommandFails:
    def test_records_error_files_nothing_and_keeps_going(self, env: Env) -> None:
        env.gh.fail = ("gh pr list",)
        env.clusters = [_cluster("aaaaaaaaaa", calls=30), _cluster("eeeeeeeeee", "environment", calls=5, target=None)]
        assert env.tick() == 0
        assert env.states() == {"aaaaaaaaaa": "error: arbiter: gh pr list: failed", "eeeeeeeeee": "issue: environment"}
        assert len(env.gh.issues) == 1 and "<!-- mine:eeeeeeeeee -->" in env.gh.issues[0]
        assert "| aaaaaaaaaa | policy | 30 | error: arbiter: gh pr list: failed |" in env.report()

    def test_retries_the_finding_on_the_next_tick(self, env: Env) -> None:
        env.gh.fail = ("gh issue create",)
        env.clusters = [_cluster("eeeeeeeeee", "environment", calls=30, target=None), _cluster("aaaaaaaaaa", calls=5)]
        assert env.tick() == 0
        assert env.states() == {"eeeeeeeeee": "error: arbiter: gh issue create: failed", "aaaaaaaaaa": "pr_open"}
        assert "## Tick" in env.report()
        assert env.tick() == 0
        assert env.states()["eeeeeeeeee"] == "issue: environment"
        assert len(env.gh.made("gh", "issue", "create")) == 2  # the failed one and the retry


class TestGivenANonUtf8Target:
    def test_files_issue_apply_without_a_model_call(self, env: Env) -> None:
        (env.app / SETTINGS).write_bytes(b"\xff\xfe deny\n")
        _commit(env.app)
        env.clusters = [_cluster("aaaaaaaaaa")]
        assert env.tick() == 0
        assert env.states() == {"aaaaaaaaaa": "issue: apply"}
        assert not env.prompts


class TestWhenMineReviewReturnsAFindingBeforeTheCheck:
    def test_does_not_run_the_check(self, env: Env) -> None:
        ran = env.tmp / "ran"
        env.clusters = [_cluster("aaaaaaaaaa")]
        env.reply("mine-review", {"clear": False, "findings": ["runs untrusted code"]})
        assert env.tick("--check", f"app=touch {ran}") == 0
        assert env.states() == {"aaaaaaaaaa": "issue: review"}
        assert not ran.exists()


class TestGivenABriefFindingWithASpawnerToFind:
    def test_asks_the_finder_without_tools_from_the_roots_file_lists(self, env: Env) -> None:
        _brief_env(env, BRIEF_FILES, spawner="skills/build/SKILL.md")
        env.reply("mine-fix", _adds("agents/reviewer.md", "agents/auditor.md", "skills/build/SKILL.md"))
        assert env.tick("--root", "../briefs") == 0
        [(prompt, tools)] = [(p, t) for role, p, t in env.prompts if role == "mine-locate"]
        assert tools == "" and "skills/build/SKILL.md" in prompt
        assert env.states() == {"bbbbbbbbbb": "pr_open"}

    def test_reserves_the_locate_call_with_the_fix_and_review_pair(self, env: Env) -> None:
        _brief_env(env, BRIEF_FILES, spawner="skills/build/SKILL.md")
        env.reply("mine-fix", _adds("agents/reviewer.md", "agents/auditor.md", "skills/build/SKILL.md"))
        assert env.tick("--root", "../briefs") == 0
        assert env.state()["reserved_usd"] == 8.0  # decide 5 + locate 1 + fix 1 + review 1

    def test_caps_before_the_locate_call_when_the_three_calls_would_pass_max_usd(self, env: Env) -> None:
        _brief_env(env, BRIEF_FILES, spawner="skills/build/SKILL.md")
        assert env.tick("--root", "../briefs", "--max-usd", "7.99") == 0
        assert env.states() == {"bbbbbbbbbb": "capped: the locate, fix and review calls would pass $7.99"}
        assert harness.CALLS["mine-locate"] == 0 and harness.CALLS["mine-fix"] == 0

    def test_files_issue_and_never_asks_for_the_spawner_when_no_definition_file_matches(self, env: Env) -> None:
        files = {"agents/reviewer.md": "\n".join(REVIEWER[:28]) + "\n", "skills/build/SKILL.md": "# build\n"}
        _brief_env(env, files, spawner="skills/build/SKILL.md")
        assert env.tick("--root", "../briefs") == 0
        assert env.states() == {"bbbbbbbbbb": "issue: no target located"}
        assert harness.CALLS["mine-locate"] == 0 and not env.gh.made("gh", "pr", "create")

    def test_drops_a_path_outside_the_roots(self, env: Env) -> None:
        _brief_env(env, BRIEF_FILES, spawner=None)
        outside = env.tmp / "elsewhere.md"
        outside.write_text("# x\n")
        env.reply("mine-locate", {"path": str(outside)})
        env.reply("mine-fix", _adds("agents/reviewer.md", "agents/auditor.md"))
        assert env.tick("--root", "../briefs") == 0
        assert env.states() == {"bbbbbbbbbb": "pr_open: spawner not located"}


class TestWhenMaxUsdIsNotAPositiveAmount:
    @pytest.mark.parametrize("value", ["nan", "inf", "0", "-1", "ten"])
    def test_exits_2_before_mining(self, env: Env, capsys: pytest.CaptureFixture[str], value: str) -> None:
        with pytest.raises(SystemExit) as e:
            env.tick(f"--max-usd={value}")
        assert e.value.code == 2 and "needs a positive dollar amount" in capsys.readouterr().err
        assert env.mined == 0
