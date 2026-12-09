import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from arbiter import harness
from arbiter.eval import aacr, common, martian


def _ref(path: str, category: str) -> dict[str, Any]:
    return {"path": path, "category": category, "from_line": 1, "to_line": 2, "note": "n"}


def _finding(file: str) -> dict[str, Any]:
    return {"file": file, "line": 1, "claim": "c", "axis": "logic"}


def test_score_counts_a_reference_once_and_skips_files_without_refs(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    def judge(f: dict[str, Any], refs: list[tuple[int, dict[str, Any]]]) -> list[int]:
        calls.append(f["file"])
        return [refs[0][0]]

    monkeypatch.setattr(aacr, "_judge", judge)
    comments = [_ref("a.py", "Code Defect"), _ref("./a.py", aacr.MAINT), _ref("b.py", aacr.MAINT)]
    s = aacr._score([_finding("a.py"), _finding("a.py"), _finding("c.py")], comments)
    assert s["matched_new"] == 1 and s["covered"] == 1 and s["refs"] == 3
    assert calls == ["a.py", "a.py"]
    assert s["by_category"] == {"Code Defect": [1, 1], aacr.MAINT: [0, 2]}


def test_score_unjudged_is_not_a_false_positive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aacr, "_judge", lambda f, refs: None)
    s = aacr._score([_finding("a.py")], [_ref("a.py", "Code Defect")])
    assert s["unjudged"] == 1 and s["matched_new"] == 0


def test_martian_pr_filter(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    golden = tmp_path / "golden"
    golden.mkdir()
    rows = [{"url": f"https://github.com/o/r/pull/{n}", "comments": []} for n in (3, 30, 4)]
    (golden / "sentry.json").write_text(json.dumps(rows))
    (golden / "SOURCE.json").write_text("{}")
    seen: list[str] = []
    monkeypatch.setattr(martian, "GOLDEN", golden)
    monkeypatch.setattr(martian, "_prepare_pr", lambda url, commit="": seen.append(url))  # unavailable: None
    monkeypatch.setattr(martian, "apply_models", lambda a: harness.Settings("fake", "m", "v"))
    monkeypatch.setattr(martian, "write_summary", lambda *a: None)
    a = argparse.Namespace(repo="sentry", offset=0, limit=None, pr=["r/pull/3"], effort="standard")
    martian.run(a)
    assert seen == ["https://github.com/o/r/pull/3"]  # not pull/30


def test_prepare_refuses_non_sha_commits_before_any_git_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aacr, "git", lambda *a: (_ for _ in ()).throw(AssertionError("git called")))
    monkeypatch.setattr(aacr, "_snapshot", lambda *a: (_ for _ in ()).throw(AssertionError("download")))
    item = {"githubPrUrl": "https://github.com/o/r/pull/1", "source_commit": "--upload-pack=touch /tmp/x"}
    assert aacr._prepare(item | {"target_commit": "a" * 40}) is None


