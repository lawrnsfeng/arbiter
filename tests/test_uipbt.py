import hashlib
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import pytest

from arbiter import sandbox, tools, uipbt
from arbiter.model import DiffFile, ExecRecord, Lang, Placement, ProofResult, Rung, Severity, Status
from arbiter.plan import Plan
from arbiter.rundir import RunDir

TOML = '[uipbt]\nserve = "python3 -m http.server 8931 --directory public"\norigin = "http://127.0.0.1:8931/"\n'
CRASH = (
    "noUncaughtExceptions was violated:\n\nhowever at 00:00.265:\n\nuncaughtExceptions = \n"
    "  - \"Uncaught TypeError: Cannot read properties of undefined (reading 'value')\\n"
    '    at (http://127.0.0.1:8931/main.js:26:32)"\n\nTest finished, finding 1 violation!\n'
)
DIVERGED = "Clicking <a>\nReloading page\n\nError: reproduction and original test diverged!\n"


def _file(path: str, new_start: int = 5, added: int = 3) -> DiffFile:
    hunk = {"old_start": 1, "old_count": 0, "new_start": new_start, "new_count": added, "added": [], "removed": []}
    return cast(
        DiffFile,
        {"path": path, "old_path": None, "lang": Lang.TYPESCRIPT, "excluded": None, "hunks": [hunk]},
    )


def _plan(*files: DiffFile) -> Plan:
    return cast(Plan, {"files": list(files)})


def _rec(exit_code: int, stdout: str = "") -> ExecRecord:
    return ExecRecord(
        exec_id=f"x{exit_code}{len(stdout)}",
        cmd="bash -c …",
        argv=["bash", "-c", "…"],
        cwd="/wt",
        base=False,
        exit_code=exit_code,
        stdout_tail=stdout,
        stderr_tail="",
        duration_s=1.0,
        timed_out=False,
    )


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> RunDir:
    """A ready run whose HEAD has one Bombadil spec and a [uipbt] config; bombadil and Chromium are installed."""
    r = RunDir(tmp_path / "run")
    (r.path / "wt" / "e2e" / "bombadil").mkdir(parents=True)
    (r.path / "wt" / "e2e" / "bombadil" / "tally.spec.ts").write_text("export * from 'x';\n")
    (r.path / "wt" / ".arbiter.toml").write_text(TOML)
    r.save("sandbox.json", {"status": "ready", "notes": [], "fetch": []})
    monkeypatch.setattr(tools, "BIN", tmp_path / "bin")
    tools.BIN.mkdir()
    for t in uipbt.TOOLS:
        (tools.BIN / t).write_text("")
    monkeypatch.setattr(tools, "prefetch", lambda *a, **k: {})
    monkeypatch.setenv("ARBITER_UIPBT", "1")
    return r


def _runner(monkeypatch: pytest.MonkeyPatch, head: ExecRecord, replay: ExecRecord, on_base: ExecRecord) -> list[str]:
    """Fake the sandboxed bombadil at its seam: the exploration, the HEAD replay or the base replay by argv."""
    calls: list[str] = []

    def fake(run: Path, cmd: list[str], *, base: bool = False, timeout: int = 300, **_: Any) -> ExecRecord:  # noqa: ANN401
        script = cmd[-1]
        assert "--instrument-javascript ''" in script  # a replay needs the options of the run it replays
        kind = "base" if base else "replay" if "--reproduce" in script else "head"
        calls.append(kind)
        return {"head": head, "replay": replay, "base": on_base}[kind]

    monkeypatch.setattr(sandbox, "exec_", fake)
    return calls


