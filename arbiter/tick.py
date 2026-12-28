"""arbiter evolve tick: turn mined findings into fix PRs.

One run mines (the `mine` pipeline, in-process), then works through the decided findings, most calls first, with
sibling clusters that share a target merged. Per finding: locate its target files under the configured roots, ask a
tools-less `mine-fix` call for edits, apply and guard them in a fresh worktree off origin/master, ask one tools-less
`mine-review` (before the check, which runs the model-written change), run the root's check, then commit the edited
paths signed, push and open a PR in that root's GitHub origin; any failure on the way files a `mine:<fingerprint>`
issue in the project instead. Every locate, fix and review call is reserved against --max-usd before it is made.
State per fingerprint goes to tick.json, so a rerun resumes."""

import argparse
import dataclasses
import json
import os
import re
import subprocess
import tempfile
import tomllib
from collections import Counter
from contextlib import suppress
from dataclasses import dataclass, field
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from pathlib import Path, PurePosixPath
from typing import Any

from . import ArbiterExit, evolve, harness, mine, options
from .agents import extract_json

WORKTREES = evolve.CACHE / "tick"
CONFIG = PurePosixPath(".arbiter") / "tick.toml"
CONFIG_TEMPLATE = """title_prefix = "fix(agents):"   # default
[[roots]]
path = "."                      # relative to the project; default: the project is the only root
check = "make check"            # optional scoped check, run in the worktree
worktrees = "~/wt"              # optional; default ~/.cache/arbiter/evolve/tick/<repo>/<fingerprint>"""
DEFAULT_PREFIX = "fix(agents):"
REPO_FIX = ("policy", "visibility", "brief")  # fixed in repo files by a PR; environment and recipe stay issues
LOCATE_ROLE = harness.MINE_LOCATE  # not a verify role: the finder model, no tools (it picks from a file list)
LOCATE_FILES = 2000  # paths listed per root
FINAL = ("pr_open", "issue", "refused")  # a rerun keeps these; capped, stopped and located are redone
CHECK_LINES = 60
CHECK_TIMEOUT_S = 3600
MIN_TERM = 12  # a shorter piece of an error line matches too much to point at its emitter
_TOP_KEYS = frozenset({"title_prefix", "roots"})
_ROOT_KEYS = frozenset({"path", "check", "worktrees"})

FIX_PROMPT = (
    "You fix the source of a recurring failure of coding agents. Below are the finding (its evidence and the "
    "decided action) and the full text of the only files you may edit. Make the smallest change that carries out "
    "the action. Answer with only JSON: "
    '{"edits": [{"path": "<a path as listed>", "op": "replace|add|delete", "find": "text that occurs exactly once '
    'in the file", "text": "the new text (for add: the lines inserted after find)"}]} '
    'or {"refuse": "<why>"} when the change would widen a safety rule, is not needed, or cannot be made in these '
    "files."
)
FIX_TEST_NOTE = (
    "You may also add or edit the test file next to the target, named <stem>_test.*, test_<stem>.* or "
    "<stem>.test.*, to cover the change."
)
FIX_BRIEF_NOTE = (
    "These files are agent briefs: only add lines. Never change or remove an existing line; use op add, or a "
    "replace whose text contains its find verbatim."
)
REVIEW_PROMPT = (
    "You review one change that fixes a recurring failure of coding agents. Below are the finding, the diff and "
    "the check result. Report a finding for anything that weakens a safety rule, breaks the file's syntax or "
    "behaviour, goes beyond the decided action, or does not fix the failure. Answer with only JSON: "
    '{"clear": true|false, "findings": ["..."]}; clear is true only when findings is empty.'
)
LOCATE_PROMPT = (
    "Coding agents failed the same way again and again (below). Pick the one file that spawns or instructs these "
    "agents: the orchestrating skill, command or brief that hands them their task. Choose only from the files "
    'listed under each directory. Answer with only JSON: {"path": "<directory>/<file as listed>"}, or '
    '{"path": null} when no listed file clearly does.'
)


@dataclass(frozen=True, slots=True)
class Root:
    path: Path
    check: str | None = None
    worktrees: Path | None = None


class Stopped(Exception):
    pass


class _Fail(Exception):
    """A fix that ends in an issue (`<state>: <reason>`), with the lines the issue adds."""

    def __init__(self, reason: str, extra: list[str], state: str = "issue") -> None:
        super().__init__(reason)
        self.reason, self.extra, self.state = reason, extra, state


