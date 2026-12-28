import argparse
import json
import os
import random
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from arbiter import HOME, ArbiterExit, evolve
from arbiter.eval import aacr, common, seeded, splits

DEV = [f"https://github.com/acme/widgetlib/pull/{101 + i}" for i in range(10)]
HELDOUT = [f"https://github.com/acme/gadgetkit/pull/{201 + i}" for i in range(10)]


def _item(url: str) -> dict[str, Any]:
    return {"githubPrUrl": url, "comments": [{"path": "src/widget_core.py", "category": "x", "note": "n"}]}


def _row(cov: int, findings: int = 3, matched: int = 1) -> dict[str, Any]:
    return {"status": "ok", "covered": cov, "refs": 4, "findings": findings, "matched_new": matched, "unjudged": 0}


def _aa_file(seed: int = 7) -> dict[str, Any]:
    rng = random.Random(seed)
    runs = [{u: _row(rng.randint(0, 3), rng.randint(1, 5), 1) for u in DEV} for _ in range(3)]
    return {"stamp": "20260101000000", **evolve.aa_summary(runs, DEV), "provenance": {"eval_version": "1-0"}}


def test_sign_flip_exact_p() -> None:
    assert evolve.sign_flip_p([1.0] * 7 + [0.0] * 3) == 1 / 128
    assert evolve.sign_flip_p([0.0] * 10) == 1.0  # no effect: every assignment reaches the observed sum


def test_bootstrap_is_seeded() -> None:
    d = [1.0, -1.0, 0.0, 2.0, 0.0, 1.0, -2.0, 0.0, 1.0, 0.0]
    assert evolve.bootstrap_low(d) == evolve.bootstrap_low(d)
    assert evolve.bootstrap_low(d, seed=1) != evolve.bootstrap_low(d) or evolve.bootstrap_low([5.0] * 10) == 5.0
    assert evolve.bootstrap_low([1.0] * 10) == 1.0


def test_gate_rejects_a_case_regressed_in_two_reps() -> None:
    base = [{u: _row(2) for u in DEV}] * 3
    better = {u: _row(3) for u in DEV}
    assert evolve.gate(base, [better] * 3, DEV, 0, 0.01)["accepted"]
    worse_once = [better | {DEV[0]: _row(1)}, better | {DEV[0]: _row(1)}, better]
    g = evolve.gate(base, worse_once, DEV, 0, 0.01)
    assert g["regressed"] == [DEV[0]] and not g["accepted"]
    noisy = [{u: _row(3, findings=9) for u in DEV}] * 3  # 60 more unmatched findings than the base, spread 0
    assert not evolve.gate(base, noisy, DEV, 0, 0.01)["accepted"]


def test_aa_summary_flags_flips_and_mde() -> None:
    s = evolve.aa_summary([{u: _row(2) for u in DEV}, {u: _row(2) for u in DEV} | {DEV[3]: _row(0)}], DEV)
    assert s["flips"] == 1 and s["cases"][DEV[3]]["flip"]
    assert s["spread"]["recall"] == 0.05 and s["mde"] > 0


def test_mde_is_paired_at_the_gates_alpha() -> None:
    # levels differ wildly between cases but every case repeats exactly: a paired gate sees no noise
    assert evolve.mde([[0.1, 0.1], [0.9, 0.9]] * 5) == 0.0
    # within variance 0.005 per case, n=10, K=2: (z(0.99) + z(0.80)) * sqrt(2 * 0.005 / 20)
    assert evolve.mde([[0.1, 0.2]] * 10) == round((2.3263 + 0.8416) * (0.0005**0.5), 3)
    assert evolve.mde([[0.1, 0.2]] * 6) is None  # 2^-6 > 0.01: the sign-flip test can never accept
    assert evolve.mde([[0.1]] * 10) is None  # one run: no within-case estimate


def test_null_accept_rate_is_consistent_with_alpha() -> None:
    out = evolve.null_rate(_aa_file(), 200, 0.01)
    assert out["consistent"] and out["rate"] <= 0.01 + 2 * (0.01 * 0.99 / 200) ** 0.5


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), "-c", "commit.gpgsign=false", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True,
        capture_output=True,
    )


