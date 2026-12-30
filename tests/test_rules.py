import json
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest

from arbiter import HOME, ArbiterExit, cli, feedback, harness, rules, tools

FIX = HOME / "research" / "examples" / "findings-to-rules"
RAW_RULE, BAD, GOOD = ((FIX / n).read_text() for n in ("rule.yml", "bad.ts", "good.ts"))
RULE = re.sub(
    r"(?m)^(message: .*)$", r"\1\nnote: forEach drops the returned promises, so rejections go unhandled.", RAW_RULE
)
# bad.ts holds two forEach(async) blocks cut from cal.com PR 8087: one accepted location each
RESCHEDULE, CANCEL = ("export" + b for b in BAD.split("\nexport")[1:])
CLAIM = "forEach(async ...) starts the deletions without awaiting them, so rejections are unhandled."
FIX_TEXT = "await Promise.all(bookingRefsFiltered.map(async (bookingRef) => {...}))"
HAS_SG = (tools.BIN / "ast-grep").exists()
needs_sg = pytest.mark.skipif(not HAS_SG, reason="ast-grep not installed (arbiter tools install ast-grep)")
KEY = "acme__app"  # the fixture repo's origin


def rec(fid: str, file: str, line: int, code: str, **kw: object) -> dict[str, object]:
    """A feedback row in the I5 contract format."""
    r: dict[str, object] = {
        "v": 1, "at": "2026-12-28T00:00:00+00:00", "repo": KEY, "run": "run1", "commit": "c0", "base": "b0",
        "id": fid, "verdict": "accepted", "reason": "", "agent": "A2", "agents": ["A2"], "axis": "errors",
        "axes": ["errors"], "severity": "major", "file": file, "line": line, "end_line": line + 12, "claim": CLAIM,
        "fix": FIX_TEXT, "rule": "", "tool": False, "code": code,
    }  # fmt: skip
    return r | kw


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A reviewed repo with an origin (key KEY) and an isolated state dir."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    r = tmp_path / "app"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    git(r, "remote", "add", "origin", "git@github.com:acme/app.git")
    return r


def store(rows: list[dict[str, object]]) -> None:
    p = feedback.path(KEY)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))


def test_mine_counts_one_location_across_agents_and_axes_and_drops_tool_findings(repo: Path) -> None:
    vital = "packages/app-store/vital/lib/reschedule.ts"
    store(
        [
            rec("f1", vital, 125, RESCHEDULE),
            # the same mistake reported by another agent on another axis: still one location
            rec("f2", vital, 125, RESCHEDULE, agent="A1a", agents=["A1a"], axis="concurrency", axes=["concurrency"]),
            # another wording of the same shape (cal.com PR 8087 findings)
            rec(
                "f3",
                "packages/features/bookings/lib/handleCancelBooking.ts",
                460,
                CANCEL,
                claim="The forEach(async) callback now awaits getCalendar. If getCalendar rejects, the rejection is "
                "unhandled, and apiDeletes is filled only after the later Promise.all over it has already run.",
                fix="Replace forEach(async) with a for...of loop that awaits each step, as at lines 480-483.",
            ),
            rec("f4", "lib/typed.ts", 3, RESCHEDULE, tool=True),  # a type checker said it: already deterministic
            rec("f5", "lib/old.ts", 8, RESCHEDULE, verdict="dismissed"),
            rec("f6", "lib/page.ts", 9, "for (;;) {}", claim="Off-by-one in pagination skips the last page.", fix=""),
            # same wording, but .tsx is another ast-grep language: no shared rule
            rec("f7", "packages/trpc/server/routers/viewer/bookings.tsx", 553, RESCHEDULE),
        ]
    )
    (g,) = rules.mine(KEY)
    assert g["language"] == "TypeScript"
    assert [(loc["file"], loc["line"]) for loc in g["locations"]] == [
        (vital, 125),
        ("packages/features/bookings/lib/handleCancelBooking.ts", 460),
    ]
    assert g["locations"][0]["refs"] == [["run1", "f1"], ["run1", "f2"]]
    assert g["locations"][0]["claims"] == [CLAIM]


