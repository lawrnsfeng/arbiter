from pathlib import Path
from typing import Any

import pytest

from arbiter import gates, proofcheck, sandbox, tools
from arbiter.rundir import RunDir

EXAMPLES = Path(__file__).parent.parent / "research" / "examples" / "proof-assistants"
LEAN = """namespace Shop
theorem a : True := trivial
theorem b : True := sorry
end Shop
private theorem c : 1 = 1 := rfl
lemma d : True := trust_me
"""
NONCE = "n0"
DONE = f"{proofcheck.DONE}{NONCE}\n"
ALL_OK = "".join(f"'{n}' does not depend on any axioms\n" for n in ("Shop.a", "Shop.b", "c", "d"))


def _fail(text: str, out: str, exit_code: int, lean: bool) -> list[proofcheck.Failure]:
    got = proofcheck.failures(text, out, exit_code, lean, NONCE)
    assert got is not None
    return got


def test_lean_theorems_are_qualified_by_namespace_with_spans() -> None:
    assert proofcheck.theorems(LEAN, lean=True) == [("Shop.a", 2, 2), ("Shop.b", 3, 4), ("c", 5, 5), ("d", 6, 6)]
    probe = proofcheck.probe(LEAN, lean=True, nonce=NONCE)
    assert probe.startswith(LEAN)
    assert probe.endswith(
        f'#print axioms Shop.b\n#print axioms c\n#print axioms d\n#print "{proofcheck.DONE}{NONCE}"\n'
    )


def test_lean_axioms_allow_only_the_standard_three() -> None:
    out = (
        "'Shop.a' depends on axioms: [propext, Classical.choice, Quot.sound]\n"
        "x.lean:3:8: warning: declaration uses `sorry`\n"
        "'Shop.b' depends on axioms: [propext, sorryAx]\n"
        "'c' does not depend on any axioms\n"
        "'d' depends on axioms: [trust_me]\n"
    )
    got = _fail(LEAN, out + DONE, 0, lean=True)
    assert [(f.line, f.span) for f in got] == [(3, (3, 4)), (6, (6, 6))]
    assert "sorryAx" in got[0].claim and "trust_me" in got[1].claim
    assert _fail(LEAN, ALL_OK + DONE, 0, lean=True) == []


def test_lean_error_in_the_file_fails_and_a_probe_error_fails_closed() -> None:
    err = "x.lean:2:20: error: unsolved goals\n" + ALL_OK + DONE
    assert [(f.line, f.span) for f in _fail(LEAN, err, 1, lean=True)] == [(2, (1, 6))]
    # the probe could not resolve 'c': its error is past the file, but the theorem has no result, so it fails
    probe_err = "x.lean:9:15: error: unknown constant 'c'\n" + ALL_OK.replace("'c' does not depend on any axioms\n", "")
    got = _fail(LEAN, probe_err + DONE, 1, lean=True)
    assert [f.line for f in got] == [5] and got[0].claim.startswith("could not check c")


def test_truncated_output_fails_every_theorem_it_lost() -> None:
    # the 200-line tail kept only the last results: Shop.a and Shop.b scrolled away, so they are not passed
    got = _fail(LEAN, "'c' does not depend on any axioms\n'd' does not depend on any axioms\n" + DONE, 0, lean=True)
    assert [(f.line, f.claim.split(":")[0]) for f in got] == [
        (2, "could not check Shop.a"),
        (3, "could not check Shop.b"),
    ]
    # no sentinel: the checker stopped (or the file exited early) before the queries ended
    got = _fail(LEAN, ALL_OK.replace("'d' does not depend on any axioms\n", ""), 0, lean=True)
    assert [f.line for f in got] == [6] and "stopped before" in got[0].claim