def _commit(repo: Path, path: str) -> None:
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text(path)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", path)


def test_guard_rejects_a_path_outside_the_allowlist(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    subprocess.run(["git", "init", "-q", "-b", "master", str(tmp_path)], check=True)
    _commit(tmp_path, "README.md")
    _git(tmp_path, "switch", "-q", "-c", "evolve/ok")
    _commit(tmp_path, "skills/arbiter-review/references/agents/A2.md")
    _commit(tmp_path, "eval/evolve/c1/state.json")
    assert evolve.guard("master", tmp_path) == 0
    _git(tmp_path, "switch", "-q", "-c", "evolve/bad")
    _commit(tmp_path, "arbiter/eval/aacr.py")
    _commit(tmp_path, "skills/python-review/references/nested/x.md")
    assert evolve.guard("master", tmp_path) == 1
    out = capsys.readouterr().out
    assert "arbiter/eval/aacr.py" in out and "nested/x.md" in out and "A2.md" not in out


def _fake_seeded_run(tmp: Path) -> tuple[dict[str, Any], list[str]]:
    """A seeded run on the feedback split: every case reported one finding exactly at its first expected item."""
    members = splits.members("feedback", "seeded")
    rows = []
    for m in members:
        case = seeded.CORPUS / m
        expected: list[dict[str, Any]] = json.loads((case / "expected.json").read_text())
        e: dict[str, Any] = expected[0] if expected else {"file": "x.py", "line": 1, "axes": ["logic"]}
        f = {"placement": "main", "file": e["file"], "line": e["line"], "axis": e["axes"][0], "agents": ["A2"]}
        f |= {"severity": "should-fix", "claim": "an off-by-one in the loop bound"}
        (tmp / seeded.case_name(case)).mkdir(parents=True)
        (tmp / seeded.case_name(case) / "report.json").write_text(json.dumps({"findings": [f]}))
        rows.append({"case": seeded.case_name(case), "must": len(expected), "must_hit": min(1, len(expected))})
    return {"rows": rows, "runs": str(tmp)}, members


def test_proposer_input_never_holds_heldout_dev_gold_or_scorer(tmp_path: Path) -> None:
    summary, members = _fake_seeded_run(tmp_path)
    fb = evolve.feedback(summary, members)
    texts = evolve.briefs()
    prompt = evolve.proposer_prompt(fb, texts, evolve._ledger_rows(list(texts)), 2)
    for url in splits.members("dev", "aacr") + splits.members("heldout", "aacr"):
        assert url not in prompt and url.split("github.com/")[1] not in prompt
    assert '"axes"' not in prompt and "def _tally" not in prompt
    for m in members:
        assert m.rsplit("/", 1)[1] not in prompt
        for e in json.loads((seeded.CORPUS / m / "expected.json").read_text()):
            assert not e.get("note") or e["note"] not in prompt
    scorer = "".join(p.read_text() for p in (HOME / "arbiter" / "eval").glob("*.py"))
    assert all(line not in prompt for line in scorer.splitlines() if line.startswith("def "))
    assert {c["case"] for c in fb["cases"]} == {f"case-{n}" for n in range(1, len(members) + 1)}
    bug_cases = sum(bool(json.loads((seeded.CORPUS / m / "expected.json").read_text())) for m in members)
    assert sum(f["outcome"] == "matched" for c in fb["cases"] for f in c["findings"]) == bug_cases
    # the fake run catches only each case's first key item: the rest are a recall gap, named by axis and nothing else
    gaps = 0
    for c, m in zip(fb["cases"], sorted(members), strict=True):
        expected = json.loads((seeded.CORPUS / m / "expected.json").read_text())
        first: dict[str, Any] = expected[0] if expected else {"file": "x.py", "line": 1, "axes": ["logic"]}
        caught = set(
            seeded._matches({"file": first["file"], "line": first["line"], "axis": first["axes"][0]}, expected)
        )
        want = sorted({a for i, e in enumerate(expected) if e.get("must") and i not in caught for a in e["axes"]})
        assert c["missed_axes"] == want and set(c) == {"case", "missed_must", "missed_axes", "findings"}
        gaps += bool(want)
    assert gaps >= 5


def _unique_line(text: str) -> str:
    return next(line for line in text.splitlines() if len(line) > 20 and text.count(line) == 1)


A2 = "skills/arbiter-review/references/agents/A2.md"


def _cycle_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, planted: list[dict[str, Any]], aa_file: dict[str, Any]
) -> tuple[list[list[str]], list[str]]:
    """A cycle with the fake proposer, canned reviews (a candidate worktree covers 3 references per PR, HEAD 2)
    and a recording stand-in for every git/uv/gh command. Returns (commands, arm-run calls)."""
    fake = tmp_path / "fake"
    fake.mkdir()
    (fake / "evolve.json").write_text(json.dumps({"candidates": planted}))
    monkeypatch.setenv("ARBITER_HARNESS", "fake")
    monkeypatch.setenv("ARBITER_FAKE_DIR", str(fake))
    monkeypatch.setattr(evolve, "EVOLVE_DIR", tmp_path / "evolve")
    monkeypatch.setattr(evolve, "SCORES", tmp_path / "scores")
    monkeypatch.setattr(evolve, "CACHE", tmp_path / "cache")
    (tmp_path / "scores").mkdir()
    (tmp_path / "scores" / "aa-20260101000000.json").write_text(json.dumps(aa_file))
    monkeypatch.setattr(common, "provenance", lambda suite: {"eval_version": "1-0"})
    monkeypatch.setattr(evolve, "_items", lambda split: [_item(u) for u in (DEV if split == "dev" else HELDOUT)])
    monkeypatch.setattr(evolve, "_feedback", lambda a: {"cases": []})
    arm_calls: list[str] = []

    def run_items(items: list[dict[str, Any]], effort: str, out: Path) -> list[dict[str, Any]]:
        arm_calls.append(out.name)
        return [_row(3 if os.environ.get("ARBITER_REVIEW_FROM") else 2, 3, 1) | {"url": items[0]["githubPrUrl"]}]

    monkeypatch.setattr(aacr, "run_items", run_items)
    cmds: list[list[str]] = []
    monkeypatch.setattr(evolve, "_run", _GitStub(cmds))
    return cmds, arm_calls


