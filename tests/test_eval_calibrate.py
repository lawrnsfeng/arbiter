import argparse
import csv
import json
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from arbiter import ArbiterExit
from arbiter.eval import aacr, calibrate, clef, common

type Verdicts = tuple[dict[int, bool | None], str]


def _cands(
    verdicts: Sequence[bool | None],
) -> tuple[list[dict[str, Any]], dict[str, Callable[[], Verdicts]], list[str]]:
    calls: list[str] = []

    def group(k: int, v: bool | None) -> Callable[[], Verdicts]:
        def judge() -> Verdicts:
            calls.append(f"g{k}")
            return {0: v}, "llm"

        return judge

    cands = [{"group": f"g{k}", "ref": 0, "finding": f"f{k}", "item": "pr"} for k in range(len(verdicts))]
    return cands, {f"g{k}": group(k, v) for k, v in enumerate(verdicts)}, calls


def test_draw_fills_both_strata_and_stops() -> None:
    cands, groups, calls = _cands([True] * 20 + [False] * 80)
    picked, stats = calibrate.draw(cands, groups, 10, 1, 1000)
    assert sum(p["verdict"] for p in picked) == 5 and sum(not p["verdict"] for p in picked) == 5
    assert stats["stopped"] == "strata full" and stats["judged"] == len(calls) < 100
    assert calibrate.draw(cands, groups, 10, 1, 1000)[0] == picked  # seeded


def test_draw_reports_a_short_stratum_and_skips_undecided_pairs() -> None:
    cands, groups, _ = _cands([True, True, None, None] + [False] * 40)
    picked, stats = calibrate.draw(cands, groups, 10, 3, 1000)
    assert (stats["positives"], stats["negatives"], stats["stopped"]) == (2, 5, "candidates ran out")
    assert all(p["verdict"] is not None for p in picked)


def test_draw_stops_at_the_judge_call_cap() -> None:
    cands, groups, calls = _cands([False] * 50)
    _, stats = calibrate.draw(cands, groups, 60, 1, 7)
    assert len(calls) == 7 and stats["stopped"] == "judge-call cap 7 reached"


def test_draw_judges_a_group_once_for_all_its_pairs() -> None:
    calls: list[int] = []

    def judge() -> Verdicts:
        calls.append(1)
        return {0: True, 1: False, 2: True}, "clef"

    cands = [{"group": "g", "ref": i, "item": "pr", "finding": "f"} for i in range(3)]
    picked, _ = calibrate.draw(cands, {"g": judge}, 4, 1, 10)
    assert len(calls) == 1 and sorted(p["ref"] for p in picked) == [0, 1, 2]
    assert {p["decided_by"] for p in picked} == {"clef"}


def _aacr_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data, results = tmp_path / "data", tmp_path / "results"
    data.mkdir()
    url = "https://github.com/o/r/pull/1"
    comments = [
        {"path": "a.py", "category": "Bug", "from_line": 1, "to_line": 2, "note": "off by one"},
        {"path": "./a.py", "category": "Bug", "from_line": 9, "to_line": 9, "note": "leak"},
        {"path": "b.py", "category": "Bug", "from_line": 1, "to_line": 1, "note": "other file"},
    ]
    (data / "positive_samples.json").write_text(json.dumps([{"githubPrUrl": url, "comments": comments}]))
    run = results / "aacr" / "20260101" / "o-r-pull-1"
    run.mkdir(parents=True)
    f = {"file": "a.py", "line": 1, "claim": "loop is off by one", "placement": "main"}
    (run / "report.json").write_text(json.dumps({"findings": [f, f | {"placement": "suspected"}]}))
    monkeypatch.setattr(aacr, "DATA", data)
    monkeypatch.setattr(calibrate, "RESULTS", results)
    monkeypatch.setattr(common, "RESULTS", results)
    monkeypatch.setattr(clef, "same_concern", lambda *_: None)  # Clef not confident: the LLM judge decides
    fake = tmp_path / "fake"
    fake.mkdir()
    (fake / "judge.json").write_text('{"matches": [1]}')
    monkeypatch.setenv("ARBITER_FAKE_DIR", str(fake))
    monkeypatch.setenv("ARBITER_HARNESS", "fake")


