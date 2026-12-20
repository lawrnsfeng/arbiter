import json
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Unpack, cast

import pytest

from arbiter import (
    SKILLS,
    ArbiterExit,
    agents,
    apicheck,
    cli,
    diff,
    gates,
    harness,
    pipeline,
    sandbox,
    testdiff,
    tools,
    triggers,
    units,
)
from arbiter import findings as F
from arbiter import plan as plan_mod
from arbiter.harness import Tools
from arbiter.model import (
    Axis,
    DiffFile,
    Effort,
    ExecRecord,
    Finding,
    Hunk,
    Lang,
    MaintFact,
    Metric,
    Piece,
    Proof,
    ProofResult,
    Rung,
    Severity,
    Status,
    ToolKind,
    ToolSpec,
    Unit,
    Verdict,
    VoteRecord,
)
from arbiter.rundir import RunDir

# ---------------------------------------------------------------- helpers


def git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), "-c", "commit.gpgsign=false", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True,
        capture_output=True,
    )


def mkrepo(tmp: Path, base: dict[str, str], head: dict[str, str]) -> Path:
    repo = tmp / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "master")
    for files, msg in ((base, "base"), (head, "head")):
        for path, text in files.items():
            p = repo / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "--allow-empty", "-m", msg)
    return repo


def hunk(start: int, added: list[str]) -> Hunk:
    return {
        "old_start": start,
        "old_count": 0,
        "new_start": start,
        "new_count": len(added),
        "added": [(start + i, t) for i, t in enumerate(added)],
        "removed": [],
    }


def dfile(path: str, lang: Lang, hunks: list[Hunk], churn: int = 0) -> DiffFile:
    return {
        "path": path,
        "old_path": None,
        "lang": lang,
        "added": churn,
        "deleted": 0,
        "churn": churn,
        "binary": False,
        "hunks": hunks,
        "excluded": None,
    }


def ffile(path: str, churns: list[int]) -> DiffFile:
    hunks: list[Hunk] = []
    start = 1
    for c in churns:
        h = hunk(start, ["x"] * c)
        h["churn"] = c
        hunks.append(h)
        start += c + 10
    return dfile(path, Lang.PYTHON, hunks, sum(churns))


# ---------------------------------------------------------------- units


def test_three_small_files_one_unit() -> None:
    us = units.build([ffile(f"a{i}.py", [50]) for i in range(3)], set())
    assert len(us) == 1 and us[0]["churn"] == 150


def test_three_files_over_200_one_unit_each() -> None:
    us = units.build([ffile("a.py", [100]), ffile("b.py", [100]), ffile("c.py", [50])], set())
    assert len(us) == 3


def test_big_file_chunked_by_hunks() -> None:
    us = units.build([ffile("a.py", [100, 100, 100, 100])], set())
    assert len(us) == 4 and all(u["churn"] <= 150 for u in us)
    assert sorted(i for u in us for i in u["files"][0]["hunks"]) == [0, 1, 2, 3]


def test_twelve_files_three_modules_merged() -> None:
    fs = [ffile(f"m{m}/f{i}.py", [10]) for m in range(3) for i in range(4)]
    us = units.build(fs, set())
    assert sum(len(u["files"]) for u in us) == 12
    assert all(len(u["files"]) <= 10 and u["churn"] <= 150 for u in us)
    assert len(us) < 3  # adjacent modules merged


@pytest.mark.parametrize("churns,expected", [([49], False), ([50], True), ([40, 40, 19], False), ([40, 40, 20], True)])
def test_plan_required_thresholds(churns: list[int], expected: bool) -> None:
    us = units.build([ffile(f"f{i}.py", [c]) for i, c in enumerate(churns)], set())
    assert len(us) == 1 and us[0]["plan_required"] is expected


def test_unit_language_ignores_golden_files() -> None:
    golden, code = hunk(1, ["x"] * 4), hunk(1, ["x"] * 4)
    golden["churn"] = code["churn"] = 4
    [u] = units.build(
        [
            dfile("__snapshots__/test_receipt.ambr", Lang.OTHER, [golden], 4),
            dfile("receipt.py", Lang.PYTHON, [code], 4),
        ],
        set(),
    )
    assert u["lang"] == Lang.PYTHON and set(u["langs"]) == {Lang.OTHER, Lang.PYTHON}
    [d] = units.build([dfile("data.json", Lang.OTHER, [golden], 4)], set())
    assert d["lang"] == Lang.OTHER


def _one_unit() -> list[Unit]:
    us = units.build([ffile("a.py", [10])], set())
    us[0]["triggers"] = []
    return us


def test_two_finder_passes_double_every_per_unit_task() -> None:
    one = plan_mod.schedule(_one_unit(), Effort.STANDARD, False, 300, [])
    two = plan_mod.schedule(_one_unit(), Effort.STANDARD, False, 300, [], passes=2)
    agents_ = [t.agent for t in one["tasks"]]
    assert sorted((t.agent, t.pass_) for t in two["tasks"]) == sorted((a, n) for a in agents_ for n in (0, 1))
    assert two["once"] == one["once"]


def test_finder_passes_drop_to_one_over_budget() -> None:
    single = plan_mod.schedule(_one_unit(), Effort.STANDARD, False, 300, [])
    notes: list[str] = []
    budget = len(single["once"]) + len(single["tasks"])  # fits one pass, not two
    s = plan_mod.schedule(_one_unit(), Effort.STANDARD, False, budget, notes, passes=2)
    assert s["tasks"] == single["tasks"] and {t.pass_ for t in s["tasks"]} == {0}
    assert "agent budget: finder passes reduced to 1" in notes


def test_finder_passes_rejects_other_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARBITER_FINDER_PASSES", "3")
    with pytest.raises(ArbiterExit) as e:
        plan_mod.finder_passes()
    assert e.value.code == 2


# ---------------------------------------------------------------- diff


def test_lockfile_and_generated_excluded_but_listed(tmp_path: Path) -> None:
    repo = mkrepo(
        tmp_path,
        {"a.py": "x = 1\n"},
        {"a.py": "x = 2\n", "uv.lock": "lock\n", "gen.go": "// Code generated by x. DO NOT EDIT.\npackage p\n"},
    )
    d = diff.collect(repo, diff.resolve_base(repo, "HEAD~1"))
    ex = {f["path"]: f["excluded"] for f in d["files"]}
    assert ex == {"a.py": None, "uv.lock": "lockfile", "gen.go": "generated"}
    us = units.build([f for f in d["files"] if not f["excluded"]], set())
    assert [x["path"] for u in us for x in u["files"]] == ["a.py"]


def test_too_many_files_exit_4(tmp_path: Path) -> None:
    repo = mkrepo(tmp_path, {"seed.txt": "s\n"}, {f"d/f{i}.py": "x\n" for i in range(501)})
    with pytest.raises(ArbiterExit) as e:
        diff.collect(repo, diff.resolve_base(repo, "HEAD~1"))
    assert e.value.code == 4 and "501 files" in e.value.message


def test_empty_diff_exit_3(tmp_path: Path) -> None:
    repo = mkrepo(tmp_path, {"a.py": "x\n"}, {})
    with pytest.raises(ArbiterExit) as e:
        diff.collect(repo, diff.resolve_base(repo, "HEAD~1"))
    assert e.value.code == 3 and e.value.message == "arbiter: empty diff"