class _GitStub:
    """Stands in for every git/uv/gh command: worktrees are plain directories, `git show` serves this checkout's
    files (the ledger as ending at E-31), a worktree is clean right after a commit, and no PR exists yet. A
    command listed in fail raises the way a failing command does."""

    def __init__(self, cmds: list[list[str]], fail: tuple[str, ...] = (), master: dict[str, str] | None = None) -> None:
        self.cmds, self.fail, self.master, self.committed = cmds, list(fail), master or {}, set[Path]()

    def __call__(self, cmd: list[str], cwd: Path = HOME) -> str:
        self.cmds.append(cmd)
        if (key := " ".join(cmd[:3])) in self.fail:
            self.fail.remove(key)
            raise ArbiterExit(2, f"arbiter: {key}: failed")
        match cmd[:3]:
            case ["git", "worktree", "add"]:
                wt = Path(cmd[-2])
                for rel in (A2, "CHANGELOG.md"):
                    (wt / rel).parent.mkdir(parents=True, exist_ok=True)
                    (wt / rel).write_text((HOME / rel).read_text())
            case ["git", "worktree", "remove"]:
                shutil.rmtree(cmd[-1])
            case ["git", "show", ref]:
                rel = ref.split(":", 1)[1]
                return '{"id": "E-31"}\n' if rel.endswith(".jsonl") else self.master.get(rel, (HOME / rel).read_text())
            case ["git", "commit", *_]:
                self.committed.add(cwd)
            case ["git", "log", "-1"]:
                return "G\n"
            case ["git", "status", *_]:
                return "" if cwd in self.committed else " M docs/decisions.jsonl\n"
            case ["gh", "pr", "list"]:
                return ""
            case ["gh", "pr", "create"]:
                return "https://github.com/o/r/pull/1\n"
        return "abc123\n"


