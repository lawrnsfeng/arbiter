import subprocess
from pathlib import Path
from typing import Any

import pytest

from arbiter import slop
from arbiter.eval import slopharvest as sh


def test_wilson_interval_matches_known_values() -> None:
    assert sh.wilson(0, 0) is None
    assert sh.wilson(5, 10) == (0.237, 0.763)
    lo, hi = sh.wilson(10, 10) or (0, 0)
    assert hi == 1.0 and lo == 0.722
    lo, hi = sh.wilson(0, 10) or (1, 1)
    assert lo == 0.0 and hi == 0.278


def _u(file: str, rule: str = "r", message: str = "m", line: int = 1) -> dict[str, Any]:
    return {"file": file, "rule": rule, "message": message, "line": line}


def test_detector_keeps_only_findings_the_base_lacks_and_follows_renames() -> None:
    base = [_u("old.tsx"), _u("a.tsx", "r", "same", 3)]
    head = [_u("new.tsx", line=9), _u("a.tsx", "r", "same", 30), _u("a.tsx", "r", "other"), _u("a.tsx", "q", "same")]
    new = sh.new_detector(head, base, {"old.tsx": "new.tsx"})
    # a moved line is not new; a renamed file keeps its base finding; another rule or message is new
    assert new == [_u("a.tsx", "r", "other"), _u("a.tsx", "q", "same")]


def _item(n: int) -> dict[str, Any]:
    return {"githubPrUrl": f"https://github.com/o/r/pull/{n}"}


def test_todo_skips_finished_prs_and_retries_failed_ones() -> None:
    state = {
        "rows": {
            _item(1)["githubPrUrl"]: {"status": "ok"},
            _item(2)["githubPrUrl"]: {"status": "partial"},
            _item(3)["githubPrUrl"]: {"status": "unavailable"},
            _item(4)["githubPrUrl"]: {"status": "error"},
        }
    }
    assert sh.todo([_item(n) for n in range(1, 6)], state) == [_item(3), _item(4), _item(5)]


def test_state_round_trips_through_the_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sh, "STATE", tmp_path / "s" / "state.json")
    assert sh._load_state(False) == {"rows": {}}
    sh._save_state({"rows": {"u": {"status": "ok"}}})
    assert sh.todo([{"githubPrUrl": "u"}], sh._load_state(False)) == []
    assert sh._load_state(True) == {"rows": {}}


def _rows(n: int) -> list[dict[str, Any]]:
    ctx = {"diff": "+x", "head": "     1  x"}
    return [
        {
            "url": f"u{k}",
            "findings": [
                {
                    "detector": "deslop",
                    "rule": "tangle",
                    "file": f"f{k}-{j}.py",
                    "line": 1,
                    "message": "m",
                    "context": ctx,
                }
                for j in range(2)
            ],
        }
        for k in range(n)
    ]


def test_spotcheck_is_deterministic_per_seed_and_caps_at_the_findings() -> None:
    a, b, c = sh.spotcheck(_rows(30), 20, 7), sh.spotcheck(_rows(30), 20, 7), sh.spotcheck(_rows(30), 20, 8)
    assert a == b and a != c
    assert a.count("- [ ] real problem") == 20 and "20 of 60 findings" in a
    assert sh.spotcheck(_rows(2), 20, 7).count("- [ ] real problem") == 4


def test_precision_skips_unjudged_and_groups_by_detector_and_rule() -> None:
    def f(det: str, rule: str, valid: bool | None, matches: list[int]) -> dict[str, Any]:
        return {"detector": det, "rule": rule, "label": {"valid": valid, "matches": matches}}

    p = sh.precision(
        [
            f("deslop", "tangle", True, [0]),
            f("deslop", "tangle", False, []),
            f("deslop", "cycle", None, []),
            f("unslop", "x", True, []),
        ]
    )
    assert p["deslop"] == {
        "findings": 3,
        "judged": 2,
        "valid": 1,
        "precision": 0.5,
        "ci95": sh.wilson(1, 2),
        "matched_reference": 1,
    }
    assert p["deslop/cycle"]["precision"] is None and p["deslop/cycle"]["ci95"] is None
    assert p["unslop/x"]["valid"] == 1