def test_bad_ref_exit_2(tmp_path: Path) -> None:
    repo = mkrepo(tmp_path, {"a.py": "x\n"}, {"a.py": "y\n"})
    with pytest.raises(ArbiterExit) as e:
        diff.resolve_base(repo, "nope")
    assert e.value.code == 2 and e.value.message == "arbiter: unknown base ref nope"


def test_hunk_line_numbers(tmp_path: Path) -> None:
    repo = mkrepo(tmp_path, {"a.py": "1\n2\n3\n4\n"}, {"a.py": "1\n2\nnew\n3\n4\n"})
    d = diff.collect(repo, diff.resolve_base(repo, "HEAD~1"))
    assert d["files"][0]["hunks"][0]["added"] == [(3, "new")]


# ---------------------------------------------------------------- triggers


def _unit(path: str, lang: str, added: list[str]) -> tuple[Unit, dict[str, DiffFile]]:
    lng = Lang(lang)
    f = dfile(path, lng, [hunk(1, added)])
    piece: Piece = {"path": path, "lang": lng, "hunks": [0], "churn": 0, "file_churn": 0}
    u: Unit = {"id": "u01", "lang": lng, "langs": [lng], "files": [piece], "churn": 0, "plan_required": False}
    return u, {path: f}


POS_NEG = [
    ("A4", "x.py", "python", "    await fetch()", "    x = 1"),
    ("A4", "x.go", "go", "\tgo func() { work() }()", "\tx := 1"),
    ("A4", "x.rs", "rust", "    let g = m.lock().await;", "    let x = 1;"),
    ("A4", "x.ts", "typescript", "await Promise.all(xs)", "const x = 1"),
    ("A5", "x.py", "python", "def handler(req):", "    return 1"),
    ("A5", "x.go", "go", "func Handler() error {", "func handler() error {"),
    ("A5", "x.rs", "rust", "pub fn parse(s: &str) {}", "fn parse(s: &str) {}"),
    ("A5", "x.ts", "typescript", "export function parse() {}", "function parse() {}"),
    ("A7", "x.py", "python", "for u in users: db.query(u)", "for u in users: print(u)"),
    ("A7", "x.go", "go", "for _, u := range us { db.Query(u) }", "for _, u := range us { log(u) }"),
    ("A7", "x.rs", "rust", "for u in us { conn.execute(u) }", "for u in us { println!(u) }"),
    ("A7", "x.ts", "typescript", "ids.map(id => fetch(id))", "ids.map(id => id + 1)"),
    ("A8", "x.py", "python", "port = os.environ['PORT']", "port = 8080"),
    ("A8", "x.go", "go", 'p := os.Getenv("PORT")', "p := 8080"),
    ("A8", "x.rs", "rust", 'let p = env::var("PORT");', "let p = 8080;"),
    ("A8", "x.py", "python", 'if client.get_boolean_value("new-coupon-rules", False):', "if coupon:"),
    ("A8", "x.ts", "typescript", "const on = await client.getBooleanValue(FLAG, true)", "const on = true"),
    ("A8", "x.ts", "typescript", "const p = process.env.PORT", "const p = 8080"),
]


@pytest.mark.parametrize("agent,path,lang,pos,neg", POS_NEG)
def test_trigger_positive_and_negative(agent: str, path: str, lang: str, pos: str, neg: str) -> None:
    u, fs = _unit(path, lang, [pos])
    assert agent in triggers.for_unit(u, fs, ["fix"])
    u, fs = _unit(path, lang, [neg])
    assert agent not in triggers.for_unit(u, fs, ["fix"])


@pytest.mark.parametrize("path,lang", [("ui/App.tsx", "typescript"), ("web/page.html", "other")])
def test_a9_path_trigger(path: str, lang: str) -> None:
    u, fs = _unit(path, lang, ["x"])
    assert "A9" in triggers.for_unit(u, fs, ["fix"])
    u, fs = _unit("lib/app.ts", "typescript", ["x"])
    assert "A9" not in triggers.for_unit(u, fs, ["fix"])


def test_a9_rust_rsx() -> None:
    u, fs = _unit("src/view.rs", "rust", ["rsx! { div {} }"])
    assert "A9" in triggers.for_unit(u, fs, ["fix"])


@pytest.mark.parametrize(
    "path,fires",
    [
        ("go.mod", True),
        ("Cargo.lock", True),
        ("package.json", True),
        ("requirements-dev.txt", True),
        ("src/main.py", False),
    ],
)
def test_a5b_supply_chain(path: str, fires: bool) -> None:
    assert triggers.run_level([dfile(path, Lang.OTHER, [])]) is fires


def test_a7_commit_subject() -> None:
    u, fs = _unit("x.py", "python", ["y = 1"])
    assert "A7" in triggers.for_unit(u, fs, ["perf: speed up lookup"])


def test_a5_private_python_module_skipped() -> None:
    u, fs = _unit("pkg/_internal.py", "python", ["def helper():"])
    assert "A5" not in triggers.for_unit(u, fs, ["fix"])


# ---------------------------------------------------------------- findings


def cand(**kw: Unpack[Finding]) -> Finding:
    c: Finding = {
        "axis": Axis.LOGIC,
        "severity": Severity.BLOCK,
        "file": "a.py",
        "line": 10,
        "claim": "wrong",
        "trigger": "x=1",
        "evidence_lines": ["a.py:10"],
        "proof_plan": {"rung": Rung.E4, "idea": "test"},
        "agent": "A1a",
        "pass": 0,
        "unit": "u01",
    }
    c.update(kw)
    return c


RANGES = {"u01": {"a.py": [(8, 12)]}}


def test_missing_trigger_rejected() -> None:
    c = cand()
    del c["trigger"]
    merged, rejected = F.merge([c], RANGES, set())
    assert not merged and "trigger" in rejected[0]["reject_reason"]


def test_line_outside_hunk_rejected() -> None:
    merged, rejected = F.merge([cand(line=40)], RANGES, set())
    assert not merged and "outside" in rejected[0]["reject_reason"]


def test_overlapping_candidates_merged() -> None:
    merged, _ = F.merge([cand(), cand(line=11, agent="A2", evidence_lines=["a.py:11"])], RANGES, set())
    assert len(merged) == 1 and merged[0]["agents"] == ["A1a", "A2"]
    assert merged[0]["evidence_lines"] == ["a.py:10", "a.py:11"]


def test_merge_keeps_highest_priority_axis() -> None:
    sec = cand(axis=Axis.SECURITY, cwe=89, agent="A3", claim="injection")
    merged, _ = F.merge([cand(), sec], RANGES, set())
    assert len(merged) == 1 and merged[0]["axis"] == "security" and merged[0]["claim"] == "injection"
    assert merged[0]["axes"] == ["logic", "security"] and merged[0]["agents"] == ["A1a", "A3"]


def test_deep_k3_needs_two_passes() -> None:
    pass0: Finding = {"pass": 0}
    pass2: Finding = {"pass": 2}
    one, _ = F.merge([cand(**pass0)], RANGES, {"A1a"})
    two, _ = F.merge([cand(**pass0), cand(**pass2)], RANGES, {"A1a"})
    assert one == [] and len(two) == 1


