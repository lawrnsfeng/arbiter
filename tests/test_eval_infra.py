import argparse
import json
import os
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from arbiter import ArbiterExit, harness
from arbiter.eval import aacr, common, seeded, splits
from arbiter.eval import main as eval_main

BUG = seeded.CORPUS / "python" / "01-pagination-off-by-one"
CLEAN = seeded.CORPUS / "python" / "06-clean-rename"


def test_claude_json_output_is_parsed_and_counted(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    out = {
        "type": "result",
        "is_error": False,
        "result": '{"findings": []}',
        "usage": {"input_tokens": 120, "output_tokens": 7},
    }
    seen: list[list[str]] = []

    def run(cmd: list[str], **kw: object) -> subprocess.CompletedProcess[str]:
        seen.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, json.dumps(out), "")

    monkeypatch.setenv("ARBITER_HARNESS", "claude")
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(harness, "CALLS", Counter())
    monkeypatch.setattr(harness, "TOKENS", {})
    assert harness.call("A1a", "p", cwd=tmp_path) == '{"findings": []}'
    harness.call("A1a", "p", cwd=tmp_path)
    assert seen[0][seen[0].index("--output-format") + 1] == "json"
    assert harness.CALLS == {"A1a": 2}
    assert harness.TOKENS == {"A1a": {"input": 240, "output": 14}}


def test_claude_error_result_is_a_harness_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """An API error (rate limit, sign-in) exits 0 with is_error true: it must not pass as the reply."""
    out = {"is_error": True, "subtype": "success", "result": "rate limited"}
    monkeypatch.setenv("ARBITER_HARNESS", "claude")
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, json.dumps(out), ""))
    with pytest.raises(harness.HarnessError, match="rate limited"):
        harness.call("A1a", "p", cwd=tmp_path)


def _expected_findings(case: Path) -> list[dict[str, Any]]:
    return [
        {
            "file": e["file"],
            "line": e["line"],
            "axis": e["axes"][0],
            "claim": "c",
            "placement": "main",
            "agents": ["A1a"],
        }
        for e in json.loads((case / "expected.json").read_text())
        if e.get("must", True)
    ]


def _seeded_summary(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, findings: dict[str, list[Any]]) -> dict[str, Any]:
    """seeded.run over BUG and CLEAN, each review returning the given main findings."""
    for c in (BUG, CLEAN):
        (tmp_path / "repos" / seeded.case_name(c)).mkdir(parents=True)

    def review(repo: Path, base: str, effort: str, out: Path) -> common.Review:
        report = {"verdict": "fail", "findings": findings[repo.name]}
        return common.Review(1, report, "", "", 0)

    monkeypatch.setattr(seeded, "REPOS", tmp_path / "repos")
    monkeypatch.setattr(seeded, "RESULTS", tmp_path)
    monkeypatch.setattr(seeded, "review", review)
    monkeypatch.setattr(seeded, "apply_models", lambda a: harness.Settings("fake", "m", "v"))
    monkeypatch.setattr(seeded, "write_summary", lambda name, s: tmp_path / name)
    return seeded.run([BUG, CLEAN], argparse.Namespace(effort="standard", parallel=1))


