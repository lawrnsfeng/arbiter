from pathlib import Path
from typing import Any

import pytest

from arbiter import gates, proofcheck, sandbox
from arbiter.rundir import RunDir

EXAMPLES = Path(__file__).parent.parent / "research" / "examples" / "proof-assistants"
LEAN = """namespace Shop
theorem a : True := trivial
theorem b : True := sorry
end Shop
private theorem c : 1 = 1 := rfl
lemma d : True := trust_me
"""


def test_lean_theorems_are_qualified_by_namespace_with_spans() -> None:
    assert proofcheck.theorems(LEAN, lean=True) == [("Shop.a", 2, 2), ("Shop.b", 3, 4), ("c", 5, 5), ("d", 6, 6)]
    probe = proofcheck.probe(LEAN, lean=True)
    assert probe.startswith(LEAN) and probe.endswith("#print axioms Shop.b\n#print axioms c\n#print axioms d\n")


def test_lean_axioms_allow_only_the_standard_three() -> None:
    out = (
        "'Shop.a' depends on axioms: [propext, Classical.choice, Quot.sound]\n"
        "x.lean:3:8: warning: declaration uses `sorry`\n"
        "'Shop.b' depends on axioms: [propext, sorryAx]\n"
        "'c' does not depend on any axioms\n"
        "'d' depends on axioms: [trust_me]\n"
    )
    got = proofcheck.failures(LEAN, out, 0, lean=True)
    assert got is not None
    assert [(f.line, f.span) for f in got] == [(3, (3, 4)), (6, (6, 6))]
    assert "sorryAx" in got[0].claim and "trust_me" in got[1].claim


def test_lean_error_in_the_file_fails_but_a_probe_error_does_not() -> None:
    err = "x.lean:2:20: error: unsolved goals\n'Shop.b' depends on axioms: [propext]\n"
    got = proofcheck.failures(LEAN, err, 1, lean=True)
    assert got is not None and [(f.line, f.span) for f in got] == [(2, (1, 6))]
    probe_err = "x.lean:9:15: error: unknown constant 'c'\n'd' does not depend on any axioms\n"
    assert proofcheck.failures(LEAN, probe_err, 1, lean=True) == []
    assert proofcheck.failures(LEAN, "error: unknown module prefix 'Mathlib'", 1, lean=True) is None


def test_rocq_print_assumptions_and_admitted() -> None:
    text = (EXAMPLES / "04-rocq-order" / "OrderAdmitted.v").read_text()
    assert proofcheck.is_rocq(text) and not proofcheck.is_rocq("module top(input a); endmodule\n")
    (name, start, _), *_ = proofcheck.theorems(text, lean=False)
    out = f"{proofcheck.MARK}{name}\nAxioms:\n{name} : forall o : order, reachable o -> shipped_paid o\n"
    got = proofcheck.failures(text, out, 0, lean=False)
    assert got is not None and [f.line for f in got] == [start] and "assumes inv_reachable" in got[0].claim
    closed = f"{proofcheck.MARK}{name}\nClosed under the global context\n"
    assert proofcheck.failures(text, closed, 0, lean=False) == []
    assert [f.line for f in proofcheck.admitted(text)] == [
        n for n, ln in enumerate(text.splitlines(), 1) if "Admitted." in ln
    ]


def test_rocq_compile_error_is_reported_at_its_line() -> None:
    text = (EXAMPLES / "04-rocq-order" / "OrderBug.v").read_text()
    out = 'File "./OrderBug_arbiter_probe.v", line 28, characters 0-4:\nError:  (in proof inv_reachable): Attempt\n'
    got = proofcheck.failures(text, out, 1, lean=False)
    assert got is not None and [f.line for f in got] == [28] and "does not check" in got[0].claim


def test_proof_gate_greps_admitted_on_changed_lines_without_a_sandbox(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wt = tmp_path / "wt"
    wt.mkdir()
    text = (EXAMPLES / "04-rocq-order" / "OrderAdmitted.v").read_text()
    (wt / "Order.v").write_text(text)
    (wt / "rtl.v").write_text("module top(input a);\nendmodule\n")  # Verilog: never a proof file
    line = next(n for n, ln in enumerate(text.splitlines(), 1) if "Admitted." in ln)
    monkeypatch.setattr(sandbox, "available", lambda run: False)
    got: list[dict[str, Any]] = []
    notes: list[str] = []
    added = {"Order.v": {line}, "rtl.v": {1}}
    gates._proof_gate(RunDir(tmp_path), wt, added, lambda s, r, **k: got.append(k), notes.append)
    assert [(g["path"], g["line"], g["rule"], g["sev"]) for g in got] == [
        ("Order.v", line, "arbiter-proof-integrity", "block")
    ]
    assert notes == ["proof-integrity: no result, sandbox unavailable"]
    got.clear()
    gates._proof_gate(RunDir(tmp_path), wt, {"Order.v": {1}}, lambda s, r, **k: got.append(k), notes.append)
    assert got == []