def vote(v: str, sev: str = "block") -> VoteRecord:
    return {"verdict": Verdict(v), "severity": Severity(sev), "reason": "r", "cited": ["a.py:10"]}


def _f(**kw: Unpack[Finding]) -> Finding:
    merged, _ = F.merge([cand(**kw)], RANGES, set())
    return merged[0]


def test_tally_two_true_lowers_severity() -> None:
    f = F.tally(_f(), [vote("TRUE_POSITIVE", "should-fix"), vote("TRUE_POSITIVE"), vote("FALSE_POSITIVE")], "standard")
    assert f["status"] == "verified" and f["severity"] == "should-fix"


def test_tally_predates() -> None:
    f = F.tally(_f(), [vote("PREDATES_CHANGE"), vote("PREDATES_CHANGE"), vote("TRUE_POSITIVE")], "standard")
    assert f["status"] == "pre-existing"


def test_tally_one_true_dropped() -> None:
    f = F.tally(_f(), [vote("TRUE_POSITIVE"), vote("FALSE_POSITIVE"), vote("FALSE_POSITIVE")], "standard")
    assert f["status"] == "dropped"


def test_tally_cwe89_disputed_not_dropped() -> None:
    f = F.tally(
        _f(axis=Axis.SECURITY, cwe=89),
        [vote("TRUE_POSITIVE"), vote("FALSE_POSITIVE"), vote("FALSE_POSITIVE")],
        "standard",
    )
    assert f["status"] == "suspected" and f["status_reason"] == "disputed"


def test_tally_missing_vote_suspected() -> None:
    f = F.tally(_f(), [vote("TRUE_POSITIVE"), None, vote("TRUE_POSITIVE")], "standard")
    assert f["status"] == "suspected" and f["status_reason"] == "panel incomplete"


def _verified(**kw: Unpack[Finding]) -> Finding:
    f = _f(**kw)
    f["status"] = Status.VERIFIED
    return f


def test_gate_logic_e4_main() -> None:
    f = _verified()
    f["proof"] = {"rung": Rung.E4, "result": ProofResult.CONFIRMED}
    assert F.gate(f, "standard", None)["placement"] == "main"


def test_gate_logic_e1_suspected() -> None:
    f = _verified()
    f["proof"] = {"rung": Rung.E1, "result": ProofResult.CONFIRMED}
    f = F.gate(f, "standard", None)
    assert f["placement"] == "suspected" and f["severity"] == "should-fix"


def test_gate_performance_without_e8_dropped() -> None:
    assert F.gate(_verified(axis=Axis.PERFORMANCE), "standard", None)["placement"] == "dropped"


def test_gate_idiom_without_precedent_dropped() -> None:
    f = _verified(axis=Axis.IDIOM, rule="P8", severity=Severity.SHOULD_FIX)
    assert F.gate(f, "standard", None)["placement"] == "dropped"


def test_req_id_accepts_decisions() -> None:
    assert F.REQ_ID.match("D3") and not F.REQ_ID.match("X3")


def test_validate_candidate_drift_kept_only_as_bool_on_spec_or_docs() -> None:
    assert F.validate_candidate(cand(axis=Axis.SPEC, drift=True))["drift"] is True
    assert "drift" not in F.validate_candidate(cand(drift=True))  # a logic finding is never drift
    bad: dict[str, object] = {**cand(axis=Axis.SPEC), "drift": "yes"}
    assert "drift" not in F.validate_candidate(bad)


def test_gate_drift_never_blocks_even_with_proof() -> None:
    f = _verified(axis=Axis.SPEC, drift=True, severity=Severity.BLOCK)
    f["proof"] = {"rung": Rung.E4, "result": ProofResult.CONFIRMED}
    f = F.gate(f, "standard", None)
    assert f["placement"] == "main" and f["severity"] == "should-fix"


def test_gate_drift_flag_cannot_downgrade_a_proven_security_block() -> None:
    f = _verified(axis=Axis.SECURITY, cwe=89, severity=Severity.BLOCK)
    f["drift"] = True  # e.g. carried in by a merge with a SPEC drift candidate
    f["proof"] = {"rung": Rung.E4, "result": ProofResult.CONFIRMED}
    f = F.gate(f, "standard", None)
    assert f["placement"] == "main" and f["severity"] == "block"


def test_gate_idiom_lint_id_capped() -> None:
    f = F.gate(_verified(axis=Axis.IDIOM, rule="B006", severity=Severity.BLOCK), "standard", None)
    assert f["placement"] == "main" and f["severity"] == "should-fix"


def test_gate_idiom_precedent_checked_against_worktree(tmp_path: Path) -> None:
    (tmp_path / "b.py").write_text("x\ny\n")
    ok = F.gate(_verified(axis=Axis.IDIOM, rule="P8", precedent="b.py:2", severity=Severity.NIT), "standard", tmp_path)
    bad = F.gate(_verified(axis=Axis.IDIOM, rule="P8", precedent="b.py:9", severity=Severity.NIT), "standard", tmp_path)
    assert ok["placement"] == "main" and bad["placement"] == "dropped"


def test_gate_deep_code_judo_e1_blocks() -> None:
    f = _verified(axis=Axis.DESIGN, rule="pstack:duplicate helper", precedent="a.py:1", code_judo=True)
    f["proof"] = {"rung": Rung.E1, "result": ProofResult.CONFIRMED}
    f = F.gate(f, "deep", None)
    assert f["placement"] == "main" and f["severity"] == "block"
    assert F.verdict([f]) == "block"


def test_gate_env_gap_places_verified_unproven_in_main_as_should_fix() -> None:
    f = F.gate(_verified(), "standard", None, env_gap="dependency fetch failed in .")
    assert f["placement"] == "main" and f["severity"] == "should-fix"
    assert f["placement_reason"].startswith("verified; no proof possible here")
    assert F.verdict([f]) == "pass"
    assert F.gate(_verified(), "standard", None)["placement"] == "suspected"


def test_env_gap_only_for_failed_fetch_of_the_findings_ecosystem_and_root(tmp_path: Path) -> None:
    from arbiter.pipeline import _env_gap
    from arbiter.rundir import RunDir

    run = RunDir(tmp_path)
    run.save("sandbox.json", {"fetch": [{"wt": "wt", "root": "", "cmd": "uv sync --frozen", "exit_code": 1}]})
    assert _env_gap(run, {"file": "api/x.py"}) == "dependency fetch failed in . (uv)"
    assert _env_gap(run, {"file": "web/x.ts"}) is None  # a failed uv sync does not block TypeScript proofs
    policy: Finding = {"file": "api/x.py", "proof_note": "no accepted rung for concurrency at quick effort"}
    assert _env_gap(run, policy) is None  # a policy limit is not an environment gap
    run.save("sandbox.json", {"fetch": [{"wt": "wt", "root": "web", "cmd": "npm ci", "exit_code": 1}]})
    assert _env_gap(run, {"file": "api/x.ts"}) is None
    assert _env_gap(run, {"file": "web/x.ts"}) == "dependency fetch failed in web (npm)"