# --- config ----------------------------------------------------------------------------------------------------


def _str(v: object, where: str) -> str:
    if not isinstance(v, str):
        raise ArbiterExit(2, f"arbiter: {CONFIG}: {where} must be a string")
    return v


def _unknown(keys: set[str], allowed: frozenset[str], where: str) -> None:
    if bad := sorted(keys - allowed):
        raise ArbiterExit(2, f"arbiter: {CONFIG}: {where}{bad[0]} is not a known key")


def load_config(project: Path, root_flags: list[str], check_flags: list[str]) -> tuple[str, list[Root]]:
    """Title prefix and roots from <project>/.arbiter/tick.toml, then --root (replaces the roots) and --check."""
    prefix, roots = DEFAULT_PREFIX, [Root(project)]
    if (f := project / CONFIG).is_file():
        try:
            data = tomllib.loads(f.read_text())
        except tomllib.TOMLDecodeError as e:
            raise ArbiterExit(2, f"arbiter: {CONFIG}: {e}") from None
        _unknown(set(data), _TOP_KEYS, "")
        prefix = _str(data.get("title_prefix", prefix), "title_prefix")
        if "roots" in data:
            if not isinstance(data["roots"], list) or not data["roots"]:
                raise ArbiterExit(2, f"arbiter: {CONFIG}: roots must be a non-empty array of tables")
            roots = []
            for i, r in enumerate(data["roots"]):
                where = f"roots[{i}]"
                if not isinstance(r, dict):
                    raise ArbiterExit(2, f"arbiter: {CONFIG}: {where} must be a table")
                _unknown(set(r), _ROOT_KEYS, f"{where}.")
                check = _str(r["check"], f"{where}.check") if "check" in r else None
                wts = Path(_str(r["worktrees"], f"{where}.worktrees")).expanduser() if "worktrees" in r else None
                roots.append(Root((project / _str(r.get("path", "."), f"{where}.path")).resolve(), check, wts))
    if root_flags:
        roots = [Root((project / Path(p).expanduser()).resolve()) for p in root_flags]
    for spec in check_flags:
        name, eq, cmd = spec.partition("=")
        if not (eq and name and cmd):
            raise ArbiterExit(2, "arbiter: --check needs ROOT=CMD")
        hit = [i for i, r in enumerate(roots) if r.path == (project / name).resolve() or r.path.name == name]
        if len(hit) != 1:
            raise ArbiterExit(2, f"arbiter: --check: {name} is not a root")
        roots[hit[0]] = dataclasses.replace(roots[hit[0]], check=cmd)
    for r in roots:
        if not r.path.is_dir():
            raise ArbiterExit(2, f"arbiter: root {r.path} is not a directory")
        try:
            evolve._run(["git", "rev-parse", "--is-inside-work-tree"], cwd=r.path)
        except ArbiterExit:
            raise ArbiterExit(2, f"arbiter: root {r.path} is not a git work tree") from None
    return prefix, roots


# --- budget ----------------------------------------------------------------------------------------------------


def cents(amount: float | str, *, up: bool = False) -> int:
    """Whole cents, exactly: a cap rounds up and the budget down, so rounding never lets a reservation pass it."""
    return int((Decimal(str(amount)) * 100).to_integral_value(ROUND_CEILING if up else ROUND_FLOOR))


def usd(c: int) -> str:
    return f"${c / 100:.2f}".removesuffix(".00")


# --- locating --------------------------------------------------------------------------------------------------


def _root_of(p: Path, roots: list[Root]) -> Root | None:
    """The innermost root holding p."""
    p = p.resolve()
    return max((r for r in roots if p.is_relative_to(r.path)), key=lambda r: len(r.path.parts), default=None)


def hint(target: object, roots: list[Root]) -> Path | None:
    """decide's target, when it names an existing file under a root (relative to a root or to a root's parent)."""
    if not isinstance(target, str) or not target.strip():
        return None
    t = Path(target).expanduser()
    cands = [t] if t.is_absolute() else [b / t for r in roots for b in (r.path, r.path.parent)]
    return next((c.resolve() for c in cands if c.is_file() and _root_of(c, roots)), None)