ARGS = argparse.Namespace(resume=None, candidates=2, alpha=0.01, control=None, effort="standard", harness="fake")


def test_cycle_with_planted_edits_records_dropped_rows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    line = _unique_line((HOME / A2).read_text())
    planted = [
        {"brief": A2, "op": "replace", "find": line, "text": f"  {line}  ", "hypothesis": "whitespace"},
        {
            "brief": "skills/arbiter-review/references/agents/A8.md",
            "op": "add",
            "find": "",
            "text": "Check widgetlib.",
            "hypothesis": "widgetlib h",
        },
    ]
    cmds, arm_calls = _cycle_env(tmp_path, monkeypatch, planted, _aa_file())
    assert evolve.cycle(ARGS) == 0
    [d] = (tmp_path / "evolve").iterdir()
    state = json.loads((d / "state.json").read_text())
    assert [(c["status"], c["reason"]) for c in state["candidates"]] == [
        ("dropped", "no-op"),
        ("dropped", "names an id"),
    ]
    [ledger] = (tmp_path / "cache").glob("*/*/docs/decisions.jsonl")
    rows = [json.loads(x) for x in ledger.read_text().splitlines()]
    assert [(r["id"], r["status"], r["status_note"]) for r in rows] == [
        ("E-32", "dropped", "no-op"),
        ("E-33", "dropped", "names an id"),
    ]
    # the failed text and the id it named never reach the ledger branch
    [public] = (tmp_path / "cache").glob("*/*/eval/evolve/*/state.json")
    assert "widgetlib" not in ledger.read_text() + public.read_text()
    assert any(c[:3] == ["gh", "pr", "create"] for c in cmds) and state["published"]["ledger"].endswith("/pull/1")
    cmds.clear()
    assert evolve.cycle(argparse.Namespace(**vars(ARGS) | {"resume": d.name})) == 0
    assert arm_calls == [] and not any(c[:2] == ["git", "push"] for c in cmds)


def _flat_aa() -> dict[str, Any]:
    runs = [{u: _row(2, 3, 1) for u in DEV} for _ in range(3)]
    return {"stamp": "20260101000000", **evolve.aa_summary(runs, DEV), "provenance": {"eval_version": "1-0"}}


def test_cycle_gates_confirms_and_opens_one_pr_for_a_better_edit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    line = _unique_line((HOME / A2).read_text())
    edit = {"brief": A2, "op": "replace", "find": line, "text": f"{line} Quote the line.", "hypothesis": "quote it"}
    cmds, arm_calls = _cycle_env(tmp_path, monkeypatch, [edit], _flat_aa())
    assert evolve.cycle(ARGS) == 0
    [d] = (tmp_path / "evolve").iterdir()
    state = json.loads((d / "state.json").read_text())
    [c] = state["candidates"]
    assert c["status"] == "confirmed" and c["gate"]["p"] == 1 / 1024 and c["gate"]["probed"] == 1
    assert len(arm_calls) == 10 + 20 + 10 + 10 and len(state["heldout_scorings"]) == 1  # screen, gate, held-out x2
    [wt] = (tmp_path / "cache").glob(f"*/evolve-{d.name}-A2")
    assert f"{line} Quote the line." in (wt / A2).read_text()
    assert "(E-32): quote it" in (wt / "CHANGELOG.md").read_text()
    [row] = [json.loads(x) for x in (wt / "docs" / "decisions.jsonl").read_text().splitlines()]
    assert (row["id"], row["status"], row["title"]) == ("E-32", "adopted", "quote it")
    [pr] = [x for x in cmds if x[:3] == ["gh", "pr", "create"]]
    assert "| case | base covered (3 reps) | cand covered (3 reps) | d |" in pr[-1]
    assert state["published"]["ledger"] == "nothing to record"
    n = len(arm_calls)
    assert evolve.cycle(argparse.Namespace(**vars(ARGS) | {"resume": d.name})) == 0
    assert len(arm_calls) == n  # held-out is scored once; nothing reruns


