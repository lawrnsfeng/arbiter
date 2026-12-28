import json
import subprocess
from pathlib import Path

import pytest

from arbiter import HOME, feedback, rules, tools

FIX = HOME / "research" / "examples" / "findings-to-rules"
RULE, BAD, GOOD = ((FIX / n).read_text() for n in ("rule.yml", "bad.ts", "good.ts"))
# bad.ts holds two forEach(async) blocks cut from cal.com PR 8087: one accepted location each
RESCHEDULE, CANCEL = ("export" + b for b in BAD.split("\nexport")[1:])
CLAIM = "forEach(async ...) starts the deletions without awaiting them, so rejections are unhandled."
FIX_TEXT = "await Promise.all(bookingRefsFiltered.map(async (bookingRef) => {...}))"
HAS_SG = (tools.BIN / "ast-grep").exists()
needs_sg = pytest.mark.skipif(not HAS_SG, reason="ast-grep not installed (arbiter tools install ast-grep)")


def rec(fid: str, file: str, line: int, code: str, **kw: object) -> dict[str, object]:
    """A feedback row in the I5 contract format."""
    r: dict[str, object] = {
        "v": 1, "at": "2026-12-28T00:00:00+00:00", "repo": "app", "run": "run1", "commit": "c0", "base": "b0",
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
    """A reviewed repo with no origin (key = its dir name) and an isolated state dir."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    r = tmp_path / "app"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    return r


def store(rows: list[dict[str, object]]) -> None:
    p = feedback.path("app")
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
    (g,) = rules.mine("app")
    assert g["language"] == "TypeScript"
    assert [(loc["file"], loc["line"]) for loc in g["locations"]] == [
        (vital, 125),
        ("packages/features/bookings/lib/handleCancelBooking.ts", 460),
    ]
    assert g["locations"][0]["refs"] == [["run1", "f1"], ["run1", "f2"]]
    assert g["locations"][0]["claims"] == [CLAIM]


def test_mine_needs_two_locations(repo: Path) -> None:
    store([rec("f1", "a.ts", 1, RESCHEDULE), rec("f2", "a.ts", 1, RESCHEDULE, agent="A4", agents=["A4"])])
    assert rules.mine("app") == []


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
    d = rules.root("app") / "no-async-foreach"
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
    assert not rules.root("app").exists()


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
    d = rules.root("app") / "no-async-foreach"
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