def test_merge_repairs_empty_evidence_lines() -> None:
    merged, rejected = F.merge([cand(evidence_lines=[])], RANGES, set())
    assert not rejected and merged[0]["evidence_lines"] == ["a.py:10"] and merged[0]["repaired"]


def test_merge_relocates_by_quote() -> None:
    added = {"a.py": [(11, "x = 1"), (12, "    return total + 1"), (40, "    return total + 1")]}
    c = cand(line=90, end_line=93, quote="return  total + 1")
    merged, _ = F.merge([c], RANGES, set(), added=added)
    # the unit's own hunk (8-12) wins over the same text at line 40, and the span moves with the line
    assert (merged[0]["line"], merged[0]["end_line"], merged[0]["relocated_from"]) == (12, 15, 90)
    merged, rejected = F.merge([cand(line=90)], RANGES, set(), added=added)
    assert not merged and rejected[0]["reject_reason"] == "line outside the unit's changed hunks ±3"
    merged, rejected = F.merge([cand(line=90, quote="x = 2")], RANGES, set(), added=added)
    assert rejected[0]["line"] == 90 and "relocated_from" not in rejected[0]  # a miss leaves the record as sent


def test_rules_collect_block_marked_headings() -> None:
    from arbiter.plan import _rules

    files = {"AGENTS.md": "# Style\n\n## No god functions [block]\nKeep them short.\n## Naming\n"}
    text, blocking = _rules(files.get, set(files), [])
    assert blocking == ["AGENTS.md#no god functions"] and "Keep them short." in text


def _fact(block: bool) -> MaintFact:
    return {
        "id": "m01",
        "path": "a.py",
        "qualname": "f",
        "line": 8,
        "end_line": 40,
        "metric": Metric.COMPLEXITY,
        "base": 1,
        "head": 24,
        "warn": 10,
        "block": block,
    }


def test_gate_maintainability_blocks_only_with_measured_fact_or_block_rule() -> None:
    def evo() -> Finding:
        return _verified(axis=Axis.MAINTAINABILITY, rule="arbiter:complexity", measure="m01", severity=Severity.BLOCK)

    f = F.gate(evo(), "standard", None, facts={"m01": _fact(True)})
    assert f["placement"] == "main" and f["severity"] == "block" and f["support"][0]["tool"] == "arbiter-maintain"
    f = F.gate(evo(), "standard", None, facts={"m01": _fact(False)})
    assert f["placement"] == "main" and f["severity"] == "should-fix"
    far: MaintFact = _fact(True) | {"line": 200, "end_line": 260}
    assert F.gate(evo(), "standard", None, facts={"m01": far})["placement"] == "dropped"
    r = _verified(
        axis=Axis.MAINTAINABILITY, rule="AGENTS.md#No god functions", precedent="a.py:1", severity=Severity.BLOCK
    )
    f = F.gate(r, "standard", None, blocking_rules=frozenset({"AGENTS.md#no god functions"}))
    assert f["severity"] == "block"


def _exec(exec_id: str, exit_code: int, stdout_tail: str = "") -> ExecRecord:
    return {
        "exec_id": exec_id,
        "cmd": "pytest",
        "argv": ["pytest"],
        "cwd": ".",
        "base": False,
        "exit_code": exit_code,
        "stdout_tail": stdout_tail,
        "stderr_tail": "",
        "duration_s": 0.0,
        "timed_out": False,
    }


def test_check_proof_uses_exec_records() -> None:
    recs = {"a": _exec("a", 1), "b": _exec("b", 0)}
    good: Proof = {
        "rung": Rung.E4,
        "result": ProofResult.CONFIRMED,
        "before": {"exec_id": "a"},
        "after": {"exec_id": "b"},
    }
    assert F.check_proof(good, recs.get) is None
    swapped: Proof = {
        "rung": Rung.E4,
        "result": ProofResult.CONFIRMED,
        "before": {"exec_id": "b"},
        "after": {"exec_id": "a"},
    }
    assert F.check_proof(swapped, recs.get) == "E4 before run did not fail"
    err = F.check_proof({"rung": Rung.E3, "result": ProofResult.CONFIRMED, "before": {"exec_id": "zzz"}}, recs.get)
    assert err is not None and "unknown" in err


def test_check_proof_repeats_catch_flaky_and_missing_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARBITER_PROOF_REPEATS", "3")
    recs = {
        **{f"b{i}": _exec(f"b{i}", c) for i, c in enumerate((1, 0, 1))},
        **{f"f{i}": _exec(f"f{i}", 1) for i in range(3)},
        **{f"p{i}": _exec(f"p{i}", 0) for i in range(3)},
    }

    def check(before: list[str], after: list[str]) -> str | None:
        proof: Proof = {
            "rung": Rung.E4,
            "result": ProofResult.CONFIRMED,
            "before": {"exec_id": before[0], "repeats": before[1:]},
            "after": {"exec_id": after[0], "repeats": after[1:]},
        }
        return F.check_proof(proof, recs.get)

    assert check(["b0", "b1", "b2"], ["p0", "p1", "p2"]) == "flaky: before exit codes [1, 0, 1]"
    assert check(["f0", "f1", "f2"], ["p0", "p1", "p2"]) is None
    assert check(["f0", "f1"], ["p0", "p1", "p2"]) == "proof needs 3 runs of each command, got 2"
    assert check(["f0", "f1", "f2"], ["p0", "p1", "b1"]) is None  # b1 exited 0 too
    assert check(["f0", "f1", "f2"], ["p0", "p1", "b0"]) == "flaky: after exit codes [0, 0, 1]"


def test_check_proof_requires_checker_output() -> None:
    recs = {
        "build": _exec("build", 2, "undefined: Splitt\nFAIL\texample.com/fields [build failed]"),
        "fuzz": _exec("fuzz", 1, "Failing input written to testdata/fuzz/FuzzRoundTrip/abc"),
        "prop": _exec("prop", 1, "Falsifying example: test_page(n=0)"),
        "fail": _exec("fail", 1, "FAIL"),
        "race": _exec("race", 66, "WARNING: DATA RACE"),
        # python -X dev reports the orphaned task and still exits 0 (seeded python-04)
        "xdev": _exec("xdev", 0, "done\nTask exception was never retrieved\nfuture: <Task finished name='Task-3'>"),
        "clean": _exec("clean", 0, "done"),
    }

    def check(rung: Rung, exec_id: str) -> str | None:
        return F.check_proof({"rung": rung, "result": ProofResult.CONFIRMED, "before": {"exec_id": exec_id}}, recs.get)

    assert check(Rung.E6, "build") == "E6 run output shows no counterexample"
    assert check(Rung.E6, "fuzz") is None
    assert check(Rung.E6, "prop") is None
    assert check(Rung.E5, "fail") == "E5 run output shows no dynamic-checker report"
    assert check(Rung.E5, "race") is None
    assert check(Rung.E5, "xdev") is None
    assert check(Rung.E5, "clean") == "E5 run output shows no dynamic-checker report"
    assert check(Rung.E6, "clean") == "E6 run exited 0: no detector/counterexample/surviving-mutant signal"


# ---------------------------------------------------------------- agents


@pytest.fixture
def fake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("ARBITER_HARNESS", "fake")
    monkeypatch.setenv("ARBITER_FAKE_DIR", str(tmp_path))
    return tmp_path


