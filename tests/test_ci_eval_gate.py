"""skills/ci-eval/templates/gate.py: the copyable regression gate (stdlib only, so it is loaded by path)."""

import importlib.util
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType

import pytest

GATE = Path(__file__).resolve().parent.parent / "skills" / "ci-eval" / "templates" / "gate.py"


def _gate() -> ModuleType:
    spec = importlib.util.spec_from_file_location("ci_eval_gate", GATE)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses resolve annotations through sys.modules
    spec.loader.exec_module(mod)
    return mod


gate = _gate()


def _run(path: Path, grades: Mapping[str, Sequence[bool | None]], critical: frozenset[str] = frozenset()) -> str:
    rows = [
        {"case": c, "rep": i, "status": "error" if g is None else "ok", "pass": g, "critical": c in critical}
        for c, gs in grades.items()
        for i, g in enumerate(gs)
    ]
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return str(path)


def _cases(n: int, passing: int, reps: int = 2) -> dict[str, list[bool | None]]:
    """n cases; the first `passing` pass every rep, the rest fail every rep."""
    return {f"c{i:02d}": [i < passing] * reps for i in range(n)}


def _noise(tmp: Path, min_effect: str = "0.000") -> list[str]:
    """The flags a blocking compare needs: --block plus a noise report as `gate.py noise --report` writes it."""
    report = tmp / "noise.md"
    report.write_text(f"## Eval noise\n\nSuggested --min-effect: {min_effect}\n(two standard deviations)\n")
    return ["--block", "--noise", str(report)]


def test_identical_runs_pass(tmp_path: Path) -> None:
    b = _run(tmp_path / "b.jsonl", _cases(20, 18))
    assert gate.main(["compare", "--baseline", b, "--candidate", b]) == gate.PASS


def test_confident_drop_fails(tmp_path: Path) -> None:
    b = _run(tmp_path / "b.jsonl", _cases(30, 30))
    c = _run(tmp_path / "c.jsonl", _cases(30, 18))
    assert gate.main(["compare", "--baseline", b, "--candidate", c, *_noise(tmp_path)]) == gate.FAIL


def test_drop_below_min_effect_passes(tmp_path: Path) -> None:
    b = _run(tmp_path / "b.jsonl", _cases(30, 30))
    c = _run(tmp_path / "c.jsonl", _cases(30, 18))  # -40 pp
    flags = [*_noise(tmp_path), "--min-effect", "0.5"]
    assert gate.main(["compare", "--baseline", b, "--candidate", c, *flags]) == gate.PASS