def test_totals_count_findings_per_detector_and_rule() -> None:
    rows = [*_rows(2), {"url": "x", "status": "unavailable", "findings": []}]
    for r in rows[:2]:
        r["status"] = "ok"
    t = sh.totals(rows)
    assert t["prs"] == 3 and t["scanned"] == 2 and t["with_findings"] == 2
    assert t["by_detector"] == {"deslop": 4} and t["by_rule"] == {"deslop/tangle": 4}


def test_changes_feed_wiring_anchor_through_a_rename(tmp_path: Path) -> None:
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True, text=True).stdout

    git("init", "-q")
    git("config", "user.email", "t@t")
    git("config", "user.name", "t")
    body = "".join(f"line {n}\n" for n in range(1, 21))
    (tmp_path / "a.tsx").write_text(body)
    (tmp_path / "gone.ts").write_text("x\n")
    git("add", ".")
    git("commit", "-q", "--no-gpg-sign", "-m", "base")
    base = git("rev-parse", "HEAD").strip()
    git("mv", "a.tsx", "b.tsx")
    (tmp_path / "b.tsx").write_text(body.replace("line 15\n", ""))
    git("rm", "-q", "gone.ts")
    git("add", "b.tsx")
    git("commit", "-q", "--no-gpg-sign", "-m", "head")
    files = sh._changes(tmp_path, base, git("rev-parse", "HEAD").strip())
    by = {f["path"]: f for f in files}
    assert by["b.tsx"]["old_path"] == "a.tsx" and by["gone.ts"]["old_path"] is None
    assert slop.wiring_anchor(files, "a.tsx:15", "") == ("b.tsx", 14)


def test_deslop_roots_group_changed_files_by_nearest_marker() -> None:
    tree = {"server/package.json", "web/package.json", "py/pyproject.toml", "py/pkg/a.py", "tools/b.py", "README.md"}
    changed = {"server/src/x.ts", "web/src/y.tsx", "web/src/z.ts", "py/pkg/a.py", "tools/b.py", "README.md", "root.js"}
    assert sh.deslop_roots(changed, tree) == [
        ("python", ""),
        ("python", "py"),
        ("typescript", ""),
        ("typescript", "server"),
        ("typescript", "web"),
    ]


def _many(det: str, n: int) -> list[dict[str, Any]]:
    return [{"detector": det, "rule": "r", "n": k} for k in range(n)]


def test_cap_sample_limits_each_pr_and_detector_and_is_seeded() -> None:
    def rows() -> list[dict[str, Any]]:
        return [{"url": "a", "findings": _many("unslop-wiring", 100) + _many("deslop", 3)}]

    x, y, z = rows(), rows(), rows()
    sh.cap_sample(x, 10, 1)
    sh.cap_sample(y, 10, 1)
    sh.cap_sample(z, 10, 2)
    picked = [f["sampled"] for f in x[0]["findings"]]
    assert picked == [f["sampled"] for f in y[0]["findings"]] != [f["sampled"] for f in z[0]["findings"]]
    assert sum(picked[:100]) == 10 and all(picked[100:])


def test_macro_precision_weights_each_pr_once() -> None:
    def f(valid: bool | None, sampled: bool = True) -> dict[str, Any]:
        return {"detector": "d", "sampled": sampled, "label": {"valid": valid, "matches": []}}

    rows = [
        {"findings": [f(True)] * 9 + [f(False)]},  # 0.9
        {"findings": [f(False), f(None), f(True, sampled=False)]},  # 0.0: unjudged and unsampled ignored
        {"findings": [f(None)]},  # no judged finding: not a PR of the mean
    ]
    assert sh.macro(rows) == {"d": {"prs": 2, "precision": 0.45}}