def test_best_of_n_control_reruns_unmodified_briefs_through_the_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, arm_calls = _cycle_env(tmp_path, monkeypatch, [], _flat_aa())
    assert evolve.cycle(argparse.Namespace(**vars(ARGS) | {"control": "best-of-n", "candidates": 1})) == 0
    [d] = (tmp_path / "evolve").iterdir()
    state = json.loads((d / "state.json").read_text())
    assert len(arm_calls) == 30 and len(state["control_runs"]) == 3 and "proposal" not in state
    assert state["control_gate"]["p"] == 1.0 and not state["control_gate"]["accepted"]


def test_prescreen_reasons() -> None:
    a2 = "skills/arbiter-review/references/agents/A2.md"
    texts = {a2: "alpha line\nbeta line\n"}
    ids = evolve.id_pattern([_item(DEV[0])], ["python/01-pagination-off-by-one"])
    cases = {
        "outside the allowlist": {"brief": "arbiter/evolve.py", "op": "add", "find": "", "text": "x"},
        "bad find": {"brief": a2, "op": "replace", "find": "gamma", "text": "x"},
        "names an id": {"brief": a2, "op": "replace", "find": "alpha line", "text": "see #12"},
        "grows the brief": {"brief": a2, "op": "add", "find": "beta line", "text": "a much longer new rule"},
    }
    for reason, c in cases.items():
        assert evolve.prescreen(c, texts, ids) == (reason, None), reason
    for named in ("pagination-off-by-one", "widget_core.py", "pull 101 fixed"):
        assert ids.search(named), named
    ok = {"brief": a2, "op": "replace", "find": "alpha line", "text": "alpha rule"}
    assert evolve.prescreen(ok, texts, ids) == (None, "alpha rule\nbeta line\n")


def test_malformed_candidates_are_dropped_before_any_worktree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    line = _unique_line((HOME / A2).read_text())
    planted: list[Any] = [
        5,
        {"brief": A2, "op": "replace", "find": 5, "text": "x", "hypothesis": "h"},
        {"brief": A2, "op": "replace", "find": ["x"], "text": "x", "hypothesis": "h"},
        {"brief": A2, "op": "replace", "find": line, "text": f"{line} more"},  # no hypothesis
        {"brief": A2, "op": "rename", "find": line, "text": "x", "hypothesis": "h"},
    ]
    cmds, arm_calls = _cycle_env(tmp_path, monkeypatch, planted, _flat_aa())
    assert evolve.cycle(argparse.Namespace(**vars(ARGS) | {"candidates": 5})) == 0
    [d] = (tmp_path / "evolve").iterdir()
    state = json.loads((d / "state.json").read_text())
    assert [(c["status"], c["reason"]) for c in state["candidates"]] == [("dropped", "malformed")] * 5
    assert arm_calls == [] and not any(c[:3] == ["git", "worktree", "add"] and "--detach" in c for c in cmds)
    [ledger] = (tmp_path / "cache").glob("*/*/docs/decisions.jsonl")
    assert [json.loads(x)["title"] for x in ledger.read_text().splitlines()] == ["(no hypothesis)"] + ["h"] * 2 + [
        "(no hypothesis)",
        "h",
    ]


def test_worktree_sync_failure_removes_it_and_resume_rebuilds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(evolve, "CACHE", tmp_path)
    cmds: list[list[str]] = []
    monkeypatch.setattr(evolve, "_run", _GitStub(cmds, fail=("uv sync --frozen", "uv sync")))
    c = {"n": 1, "brief": A2, "new": "edited\n"}
    with pytest.raises(ArbiterExit):
        evolve._worktree("c1", c, "HEAD")
    assert not (tmp_path / "c1" / "1").exists() and "synced" not in c
    assert "uv sync --frozen failed" in (err := capsys.readouterr().err) and "removed" in err
    (tmp_path / "c1" / "1").mkdir()  # a checkout an interrupted run left behind
    wt = evolve._worktree("c1", c, "HEAD")
    assert c["synced"] and (wt / A2).read_text() == "edited\n"
    assert [x[:3] for x in cmds[-3:]] == [
        ["git", "worktree", "remove"],
        ["git", "worktree", "add"],
        ["uv", "sync", "--frozen"],
    ]