def test_report_only_by_default_exits_zero_on_a_confident_drop(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    b = _run(tmp_path / "b.jsonl", _cases(30, 30))
    c = _run(tmp_path / "c.jsonl", _cases(30, 18))
    assert gate.main(["compare", "--baseline", b, "--candidate", c]) == gate.PASS
    out = capsys.readouterr().out
    assert out.startswith("## Gate (report only)")
    assert "**FAIL**" in out and "entirely below zero" in out


def test_block_without_noise_is_a_usage_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    b = _run(tmp_path / "b.jsonl", _cases(30, 30))
    assert gate.main(["compare", "--baseline", b, "--candidate", b, "--block"]) == gate.USAGE
    assert "--block needs --noise" in capsys.readouterr().err


def test_noise_file_supplies_min_effect(tmp_path: Path) -> None:
    b = _run(tmp_path / "b.jsonl", _cases(30, 30))
    c = _run(tmp_path / "c.jsonl", _cases(30, 18))  # -40 pp, a confident drop
    assert gate.main(["compare", "--baseline", b, "--candidate", c, *_noise(tmp_path, "0.500")]) == gate.PASS
    assert gate.main(["compare", "--baseline", b, "--candidate", c, *_noise(tmp_path, "0.300")]) == gate.FAIL


def test_noise_report_round_trips_into_compare(tmp_path: Path) -> None:
    r1 = _run(tmp_path / "r1.jsonl", _cases(10, 8))
    r2 = _run(tmp_path / "r2.jsonl", _cases(10, 9))
    report = tmp_path / "noise.md"
    assert gate.main(["noise", r1, r2, "--report", str(report)]) == gate.PASS
    assert gate.min_effect_from(str(report)) == pytest.approx(0.141)


def test_one_noisy_case_is_inconclusive_not_a_fail(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    b = _run(tmp_path / "b.jsonl", _cases(20, 20))
    worse = _cases(20, 20) | {"c00": [True, False]}
    c = _run(tmp_path / "c.jsonl", worse)
    assert gate.main(["compare", "--baseline", b, "--candidate", c]) == gate.PASS
    assert "a drop is possible but not shown" in capsys.readouterr().out


def test_critical_case_must_pass_every_rep(tmp_path: Path) -> None:
    b = _run(tmp_path / "b.jsonl", _cases(20, 20), frozenset({"c03"}))
    c = _run(tmp_path / "c.jsonl", _cases(20, 20) | {"c03": [True, False]}, frozenset({"c03"}))
    assert gate.main(["compare", "--baseline", b, "--candidate", c, *_noise(tmp_path)]) == gate.FAIL


def test_infra_errors_give_no_verdict_and_are_not_scored(tmp_path: Path) -> None:
    b = _run(tmp_path / "b.jsonl", _cases(10, 10))
    c = _run(tmp_path / "c.jsonl", _cases(10, 10) | {"c00": [None, None], "c01": [None, True]})
    assert gate.main(["compare", "--baseline", b, "--candidate", c]) == gate.NO_VERDICT
    assert gate.load(c).grades["c01"] == [True]


def test_new_total_failure_blocks_only_when_asked(tmp_path: Path) -> None:
    b = _run(tmp_path / "b.jsonl", _cases(20, 20))
    c = _run(tmp_path / "c.jsonl", _cases(20, 20) | {"c05": [False, False]})
    flags = [*_noise(tmp_path)]
    assert gate.main(["compare", "--baseline", b, "--candidate", c, *flags]) == gate.PASS
    flags.append("--block-new-total-failures")
    assert gate.main(["compare", "--baseline", b, "--candidate", c, *flags]) == gate.FAIL


def test_noise_reports_spread_and_flaky_cases(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    r1 = _run(tmp_path / "r1.jsonl", _cases(10, 8))
    r2 = _run(tmp_path / "r2.jsonl", _cases(10, 9))
    assert gate.main(["noise", r1, r2]) == gate.PASS
    out = capsys.readouterr().out
    assert "Cases whose grade changes between reps or runs (1): c08" in out
    assert "Suggested --min-effect: 0.141" in out


def test_malformed_row_is_no_verdict_not_a_regression(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"case": "x", "status": "ok", "pass": "yes"}\n')
    with pytest.raises(SystemExit) as e:
        gate.main(["compare", "--baseline", str(bad), "--candidate", str(bad), *_noise(tmp_path)])
    assert e.value.code == gate.NO_VERDICT
    assert "pass a boolean" in capsys.readouterr().err


def test_critical_case_with_no_graded_rep_is_no_verdict(tmp_path: Path) -> None:
    b = _run(tmp_path / "b.jsonl", _cases(40, 40), frozenset({"c03"}))
    c = _run(tmp_path / "c.jsonl", _cases(40, 40) | {"c03": [None, None]}, frozenset({"c03"}))  # 2 of 80 errors
    assert gate.main(["compare", "--baseline", b, "--candidate", c, *_noise(tmp_path)]) == gate.NO_VERDICT


def test_tiny_llm_app_example_reports_its_recorded_drop(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """skills/ci-eval/examples/tiny-llm-app: the worked example the skill points to does what its README says."""
    app = GATE.parent.parent / "examples" / "tiny-llm-app"
    spec = importlib.util.spec_from_file_location("tiny_llm_runner", app / "runner.py")
    assert spec and spec.loader
    runner = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(app))  # runner imports app.py beside it
    try:
        spec.loader.exec_module(runner)
    finally:
        sys.path.remove(str(app))
    a, b = str(tmp_path / "a.jsonl"), str(tmp_path / "b.jsonl")
    assert runner.main(["--out", a]) == 0
    assert runner.main(["--out", b, "--model-file", str(app / "fixtures" / "model-worse.json")]) == 0
    capsys.readouterr()
    assert gate.main(["compare", "--baseline", a, "--candidate", b]) == gate.PASS
    out = capsys.readouterr().out
    assert out.startswith("## Gate (report only)") and "entirely below zero" in out
    assert "other-refund-policy, refund-cancel, refund-late" in out
    assert gate.main(["compare", "--baseline", a, "--candidate", b, "--block"]) == gate.USAGE
