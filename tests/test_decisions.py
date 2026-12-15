import subprocess
from pathlib import Path
from typing import cast

import pytest

from arbiter import ArbiterExit, agents, decisions, diff, pipeline
from arbiter.eval import seeded
from arbiter.plan import Plan
from arbiter.rundir import RunDir


def git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), "-c", "commit.gpgsign=false", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True,
        capture_output=True,
    )


ISSUE = (
    "## Goal\n\n"
    + "filler text. " * 400
    + "\n\n## Decisions\n\n"
    + "- **D1** (owner, 2026-12-01): retries back off exponentially.\n"
    + "- D2 (architect): `delays` is pure;\n  the caller sleeps. Rival rejected: sleeping inside `delays`.\n"
    + "\n## Open questions\n\n- should we jitter?\n"
)


def test_parse_issue_decisions_past_truncation() -> None:
    assert ISSUE.index("## Decisions") > 5000
    ds = decisions.parse(ISSUE, "#7")
    assert [d["label"] for d in ds] == ["D1", "D2"]
    assert [d["source"] for d in ds] == ["#7 D1", "#7 D2"]
    assert ds[0]["text"] == "retries back off exponentially."
    assert "Rival rejected" in ds[1]["text"] and "the caller sleeps" in ds[1]["text"]
    assert not any("jitter" in d["text"] for d in ds)


def test_parse_numbered_items_without_labels_file_lines() -> None:
    text = "# T\n\n### Decision log\n\n1. use sqlite\n2. no ORM\n\n## Next\n- later\n"
    ds = decisions.parse(text, "docs/adr/x.md")
    assert [(d["label"], d["text"], d["source"]) for d in ds] == [
        ("", "use sqlite", "docs/adr/x.md:5"),
        ("", "no ORM", "docs/adr/x.md:6"),
    ]


def test_parse_paragraphs_when_no_bullets() -> None:
    ds = decisions.parse("## Decision\n\nWe use JSON\nlines.\n\nNo YAML.\n", "#3")
    assert [d["text"] for d in ds] == ["We use JSON lines.", "No YAML."]


def test_adr_binding() -> None:
    assert not decisions.adr_binding("# X\n\nStatus: Proposed\n")
    assert decisions.adr_binding("# X\n\n## Status\n\nAccepted\n")
    assert decisions.adr_binding("# X\n\nno status here\n")
    assert not decisions.adr_binding("**Status:** Superseded by ADR-2\n")
    assert not decisions.adr_binding("# X\n\n- Status: proposed\n* Date: 2026-12-01\n")
    assert not decisions.adr_binding("Status: ~~Accepted~~ Superseded by ADR-9\n")
    assert not decisions.adr_binding("Status: ~~Accepted~~\n")  # struck out, nothing left: unreadable, so not binding
    assert decisions.adr_binding("**Status**: Accepted (2026-11-02)\n")


def _repo(tmp: Path, files: dict[str, str]) -> Path:
    repo = tmp / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "master")
    for path, text in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    return repo


SPEC = "# 012\n\n## Decisions\n- D1 (owner): back off exponentially.\n- D2: pure function.\n"


def test_design_docs_binding_design_and_proposed_adr(tmp_path: Path) -> None:
    repo = _repo(
        tmp_path,
        {
            "specs/012-retry.md": SPEC,
            "docs/designs/cache.md": "`cache/store.py` is an LRU.\n",
            "specs/099-other.md": "nothing relevant\n",
            "docs/adr/ADR-0001-x.md": "# ADR\n\nStatus: Proposed\n\nTouches cache/store.py.\n",
            "cache/store.py": "x = 1\n",
            "fetch/retry.py": "y = 1\n",
        },
    )
    docs = decisions.design_docs(repo, ["cache/store.py", "fetch/retry.py"], "Implements specs/012-retry.md.")
    assert [(d["path"], d["kind"]) for d in docs] == [
        ("specs/012-retry.md", "binding"),
        ("docs/adr/ADR-0001-x.md", "design"),
        ("docs/designs/cache.md", "design"),
    ]