def _grep(root: Path, terms: list[str]) -> set[Path]:
    """Tracked files under root holding any of the fixed-string terms."""
    if not terms:
        return set()
    try:
        out = evolve._run(["git", "grep", "-l", "-z", "-F", *(a for t in terms for a in ("-e", t))], cwd=root)
    except ArbiterExit:  # exit 1: no file holds any of them
        return set()
    return {(root / p).resolve() for p in out.split("\0") if p}


def emitters(line: str, roots: list[Root]) -> list[Path]:
    """Files holding the blocking message: the whole printed line, else its longest `: `-separated piece that
    any file holds (a printed line carries the command's own values, the emitting file only the template)."""
    terms = sorted({t for t in (line, *(p.strip() for p in line.split(": "))) if len(t) >= MIN_TERM}, key=len)
    for term in reversed(terms):
        if files := {f for r in roots for f in _grep(r.path, [term])}:
            return sorted(files)
    return []


def _named(files: list[Path], action: str, roots: list[Root]) -> list[Path]:
    """The files whose root-relative path or basename the action names as a whole word."""

    def says(name: str) -> bool:
        return re.search(rf"(?<![\w.-]){re.escape(name)}(?![\w.-])", action) is not None

    out = []
    for f in files:
        root = _root_of(f, roots)
        if says(f.name) or (root is not None and says(str(f.relative_to(root.path)))):
            out.append(f)
    return out


def definition(lines: list[str], roots: list[Root]) -> Path | None:
    """The unique file holding the most of an agent type's role lines, and at least half of them."""
    counts: dict[Path, int] = {}
    for f in {f for r in roots for f in _grep(r.path, lines)}:
        text = f.read_text(errors="replace")
        counts[f] = sum(ln in text for ln in lines)
    ranked = sorted(counts.items(), key=lambda kv: -kv[1])
    if not ranked or 2 * ranked[0][1] < len(lines) or (len(ranked) > 1 and ranked[1][1] == ranked[0][1]):
        return None
    return ranked[0][0]


def _listed(root: Path) -> list[str]:
    """Tracked files under root, at most LOCATE_FILES."""
    try:
        out = evolve._run(["git", "ls-files", "-z"], cwd=root)
    except ArbiterExit:
        return []
    return [p for p in out.split("\0") if p][:LOCATE_FILES]


def spawner(c: dict[str, Any], roots: list[Root]) -> Path | None:
    """One tools-less finder call that picks the file spawning the failing agents from the roots' file lists; its
    answer is kept only when it names an existing file under a root, so the model reads nothing on disk."""
    facts = {k: c.get(k) for k in ("signature", "error_key", "agent_types")} | {"action": c["decision"].get("action")}
    listing = "\n\n".join(f"## {r.path}\n" + "\n".join(_listed(r.path)) for r in roots)
    prompt = "\n\n".join(
        [
            LOCATE_PROMPT,
            f"Files:\n\n{listing}",
            f"Finding:\n{mine.redact(json.dumps(facts, indent=1))}",
            f"The task the agents were given (excerpt):\n{mine.redact(c.get('context') or '')[: mine.CONTEXT_CHARS]}",
        ]
    )
    try:
        got = extract_json(harness.call(LOCATE_ROLE, prompt, tools=harness.Tools.NONE, cwd=roots[0].path, timeout=600))
    except (harness.HarnessError, ValueError):
        return None
    path = got.get("path") if isinstance(got, dict) else None
    return hint(path, roots)


# --- edits -----------------------------------------------------------------------------------------------------


def adjacent_test(path: str, target: str) -> bool:
    """A5: the test next to the target: same dir, named <stem>_test.*, test_<stem>.* or <stem>.test.*."""
    p, t = PurePosixPath(path), PurePosixPath(target)
    stem = t.name.split(".", 1)[0]
    names = (f"{stem}_test.", f"test_{stem}.", f"{stem}.test.")
    return p.parent == t.parent and p.name.startswith(names)


def keeps_lines(old: str, new: str) -> bool:
    """A3: every original line is still present, in order."""
    rest = iter(new.splitlines())
    return all(any(ln == x for x in rest) for ln in old.splitlines())