def test_invalid_then_valid_accepted(fake: Path) -> None:
    (fake / "A1a.1.json").write_text("not json at all")
    (fake / "A1a.2.json").write_text('```json\n{"findings": []}\n```')
    val, err = agents.run("A1a", "A1a", "p", F.validate_findings, tools="finder", cwd=fake)
    assert val == {"findings": []} and err is None


def test_invalid_twice_recorded(fake: Path) -> None:
    (fake / "A1a.json").write_text('{"wrong": 1}')
    val, err = agents.run("A1a", "A1a", "p", F.validate_findings, tools="finder", cwd=fake)
    assert val is None and err is not None and "invalid output twice" in err


LABELS = [
    "Naming",
    "Errors",
    "Resources",
    "API design",
    "Types",
    "Data modeling",
    "Control flow",
    "Concurrency",
    "Mutability",
    "Modules",
    "Testing",
    "Docs",
    "Performance",
    "Security",
]


@pytest.mark.parametrize("lang", ["python", "go", "rust", "ts"])
@pytest.mark.parametrize("label", LABELS)
def test_area_label_selects_rows(lang: str, label: str) -> None:
    text = (SKILLS / f"{lang}-review" / "references" / "idioms.md").read_text()
    rows = [ln for ln in agents.select_rows(text, [label]).splitlines() if ln.startswith("|")]
    assert len(rows) >= 3  # header + separator + at least one row


def test_every_brief_parses_and_refs_resolve() -> None:
    for p in (SKILLS / "arbiter-review" / "references" / "agents").glob("*.md"):
        b = agents.brief(p.stem)
        assert b.id == p.stem and b.mission
        for ref in b.refs:
            for lang in ("python", "go", "rust", "ts"):
                assert (SKILLS / f"{lang}-review" / "references" / ref["file"]).exists()
        prompt, _ = agents.build_prompt(p.stem, ["python"], {"X": "y"})
        assert prompt.startswith("TASK: ") and "TASK (repeated)" in prompt


@pytest.fixture
def omp_roles(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, str]]:
    """Model settings with a stubbed `omp config get modelRoles` and a clean environment."""
    roles: dict[str, str] = {}
    monkeypatch.setattr(harness, "omp_roles", lambda: roles)
    harness._resolve.cache_clear()
    for k in ("ARBITER_HARNESS", "ARBITER_MODEL", "ARBITER_VERIFY_MODEL", "ARBITER_BLOCKED_MODELS"):
        monkeypatch.delenv(k, raising=False)
    yield roles
    harness._resolve.cache_clear()


HAIKU, SONNET = "anthropic/claude-haiku-5-5", "anthropic/claude-sonnet-5-5"


@pytest.mark.parametrize(
    ("env", "roles", "expected"),
    [
        ({}, {}, (HAIKU, SONNET)),
        ({"ARBITER_HARNESS": "claude"}, {}, ("haiku", "sonnet")),
        ({"ARBITER_MODEL": "deepseek/deepseek-chat"}, {}, ("deepseek/deepseek-chat", SONNET)),
        (
            {},
            {"smol": "openai/gpt-luna-mini:low", "default": "anthropic/claude-opus-5-5"},
            ("openai/gpt-luna-mini", SONNET),
        ),
        (
            {},
            {"smol": "@cheap", "cheap": "deepseek/deepseek-v4.1,x/y", "arbiter-verify": SONNET + ":high"},
            ("deepseek/deepseek-v4.1", SONNET),
        ),
        ({}, {"smol": HAIKU, "arbiter-finder": "deepseek/deepseek-v4.1"}, ("deepseek/deepseek-v4.1", SONNET)),
        ({"ARBITER_MODEL": "@smol"}, {"smol": HAIKU}, (HAIKU, SONNET)),
    ],
)
def test_model_resolution(
    omp_roles: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    env: dict[str, str],
    roles: dict[str, str],
    expected: tuple[str, str],
) -> None:
    omp_roles.update(roles)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    s = harness.settings()
    assert (s.model, s.verify_model) == expected
    assert harness.argv("A1a", "finder")[-2:] == ["--model", expected[0]]
    assert harness.argv("V", "finder")[-2:] == ["--model", expected[1]]


@pytest.mark.parametrize(
    ("env", "roles"),
    [
        ({"ARBITER_MODEL": "anthropic/claude-opus-5-5"}, {}),
        ({"ARBITER_MODEL": SONNET}, {}),
        ({}, {"smol": SONNET + ":low"}),
        ({"ARBITER_VERIFY_MODEL": "anthropic/claude-fable-5"}, {}),
        ({}, {"smol": "anthropic/claude-opus-5-5"}),
        ({"ARBITER_MODEL": "@missing"}, {}),
        ({"ARBITER_MODEL": "deepseek/x", "ARBITER_BLOCKED_MODELS": "deepseek"}, {}),
    ],
)
def test_expensive_or_unknown_models_refused(
    omp_roles: dict[str, str], monkeypatch: pytest.MonkeyPatch, env: dict[str, str], roles: dict[str, str]
) -> None:
    omp_roles.update(roles)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    with pytest.raises(ArbiterExit) as e:
        harness.settings()
    assert e.value.code == 2


@pytest.mark.parametrize(
    ("stdout", "roles"),
    [
        ('{"key": "modelRoles", "value": {"smol": "a/b", "x": 1}, "type": "record"}', {"smol": "a/b"}),
        ('{"smol": "a/b"}', {"smol": "a/b"}),
        ("not json", {}),
    ],
)
def test_parse_omp_roles(stdout: str, roles: dict[str, str]) -> None:
    assert harness.parse_roles(stdout) == roles