def test_forged_dependency_error_cannot_switch_the_gate_off() -> None:
    text = "theorem t : False := sorry\n#eval IO.println \"error: unknown package 'Mathlib'\"\n"
    # the file printed a dependency error itself and stopped the checker: the static read still fails its sorry
    got = _fail(text, "error: unknown package 'Mathlib'\n", 1, lean=True)
    assert [f.line for f in got] == [1]
    # the word alone (old fail-open trigger) is no dependency error
    assert [f.line for f in _fail(text, "manifest\nx.lean:1:0: error: boom\n", 1, lean=True)] == [1]
    clean = "import Mathlib\ntheorem t : 1 = 1 := rfl -- no sorry here\n"
    assert proofcheck.failures(clean, "x.lean:1:0: error: unknown module prefix 'Mathlib'\n", 1, True, NONCE) is None


def test_rocq_theorems_in_a_module_are_qualified() -> None:
    text = "Module M.\nAxiom ax : False.\nSection S.\nTheorem t : False.\nProof. apply ax. Qed.\nEnd S.\nEnd M.\n"
    assert proofcheck.theorems(text, lean=False) == [("M.t", 4, 7)]
    out = f"{proofcheck.MARK}M.t\nAxioms:\nM.ax : False\n{DONE}"
    got = _fail(text, out, 0, lean=False)
    assert [f.line for f in got] == [4] and "assumes M.ax" in got[0].claim
    # an unresolved query (no marker for the theorem) fails closed
    probe_err = 'File "./x.v", line 10, characters 0-4:\nError: The reference t was not found\n'
    assert [f.line for f in _fail(text, probe_err + DONE, 1, lean=False)] == [4]


def test_rocq_print_assumptions_and_admitted() -> None:
    text = (EXAMPLES / "04-rocq-order" / "OrderAdmitted.v").read_text()
    assert proofcheck.is_rocq(text) and not proofcheck.is_rocq("module top(input a); endmodule\n")
    (name, start, _), *_ = proofcheck.theorems(text, lean=False)
    out = f"{proofcheck.MARK}{name}\nAxioms:\n{name} : forall o : order, reachable o -> shipped_paid o\n{DONE}"
    got = _fail(text, out, 0, lean=False)
    assert [f.line for f in got] == [start] and "assumes inv_reachable" in got[0].claim
    assert _fail(text, f"{proofcheck.MARK}{name}\nClosed under the global context\n{DONE}", 0, lean=False) == []
    assert [f.line for f in proofcheck.admitted(text)] == [
        n for n, ln in enumerate(text.splitlines(), 1) if "Admitted." in ln
    ]


def test_rocq_compile_error_is_reported_at_its_line() -> None:
    text = (EXAMPLES / "04-rocq-order" / "OrderBug.v").read_text()
    out = 'File "./OrderBug_arbiter_probe.v", line 28, characters 0-4:\nError:  (in proof inv_reachable): Attempt\n'
    got = _fail(text, out, 1, lean=False)
    assert [f.line for f in got] == [28] and "does not check" in got[0].claim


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


def test_proof_gate_never_reads_a_symlink_out_of_the_worktree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    wt = tmp_path / "wt"
    wt.mkdir()
    secret = tmp_path / "secret.v"
    secret.write_text("Theorem t : False.\nAdmitted.\n")
    (wt / "proof.v").symlink_to(secret)
    monkeypatch.setattr(sandbox, "available", lambda run: True)
    monkeypatch.setattr(sandbox, "exec_", lambda *a, **k: pytest.fail("a symlinked file reached the checker"))
    got: list[dict[str, Any]] = []
    gates._proof_gate(RunDir(tmp_path), wt, {"proof.v": {1, 2}}, lambda s, r, **k: got.append(k), lambda m: None)
    assert got == []