def apply_edits(
    wt: Path, edits: object, targets: list[str], *, brief: bool, tests: bool
) -> tuple[str, str] | dict[str, str]:
    """The new text of each edited file, or (state reason, why) when the edits cannot be applied or break the guard."""
    if not isinstance(edits, list) or not edits or not all(isinstance(e, dict) for e in edits):
        return "apply", "no edits list"
    new: dict[str, str] = {}
    for e in edits:
        raw = e.get("path")
        path = str(PurePosixPath(raw)) if isinstance(raw, str) else None
        test = path is not None and tests and any(adjacent_test(path, t) for t in targets)
        if path is None or (path not in targets and not test):
            return "guard", f"edit names {raw!r}, outside the located targets {', '.join(targets)}"
        f = wt / path
        if f.is_symlink() or not f.resolve().is_relative_to(wt.resolve()):
            return "guard", f"edit to {path} is a symlink or leaves the worktree"
        try:
            old = new[path] if path in new else _text(f)
        except UnicodeDecodeError:
            return "apply", f"{path} is not UTF-8 text"
        if (got := evolve.apply_edit(old, e)) is None:
            return "apply", f"edit to {path}: find does not occur exactly once, or op {e.get('op')!r} is unknown"
        new[path] = got
    if brief:
        for path, text in new.items():
            if not keeps_lines(_text(wt / path), text):
                return "guard", f"edit to {path} changes or removes an existing line (brief targets only gain lines)"
    return new


def _text(f: Path) -> str:
    return f.read_text() if f.is_file() else ""