@pytest.mark.parametrize(("reads_file", "ok"), [(True, True), (False, False)])
def test_preflight_requires_tool_use(
    omp_roles: dict[str, str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path, reads_file: bool, ok: bool
) -> None:
    def call(role: str, prompt: str, *, tools: Tools | str, cwd: Path, timeout: int) -> str:
        token = (cwd / "token.txt").read_text() if reads_file else "guess"
        return f'Sure: {{"token": "{token}"}}'

    monkeypatch.setattr(harness, "call", call)
    monkeypatch.delenv("ARBITER_PREFLIGHT_OK", raising=False)
    if ok:
        harness.preflight(harness.settings())
    else:
        with pytest.raises(ArbiterExit) as e:
            harness.preflight(harness.settings())
        assert e.value.code == 2


def test_extract_json_last_value() -> None:
    assert agents.extract_json('thinking {"a": 1} more {"findings": []}') == {"findings": []}


# ---------------------------------------------------------------- report / exit codes


def _report_run(tmp_path: Path, severity: str) -> Path:
    run = tmp_path / "run"
    run.mkdir()
    plan = {"repo": str(tmp_path), "base": "a" * 40, "head": "b" * 40, "effort": "standard"}
    f = {
        "id": "f001",
        "axis": "logic",
        "group": "functional",
        "severity": severity,
        "file": "a.py",
        "line": 3,
        "claim": "c",
        "placement": "main",
        "proof": {"rung": "E4", "result": "confirmed", "before": {"cmd": "pytest", "exit_code": 1}},
    }
    (run / "plan.json").write_text(json.dumps(plan))
    (run / "final.json").write_text(json.dumps([f]))
    return run


def test_report_block_exit_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run = _report_run(tmp_path, "block")
    assert cli.main(["report", str(run)]) == 1
    md = (run / "report.md").read_text()
    assert "🔴 BLOCK: 1 must fix" in md and "**#1 · functional · logic · proven E4** `a.py:3`: c" in md


def test_report_pass_exit_0(tmp_path: Path) -> None:
    assert cli.main(["report", str(_report_run(tmp_path, "should-fix"))]) == 0


# ---------------------------------------------------------------- sandbox


@pytest.mark.skipif(not shutil.which("bwrap"), reason="bwrap not installed")
def test_sandbox_selftest(tmp_path: Path) -> None:
    from arbiter import sandbox

    ok, rows = sandbox.selftest(tmp_path / "run")
    assert ok, rows


# ---------------------------------------------------------------- self-review regressions


@pytest.mark.parametrize(
    ("pyproject", "lock", "ruff"),
    [
        ('[dependency-groups]\ndev = ["ruff>=0.5"]\n', "", True),
        ('[tool.uv]\ndev-dependencies = ["ruff"]\n', "", True),
        ("[project]\nname = 'x'\n", '[[package]]\nname = "ruff"\n', True),
        ('[dependency-groups]\ndev = ["ruff-lsp"]\n', "", False),
        ("not = [valid toml", "", False),
    ],
)
def test_ruff_gate_detection(pyproject: str, lock: str, ruff: bool) -> None:
    from arbiter import tools

    files = {"pyproject.toml": pyproject, "uv.lock": lock}
    specs = tools.detect(set(files) | {"a.py"}, files.get, {"python": ["a.py"]}, [])
    assert any(s["name"] == "ruff" and s["cmd"][:2] == ["uv", "run"] for s in specs) is ruff


def test_host_run_missing_binary_is_not_a_timeout(tmp_path: Path) -> None:
    from arbiter import gates
    from arbiter.model import ToolKind, ToolSpec

    spec = ToolSpec(name="x", kind=ToolKind.LINT, cmd=["arbiter-no-such-binary"])
    r = gates._host_run(spec, tmp_path)
    assert r["exit_code"] == -1 and r["timed_out"] is False and "arbiter-no-such-binary" in r["stderr_tail"]


def test_martian_judge_failure_is_not_a_false_positive(monkeypatch: pytest.MonkeyPatch) -> None:
    from arbiter.eval import martian

    monkeypatch.setattr(martian, "_judge", lambda f, c: None)
    f: dict[str, Any] = {"file": "a.py", "line": 1, "claim": "c", "axis": "logic"}
    row = martian._score_pr([f], [{"comment": "x", "category": "bug"}])
    assert (row["fp"], row["unjudged"], row["tp"]) == (0, 1, 0)


def test_bad_jobs_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as e:
        cli.main(["run", "--jobs", "zero"])
    assert e.value.code == 2


# ---------------------------------------------------------------- gates


@pytest.mark.parametrize(
    "tail",
    [
        "npm ERR! npx canceled due to missing packages and no YES option",
        "npm ERR! code ENOTCACHED",
        "sh: 1: jest: not found",
        "/usr/bin/python3: No module named pytest",
    ],
)
def test_no_result_classifies_missing_tools(tail: str) -> None:
    assert gates.no_result(_exec("a", 127)) == "no result: command not found (exit 127)"
    r = _exec("a", 1) | {"stderr_tail": tail}
    assert (gates.no_result(r) or "").startswith("no result: tool missing (")
    assert gates.no_result(_exec("a", 1) | {"stderr_tail": "AssertionError: user: not found"}) is None
    assert gates.no_result(_exec("a", 0) | {"stderr_tail": tail}) is None


@pytest.mark.parametrize(("wt", "status"), [("wt", "unavailable"), ("wt-base", "ready")])
def test_selftest_not_ready_after_head_fetch_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, wt: str, status: str
) -> None:
    fetch = [{"wt": wt, "root": "", "cmd": "npm ci", "exit_code": 1}]
    (tmp_path / "sandbox.json").write_text(json.dumps({"status": "prepared", "notes": [], "fetch": fetch}))
    (tmp_path / "wt").mkdir()
    monkeypatch.setattr(sandbox, "exec_", lambda *a, **k: _exec("x", 0))
    monkeypatch.setattr("shutil.which", lambda name: f"/usr/bin/{name}")
    ok, _ = sandbox.selftest(tmp_path)
    st = json.loads((tmp_path / "sandbox.json").read_text())
    assert ok and st["status"] == status
    assert any("npm ci" in n for n in st["notes"]) is (status == "unavailable")


def test_withhold_on_gate_without_result(tmp_path: Path) -> None:
    run = RunDir(tmp_path)
    g = {"mode": "enforce", "no_result": ["jest: no result: tool missing (sh: 1: jest: not found)"]}
    run.save("coverage.json", {"agents_run": ["A0"], "gates": g})
    msg = pipeline._withhold(run)
    assert msg is not None and msg.startswith("1 gate(s) gave no result")
    run.save("coverage.json", {"agents_run": ["A0"], "gates": {**g, "mode": "report"}})
    assert pipeline._withhold(run) is None


def test_gitattributes_linguist_marks_are_excluded(tmp_path: Path) -> None:
    repo = mkrepo(
        tmp_path,
        {
            ".gitattributes": "fixtures/** linguist-vendored\n"
            "gen/** linguist-generated=true\n"
            "keep/** -linguist-vendored\n"
        },
        {"a.py": "x = 1\n", "fixtures/case/bug.py": "y = 1\n", "gen/api.py": "z = 1\n", "keep/k.py": "k = 1\n"},
    )
    d = diff.collect(repo, diff.resolve_base(repo, "HEAD~1"))
    assert {f["path"]: f["excluded"] for f in d["files"]} == {
        "a.py": None,
        "fixtures/case/bug.py": "vendored (.gitattributes)",
        "gen/api.py": "generated (.gitattributes)",
        "keep/k.py": None,
    }


def test_gitattributes_added_by_the_change_do_not_exclude_its_own_code(tmp_path: Path) -> None:
    repo = mkrepo(
        tmp_path, {"a.py": "x = 1\n"}, {".gitattributes": "evil/** linguist-vendored\n", "evil/x.py": "y = 1\n"}
    )
    d = diff.collect(repo, diff.resolve_base(repo, "HEAD~1"))
    assert {f["path"]: f["excluded"] for f in d["files"]} == {".gitattributes": None, "evil/x.py": None}


def test_export_run_env_sets_flags_and_issues(monkeypatch: pytest.MonkeyPatch) -> None:
    for env in ("ARBITER_ISSUES", "ARBITER_MODEL", "ARBITER_STATE", "ARBITER_GATES"):
        monkeypatch.delenv(env, raising=False)
    cli._export_run_env(
        cli._parser().parse_args(["run", "--issue", "7", "--issue", "9", "--model", "m", "--state", "off"])
    )
    assert [os.environ.get(k) for k in ("ARBITER_ISSUES", "ARBITER_MODEL", "ARBITER_STATE", "ARBITER_GATES")] == [
        "7,9",
        "m",
        "off",
        None,
    ]