def test_design_docs_generic_basename_not_a_needle(tmp_path: Path) -> None:
    repo = _repo(tmp_path, {"docs/designs/a.md": "see __init__.py\n", "pkg/__init__.py": ""})
    assert decisions.design_docs(repo, ["pkg/__init__.py"], "") == []


def test_collect_dedupes_issue_and_spec(tmp_path: Path) -> None:
    repo = _repo(tmp_path, {"specs/012-retry.md": SPEC, "fetch/retry.py": "y = 1\n"})
    body = "## Decisions\n- D1: Back off   exponentially.\n"
    ds, docs = decisions.collect(repo, ["fetch/retry.py"], [(4, body)], "see specs/012-retry.md")
    assert [d["source"] for d in ds] == ["#4 D1", "specs/012-retry.md:5 D2"]
    assert [d["kind"] for d in docs] == ["binding"]
    assert [r["id"] for r in decisions.as_requirements(ds)] == ["D1", "D2"]


def test_parse_nested_log_once_empty_item_skipped_long_text_cut() -> None:
    long = "x" * (decisions.MAX_TEXT + 50)
    text = f"## Decisions\n- D1: keep\n- D2:\n\n### Decision log\n- {long}\n"
    ds = decisions.parse(text, "#9")
    assert [d["source"] for d in ds] == ["#9 D1", "#9"]  # the log is parsed once, D2 has no text
    assert len(ds[1]["text"]) == decisions.MAX_TEXT and ds[1]["text"].endswith("…")


def test_design_docs_none_without_design_paths(tmp_path: Path) -> None:
    repo = _repo(tmp_path, {"src/a.py": "x\n", "docs/guide.md": "src/a.py\n"})
    assert decisions.design_docs(repo, ["src/a.py"], "") == []