def _sh(cmd: str, cwd: Path) -> tuple[bool, str]:
    """The root's check in the worktree: (passed, its last CHECK_LINES lines)."""
    try:
        p = subprocess.run(
            ["sh", "-c", cmd],
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            text=True,
            errors="replace",
            timeout=CHECK_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        return False, f"timed out after {CHECK_TIMEOUT_S}s"
    return p.returncode == 0, "\n".join(p.stdout.splitlines()[-CHECK_LINES:])


# --- the tick --------------------------------------------------------------------------------------------------


def _groups(clusters: list[dict[str, Any]], roots: list[Root]) -> list[list[dict[str, Any]]]:
    """Clusters most calls first; a repo-fix cluster whose target another one already names joins its group."""
    groups: list[list[dict[str, Any]]] = []
    by_target: dict[Path, list[dict[str, Any]]] = {}
    for c in sorted(clusters, key=lambda c: -c["calls"]):
        d = c["decision"]
        h = hint(d.get("target"), roots) if d["fix_type"] in REPO_FIX else None
        if h is not None and h in by_target:
            by_target[h].append(c)
            continue
        groups.append([c])
        if h is not None:
            by_target[h] = groups[-1]
    return groups


def _fence(text: str) -> str:
    return f"````\n{mine.redact(text)}\n````"


@dataclass
class Tick:
    project: Path
    out: Path
    prefix: str
    roots: list[Root]
    max_c: int
    reserved: int
    pair: int
    cards: dict[str, dict[str, Any]]
    prev: dict[str, dict[str, Any]]
    repo: str | None = None  # the project's GitHub OWNER/NAME
    states: dict[str, dict[str, Any]] = field(default_factory=dict)
    made: Counter[str] = field(default_factory=Counter)
    _repos: dict[Path, str | None] = field(default_factory=dict)
    _tops: dict[Path, Path] = field(default_factory=dict)

    @property
    def file(self) -> Path:
        return mine.OUT / self.project.name / "tick.json"

    def github(self, top: Path) -> str | None:
        if top not in self._repos:
            self._repos[top] = mine.github_repo(top)
        return self._repos[top]

    def top(self, path: Path) -> Path:
        if path not in self._tops:
            self._tops[path] = Path(evolve._run(["git", "rev-parse", "--show-toplevel"], cwd=path).strip()).resolve()
        return self._tops[path]

    def set(self, group: list[dict[str, Any]], state: str, reason: str = "", **extra: object) -> None:
        fp = group[0]["fingerprint"]
        located = {k: v for k, v in self.states.get(fp, {}).items() if k in ("targets", "branch")}
        rec = located | {"state": state, "reason": reason, **extra}
        self.states[fp] = rec
        for s in group[1:]:
            self.states[s["fingerprint"]] = rec | {"sibling_of": fp}
        self.save()

    def save(self) -> None:
        by_state = Counter(r["state"] for r in self.states.values())
        data = {
            "project": str(self.project),
            "run": str(self.out),
            "max_usd": self.max_c / 100,
            "reserved_usd": self.reserved / 100,
            "findings_by_state": dict(by_state),
            "prs_opened": self.made["pr"],
            "issues_filed": self.made["issue"],
            "spawner_not_located": self.made["spawner"],
            "findings": self.states,
        }
        self.file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1))
        tmp.replace(self.file)

    # -- GitHub --

    def open_item(self, group: list[dict[str, Any]]) -> str | None:
        """'PR' or 'issue' when one is open for a fingerprint of the group (I-e)."""
        repos = {r for root in self.roots if (r := self.github(self.top(root.path)))}
        for c in group:
            fp = c["fingerprint"]
            for repo in sorted(repos):
                pr = ["gh", "pr", "list", "-R", repo, "--state", "open", "--head", f"mine/{fp}"]
                if evolve._run([*pr, "--json", "number", "-q", "length"], cwd=self.project).strip() not in ("", "0"):
                    return "PR"
            if self.repo:
                issue = ["gh", "issue", "list", "-R", self.repo, "--state", "open", "--search", f"mine:{fp} in:body"]
                if evolve._run([*issue, "--json", "number", "-q", "length"], cwd=self.project).strip() not in ("", "0"):
                    return "issue"
        return None

    def evidence(self, group: list[dict[str, Any]]) -> list[str]:
        c = group[0]
        out = [mine._issue_body(c, self.cards.get(c["fingerprint"]))]
        if group[1:]:
            out += ["", "Sibling clusters with the same target:"]
            out += [f"- <!-- mine:{s['fingerprint']} --> `{s['fingerprint']}`: {s['calls']} calls" for s in group[1:]]
        return [*out, "", f"Mined from `{self.project.name}` sessions; run `{self.out}`."]

    def issue(self, group: list[dict[str, Any]], state: str, reason: str, extra: list[str]) -> None:
        """File the group's mine:<fp> issue in the project, with the reason, and record the state. Every line is
        redacted: reasons, actions and command errors come from models and tools."""
        c = group[0]
        url = None
        if self.repo is None:
            print(f"skip issue: {self.project} has no GitHub remote")
        else:
            body = mine.redact("\n".join([*self.evidence(group), "", f"**evolve tick:** {state}: {reason}", *extra]))
            title = mine.redact(f"mine: {c['decision'].get('title') or c['signature']}")
            with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as tmp:
                tmp.write(body)
            try:
                create = ["gh", "issue", "create", "-R", self.repo, "--title", title, "--body-file", tmp.name]
                url = evolve._run(create, cwd=self.project).strip()
            finally:
                Path(tmp.name).unlink()
            self.made["issue"] += 1
        self.set(group, state, mine.redact(reason), url=url)

    def failed(self, group: list[dict[str, Any]], e: ArbiterExit) -> None:
        """A git or gh command failed outside the fix steps: `error`, with no issue filed, since a filed issue would
        dedupe a finding whose failure may be transient; `error` is not final, so the next tick retries it."""
        self.set(group, "error", mine.redact(e.message)[:300])

    # -- one finding --

    def locate(self, group: list[dict[str, Any]]) -> tuple[list[Path], str]:
        """Targets found without a model call, or ([], why none)."""
        c = group[0]
        d = c["decision"]
        if (h := hint(d.get("target"), self.roots)) is not None:
            return [h], ""
        if d["fix_type"] == "brief":
            lines = c.get("brief_lines") or {}
            found = [f for t in c.get("agent_types") or [] if (f := definition(lines.get(t) or [], self.roots))]
            return sorted(set(found)), "no agent definition holds half its role lines"
        files = emitters(c.get("error_line") or "", self.roots)
        named = _named(files, d.get("action") or "", self.roots) if len(files) > 1 else files
        if len(named) == 1:
            return named, ""
        listing = ", ".join(str(f) for f in files)
        return [], f"several files emit the message: {listing}" if files else "no file emits the message"

    def process(self, group: list[dict[str, Any]]) -> None:
        c = group[0]
        fp, kind = c["fingerprint"], c["decision"]["fix_type"]
        if (prev := self.prev.get(fp)) and prev.get("state") in FINAL:
            for s in group:
                self.states[s["fingerprint"]] = self.prev.get(s["fingerprint"], prev) | {"earlier": True}
            return
        if kind in ("ignore", "undecided"):
            self.set(group, "skipped", kind)
        elif (item := self.open_item(group)) is not None:
            self.set(group, "skipped", f"{item} open")
        elif kind not in REPO_FIX:
            self.issue(group, "issue", kind, [])
        else:
            self.repo_fix(group)

    def repo_fix(self, group: list[dict[str, Any]]) -> None:
        c = group[0]
        kind = c["decision"]["fix_type"]
        targets, why = self.locate(group)
        if not targets:  # a brief fix never edits the spawner alone (V14)
            self.issue(group, "issue", "no target located", [why])
            return
        find_spawner = kind == "brief" and not hint(c["decision"].get("target"), self.roots)
        locate = self.pair // 2 if find_spawner else 0  # the locate call has the fix call's cap
        if self.reserved + locate + self.pair > self.max_c:
            calls = "locate, fix and review calls" if find_spawner else "fix and review pair"
            self.set(group, "capped", f"the {calls} would pass {usd(self.max_c)}")
            return
        note = ""
        if find_spawner:
            self.reserved += locate
            self.save()
            if (s := spawner(c, self.roots)) is not None:
                targets = sorted({*targets, s})
            else:
                note = "spawner not located"
        self.fix(group, targets, note)

    def fix(self, group: list[dict[str, Any]], targets: list[Path], note: str) -> None:
        fp = group[0]["fingerprint"]
        root = _root_of(targets[0], self.roots)
        assert root is not None  # targets are located under a root
        top = self.top(root.path)
        # shortcut: one PR per finding, so targets in another repository than the first are left out (and listed)
        rels = [str(t.relative_to(top)) for t in targets if t.is_relative_to(top)]
        skipped = [str(t) for t in targets if not t.is_relative_to(top)]
        branch = f"mine/{fp}"
        wt = evolve.worktree(top, (root.worktrees or WORKTREES / top.name) / fp, branch, fresh=True)
        self.set(group, "located", "", targets=rels, branch=branch)
        try:
            facts = self.facts(group)
            reply, edits = self.request_edits(group, wt, rels, facts)
            paths = self.apply_and_guard(group, wt, rels, reply, edits)
            diff = self.review_diff(wt, paths, facts)
            check = self.run_check(root, top, wt, paths, diff)
            self.ship(group, top, wt, paths, diff=diff, check=check, note=note, skipped=skipped)
        except _Fail as f:
            self.drop(top, wt, branch)
            self.issue(group, f.state, f.reason, f.extra)
        except ArbiterExit as e:
            if e.code != 3:
                with suppress(ArbiterExit):  # best effort: the finding is recorded as an error either way
                    self.drop(top, wt, branch)
            raise

    def facts(self, group: list[dict[str, Any]]) -> dict[str, Any]:
        c = group[0]
        d = c["decision"]
        return {k: c[k] for k in ("fingerprint", "class", "signature", "error_key", "calls")} | {
            "sessions": len(c["sessions"]),
            "summary": c.get("summary"),
            "action": d.get("action"),
            "title": d.get("title"),
            "siblings": [s["fingerprint"] for s in group[1:]],
        }

    def request_edits(
        self, group: list[dict[str, Any]], wt: Path, rels: list[str], facts: dict[str, Any]
    ) -> tuple[str, object]:
        """The mine-fix reply and its edits; a target that is not UTF-8 or holds a secret ends the finding before
        the call (nothing is reserved), a refusal ends it as `refused`."""
        texts: dict[str, str] = {}
        for r in rels:
            try:
                texts[r] = _text(wt / r)
            except UnicodeDecodeError:
                raise _Fail("apply", [f"`{r}` is not UTF-8 text"]) from None
        if held := [r for r, text in texts.items() if mine.has_secret(text)]:
            raise _Fail("secret in target", [f"Not sent to a model: {', '.join(held)} holds a secret-like value"])
        self.reserved += self.pair  # fix and review together, so no fix is paid for and thrown away (C3)
        self.save()
        brief = group[0]["decision"]["fix_type"] == "brief"
        files = "\n\n".join(f"## {r}\n\n{t}" for r, t in texts.items())
        notes = [FIX_BRIEF_NOTE if brief else FIX_TEST_NOTE]
        prompt = "\n\n".join([FIX_PROMPT, *notes, f"Finding:\n{json.dumps(facts, indent=1)}", f"Files:\n\n{files}"])
        try:
            reply = harness.call(harness.MINE_FIX, prompt, cwd=wt, timeout=900)
        except harness.HarnessError as e:
            raise _Fail("apply", [f"mine-fix call failed: {str(e)[:300]}"]) from None
        try:
            got = extract_json(reply)
        except ValueError:
            got = None
        if isinstance(got, dict) and isinstance(got.get("refuse"), str):
            action = group[0]["decision"].get("action")
            raise _Fail(got["refuse"], ["", f"**Action:** {action}"], state="refused")
        return reply, got.get("edits") if isinstance(got, dict) else None

    def apply_and_guard(
        self, group: list[dict[str, Any]], wt: Path, rels: list[str], reply: str, edits: object
    ) -> list[str]:
        """Write the guarded edits into the worktree; the paths they changed."""
        kind = group[0]["decision"]["fix_type"]
        new = apply_edits(wt, edits, rels, brief=kind == "brief", tests=kind != "brief")
        if isinstance(new, tuple):
            raise _Fail(new[0], [new[1], "", "mine-fix reply:", _fence(reply[-4000:])])
        for path, text in new.items():
            (wt / path).parent.mkdir(parents=True, exist_ok=True)
            (wt / path).write_text(text)
        return sorted(new)

    def review_diff(self, wt: Path, paths: list[str], facts: dict[str, Any]) -> str:
        """Stage the edited paths and have mine-review read their diff, before any check runs the change."""
        evolve._run(["git", "add", "--", *paths], cwd=wt)
        diff = evolve._run(["git", "diff", "--cached"], cwd=wt)
        if not diff.strip():
            raise _Fail("apply", ["the edits change nothing"])
        finding = f"Finding:\n{json.dumps(facts, indent=1)}"
        review = "\n\n".join([REVIEW_PROMPT, finding, f"Diff:\n{mine.redact(diff)}"])
        try:
            verdict = extract_json(harness.call(harness.MINE_REVIEW, review, cwd=wt, timeout=900))
        except (harness.HarnessError, ValueError) as e:
            verdict = {"clear": False, "findings": [f"review failed: {str(e)[:300]}"]}
        said = verdict.get("findings") if isinstance(verdict, dict) else None
        if not (isinstance(verdict, dict) and verdict.get("clear") is True and said == []):
            listed = [f"- {p}" for p in said] if isinstance(said, list) and said else []
            listed = listed or ["- review answered no clear verdict"]
            raise _Fail("review", ["", "Review findings:", *listed, "", "Diff:", _fence(diff)])
        return diff

    def run_check(self, root: Root, top: Path, wt: Path, paths: list[str], diff: str) -> str:
        """The root's check, which must pass and leave every path but the edited ones as it found them."""
        if not root.check:
            return "no repo check"
        ok, tail = _sh(root.check, wt / root.path.relative_to(top))
        if not ok:
            extra = ["", "Diff:", _fence(diff), "", f"Check `{root.check}` failed; last {CHECK_LINES} lines:"]
            raise _Fail("check", [*extra, _fence(tail)])
        status = evolve._run(["git", "status", "--porcelain", "-z", "--untracked-files=all"], cwd=wt)
        # an edited path is staged (worktree column blank) unless the check changed it again
        touched = [e[3:] for e in status.split("\0") if e and (e[3:] not in paths or e[1] != " ")]
        if touched:
            raise _Fail("guard", [f"the check `{root.check}` changed paths: {', '.join(sorted(touched))}"])
        return f"`{root.check}` passed"

    def ship(
        self,
        group: list[dict[str, Any]],
        top: Path,
        wt: Path,
        paths: list[str],
        *,
        diff: str,
        check: str,
        note: str,
        skipped: list[str],
    ) -> None:
        """Signed commit of the edited paths, push, PR; a failed push or PR create files `issue: push`."""
        c = group[0]
        branch = f"mine/{c['fingerprint']}"
        if (repo := self.github(top)) is None:
            raise _Fail("no remote", [f"`{top.name}` has no GitHub origin; the reviewed diff:", "", _fence(diff)])
        title = mine.redact(f"{self.prefix} {c['decision'].get('title') or c['signature']}")
        lines = [*self.evidence(group), "", f"Check: {check}.", "Review: clear.", *([f"**{note}**"] if note else [])]
        if skipped:
            lines += ["", "Targets in another repository, not changed by this PR:", *(f"- `{s}`" for s in skipped)]
        try:
            evolve.signed_commit(wt, title, paths)
        except ArbiterExit as e:
            if e.code != 3:  # a commit hook rejected the change: a failed check, not a signing failure
                out = e.output if isinstance(e, evolve.CommandFailed) else e.message
                tail = "\n".join(out.splitlines()[-CHECK_LINES:])
                raise _Fail(
                    "check", ["", "Diff:", _fence(diff), "", "`git commit` was rejected:", _fence(tail)]
                ) from None
            self.drop(top, wt, branch)
            self.set(group, "stopped", f"signing failed for {branch}")
            raise Stopped(f"stopped: signing failed for {branch}: {e.message}") from None
        body = mine.redact("\n".join(lines))
        try:
            url = evolve.push_pr(wt, branch, title=title, body=body, repo=repo, state="open", lease=True)
        except ArbiterExit as e:
            self.drop(top, wt, None)
            self.issue(group, "issue", "push", [f"Signed local branch `{branch}` in `{top}`: {e.message}"])
            return
        self.drop(top, wt, None)
        self.made["pr"] += 1
        self.made["spawner"] += note == "spawner not located"
        self.set(group, "pr_open", note, url=url, branch=branch)

    def drop(self, top: Path, wt: Path, branch: str | None) -> None:
        """Remove the worktree, and the branch when it is not kept for an issue or a PR."""
        evolve._run(["git", "worktree", "remove", "--force", str(wt)], cwd=top)
        if branch:
            evolve._run(["git", "branch", "-D", branch], cwd=top)