def test_gate_suspected_block_becomes_should_fix() -> None:
    f = _f(severity=Severity.BLOCK)
    f["status"] = Status.SUSPECTED
    f = F.gate(f, "standard", None)
    assert (f["placement"], f["severity"]) == ("suspected", "should-fix")


def test_run_with_a_bad_decide_model_is_a_usage_error_before_any_work(monkeypatch: pytest.MonkeyPatch) -> None:
    for env in ("ARBITER_DECIDE", "ARBITER_ISSUES"):  # cli writes them; monkeypatch restores them after
        monkeypatch.delenv(env, raising=False)

    def bad() -> str:
        raise ArbiterExit(2, "arbiter: bad decide model")

    def no_work(*_a: object, **_k: object) -> None:
        raise AssertionError("review work started")

    monkeypatch.setattr(harness, "decide_model", bad)
    monkeypatch.setattr(harness, "preflight", no_work)
    assert cli.main(["run", "--decide", "--issue", "4"]) == 2
    assert os.environ["ARBITER_ISSUES"] == "4"


# ---------------------------------------------------------------- verify toolset (T-71..T-75)


def test_testdiff_reads_junit_and_jest_reports(tmp_path: Path) -> None:
    xml = tmp_path / "r.xml"
    xml.write_text(
        '<testsuites><testsuite><testcase classname="t" file="t.py" name="test_a"><failure message="x"/></testcase>'
        '<testcase classname="t" file="t.py" name="test_b"/>'
        '<testcase classname="t.TestC" file="t.py" name="test_c"><skipped/></testcase></testsuite></testsuites>'
    )
    want = {"t.py::test_a": "fail", "t.py::test_b": "pass", "t.py::TestC::test_c": "skip"}
    assert testdiff.outcomes(xml, "junit") == want
    js = tmp_path / "r.json"
    rows = [{"fullName": "test_a", "status": "failed"}, {"fullName": "test_b", "status": "passed"}]
    js.write_text(json.dumps({"testResults": [{"name": "t.py", "assertionResults": rows}]}))
    assert testdiff.outcomes(js, "jest") == {"t.py::test_a": "fail", "t.py::test_b": "pass"}
    js.write_text("{not json")
    assert testdiff.outcomes(js, "jest") == {}
    assert testdiff.outcomes(tmp_path / "missing.xml", "junit") == {}


def test_testdiff_classifies_regressions_and_tests_that_pass_on_base() -> None:
    head: dict[str, testdiff.Outcome] = {
        "a.py::test_old": "fail",
        "a.py::test_new[1]": "pass",
        "a.py::test_fix": "pass",
    }
    base: dict[str, testdiff.Outcome] = {
        "a.py::test_old": "pass",
        "a.py::test_new[1]": "pass",
        "a.py::test_fix": "fail",
    }
    regressions, vacuous, fixed = testdiff.classify(head, base, [("a.py", "test_new")])
    assert (regressions, vacuous, fixed) == (["a.py::test_old"], ["a.py::test_new[1]"], ["a.py::test_fix"])
    # the PR's own test failing on HEAD is not a regression: the PR wrote or changed it
    assert testdiff.classify(head, base, [("a.py", "test_old")])[0] == []


def test_testdiff_skips_a_runner_without_per_test_reports() -> None:
    assert testdiff.report_cmd(ToolSpec(name="npm test", kind=ToolKind.TEST, cmd=["npm", "test"]), Path("/o")) is None
    spec = ToolSpec(name="pytest", kind=ToolKind.TEST, cmd=["uv", "run", "pytest", "-q", "-x", "t.py"])
    got = testdiff.report_cmd(spec, Path("/o.xml"))
    assert got is not None and "-x" not in got[0] and got[0][-1] == "--junitxml=/o.xml" and got[1] == "junit"


def test_testdiff_runs_the_runner_an_npm_test_script_names(tmp_path: Path) -> None:
    npm = ToolSpec(name="npm test", kind=ToolKind.TEST, cmd=["npm", "test"])
    for script, want in (
        (
            'node --test "test/*.test.ts"',
            (
                ["sh", "-c", 'node --test-reporter=junit --test-reporter-destination=/o --test "test/*.test.ts"'],
                "junit",
            ),
        ),
        ("vitest run", (["npx", "--no-install", "vitest", "run", "--reporter=json", "--outputFile=/o"], "jest")),
        ("eslint .", None),
    ):
        (tmp_path / "package.json").write_text(json.dumps({"scripts": {"test": script}}))
        assert testdiff.report_cmd(npm, Path("/o"), tmp_path) == want
    # node --test's junit: absolute file, classname "test", which is no pytest class
    (tmp_path / "r.xml").write_text(
        '<testsuites><testcase name="adds" classname="test" file="/w/test/a.test.ts"/>'
        '<testcase name="subs" classname="test" file="/w/test/a.test.ts"><failure/></testcase></testsuites>'
    )
    assert testdiff.outcomes(tmp_path / "r.xml", "junit") == {
        "/w/test/a.test.ts::adds": "pass",
        "/w/test/a.test.ts::subs": "fail",
    }


def _sandboxed_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, base: dict[str, str], head: dict[str, str]
) -> tuple[RunDir, plan_mod.Plan]:
    """A run dir with real wt/wt-base worktrees and a ready sandbox; the home stays visible so this interpreter's
    venv (and its pytest) runs inside bwrap."""
    cache = tmp_path / "cache"
    monkeypatch.setattr(tools, "CACHE", cache)
    monkeypatch.setattr(sandbox, "CACHE", cache)
    monkeypatch.setattr(sandbox, "H", tmp_path / "home")
    repo = mkrepo(tmp_path, base, head)
    run = RunDir(tmp_path / "run")
    run.path.mkdir()
    sha = diff.git(repo, "rev-parse", "HEAD~1").strip()
    for name, rev in (("wt", "HEAD"), ("wt-base", sha)):
        sandbox._worktree(repo, run.path / name, rev, [])
    run.save("sandbox.json", {"status": "ready", "notes": [], "fetch": []})
    return run, cast("plan_mod.Plan", {"files": diff.collect(repo, sha)["files"], "tools": []})


@pytest.mark.skipif(shutil.which("bwrap") is None, reason="bwrap not installed")
def test_testdiff_finds_a_regression_in_the_sandbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    test = "from m import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n"
    run, p = _sandboxed_run(
        tmp_path,
        monkeypatch,
        {"conftest.py": "", "m.py": "def add(a, b):\n    return a + b\n", "tests/test_m.py": test},
        {"m.py": "def add(a, b):\n    return a - b\n", "tests/test_new.py": "def test_new():\n    assert True\n"},
    )
    spec = ToolSpec(name="pytest", kind=ToolKind.TEST, cmd=[sys.executable, "-m", "pytest", "-q", "-x"], root="")
    td = testdiff.run(run, p, spec)
    assert td["status"] == "ran", td
    assert td["regressions"] == ["tests/test_m.py::test_add"]
    assert td["vacuous"] == ["tests/test_new.py::test_new"]
    assert not (run.path / "wt-base" / "tests" / "test_new.py").exists()  # the base worktree is restored