def test_seeded_scorer_oracle_and_null(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The gold answer scores recall 1.0 with no clean-case findings; an empty review scores recall 0.0."""
    names = {seeded.case_name(c): c for c in (BUG, CLEAN)}
    oracle = _seeded_summary(monkeypatch, tmp_path / "o", {n: _expected_findings(c) for n, c in names.items()})
    assert oracle["recall"] == 1.0 and oracle["precision"] == 1.0 and oracle["clean_case_findings"] == 0
    null = _seeded_summary(monkeypatch, tmp_path / "n", {n: [] for n in names})
    assert null["recall"] == 0.0 and null["clean_case_findings"] == 0


def test_aacr_score_oracle_and_null(monkeypatch: pytest.MonkeyPatch) -> None:
    """One finding per reference (judged a match by its note) covers every reference; no findings cover none."""
    comments = [
        {"path": "a.py", "category": "Code Defect", "from_line": 3, "to_line": 4, "note": "off by one"},
        {"path": "a.py", "category": aacr.MAINT, "from_line": 9, "to_line": 9, "note": "rename x"},
        {"path": "b.go", "category": "Security Vulnerability", "from_line": 1, "to_line": 2, "note": "sql injection"},
    ]
    monkeypatch.setattr(aacr, "_judge", lambda f, refs: [i for i, c in refs if c["note"] == f["claim"]])
    oracle = [{"file": c["path"], "line": c["from_line"], "claim": c["note"], "axis": "logic"} for c in comments]
    full = aacr._arm([aacr._score(oracle, comments)])
    assert full["recall"] == 1.0 and full["precision"] == 1.0
    empty = aacr._arm([aacr._score([], comments)])
    assert empty["recall"] == 0.0 and empty["findings"] == 0 and empty["covered"] == 0


def test_per_agent_counts_shared_findings_for_each_agent() -> None:
    shared = {"agents": ["A1a", "A2"]}
    rows = [([shared, {"agents": ["A2"]}], {0}), ([{"agents": ["A1a"]}, {}], set())]
    assert common.per_agent(rows) == {
        "A1a": {"main": 2, "tp": 1, "fp": 1, "precision": 0.5},
        "A2": {"main": 2, "tp": 1, "fp": 1, "precision": 0.5},
    }
    one = common.per_agent(rows[:1])
    assert common.merge_agents([one, common.per_agent(rows[1:])]) == common.per_agent(rows)


def test_splits_are_frozen_disjoint_and_name_existing_cases() -> None:
    dev, held = splits.members("dev", "aacr"), splits.members("heldout", "aacr")
    assert len(dev) == len(held) == 10 and not set(dev) & set(held)
    feedback = splits.members("feedback", "seeded")
    assert feedback and all((seeded.CORPUS / m / "expected.json").exists() for m in feedback)
    assert [f"{p.parent.name}/{p.name}" for p in seeded.cases(None, None, "feedback")] == sorted(feedback)


def test_split_missing_for_a_suite_is_a_usage_error() -> None:
    with pytest.raises(ArbiterExit) as e:
        splits.members("dev", "seeded")
    assert e.value.code == 2
    with pytest.raises(SystemExit) as s:
        eval_main(["seeded", "run", "--split", "dev"])
    assert s.value.code == 2


def test_aacr_split_keeps_only_its_prs(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    dev = splits.members("dev", "aacr")
    data = tmp_path / "data"
    data.mkdir()
    items = [{"githubPrUrl": u, "project_main_language": "Go"} for u in [*dev[:2], "https://github.com/o/r/pull/1"]]
    (data / "positive_samples.json").write_text(json.dumps(items))
    (data / "SOURCE.json").write_text("{}")
    got: list[str] = []

    def run_items(items: list[dict[str, Any]], effort: str, out: Path) -> list[dict[str, Any]]:
        got.extend(i["githubPrUrl"] for i in items)
        return []

    monkeypatch.setattr(aacr, "DATA", data)
    monkeypatch.setattr(aacr, "apply_models", lambda a: harness.Settings("fake", "m", "v"))
    monkeypatch.setattr(aacr, "run_items", run_items)
    monkeypatch.setattr(aacr, "write_summary", lambda *a: None)
    a = argparse.Namespace(lang=None, pr=None, split="dev", limit=None, effort="standard")
    assert aacr.run(a) == 0
    assert got == dev[:2]


def test_write_summary_records_provenance_and_comparable(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ARBITER_HARNESS", "fake")
    monkeypatch.setattr(common, "RESULTS", tmp_path)
    monkeypatch.setattr(common, "_CHILD_CALLS", Counter({"A1a": 3}))
    monkeypatch.setattr(common, "_CHILD_TOKENS", {})
    monkeypatch.setattr(harness, "CALLS", Counter({"judge": 2}))
    monkeypatch.setattr(harness, "TOKENS", {})
    a = json.loads(common.write_summary("aacr-1", {}).read_text())["provenance"]
    assert a["eval_version"] == common.EVAL_VERSIONS["aacr"] and a["harness_version"] == "fake"
    assert a["calls"] == {"A1a": 3, "judge": 2} and a["tokens"] is None
    assert a["judge_prompt_sha"] and len(a["arbiter_commit"]) == 40
    seeded_p = json.loads(common.write_summary("seeded-1", {}).read_text())["provenance"]
    assert seeded_p["judge_prompt_sha"] is None
    assert common.comparable({"provenance": {"eval_version": "1-0"}}, {"provenance": {"eval_version": "1-3"}})
    assert not common.comparable({"provenance": {"eval_version": "1-0"}}, {"provenance": {"eval_version": "2-0"}})
    assert not common.comparable({}, {})


def test_review_sums_child_calls_and_tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(common, "_CHILD_CALLS", Counter())
    monkeypatch.setattr(common, "_CHILD_TOKENS", {})
    common._add_usage({"calls": {"A1a": 2, "V": 1}, "tokens": {"V": {"input": 10, "output": 1}}})
    common._add_usage({"calls": {"A1a": 1}, "tokens": None})
    assert common._CHILD_CALLS == {"A1a": 3, "V": 1}
    assert common._CHILD_TOKENS == {"V": {"input": 10, "output": 1}}


def test_apply_models_isolates_owner_state_and_refuses_a_review_from_without_venv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for var in ("ARBITER_PRESET", "ARBITER_STATE", "ARBITER_GATES"):  # apply_models writes these: restore them
        monkeypatch.setenv(var, "")
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "owner"))
    monkeypatch.setenv("ARBITER_REVIEW_FROM", str(tmp_path / "arm"))
    (tmp_path / "arm").mkdir()
    with pytest.raises(SystemExit, match=r"no \.venv/bin/python"):
        common.apply_models(argparse.Namespace())
    # children read a fresh state dir, never the owner's feedback store or mined rules
    state = Path(os.environ["XDG_STATE_HOME"])
    assert state != tmp_path / "owner" and state.name.startswith("arbiter-eval-state-") and state.is_dir()