def test_mine_needs_two_locations(repo: Path) -> None:
    store([rec("f1", "a.ts", 1, RESCHEDULE), rec("f2", "a.ts", 1, RESCHEDULE, agent="A4", agents=["A4"])])
    assert rules.mine(KEY) == []


def _fake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reply: dict[str, str]) -> None:
    d = tmp_path / "fake"
    d.mkdir()
    (d / "rules.json").write_text(json.dumps(reply))
    monkeypatch.setenv("ARBITER_HARNESS", "fake")
    monkeypatch.setenv("ARBITER_FAKE_DIR", str(d))


ACCEPTED = [rec("f1", "lib/reschedule.ts", 125, RESCHEDULE), rec("f2", "lib/cancel.ts", 458, CANCEL)]


@needs_sg
def test_generate_keeps_a_rule_proved_on_two_accepted_locations_and_never_touches_the_repo(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (repo / "x.ts").write_text("export const x = 1;\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "init")
    store(
        [*ACCEPTED, rec("f3", "lib/other.ts", 4, "await Promise.all(xs.map(async (x) => f(x)));", verdict="dismissed")]
    )
    _fake(tmp_path, monkeypatch, {"id": "no-async-foreach", "rule": RULE, "bad": BAD, "good": GOOD})
    log: list[str] = []
    (proof,) = rules.generate(repo, 5, log.append)
    d = rules.root(KEY) / "no-async-foreach"
    assert {p.name for p in d.iterdir()} == {"rule.yml", "bad.ts", "good.ts", "proof.json"}
    assert json.loads((d / "proof.json").read_text()) == proof
    assert proof["findings"] == [["run1", "f1"], ["run1", "f2"]]
    assert (proof["bad_hits"], proof["good_hits"], proof["dismissed_hits"]) == (2, 0, 0)
    assert proof["language"] == "TypeScript" and proof["status"] == "candidate"
    assert git(repo, "status", "--porcelain") == ""
    # a second run finds every location covered and asks the model nothing
    assert rules.generate(repo, 5, log.append) == []
    assert log[-1].startswith("no new candidate group")


@needs_sg
@pytest.mark.parametrize(
    ("good", "dismissed", "why"),
    [
        (BAD, [], "good_hits 2"),  # fires on the fixed code
        (GOOD, [rec("f3", "lib/legacy.ts", 7, CANCEL, verdict="dismissed")], "dismissed_hits 1"),  # the owner said no
    ],
)
def test_generate_rejects_a_rule_that_fires_on_good_or_dismissed_code(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, good: str, dismissed: list[dict[str, object]], why: str
) -> None:
    store([*ACCEPTED, *dismissed])
    _fake(tmp_path, monkeypatch, {"id": "no-async-foreach", "rule": RULE, "bad": BAD, "good": good})
    log: list[str] = []
    assert rules.generate(repo, 5, log.append) == []
    assert why in log[0] and log[0].startswith("rejected")
    assert not rules.root(KEY).exists()


@needs_sg
def test_generate_rejects_a_rule_whose_message_gives_no_reason(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store(ACCEPTED)
    _fake(tmp_path, monkeypatch, {"id": "no-async-foreach", "rule": RAW_RULE, "bad": BAD, "good": GOOD})
    log: list[str] = []
    assert rules.generate(repo, 5, log.append) == []
    assert "rule lacks a note giving the reason" in log[0]
    assert not rules.root(KEY).exists()


@pytest.mark.parametrize(
    ("rule", "why"),
    [
        (RULE, None),
        (RAW_RULE, "rule lacks a note giving the reason"),
        (RULE.replace("`", ""), "message names no replacement in backticks"),
        (
            RULE.replace("`await Promise.all(xs.map(async ...))`", "`Bluebird.each(xs)`"),
            "message's replacement `Bluebird.each(xs)` is not in the good code",
        ),
    ],
)
def test_message_gap_wants_a_named_replacement_found_in_good_code_and_a_note(rule: str, why: str | None) -> None:
    assert rules.message_gap(rule, GOOD) == why


@needs_sg
def test_generate_rejects_a_path_like_rule_id(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store(ACCEPTED)
    _fake(tmp_path, monkeypatch, {"id": "../../evil", "rule": RULE, "bad": BAD, "good": GOOD})
    log: list[str] = []
    assert rules.generate(repo, 5, log.append) == []
    assert "bad rule id" in log[0]
    assert not (tmp_path / "state" / "evil").exists()


A_BASE = "export function a(xs: number[]) {\n  xs.forEach(async (x) => {\n    await f(x);\n  });\n}\n"
C_TS = "export function c(ys: number[]) {\n  ys.forEach(async (y) => {\n    await h(y);\n  });\n}\n"


@needs_sg
def test_scan_diff_reports_an_edited_old_match_and_a_new_one_with_base_and_head_counts(repo: Path) -> None:
    (repo / "a.ts").write_text(A_BASE)
    (repo / "c.ts").write_text(C_TS)
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD").strip()
    # the change edits the old match's body (line 3), adds a new match in b.ts and leaves c.ts alone
    (repo / "a.ts").write_text(A_BASE.replace("await f(x)", "await g(x)"))
    (repo / "b.ts").write_text("zs.forEach(async (z) => {\n  await k(z);\n});\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "head")
    head = git(repo, "rev-parse", "HEAD").strip()
    d = rules.root(KEY) / "no-async-foreach"
    d.mkdir(parents=True)
    (d / "rule.yml").write_text(RULE)
    (d / "proof.json").write_text(json.dumps({"id": "no-async-foreach", "language": "TypeScript", "findings": []}))

    (r,) = rules.scan_diff(repo, base, head, {"a.ts": {3}, "b.ts": {1, 2, 3}})
    assert (r["base_count"], r["head_count"]) == (2, 3)  # a count ratchet sees +1 and misses a.ts
    assert r["hits"] == [{"file": "a.ts", "line": 2, "end_line": 4}, {"file": "b.ts", "line": 1, "end_line": 3}]
    assert git(repo, "worktree", "list").count("\n") == 1
    md = rules.render_md([r])
    assert md[0] == "## Rule candidates"
    assert f"- `no-async-foreach` · base 2 → head 3 · `{d}/rule.yml`" in md
    assert "  - `a.ts:2`" in md and "  - `b.ts:1`" in md and not any("c.ts" in ln for ln in md)
    # a change touching no rule's language checks nothing out and shows nothing
    assert rules.scan_diff(repo, base, head, {"README.md": {1}}) == []
    assert rules.render_md([r | {"hits": []}]) == []


def test_binary_installs_ast_grep_once_and_exits_2_when_the_install_leaves_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tools, "BIN", tmp_path)
    asked: list[frozenset[str] | None] = []

    def install(log: object, *, only: frozenset[str] | None = None, create: bool = False) -> dict[str, str]:
        asked.append(only)
        if create:
            (tmp_path / "ast-grep").touch()
        return {}

    monkeypatch.setattr(tools, "prefetch", install)
    with pytest.raises(ArbiterExit) as e:
        rules.binary()
    assert e.value.code == 2 and "ast-grep is not installed" in e.value.message
    monkeypatch.setattr(tools, "prefetch", lambda log, *, only=None: install(log, only=only, create=True))
    assert rules.binary() == str(tmp_path / "ast-grep")
    assert asked == [frozenset({"ast-grep"})] * 2
    monkeypatch.setattr(tools, "prefetch", lambda *a, **k: pytest.fail("installed again"))
    assert rules.binary() == str(tmp_path / "ast-grep")


@pytest.mark.parametrize(
    ("result", "error"),
    [
        (subprocess.TimeoutExpired(["sg"], rules.SCAN_TIMEOUT), f"ast-grep timed out after {rules.SCAN_TIMEOUT}s"),
        (subprocess.CompletedProcess(["sg"], 2, "", "Error: Cannot parse rule rule.yml\n"), "Cannot parse rule"),
        (subprocess.CompletedProcess(["sg"], 3, "", ""), "ast-grep exit 3"),
    ],
)
def test_scan_turns_a_timeout_or_a_failed_run_into_value_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, result: object, error: str
) -> None:
    def run(*a: object, **k: object) -> object:
        if isinstance(result, BaseException):
            raise result
        return result

    monkeypatch.setattr(rules, "binary", lambda: "sg")
    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(ValueError, match=error):
        rules.scan(tmp_path / "rule.yml", tmp_path, ["."])


def test_scan_reads_hits_when_ast_grep_exits_1(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    hit = {"file": "./a.ts", "range": {"start": {"line": 1}, "end": {"line": 3}}}
    out = subprocess.CompletedProcess(["sg"], 1, json.dumps(hit) + "\n\n", "")
    monkeypatch.setattr(rules, "binary", lambda: "sg")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: out)
    assert rules.scan(tmp_path / "rule.yml", tmp_path, ["."]) == [hit]


def test_generate_rejects_a_group_whose_scan_times_out_and_stores_nothing(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store(ACCEPTED)
    _fake(tmp_path, monkeypatch, {"id": "no-async-foreach", "rule": RULE, "bad": BAD, "good": GOOD})
    monkeypatch.setattr(rules, "binary", lambda: "sg")

    run = subprocess.run

    def hang(cmd: list[str], **k: Any) -> "subprocess.CompletedProcess[str]":  # noqa: ANN401 - run's own kwargs
        if cmd[0] == "sg":
            raise subprocess.TimeoutExpired(cmd, rules.SCAN_TIMEOUT)
        return run(cmd, **k)  # git keeps working

    monkeypatch.setattr(subprocess, "run", hang)
    log: list[str] = []
    assert rules.generate(repo, 5, log.append) == []
    assert log == [
        "rejected lib/reschedule.ts:125, lib/cancel.ts:458: ast-grep rejects the rule: "
        f"ast-grep timed out after {rules.SCAN_TIMEOUT}s"
    ]
    assert not rules.root(KEY).exists()


TS_GROUP = rules.Group(language="TypeScript", ext=".ts", locations=[])


@pytest.mark.parametrize(
    ("reply", "why"),
    [
        (None, "the model found no shared shape"),  # no JSON in the model's answer
        ({"id": ""}, "the model found no shared shape"),
        ({"id": "x", "rule": "  ", "bad": BAD, "good": GOOD}, "reply lacks rule, bad or good"),
        ({"id": "x", "rule": RULE, "bad": BAD}, "reply lacks rule, bad or good"),
        ({"id": "x", "rule": RULE, "bad": BAD, "good": 3}, "reply lacks rule, bad or good"),
    ],
)
def test_prove_rejects_an_incomplete_reply_before_writing_anything(tmp_path: Path, reply: object, why: str) -> None:
    assert rules.prove(TS_GROUP, reply, [], [], tmp_path) == (None, why)
    assert list(tmp_path.iterdir()) == []


@needs_sg
def test_prove_rejects_a_rule_ast_grep_cannot_load(tmp_path: Path) -> None:
    reply = {"id": "x", "rule": "id: x\nlanguage: TypeScript\nrule:\n  nope: 1\n", "bad": BAD, "good": GOOD}
    proof, why = rules.prove(TS_GROUP, reply, [], [], tmp_path)
    assert proof is None and why.startswith("ast-grep rejects the rule: ")


def test_generate_logs_a_failed_model_call_and_stops_at_max(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # the same wording in Python is a second group: .py is another ast-grep language
    store([*ACCEPTED, rec("p1", "a.py", 1, "for x in xs: pass"), rec("p2", "b.py", 2, "for y in ys: pass")])
    calls: list[str] = []

    def fail(role: str, prompt: str, **k: object) -> str:
        calls.append(role)
        raise harness.HarnessError("claude exited 1")

    monkeypatch.setattr(harness, "call", fail)
    log: list[str] = []
    assert rules.generate(repo, 1, log.append) == []
    assert calls == [rules.ROLE]
    assert log == [
        "rejected lib/reschedule.ts:125, lib/cancel.ts:458: model call failed: claude exited 1",
        "1 more groups left (--max 1)",
    ]
    assert not rules.root(KEY).exists()


def _stored(rid: str, findings: list[list[str]]) -> Path:
    d = rules.root(KEY) / rid
    d.mkdir(parents=True)
    (d / "rule.yml").write_text(RULE)
    proof = {"v": 1, "id": rid, "language": "TypeScript", "created": "2026-12-28T00:00:00+00:00", "findings": findings}
    (d / "proof.json").write_text(json.dumps(proof) + "\n")
    return d


@needs_sg
def test_generate_never_overwrites_a_stored_rule_with_the_same_id(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store(ACCEPTED)
    d = _stored("no-async-foreach", [["run0", "older"]])  # covers other findings: the group is still new
    before = (d / "proof.json").read_text()
    _fake(tmp_path, monkeypatch, {"id": "no-async-foreach", "rule": RULE, "bad": BAD, "good": GOOD})
    log: list[str] = []
    assert rules.generate(repo, 5, log.append) == []
    assert log == ["rejected lib/reschedule.ts:125, lib/cancel.ts:458: rule id no-async-foreach is already stored"]
    assert (d / "proof.json").read_text() == before
    assert {p.name for p in d.iterdir()} == {"rule.yml", "proof.json"}


def test_cli_rules_list_and_show_print_stored_rules(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["rules", "list", "--repo", str(repo)]) == 0
    assert capsys.readouterr().out == ""
    d = _stored("no-async-foreach", [["run1", "f1"], ["run1", "f2"], ["run1", "f1"]])
    assert cli.main(["rules", "list", "--repo", str(repo)]) == 0
    assert capsys.readouterr().out == f"no-async-foreach  TypeScript  2 findings  2026-12-28T00:00:00+00:00  {d}\n"
    assert cli.main(["rules", "show", "no-async-foreach", "--repo", str(repo)]) == 0
    out = capsys.readouterr().out
    assert out == f"# {d}\n\n{RULE}\n{(d / 'proof.json').read_text()}"


@pytest.mark.parametrize("rid", ["missing", "../no-async-foreach"])
def test_cli_rules_show_exits_2_for_an_unknown_or_path_like_id(
    repo: Path, capsys: pytest.CaptureFixture[str], rid: str
) -> None:
    _stored("no-async-foreach", [])
    assert cli.main(["rules", "show", rid, "--repo", str(repo)]) == 2
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err == f"arbiter: no stored rule {rid} for {KEY} (arbiter rules list)\n"


@needs_sg
def test_cli_rules_mine_stores_a_proved_rule_and_says_a_human_applies_it(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    store(ACCEPTED)
    _fake(tmp_path, monkeypatch, {"id": "no-async-foreach", "rule": RULE, "bad": BAD, "good": GOOD})
    assert cli.main(["rules", "mine", "--repo", str(repo), "--max", "1"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("kept no-async-foreach (2 accepted locations, bad_hits 2, good_hits 0, dismissed_hits 0)")
    assert out[1] == "A human applies a rule: arbiter never writes one into the repo."
    assert (rules.root(KEY) / "no-async-foreach" / "proof.json").exists()