def test_diff_coverage_line_runs() -> None:
    src = 'def f(x):\n    """doc."""\n    if x:\n        return 1\n\n    return 2\n'
    assert pipeline._py_exec_lines(src, "m.py") >= {1, 3, 4, 6}
    assert 5 not in pipeline._py_exec_lines(src, "m.py")
    assert pipeline._runs([3, 4, 6, 9, 10], {6}) == [(3, 4), (9, 10)]
    assert pipeline._runs([3], set()) == [(3, 3)]
    assert pipeline._runs([3, 4], {3, 4}) == []


@pytest.mark.skipif(shutil.which("bwrap") is None, reason="bwrap not installed")
def test_diff_coverage_reports_changed_lines_no_test_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARBITER_DIFFCOV", "1")
    test = "from m import f\n\n\ndef test_f():\n    assert f(1) == 1\n"
    head = "def f(x):\n    if x > 5:\n        x = 5\n        x += 0\n    return x\n"
    run, p = _sandboxed_run(
        tmp_path,
        monkeypatch,
        {"conftest.py": "", "m.py": "def f(x):\n    return x\n", "tests/test_m.py": test},
        {"m.py": head},
    )
    spec = ToolSpec(name="pytest", kind=ToolKind.TEST, cmd=[sys.executable, "-m", "pytest", "-q"], available=True)
    p["tools"] = [spec]
    pipeline.diff_coverage(run, p)
    [g] = run.load("gates.json")["findings"]
    assert (g["file"], g["line"], g["end_line"], g["claim"]) == ("m.py", 3, 4, "changed lines 3-4 run by no test")
    assert run.load("coverage.json")["diff_coverage"] == {"m.py": {"exec": 3, "hit": 1}}


def test_a_moved_function_leaves_the_review_units(tmp_path: Path) -> None:
    fn = "def total(xs):\n    out = 0\n    for x in xs:\n        out += x\n    return out\n\n"
    repo = mkrepo(
        tmp_path,
        {"a.py": f"import os\n\n\n{fn}def keep():\n    return 1\n", "b.py": "X = 1\n"},
        {"a.py": "import os\n\n\ndef keep():\n    return 1\n", "b.py": f"X = 1\n\n\n{fn}"},
    )
    files = diff.collect(repo, diff.git(repo, "rev-parse", "HEAD~1").strip())["files"]
    skip = diff.moved_spans(files)
    assert skip == {"b.py": [(2, 9)]}
    tree = {"a.py", "b.py"}
    assert {x["path"] for u in units.build(files, tree) for x in u["files"]} == {"a.py", "b.py"}
    # the move's source (a deletion) still gets reviewed; its unchanged copy does not
    assert {x["path"] for u in units.build(files, tree, skip=skip) for x in u["files"]} == {"a.py"}


def test_a_short_or_edited_block_is_not_a_move() -> None:
    def f(path: str, removed: list[str], added: list[str]) -> DiffFile:
        h = Hunk(old_start=1, old_count=len(removed), new_start=1, new_count=len(added), removed=removed, added=[])
        h["added"] = [(n, t) for n, t in enumerate(added, 1)]
        return DiffFile(
            path=path,
            old_path=None,
            lang=Lang.PYTHON,
            added=0,
            deleted=0,
            churn=0,
            binary=False,
            hunks=[h],
            excluded=None,
        )

    body = ["a = 1", "b = 2", "c = 3", "d = 4", "e = 5"]
    assert diff.moved_spans([f("x.py", body, []), f("y.py", [], ["    " + b for b in body])]) == {"y.py": [(1, 5)]}
    assert diff.moved_spans([f("x.py", body[:4], []), f("y.py", [], body[:4])]) == {}
    assert diff.moved_spans([f("x.py", body, []), f("y.py", [], [*body[:4], "e = 6"])]) == {}
    assert diff.moved_spans([f("x.py", body, body)]) == {}  # rewritten in place by the same hunk


def test_ci_specs_lint_only_changed_workflows_and_actions() -> None:
    specs = tools.ci_specs([".github/workflows/ci.yml", "src/a.py", "act/action.yaml"])
    assert [(s["name"], s["cmd"][-2:] if s["name"] == "zizmor" else s["cmd"][-1:]) for s in specs] == [
        ("actionlint", [".github/workflows/ci.yml"]),
        ("zizmor", [".github/workflows/ci.yml", "act/action.yaml"]),
    ]
    assert {(s["lang"], s["root"], s["kind"]) for s in specs} == {(Lang.OTHER, "", ToolKind.LINT)}
    assert tools.ci_specs(["src/a.py", "docs/workflows/x.yml"]) == []


def test_ci_lint_diagnostics() -> None:
    lint = tools.ci_specs([".github/workflows/ci.yml"])
    out = '[{"filepath":".github/workflows/ci.yml","line":7,"message":"x","kind":"expression","column":3}]'
    assert tools.diagnostics(lint[0], out, "", "/wt") == [
        {"path": ".github/workflows/ci.yml", "line": 7, "msg": "x", "rule": "expression"}
    ]
    out = (
        "::error file=.github/workflows/ci.yml,line=12,title=template-injection::ci.yml:12: code injection\n"
        "::warning file=.github/workflows/ci.yml,line=x,title=bad::no line\n"
    )
    assert tools.diagnostics(lint[1], out, "", "/wt") == [
        {"path": ".github/workflows/ci.yml", "line": 12, "msg": "code injection", "rule": "template-injection"}
    ]
    assert tools.diagnostics(lint[0], "not json", "", "/wt") == []


def test_apicheck_compares_exports() -> None:
    old = {"f": {"kind": "value", "sig": "(a: number) => void"}, "T": {"kind": "type", "sig": "type T = 1;"}}
    assert apicheck.compare(old, {"T": old["T"]}) == [("f", "export f removed")]
    [(name, text)] = apicheck.compare(old, {**old, "f": {"kind": "value", "sig": "(a: string) => void"}})
    assert name == "f" and "type changed: (a: number) => void → (a: string) => void" in text
    assert apicheck.compare(old, {**old, "g": {"kind": "value", "sig": "number"}}) == []  # an addition breaks nothing


@pytest.mark.skipif(not (tools.BIN / "griffe").exists(), reason="griffe not prefetched")
def test_apicheck_finds_python_api_breaks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lib = "def add(a, b):\n    return a + b\n\n\ndef sub(a, b):\n    return a - b\n"
    run, p = _sandboxed_run(
        tmp_path,
        monkeypatch,
        {"pyproject.toml": '[project]\nname = "pkg"\n', "pkg/__init__.py": lib},
        {"pkg/__init__.py": "def add(a):\n    return a\n"},
    )
    p["tools"] = [ToolSpec(name="pytest", kind=ToolKind.TEST, cmd=["pytest"], lang=Lang.PYTHON, root="")]
    got = apicheck.run(run, p)
    assert sorted((f["file"], f["line"], f["claim"]) for f in got) == [
        ("pkg/__init__.py", 1, "public API break in pkg.add: add(b): Parameter was removed; verify consumers"),
        ("pkg/__init__.py", 1, "public API break in pkg.sub: sub: Public object was removed; verify consumers"),
    ]
    assert {(f["rule"], f["axis"], f["severity"]) for f in got} == {("arbiter-api-break", "api", "should-fix")}