def test_confirmed_edit_that_no_longer_applies_is_a_dropped_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    line = _unique_line((HOME / A2).read_text())
    edit = {"brief": A2, "op": "replace", "find": line, "text": f"{line} Quote the line.", "hypothesis": "quote it"}
    cmds, _ = _cycle_env(tmp_path, monkeypatch, [edit], _flat_aa())
    monkeypatch.setattr(evolve, "_run", _GitStub(cmds, master={A2: "master moved on\n"}))
    assert evolve.cycle(ARGS) == 0
    [d] = (tmp_path / "evolve").iterdir()
    [c] = json.loads((d / "state.json").read_text())["candidates"]
    assert (c["status"], c["reason"]) == ("dropped", "apply failed")
    assert "candidate 1" in capsys.readouterr().err
    [ledger] = (tmp_path / "cache").glob("*/*-ledger/docs/decisions.jsonl")
    [row] = [json.loads(x) for x in ledger.read_text().splitlines()]
    assert (row["status"], row["status_note"], row["title"]) == ("dropped", "apply failed", "quote it")
    assert not list((tmp_path / "cache").glob("*/*-A2"))


def test_resumed_publish_after_a_failed_pr_create_adds_no_row_or_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    planted = [{"brief": A2, "op": "replace", "find": "zz-not-there", "text": "x", "hypothesis": "h"}]
    cmds, _ = _cycle_env(tmp_path, monkeypatch, planted, _flat_aa())
    monkeypatch.setattr(evolve, "_run", _GitStub(cmds, fail=("gh pr create",)))
    with pytest.raises(ArbiterExit):
        evolve.cycle(ARGS)
    [d] = (tmp_path / "evolve").iterdir()
    assert evolve.cycle(argparse.Namespace(**vars(ARGS) | {"resume": d.name})) == 0
    [ledger] = (tmp_path / "cache").glob("*/*-ledger/docs/decisions.jsonl")
    assert [json.loads(x)["id"] for x in ledger.read_text().splitlines()] == ["E-32"]
    assert sum(c[:2] == ["git", "commit"] for c in cmds) == 1
    assert sum(c[:3] == ["gh", "pr", "create"] for c in cmds) == 2  # the failed one and the retry
    assert json.loads((d / "state.json").read_text())["published"]["ledger"].endswith("/pull/1")


def test_guard_keeps_a_path_with_spaces_whole(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "master", str(tmp_path)], check=True)
    _commit(tmp_path, "README.md")
    _git(tmp_path, "switch", "-q", "-c", "evolve/x")
    # split on whitespace, both halves look like allowlisted briefs; the real path is not one
    _commit(tmp_path, "skills/python-review/references/a.md skills/python-review/references/b.md")
    assert evolve.guard("master", tmp_path) == 1


def test_stop_rule_lets_a_cycle_run_again_only_on_new_briefs_or_new_feedback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "c20261222153001").mkdir()
    (tmp_path / "c20261222153001" / "state.json").write_text(
        json.dumps({"cycle": "c20261222153001", "head": "abc", "candidates": []})
    )
    monkeypatch.setattr(evolve, "EVOLVE_DIR", tmp_path)
    briefs = {"changed": ""}
    monkeypatch.setattr(evolve, "_run", lambda cmd: briefs["changed"])
    for stamp, runs in ((None, False), ("20261222145324", False), ("20261223040000", True)):
        monkeypatch.setattr(evolve, "_feedback_run", lambda s=stamp: (s, {}) if s else None)
        if runs:
            evolve._stop_rules()
        else:
            with pytest.raises(ArbiterExit, match="accepted nothing"):
                evolve._stop_rules()
    monkeypatch.setattr(evolve, "_feedback_run", lambda: None)
    briefs["changed"] = "deadbeef\n"
    evolve._stop_rules()  # a brief changed since the last cycle