def test_rescore_arms_and_union_dedup(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    data, results = tmp_path / "data", tmp_path / "results"
    data.mkdir()
    items = [
        {"githubPrUrl": "https://github.com/o/r/pull/1", "comments": [_ref("a.py", "Code Defect")] * 2},
        {"githubPrUrl": "https://github.com/o/r/pull/2", "comments": [_ref("b.py", "Code Defect")]},
    ]
    (data / "positive_samples.json").write_text(json.dumps(items))
    monkeypatch.setattr(aacr, "DATA", data)
    monkeypatch.setattr(aacr, "RESULTS", results)
    monkeypatch.setattr("arbiter.eval.common.RESULTS", results)
    runs = {
        "old": {"o-r-pull-1": [("a.py", 10, "x")], "o-r-pull-2": [("b.py", 1, "z")]},
        "new": {"o-r-pull-1": [("a.py", 11, "x2"), ("a.py", 50, "y")], "o-r-pull-2": []},
    }
    for ts, prs in runs.items():
        for name, fs in prs.items():
            d = results / "aacr" / ts / name
            d.mkdir(parents=True)
            main = [{"file": f, "line": n, "claim": c, "axis": "logic", "placement": "main"} for f, n, c in fs]
            (d / "report.json").write_text(json.dumps({"findings": main}))
    matches = {"x": [0], "x2": [0], "y": [1], "z": []}
    monkeypatch.setattr(aacr, "_judge", lambda f, refs: matches[f["claim"]])
    a = argparse.Namespace(runs=["old", "new"], label=["old", "new"], harness="fake")
    assert aacr.rescore(a) == 0
    out = json.loads(next((results).glob("aacr-rescore-*.json")).read_text())["arms"]
    got = {k: (v["findings"], v["matched_new"], v["precision"], v["recall"], v["f2"]) for k, v in out.items()}
    assert got == {
        "old": (2, 1, 0.5, 0.333, 0.357),
        "new": (2, 2, 1.0, 0.667, 0.714),
        "union": (4, 2, 0.5, 0.667, 0.625),
        "union_dedup": (3, 2, 0.667, 0.667, 0.667),
    }


def _repo(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "r"
    repo.mkdir()
    for args in (
        ("init", "-q"),
        ("config", "user.name", "t"),
        ("config", "user.email", "t@t"),
        ("config", "commit.gpgsign", "false"),
    ):
        subprocess.run(["git", "-C", str(repo), *args], check=True)
    (repo / "keep.py").write_text("k\n")
    (repo / "old.py").write_text("o\n")
    (repo / "gone.py").write_text("g\n")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-qm", "base"], check=True)
    sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    return repo, sha


def _fake_api(monkeypatch: pytest.MonkeyPatch, files: list[dict[str, Any]], bodies: dict[str, bytes]) -> None:
    real_run, real_git = subprocess.run, common.git
    monkeypatch.setattr(martian, "gh", lambda path, *a: json.dumps({"merge_base_commit": {"sha": "x"}, "files": files}))
    monkeypatch.setattr(martian, "git", lambda repo, *a: 0 if a[0] == "fetch" else real_git(repo, *a))

    def run(argv: list[str], **kw: Any) -> "subprocess.CompletedProcess[bytes]":  # noqa: ANN401 - mirrors subprocess.run
        if argv[0] != "gh":
            out: subprocess.CompletedProcess[bytes] = real_run(argv, **kw)
            return out
        name = argv[-1].split("/contents/", 1)[1].split("?", 1)[0]
        return subprocess.CompletedProcess(argv, 0, bodies[name], b"")

    monkeypatch.setattr(subprocess, "run", run)


def test_rebuild_applies_adds_renames_and_removals_on_the_base(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    repo, base = _repo(tmp_path)
    files = [
        {"filename": "new dir/a b.py", "status": "added"},
        {"filename": "renamed.py", "previous_filename": "old.py", "status": "renamed"},
        {"filename": "gone.py", "status": "removed"},
    ]
    _fake_api(monkeypatch, files, {"new%20dir/a%20b.py": b"A\n", "renamed.py": b"o\n"})
    got = martian._rebuild_commit(repo, "o", "r", "7", base_sha=base, commit="c" * 40)
    assert got == (repo, base)
    assert sorted(p.name for p in repo.iterdir() if p.name != ".git") == ["keep.py", "new dir", "renamed.py"]
    assert (repo / "new dir" / "a b.py").read_bytes() == b"A\n"
    diff = subprocess.run(
        ["git", "-C", str(repo), "diff", "--name-status", "-M", f"{base}...HEAD"], capture_output=True, text=True
    ).stdout
    assert sorted(diff.splitlines()) == ["A	new dir/a b.py", "D	gone.py", "R100	old.py	renamed.py"]


def test_rebuild_refuses_truncated_compare_and_paths_leaving_the_clone(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repo, base = _repo(tmp_path)
    _fake_api(monkeypatch, [{"filename": f"f{i}", "status": "added"} for i in range(300)], {})
    assert martian._rebuild_commit(repo, "o", "r", "7", base_sha=base, commit="c" * 40) is None
    (tmp_path / "outside").mkdir()
    (repo / "link").symlink_to(tmp_path / "outside")
    _fake_api(monkeypatch, [{"filename": "link/x.py", "status": "added"}], {"link/x.py": b"x"})
    assert martian._rebuild_commit(repo, "o", "r", "7", base_sha=base, commit="c" * 40) is None
    assert not (tmp_path / "outside" / "x.py").exists()


def test_prepare_refuses_a_non_sha_review_commit(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        martian, "gh", lambda *a: json.dumps({"base": {"ref": "main", "sha": "b"}, "head": {"sha": "h"}})
    )
    monkeypatch.setattr(martian, "CACHE", tmp_path)
    (tmp_path / "r").mkdir()
    monkeypatch.setattr(martian, "git", lambda *a: (_ for _ in ()).throw(AssertionError("git called")))
    assert martian._prepare_pr("https://github.com/o/r/pull/1", "--upload-pack=touch /tmp/x") is None


def test_review_key_labels_follow_thread_ids_not_answer_order(monkeypatch: pytest.MonkeyPatch) -> None:
    from arbiter.eval import reviewkey

    batch = [
        {"id": 1, "path": "a", "line": 1, "hunk": "", "comment": "c1", "replies": [], "later_change": ""},
        {"id": 2, "path": "b", "line": 2, "hunk": "", "comment": "c2", "replies": [], "later_change": ""},
    ]
    answer = '{"threads": [{"id": 2, "label": "nit"}, {"id": 1, "label": "issue"}]}'
    monkeypatch.setattr(harness, "call", lambda *a, **k: answer)
    assert [x.get("label") for x in reviewkey._label("t", batch)] == ["issue", "nit"]