def test_option_off_runs_nothing(run: RunDir, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARBITER_UIPBT", "0")
    calls = _runner(monkeypatch, _rec(2, CRASH), _rec(2, CRASH), _rec(0))
    uipbt.run(run, _plan(_file("public/main.js")))
    assert calls == []
    assert run.load("coverage.json") is None and run.load("gates.json") is None


@pytest.mark.parametrize(
    ("setup", "files", "why"),
    [
        (lambda wt: (wt / "e2e/bombadil/tally.spec.ts").unlink(), ["public/main.js"], "no e2e/bombadil/*.spec.ts"),
        (lambda wt: None, ["README.md", "e2e/bombadil/tally.spec.ts"], "the diff changes no UI file"),
        (
            lambda wt: (wt / ".arbiter.toml").write_text('[uipbt]\nserve = "make serve"\n'),
            ["public/main.js"],
            "[uipbt]",
        ),
    ],
    ids=["no-spec", "no-ui-change", "no-origin"],
)
def test_skips_with_a_coverage_note(
    run: RunDir, monkeypatch: pytest.MonkeyPatch, setup: Callable[[Path], object], files: list[str], why: str
) -> None:
    setup(run / "wt")
    calls = _runner(monkeypatch, _rec(2, CRASH), _rec(2, CRASH), _rec(0))
    uipbt.run(run, _plan(*(_file(f) for f in files)))
    assert calls == []
    notes = run.load("coverage.json")["notes"]
    assert len(notes) == 1 and why in notes[0] and notes[0].endswith("skipped")
    assert run.load("gates.json") is None


def test_replayed_violation_absent_on_base_is_a_blocking_e4_finding_at_the_stack_line(
    run: RunDir, monkeypatch: pytest.MonkeyPatch
) -> None:
    replay = _rec(2, CRASH.replace("Test finished", "Reproduction finished"))
    base = _rec(0, "Reproduction finished!\n")
    calls = _runner(monkeypatch, _rec(2, CRASH), replay, base)
    uipbt.run(run, _plan(_file("public/index.html"), _file("public/main.js")))
    assert calls == ["head", "replay", "base"]
    [f] = run.load("gates.json")["findings"]
    assert (f["file"], f["line"]) == ("public/main.js", 27)  # DevTools line 26 is 0-based
    assert f["severity"] == Severity.BLOCK and f["placement"] == Placement.MAIN and f["status"] == Status.VERIFIED
    assert f["rule"] == "bombadil-noUncaughtExceptions" and "noUncaughtExceptions" in f["claim"]
    proof = f["proof"]
    assert proof["rung"] == Rung.E4 and proof["result"] == ProofResult.CONFIRMED
    assert proof["before"]["exec_id"] == replay["exec_id"] and "TypeError" in proof["before"]["output_excerpt"]
    assert proof["after"]["exec_id"] == base["exec_id"] and proof["after"]["exit_code"] == 0
    assert run.load("coverage.json")["uipbt"][0]["result"] == "confirmed"


def test_violation_base_also_replays_is_pre_existing_not_a_finding(
    run: RunDir, monkeypatch: pytest.MonkeyPatch
) -> None:
    _runner(monkeypatch, _rec(2, CRASH), _rec(2, CRASH), _rec(2, CRASH))
    uipbt.run(run, _plan(_file("public/main.js")))
    g = run.load("gates.json")
    assert g["findings"] == []
    assert [p["name"] for p in g["preexisting"]] == ["bombadil e2e/bombadil/tally.spec.ts noUncaughtExceptions"]


def test_diverging_replay_is_report_only(run: RunDir, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _runner(monkeypatch, _rec(2, CRASH), _rec(1, DIVERGED), _rec(0))
    uipbt.run(run, _plan(_file("public/main.js", new_start=9)))
    assert calls == ["head", "replay"]  # nothing to compare on base
    [f] = run.load("gates.json")["findings"]
    assert f["placement"] == Placement.SUSPECTED and f["status"] == Status.SUSPECTED
    assert f["severity"] == Severity.SHOULD_FIX and f["proof"]["result"] == ProofResult.NOT_REPRODUCED
    assert "diverged" in f["claim"]


def test_replay_violating_another_property_is_report_only(run: RunDir, monkeypatch: pytest.MonkeyPatch) -> None:
    other = _rec(2, "badgeEqualsRows was violated:\n\nbadge: 1\nrows: 2\n")
    _runner(monkeypatch, _rec(2, CRASH), other, _rec(0))
    uipbt.run(run, _plan(_file("public/main.js")))
    [f] = run.load("gates.json")["findings"]
    assert f["placement"] == Placement.SUSPECTED


def test_clean_run_adds_nothing(run: RunDir, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _runner(monkeypatch, _rec(0, "Test finished after time limit!\n"), _rec(2, CRASH), _rec(0))
    uipbt.run(run, _plan(_file("public/main.js")))
    assert calls == ["head"]
    assert run.load("gates.json")["findings"] == [] and run.load("gates.json")["preexisting"] == []


def test_invariant_violation_without_a_stack_anchors_at_the_first_changed_ui_line() -> None:
    block = "badgeEqualsRows was violated:\n\nbadge: 1\nrows: 2\n"
    assert uipbt.anchor(block, [_file("public/main.js", new_start=12)]) == ("public/main.js", 12)
    root = '  - "Uncaught TypeError\\n    at (http://127.0.0.1:8931/:56:12)"'
    assert uipbt.anchor(root, [_file("src/a.js"), _file("public/index.html")]) == ("public/index.html", 57)


def test_install_zip_links_a_named_member_and_keeps_its_helpers_executable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tools, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(tools, "BIN", tmp_path / "cache" / "bin")
    tools.BIN.mkdir(parents=True)
    z = tmp_path / "chrome.zip"
    with zipfile.ZipFile(z, "w") as f:
        for name in ("chrome-linux64/chrome", "chrome-linux64/chrome_crashpad_handler"):
            info = zipfile.ZipInfo(name)
            info.external_attr = 0o100755 << 16
            f.writestr(info, "#!/bin/sh\n")
        f.writestr("chrome-linux64/resources.pak", "")
    digest = hashlib.sha256(z.read_bytes()).hexdigest()
    assert tools._install_zip("chromium", z.as_uri(), digest, "chrome-linux64/chrome") is None
    assert (tools.BIN / "chromium").resolve() == (tools.CACHE / "chromium/chrome-linux64/chrome").resolve()
    assert (tools.CACHE / "chromium/chrome-linux64/chrome_crashpad_handler").stat().st_mode & 0o111
    assert not (tools.CACHE / "chromium/chrome-linux64/resources.pak").stat().st_mode & 0o111