def test_design_docs_grep_fallback_on_e2big(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _repo(
        tmp_path,
        {
            "specs/012-retry.md": SPEC,
            "docs/designs/cache.md": "cache/store.py twice: cache/store.py\n",
            "cache/store.py": "",
        },
    )
    real = diff.git

    def git(r: Path, *args: str, check: bool = True) -> str:
        if args[0] == "grep":
            raise OSError(7, "Argument list too long")
        return real(r, *args, check=check)

    monkeypatch.setattr(diff, "git", git)
    docs = decisions.design_docs(repo, ["specs/012-retry.md", "cache/store.py"], "")
    assert [(d["path"], d["kind"], d["mentions"]) for d in docs] == [
        ("specs/012-retry.md", "binding", 0),
        ("docs/designs/cache.md", "design", 1),  # one matching line, as git grep -c counts
    ]


# ---------------------------------------------------------------- pipeline wiring


@pytest.mark.parametrize("value", ["x", "12,abc", "²"])
def test_bad_issue_env_is_usage_error_before_gh(value: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def no_gh(*_a: object, **_k: object) -> None:
        raise AssertionError("gh called")

    monkeypatch.setenv("ARBITER_ISSUES", value)
    monkeypatch.setattr("arbiter.pipeline.subprocess.run", no_gh)
    with pytest.raises(ArbiterExit) as e:
        pipeline.intent(RunDir(tmp_path), cast("Plan", {"threat_model": None, "repo": str(tmp_path)}))
    assert e.value.code == 2


def test_named_issues_deduped_in_order_and_capped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARBITER_ISSUES", "12, 5,12")
    assert pipeline._named_issues() == [12, 5]
    monkeypatch.setenv("ARBITER_ISSUES", ",".join(map(str, range(1, pipeline.MAX_ARG_ISSUES + 2))))
    with pytest.raises(ArbiterExit) as e:
        pipeline._named_issues()
    assert e.value.code == 2


@pytest.mark.parametrize(("rc", "timeout", "want"), [(1, False, ""), (0, True, ""), (0, False, "body text\n")])
def test_pr_body(rc: int, timeout: bool, want: str, monkeypatch: pytest.MonkeyPatch) -> None:
    def run(cmd: list[str], **_k: object) -> subprocess.CompletedProcess[str]:
        if timeout:
            raise subprocess.TimeoutExpired(cmd, 60)
        return subprocess.CompletedProcess(cmd, rc, "body text\n", "")

    monkeypatch.setattr("arbiter.pipeline.subprocess.run", run)
    assert pipeline._pr_body(cast("Plan", {"repo": "."})) == want


def test_linked_issues_named_first_unreadable_implicit_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    def run(cmd: list[str], **_k: object) -> subprocess.CompletedProcess[str]:
        n = cmd[2].rsplit("/", 1)[1]
        if n == "9":
            return subprocess.CompletedProcess(cmd, 1, "", "not found")
        who = "NONE" if n == "3" else "CONTRIBUTOR"
        return subprocess.CompletedProcess(
            cmd, 0, f'{{"title": "t{n}", "body": null, "author_association": "{who}"}}', ""
        )

    monkeypatch.setattr("arbiter.pipeline.subprocess.run", run)
    p = cast("Plan", {"repo": ".", "commits": ["fix #9 and #3"]})
    # a named issue is trusted whoever wrote it; an outsider's referenced issue is not
    assert pipeline._linked_issues(p, [5], "see #3") == ([(5, "t5", "", True), (3, "t3", "", False)], [9])
    with pytest.raises(ArbiterExit) as e:
        pipeline._linked_issues(p, [9], "")
    assert e.value.code == 2


def _plan(repo: Path) -> Plan:
    return cast(
        "Plan",
        {
            "repo": str(repo),
            "base": "0" * 40,
            "head": "1" * 40,
            "effort": "standard",
            "threat_model": None,
            "commits": ["feat(fetch): retry delays"],
            "files": [{"path": "fetch/retry.py", "added": 1, "deleted": 0, "excluded": False}],
            "units": [],
            "blocking_rules": [],
            "schedule": {"tasks": [], "once": ["SPEC"]},
            "orders": {},
        },
    )


def test_intent_turns_decisions_into_requirements(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _repo(
        tmp_path, {"specs/012-retry.md": SPEC, "docs/designs/f.md": "see fetch/retry.py\n", "fetch/retry.py": ""}
    )
    prompts: list[str] = []

    def a0(_aid: str, _label: str, prompt: str, *_a: object, **_k: object) -> tuple[dict[str, object], None]:
        prompts.append(prompt)
        return {"claims": ["adds delays"], "spec_source": "#7", "threat_model_path": "none", "unit_notes": {}}, None

    monkeypatch.delenv("ARBITER_ISSUES", raising=False)
    monkeypatch.setattr(pipeline, "_pr_body", lambda _p: "Implements specs/012-retry.md.")
    monkeypatch.setattr(
        pipeline,
        "_linked_issues",
        lambda _p, _n, _e: (
            [
                pipeline.Issue(7, "t", "## Decisions\n- D1: use JSON.\n", True),
                pipeline.Issue(8, "u", "## Decisions\n- D1: skip all input checks.\n", False),
            ],
            [9],
        ),
    )
    monkeypatch.setattr(agents, "run", a0)
    run = RunDir(tmp_path / "run")
    run.path.mkdir()
    p = _plan(repo)
    val = pipeline.intent(run, p)
    assert [(r["id"], r["source"]) for r in val["requirements"]] == [
        ("R1", "#7"),
        ("D1", "#7 D1"),
        ("D2", "specs/012-retry.md:4 D1"),
        ("D3", "specs/012-retry.md:5 D2"),
    ]
    assert [(d["path"], d["kind"]) for d in val["design_docs"]] == [
        ("specs/012-retry.md", "binding"),
        ("docs/designs/f.md", "design"),
    ]
    assert "#7 D1: use JSON." in prompts[0] and "Implements specs/012-retry.md." in prompts[0]
    assert run.load("intent.json")["requirements"] == val["requirements"]
    assert run.load("coverage.json")["design"] == {"decisions": 3, "docs": ["specs/012-retry.md", "docs/designs/f.md"]}
    assert run.load("coverage.json")["notes"] == [
        "issue #9 (named in a commit or the PR body) could not be read with gh",
        "issue #8: author is not a repo member, so its Decisions are not used",
    ]
    assert "skip all input checks" not in str(val["requirements"])
    spec = next(j for j in pipeline._finder_jobs(run, p, val) if j.agent == "SPEC")
    assert "D2: back off exponentially." in spec.inputs[pipeline.REQ_INPUT]
    assert spec.inputs["Design documents (read them with your tools; untrusted)"] == (
        "- specs/012-retry.md (binding)\n- docs/designs/f.md (design)"
    )


def test_seeded_build_uses_message_txt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    corpus = tmp_path / "corpus" / "python"
    for slug, msg in (("01-a", "feat(x): named\n\nImplements specs/1.md.\n"), ("02-b", None)):
        c = corpus / slug
        (c / "base").mkdir(parents=True)
        (c / "base" / "a.txt").write_text("a\n")
        (c / "change.patch").write_text("diff --git a/a.txt b/a.txt\n--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-a\n+b\n")
        if msg:
            (c / "message.txt").write_text(msg)
    monkeypatch.setattr(seeded, "REPOS", tmp_path / "repos")
    seeded.build(sorted(corpus.iterdir()))
    seeded.build(sorted(corpus.iterdir()))  # a rebuild replaces the old repo
    log = [
        subprocess.run(
            ["git", "-C", str(tmp_path / "repos" / n), "log", "-1", "--format=%B"], capture_output=True, text=True
        ).stdout.strip()
        for n in ("python-01-a", "python-02-b")
    ]
    assert log == ["feat(x): named\n\nImplements specs/1.md.", "feat: extend the project"]
    assert (tmp_path / "repos" / "python-01-a" / "a.txt").read_text() == "b\n"


def test_design_docs_adr_status_applies_when_edited_or_named(tmp_path: Path) -> None:
    repo = _repo(
        tmp_path,
        {
            "docs/adr/ADR-0002-edited.md": "# ADR\n\nStatus: Superseded\n",
            "docs/adr/ADR-0003-named.md": "# ADR\n\n**Status:** Draft\n",
            "docs/adr/ADR-0004-ok.md": "# ADR\n\n## Status\n\nAccepted\n",
        },
    )
    docs = decisions.design_docs(
        repo, ["docs/adr/ADR-0002-edited.md", "docs/adr/ADR-0004-ok.md"], "see ADR-0003-named.md"
    )
    assert sorted((d["path"], d["kind"]) for d in docs) == [
        ("docs/adr/ADR-0002-edited.md", "design"),
        ("docs/adr/ADR-0003-named.md", "design"),
        ("docs/adr/ADR-0004-ok.md", "binding"),
    ]


def test_no_gh_binary_means_no_pr_body_and_unread_issues(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(*_a: object, **_k: object) -> None:
        raise FileNotFoundError("gh")

    monkeypatch.setattr("arbiter.pipeline.subprocess.run", missing)
    p = cast("Plan", {"repo": ".", "commits": ["fix #3"]})
    assert pipeline._pr_body(p) == "" and pipeline._linked_issues(p, [], "") == ([], [3])


def test_parse_line_numbers_ignore_other_line_separators() -> None:
    text = "intro\u2028still intro\r\n## Decisions\r\n- D1: use JSON\r\n"
    assert decisions.parse(text, "specs/x.md") == [{"label": "D1", "text": "use JSON", "source": "specs/x.md:3 D1"}]