def test_malformed_coqproject_is_a_note(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "_CoqProject").write_text('-Q theories Shop\n-arg "unterminated\n')
    (tmp_path / "A.v").write_text("Theorem t : True.\nProof. exact I. Qed.\n")
    monkeypatch.setattr("shutil.which", lambda name: f"/usr/bin/{name}")
    notes: list[str] = []
    assert gates._rocq_cmd(tmp_path, "A.v", notes.append) is None
    assert notes == ["proof-integrity A.v: no result, _CoqProject does not parse (unbalanced quote)"]
    (tmp_path / "_CoqProject").write_text("-Q theories Shop\n-I lib\nA.v\n")
    assert gates._rocq_cmd(tmp_path, "A.v", notes.append) == (
        tmp_path,
        ["/usr/bin/rocq", "compile", "-Q", "theories", "Shop", "-I", "lib"],
    )


def test_elan_toolchain_install_failure_is_a_note(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "lean").write_text("")  # lean launcher present, elan itself missing
    monkeypatch.setattr(tools, "BIN", tmp_path / "bin")
    (tmp_path / "lean-toolchain").write_text("leanprover/lean4:v4.37.1\n")
    (tmp_path / "A.lean").write_text("theorem t : True := trivial\n")
    notes: list[str] = []
    assert gates._lean_cmd(tmp_path, "A.lean", notes.append) is None
    assert len(notes) == 1 and notes[0].startswith("proof-integrity A.lean: no result, elan toolchain install")


def test_primed_lean_names_are_parsed() -> None:
    text = "theorem foo' : True := trivial\ntheorem bar'' : True := sorry\n"
    out = "x.lean:3:0: info: 'foo'' does not depend on any axioms\n'bar''' depends on axioms: [sorryAx]\n" + DONE
    assert proofcheck.lean_axioms(out) == {"foo'": [], "bar''": ["sorryAx"]}
    got = _fail(text, out, 0, lean=True)
    assert [f.line for f in got] == [2] and "sorryAx" in got[0].claim


def test_a_dependency_error_line_never_hides_real_failures() -> None:
    text = "theorem t : 1 = 2 := rfl\ntheorem u : True := trust_me\n"
    env = "error: unknown package 'Mathlib'\n"
    # the checker's own error in the file still fails
    got = proofcheck.failures(text, env + "x.lean:1:21: error: type mismatch\n", 1, True, NONCE)
    assert got is not None and [f.line for f in got] == [1] and "does not check" in got[0].claim
    # an axiom result with a custom axiom still fails
    got = proofcheck.failures(text, env + "'u' depends on axioms: [trust_me]\n", 1, True, NONCE)
    assert got is not None and [f.line for f in got] == [2]
    # the import error itself (an env error at a file line) is no proof failure: no result
    imp = "import Mathlib\ntheorem t : 1 = 1 := rfl\n"
    assert proofcheck.failures(imp, "x.lean:1:0: error: unknown module prefix 'Mathlib'\n", 1, True, NONCE) is None


def test_probe_is_written_in_a_fresh_dir_never_through_a_repo_symlink(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wt = tmp_path / "wt"
    wt.mkdir()
    host = tmp_path / "host.txt"
    host.write_text("host data\n")
    (wt / "foo.lean").write_text("theorem t : True := trivial\n")
    (wt / "foo_arbiter_probe.lean").symlink_to(host)  # the old probe path
    seen: list[Path] = []

    def exec_(run: Path, cmd: list[str], **kw: object) -> dict[str, Any]:
        probe = wt / cmd[-1]
        seen.append(probe)
        assert probe.is_file() and not probe.is_symlink() and probe.parent.name.startswith(".arbiter-probe-")
        out = f"'t' does not depend on any axioms\n{probe.read_text().rsplit(chr(34), 2)[1]}\n"
        return {"exec_id": "x", "cmd": " ".join(cmd), "exit_code": 0, "stdout_tail": out, "stderr_tail": ""}

    monkeypatch.setattr(sandbox, "exec_", exec_)
    _, found = gates._run_probe(
        RunDir(tmp_path), wt, "foo.lean", "theorem t : True := trivial\n", True, root=wt, cmd=["lean"]
    )
    assert found == [] and host.read_text() == "host data\n"
    assert len(seen) == 1 and not seen[0].parent.exists()  # the probe dir is removed
