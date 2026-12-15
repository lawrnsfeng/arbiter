import subprocess
from pathlib import Path

from arbiter import decisions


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