def test_aacr_pairs_main_findings_with_same_file_references(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _aacr_fixture(tmp_path, monkeypatch)
    cands, groups = calibrate._aacr()
    assert [(c["ref"], c["reference"].endswith(("off by one", "leak"))) for c in cands] == [(0, True), (1, True)]
    assert groups[cands[0]["group"]]() == ({0: True, 1: False}, "llm")


def test_sheet_hides_the_verdict_and_the_key_keeps_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _aacr_fixture(tmp_path, monkeypatch)
    a = argparse.Namespace(bench="aacr", n=2, seed=1, max_judged=10, harness="fake", verify_model=None)
    assert calibrate.sheet(a) == 0
    (sheet,) = (tmp_path / "results").glob("calibrate-aacr-*[0-9].csv")
    with sheet.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert list(rows[0]) == list(calibrate.FIELDS) and len(rows) == 2
    assert all(r["human_label"] == r["clear"] == "" for r in rows)
    text = sheet.read_text() + sheet.with_suffix(".md").read_text()
    assert "verdict" not in text and "llm" not in text
    key = json.loads(sheet.with_name(f"{sheet.stem}-key.json").read_text())
    assert sorted(p["verdict"] for p in key["pairs"].values()) == [False, True]
    assert key["provenance"]["judge_prompt_sha"] and key["judge_calls"]["llm"] == 1


def _labelled(tmp_path: Path, rows: list[tuple[bool, str, str]]) -> Path:
    sheet = tmp_path / "calibrate-aacr-1.csv"
    pairs = {f"P{k}": {"verdict": v, "decided_by": "clef" if k % 2 else "llm"} for k, (v, _, _) in enumerate(rows)}
    sheet.with_name("calibrate-aacr-1-key.json").write_text(
        json.dumps({"benchmark": "aacr", "pairs": pairs, "provenance": {"judge_model": "m"}})
    )
    with sheet.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=calibrate.FIELDS)
        w.writeheader()
        for k, (_, label, clear) in enumerate(rows):
            w.writerow(dict.fromkeys(calibrate.FIELDS, "") | {"pair_id": f"P{k}", "human_label": label, "clear": clear})
    return sheet


def test_score_reports_tpr_tnr_and_the_clear_subset(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(common, "RESULTS", tmp_path)
    sheet = _labelled(
        tmp_path,
        [
            (True, "match", "yes"),
            (True, "Match", ""),
            (False, "match", "yes"),
            (False, "no-match", "yes"),
            (True, "no-match", "no"),
            (True, "", "yes"),  # unlabelled: skipped, not counted
        ],
    )
    assert calibrate.score(argparse.Namespace(sheet=str(sheet))) == 0
    out = json.loads((tmp_path / "calibrate-aacr-1-score.json").read_text())
    every, clear = out["subsets"]["all"], out["subsets"]["clear"]
    assert (every["labelled"], every["tpr"], every["tnr"]) == (5, 0.667, 0.5)
    assert (clear["labelled"], clear["tpr"], clear["tnr"]) == (3, 0.5, 1.0)
    assert every["tpr_ci95"] == [0.208, 0.939] and clear["tnr_ci95"] == [0.207, 1.0]
    assert out["skipped_unlabelled"] == 1 and out["gate"]["may_gate"] is False
    assert out["subsets"]["decided by clef"]["labelled"] + out["subsets"]["decided by llm"]["labelled"] == 5


def test_gate_needs_both_rates_on_clear_cases() -> None:
    pairs = {f"P{k}": {"verdict": k < 10, "decided_by": "llm"} for k in range(20)}
    rows = [{"pair_id": f"P{k}", "human_label": "match" if k < 10 else "no", "clear": "yes"} for k in range(20)]
    assert calibrate.agreement(rows, pairs)["gate"]["may_gate"] is True
    rows[0]["human_label"] = "no-match"  # one judge-positive the human rejects: TNR 10/11 = 0.909
    assert calibrate.agreement(rows, pairs)["gate"]["may_gate"] is True
    rows[1]["human_label"] = rows[2]["human_label"] = "no-match"  # TNR 10/13 < 0.9
    assert calibrate.agreement(rows, pairs)["gate"]["may_gate"] is False


def test_score_rejects_an_unknown_label() -> None:
    with pytest.raises(ArbiterExit):
        calibrate.agreement([{"pair_id": "P0", "human_label": "maybe"}], {"P0": {"verdict": True}})