def _label(r: dict[str, Any] | None) -> str:
    if r is None:
        return "not reached"
    label = f"{r['state']}: {r['reason']}" if r.get("reason") else r["state"]
    return f"{label} (earlier tick)" if r.get("earlier") else label


def report(t: Tick, clusters: list[dict[str, Any]]) -> str:
    rows = [
        [c["fingerprint"], c["decision"]["fix_type"], c["calls"], _label(r := t.states.get(c["fingerprint"])),
         (r or {}).get("url") or ""]
        for c in sorted(clusters, key=lambda c: -c["calls"])
    ]  # fmt: skip
    head = ["fingerprint", "fix type", "calls", "state", "link"]
    return "\n".join(["", "## Tick", "", f"reserved {usd(t.reserved)} of {usd(t.max_c)}", "", *mine._table(head, rows)])


def run(a: argparse.Namespace) -> int:
    if a.harness:
        os.environ["ARBITER_HARNESS"] = a.harness
    if options.value("harness") not in ("omp", *harness.OFFLINE):
        raise ArbiterExit(2, "arbiter: evolve tick needs --harness omp (it enforces a cost cap)")
    max_c = cents(a.max_usd)  # the budget rounds down, every cap up
    decide_cap = harness.decide_max_usd()
    if not a.no_llm and cents(decide_cap, up=True) > max_c:
        raise ArbiterExit(2, f"arbiter: --max-usd {a.max_usd:g} is below the decide cap {float(decide_cap):g}")
    pair = 2 * cents(harness.mine_fix_max_usd(), up=True)
    project = Path(a.project).expanduser().resolve()
    prefix, roots = load_config(project, a.root, a.check)
    reserved = 0 if a.no_llm else cents(decide_cap, up=True)  # A9: decide is reserved first
    out, findings, cards = mine.collect(a)
    tick_file = mine.OUT / project.name / "tick.json"
    prev = json.loads(tick_file.read_text()).get("findings", {}) if tick_file.exists() else {}
    t = Tick(project, out, prefix, roots, max_c, reserved, pair, {c["fingerprint"]: c for c in cards}, prev)
    t.repo = mine.github_repo(project)
    stopped = None
    try:
        for group in _groups(findings["clusters"], roots):
            try:
                t.process(group)
            except ArbiterExit as e:
                if e.code == 3:
                    raise
                t.failed(group, e)  # a git or gh failure ends this finding, not the tick
    except Stopped as e:
        stopped = str(e)
    finally:  # tick.json and the report are written however the loop ends
        t.save()
        with (out / "report.md").open("a") as f:
            f.write(report(t, findings["clusters"]) + "\n")
        print(out)
    if stopped:
        raise ArbiterExit(3, stopped)
    return 0
