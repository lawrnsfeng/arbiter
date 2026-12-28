"""arbiter evolve mine: recurring shell failures of coding agents, mined from omp session transcripts.

Mechanical first: every bash call of the window, failed calls clustered by class, program and error line, a
recurrence gate (sessions and calls). Then a cheap model reads a few redacted examples per kept cluster, one Opus
call picks each cluster's fix type, and recipe cards are checked by running them. Writes findings.json (the signal
file for the evolve loop) and report.md under ~/.cache, outside the repo: the samples hold private command text."""

import argparse
import hashlib
import json
import os
import re
import shlex
import subprocess
import tempfile
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from . import ArbiterExit, harness
from .agents import extract_json
from .evolve import CACHE, _run

SESSIONS = Path.home() / ".omp" / "agent" / "sessions"
OUT = CACHE / "mine"
READ_ROLE = "mine-read"  # not a verify role: resolves to the finder model (Haiku / omp smol), Sonnet blocked
CLASSES = (
    "policy-block",
    "not-found",
    "missing-path",
    "bad-usage",
    "missing-module",
    "timeout",
    "real-failure",
    "other",
)
FIX_TYPES = ("environment", "policy", "visibility", "recipe", "brief", "ignore")
TAIL = 400
FIX_WINDOW = 5  # a working form must follow its failure within this many calls of the same agent
RETIRE_DAYS = 30
ROLE_LINE_MIN = 40  # shorter role lines are boilerplate that many files hold
CONTEXT_CHARS = 2000
# omp system prompts mark their sections with a line like "⁂ Role"
_SECTION = re.compile(r"^[⁂§] (\w[\w ]*)$")

# failure classes in match order; real-failure is the code under work failing, not agent waste
_CLASS_RES = (
    ("policy-block", re.compile(r"^Blocked|deny rule", re.MULTILINE)),
    ("not-found", re.compile(r"command not found|: not found|No such file or directory \(os error 2\)")),
    (
        "bad-usage",
        re.compile(
            r"unexpected argument|unrecognized (option|argument)|invalid option"
            r"|unknown (flag|option|shorthand)|^Usage:",
            re.MULTILINE,
        ),
    ),
    ("missing-module", re.compile(r"No module named|Cannot find module")),
    ("missing-path", re.compile(r"No such file or directory|cannot access|does not exist|pathspec .* did not match")),
    ("timeout", re.compile(r"(?i)timed out|timeout after")),
    (
        "real-failure",
        re.compile(
            r"test result: FAILED|error\[E\d+\]|could not compile|panicked at|AssertionError|--- FAIL|^FAIL\b"
            r"|Traceback \(most recent call last\)",
            re.MULTILINE,
        ),
    ),
)
_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_HOME = re.compile(r"/home/[^/\s]+")
_SHA = re.compile(r"\b[0-9a-fA-F]{7,}\b")
_DIGITS = re.compile(r"\d+")
_KEY_LINE = re.compile(r"error|Error|Blocked|deny rule|not found")
_EXIT_TEXT = re.compile(r"\[exit code (\d+)\]|Command exited with code (\d+)")
# lines the harness adds to every result: no error text in them
_MARKER_LINE = re.compile(
    r"^\s*(?:\[exit code \d+\]|Command exited with code \d+|\(no output\)|\[took [\d.]+m?s\]"
    r"|Wall time: [\d.]+ seconds|[\d\s.:,]+)\s*$",
    re.MULTILINE,
)
# leading noise before the real program: set -x;  cd DIR &&  VAR=value  timeout N  nice  time  uv run --flags
_PREFIX = re.compile(
    r"^\s*(?:set\s+[-+][\w-]*(?:\s+\S+)?\s*;\s*"
    r"|cd\s+\S+\s*(?:&&|;)\s*"
    r"|[A-Za-z_]\w*=(?:'[^']*'|\"[^\"]*\"|\S*)\s+"
    r"|timeout\s+(?:-\S+\s+)*\S+\s+"
    r"|nice\s+(?:-n\s*\S+\s+|-\d+\s+)?"
    r"|time\s+"
    r"|uv\s+run\s+(?:(?:--with|--from|--python|--project|--directory|-p)\s+\S+\s+|--?[\w-]+(?:=\S+)?\s+)*)"
)
_CUT = re.compile(r"&&|\|\||[|;\n]")
SUBCOMMANDS = frozenset(
    "make cargo git gh npm npx docker go uv adb rtk python3 node bun".split()  # noqa: SIM905
)
_VALUE_FLAGS = frozenset({"-C", "-c", "-R", "--repo"})
RULE_FILES = re.compile(r"CLAUDE\.md|lessons-digest|\.claude/rules|RTK\.md")
_SECRETS = (
    re.compile(r"gh[pousr]_\w{20,}"),
    re.compile(r"sk-[\w-]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"(?i)bearer\s+\S+"),
    re.compile(r"(?i)(password|passwd|secret|token|api[_-]?key)\s*[=:]\s*\S+"),
    re.compile(r"xox[abeprs]-[\w-]{10,}"),
    re.compile(r"eyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]+"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.DOTALL),
)
ENV_FILE = re.compile(r"\.env(?![.\w])")
SECRET_PATH = re.compile(r"\.env(?![.\w])|age\.key|\.creds|/\.token|\.keystore|\.jks|\.ssh/")
_SHELL_CHARS = frozenset(";&|><$`\n")
_GH_READ = {
    "issue": {"view", "list"},
    "pr": {"view", "list", "diff", "checks"},
    "repo": {"view"},
    "run": {"list", "view"},
}
_GH_API_WRITE = ("-X", "--method", "-f", "-F", "--field", "--raw-field", "--input")
_GIT_READ = frozenset({"log", "show", "status", "diff", "rev-parse", "merge-base", "ls-files"})
_PLAIN_READ = frozenset({"jq", "rg", "grep", "ls", "cat", "head", "wc"})
_FIND_WRITE = frozenset({"-delete", "-exec", "-execdir", "-ok", "-okdir", "-fprint", "-fprint0", "-fprintf", "-fls"})
_IMPORT_ONLY = re.compile(r"^import [\w., ]+$")
# a plain index name only: a URL, path, VCS ref or version spec would make uv fetch and build arbitrary code
_PYPI_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_GITHUB = re.compile(r"(?:https://github\.com/|git@github\.com:)([\w.-]+)/([\w.-]+?)(?:\.git)?/?$")

DECIDE_PROMPT = """You curate fixes for recurring failures of coding agents. For each cluster choose one fix_type:
environment (install or link a tool), policy (a deny rule or hook blocks harmless commands: change it),
visibility (the right command is already documented, documented=true: a hook or message must point to it),
recipe (a one-line command card is the right fix), brief (an agent role is told to do something it may not),
ignore (not avoidable). Prefer fixing the source over a recipe. Answer with only JSON:
{"findings": [{"fingerprint": "...", "fix_type": "...", "title": "<=80 chars", "action": "the exact change",
"target": "file path or null", "recipe": {"goal": "...", "command": "...", "success": "..."} or null}]}"""
READ_PROMPT = (
    "These shell calls by coding agents failed the same way. From the examples only, answer with JSON "
    '{"goal": what the agent was trying to do, "error": the cause in one sentence, "working_command": the command '
    "that achieved the goal if an example shows one, else null}."
)


@dataclass(frozen=True, slots=True)
class Call:
    session: str
    agent: str
    at: str
    model: str
    command: str
    exit: int
    tail: str
    chars: int = 0  # full result length, for the rule re-read cost
    agent_type: str = ""  # session_init.agent of a subagent file
    role: tuple[str, ...] = ()  # its Role section lines of at least ROLE_LINE_MIN characters
    context: str = ""  # its Context section, cut to CONTEXT_CHARS


def _now() -> datetime:
    return datetime.now(UTC)


def _ts(text: str) -> datetime:
    return datetime.fromisoformat(text)


def session_dir(project: Path, root: Path = SESSIONS) -> Path:
    """omp keeps a project's sessions under its home-relative path with / turned into -."""
    d = root / ("-" + str(project.resolve().relative_to(Path.home())).replace("/", "-"))
    if not d.is_dir():
        raise ArbiterExit(2, f"arbiter: no omp sessions for {project} under {root}")
    return d


# --- loading ---------------------------------------------------------------------------------------------------


def _exit_code(msg: dict[str, Any], text: str) -> int:
    status = ((msg.get("details") or {}).get("trace") or {}).get("status")
    if isinstance(status, int):
        return status
    if m := _EXIT_TEXT.search(text):
        return int(m.group(1) or m.group(2))
    return 1 if msg.get("isError") else 0


def _messages(path: Path) -> Iterator[tuple[str, dict[str, Any]]]:
    """(timestamp, message) of every message line that mentions bash; unreadable lines are skipped."""
    with path.open(errors="replace") as f:
        for line in f:
            if '"bash"' not in line:  # cheap skip: thinking and other tools make most of the bytes
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(rec, dict) and rec.get("type") == "message" and isinstance(rec.get("message"), dict):
                yield rec.get("timestamp", ""), rec["message"]


def _bash_calls(msg: dict[str, Any]) -> Iterator[tuple[str, str]]:
    """(tool call id, command) of each bash call in an assistant message."""
    for item in msg.get("content") or []:
        if isinstance(item, dict) and item.get("type") == "toolCall" and item.get("name") == "bash":
            cmd = (item.get("arguments") or {}).get("command")
            if isinstance(cmd, str):
                yield item.get("id", ""), cmd


def _result_text(msg: dict[str, Any]) -> str:
    return "".join(
        c.get("text", "") for c in msg.get("content") or [] if isinstance(c, dict) and c.get("type") == "text"
    )


def _sections(prompt: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    lines: list[str] = []
    for line in prompt.splitlines():
        if m := _SECTION.match(line.strip()):
            lines = out.setdefault(m.group(1), [])
        else:
            lines.append(line)
    return out


def _init(path: Path) -> tuple[str, tuple[str, ...], str]:
    """(agent type, Role lines, Context text) from a subagent file's session_init record; empty when it has none."""
    with path.open(errors="replace") as f:
        try:
            rec = json.loads(f.readline())
        except json.JSONDecodeError:
            return "", (), ""
    if not isinstance(rec, dict) or rec.get("type") != "session_init":
        return "", (), ""
    sp = rec.get("systemPrompt")
    secs = _sections("\n".join(x for x in sp if isinstance(x, str)) if isinstance(sp, list) else str(sp or ""))
    role = tuple(dict.fromkeys(s for ln in secs.get("Role", []) if len(s := ln.strip()) >= ROLE_LINE_MIN))
    context = "\n".join(secs.get("Context", [])).strip()[:CONTEXT_CHARS]
    return str(rec.get("agent") or ""), role, context


def _calls_in(path: Path, session: str, agent: str, since: datetime) -> list[Call]:
    pending: dict[str, tuple[str, str, str]] = {}
    out: list[Call] = []
    kind, role, context = _init(path)
    for at, msg in _messages(path):
        if msg.get("role") == "assistant":
            pending |= {cid: (cmd, at, msg.get("model", "")) for cid, cmd in _bash_calls(msg)}
        elif msg.get("role") == "toolResult" and msg.get("toolName") == "bash":
            started = pending.pop(msg.get("toolCallId", ""), None)
            if started is None or not started[1] or _ts(started[1]) < since:
                continue
            text = _result_text(msg)
            cmd, when, model = started
            code, tail = _exit_code(msg, text), text[-TAIL:]
            out.append(Call(session, agent, when, model, cmd, code, tail, len(text), kind, role, context))
    return out


def load_calls(d: Path, since: datetime) -> list[Call]:
    """Every bash call with its result: main sessions (agent "main") and their subagents (d/<stem>/**/*.jsonl)."""
    calls: list[Call] = []
    for main in sorted(d.glob("*.jsonl")):
        calls += _calls_in(main, main.stem, "main", since)
        sub = d / main.stem
        if sub.is_dir():
            for f in sorted(sub.rglob("*.jsonl")):
                calls += _calls_in(f, main.stem, str(f.relative_to(sub).with_suffix("")), since)
    return sorted(calls, key=lambda c: (c.session, c.agent, c.at))


# --- signatures and classes ------------------------------------------------------------------------------------


def first_segment(cmd: str) -> str:
    s = cmd
    while (m := _PREFIX.match(s)) and m.end():
        s = s[m.end() :]
    return _CUT.split(s, maxsplit=1)[0].strip()


def signature(cmd: str) -> str:
    toks = first_segment(cmd).split()
    if not toks:
        return ""
    prog = toks[0].rsplit("/", 1)[-1]
    if prog not in SUBCOMMANDS:
        return prog
    skip = False
    for t in toks[1:]:
        if skip:
            skip = False
        elif t in _VALUE_FLAGS:
            skip = True
        elif not t.startswith(("-", "<", ">")):
            return f"{prog} {t}"
    return prog


def failure_class(tail: str) -> str:
    return next((name for name, rx in _CLASS_RES if rx.search(tail)), "other")


def _norm(text: str) -> str:
    """Digits, hashes and home paths out, so the same failure in two places keys the same."""
    return _DIGITS.sub("N", _SHA.sub("SHA", _HOME.sub("~", text)))


def error_line(tail: str) -> str:
    """The failure's error line as printed; "" for a failure that printed nothing but harness markers."""
    lines = [ln.strip() for ln in _MARKER_LINE.sub("", _ANSI.sub("", tail)).splitlines() if ln.strip()]
    return next((ln for ln in reversed(lines) if _KEY_LINE.search(ln)), lines[-1] if lines else "")


def error_key(tail: str) -> str:
    """The error line, normalised, so the same failure in two places keys the same."""
    return _norm(error_line(tail))[:100]


# --- redaction -------------------------------------------------------------------------------------------------


def redact(text: str) -> str:
    for rx in _SECRETS:
        text = rx.sub("<redacted>", text)
    return text


def has_secret(text: str) -> bool:
    return any(rx.search(text) for rx in _SECRETS)


def _example(c: Call) -> dict[str, str] | None:
    """A redacted example; None for a command that names an env file."""
    if ENV_FILE.search(c.command):
        return None
    return {"command": redact(c.command)[:TAIL], "tail": redact(c.tail)[-TAIL:]}


# --- clustering ------------------------------------------------------------------------------------------------


def _fingerprint(cls: str, sig: str, key: str) -> str:
    return hashlib.sha1(f"{cls}|{sig}|{key}".encode()).hexdigest()[:10]


def cluster(calls: list[Call], min_sessions: int, min_calls: int) -> list[dict[str, Any]]:
    """Failed calls (not real-failure) grouped by fingerprint, with the working forms agents switched to."""
    groups: dict[str, list[Call]] = defaultdict(list)
    meta: dict[str, tuple[str, str, str]] = {}
    fixes: dict[str, Counter[str]] = defaultdict(Counter)
    by_agent: dict[tuple[str, str], list[Call]] = defaultdict(list)
    for c in calls:
        by_agent[c.session, c.agent].append(c)
    for seq in by_agent.values():
        for i, c in enumerate(seq):
            if c.exit == 0 or (cls := failure_class(c.tail)) == "real-failure":
                continue
            # a silent failure (grep with no match, a test command) carries no error to learn from
            if not (key := error_key(c.tail)):
                continue
            sig = signature(c.command)
            fp = _fingerprint(cls, sig, key)
            groups[fp].append(c)
            meta[fp] = (cls, sig, key)
            for nxt in seq[i + 1 : i + 1 + FIX_WINDOW]:
                if nxt.exit == 0 and nxt.command != c.command and signature(nxt.command) == sig:
                    fixes[fp][_norm(first_segment(nxt.command))] += 1
                    break
    total = len(calls) or 1
    out = [
        _record(fp, meta[fp], members, fixes[fp], total)
        for fp, members in groups.items()
        if len({c.session for c in members}) >= min_sessions and len(members) >= min_calls
    ]
    return sorted(out, key=lambda x: -x["calls"])


def _examples(members: list[Call], limit: int = 5) -> list[dict[str, str]]:
    """Up to `limit` redacted examples from distinct sessions, newest first."""
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for c in sorted(members, key=lambda c: c.at, reverse=True):
        if len(out) == limit:
            break
        if c.session not in seen and (ex := _example(c)) is not None:
            seen.add(c.session)
            out.append(ex)
    return out


def _record(
    fp: str, meta: tuple[str, str, str], members: list[Call], fixes: Counter[str], total: int
) -> dict[str, Any]:
    cls, sig, key = meta
    newest = max(members, key=lambda c: c.at)
    types = sorted({c.agent_type for c in members if c.agent_type})
    return {
        "fingerprint": fp,
        "class": cls,
        "signature": sig,
        "error_key": redact(key),
        "calls": len(members),
        "sessions": sorted({c.session for c in members}),
        "agents": len({c.agent for c in members}),
        "first_seen": min(c.at for c in members),
        "last_seen": max(c.at for c in members),
        "rate_per_1k": round(len(members) * 1000 / total, 3),
        "examples": _examples(members),
        "fixes": dict(fixes.most_common()),
        # for evolve tick's locating: the message as printed, and the failing agents' briefs
        "error_line": redact(error_line(newest.tail)),
        "agent_types": types,
        "brief_lines": {
            t: [redact(ln) for ln in dict.fromkeys(ln for c in members if c.agent_type == t for ln in c.role)]
            for t in types
        },
        "context": redact(next((c.context for c in members if c.context), "")),
    }


def metrics(calls: list[Call]) -> dict[str, Any]:
    failed = [c for c in calls if c.exit != 0]
    rereads = [
        c for c in calls if first_segment(c.command).startswith("cat ") and RULE_FILES.search(first_segment(c.command))
    ]
    return {
        "bash_calls": len(calls),
        "failed": len(failed),
        "by_class": dict(Counter(failure_class(c.tail) for c in failed).most_common()),
        "rule_rereads": {
            "calls": len(rereads),
            "agents": len({(c.session, c.agent) for c in rereads}),
            "result_chars": sum(c.chars for c in rereads),
        },
    }


# --- model reads -----------------------------------------------------------------------------------------------


def read_cluster(c: dict[str, Any], cwd: Path, problems: list[str]) -> dict[str, Any] | None:
    """The cheap model's reading of one cluster's examples; None, with the reason added to `problems`, when the
    call fails or answers no JSON object."""
    parts = [READ_PROMPT, *(f"$ {ex['command'][:TAIL]}\n{ex['tail'][-TAIL:]}" for ex in c["examples"])]
    if c["fixes"]:
        top = list(c["fixes"])[:3]
        parts.append("Commands the agents ran successfully next:\n" + "\n".join(redact(f) for f in top))
    try:
        reply = harness.call(READ_ROLE, "\n\n".join(parts), tools=harness.Tools.NONE, cwd=cwd, timeout=300)
        got = extract_json(reply)
    except (harness.HarnessError, ValueError) as e:
        problems.append(f"{c['fingerprint']} read failed: {redact(str(e))[:300]}")
        return None
    if not isinstance(got, dict):
        problems.append(f"{c['fingerprint']} read answered no JSON object: {redact(json.dumps(got))[:300]}")
        return None
    return got


def project_docs(project: Path) -> str:
    files = [project / "CLAUDE.md", project / "AGENTS.md", project / "Makefile", Path.home() / ".claude" / "CLAUDE.md"]
    files += sorted((project / ".claude" / "rules").rglob("*.md")) if (project / ".claude" / "rules").is_dir() else []
    return "\n".join(f.read_text(errors="replace") for f in files if f.is_file())


def documented(cmd: str, docs: str) -> bool:
    toks = cmd.split()[:3]
    return bool(toks) and " ".join(toks) in docs


def _valid(f: object, fps: set[str]) -> str | None:
    """Why a decide entry is rejected, or None."""
    if not isinstance(f, dict):
        return "not an object"
    if not isinstance(f.get("fingerprint"), str) or f["fingerprint"] not in fps:
        return f"unknown fingerprint {f.get('fingerprint')!r}"
    if f.get("fix_type") not in FIX_TYPES:
        return f"fix_type {f.get('fix_type')!r} not in {', '.join(FIX_TYPES)}"
    recipe = f.get("recipe")
    card = isinstance(recipe, dict) and all(isinstance(recipe.get(k), str) for k in ("goal", "command", "success"))
    if (f["fix_type"] == "recipe") != card:
        return "recipe must be given exactly when fix_type is recipe"
    return None


def decide(clusters: list[dict[str, Any]], cwd: Path) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """One Opus call: each cluster's fix. Returns the valid decisions by fingerprint and the rejected entries."""
    rows = [
        {
            k: c[k] if k != "sessions" else len(c[k])
            for k in ("fingerprint", "class", "signature", "error_key", "calls", "sessions", "last_seen")
        }
        | {"summary": c.get("summary"), "documented": c.get("documented"), "fixes": list(c["fixes"])[:3]}
        for c in clusters
    ]
    prompt = f"{DECIDE_PROMPT}\n\nClusters:\n{json.dumps(rows, indent=1)}"
    try:
        reply = harness.call(harness.DECIDE, prompt, cwd=cwd, timeout=900)
    except harness.HarnessError as e:
        return {}, [f"decide call failed: {redact(str(e))[:300]}"]
    try:
        got = extract_json(reply)
    except ValueError:
        return {}, [f"decide reply has no JSON ({len(reply)} chars): {redact(reply)[-300:]!r}"]
    entries = got.get("findings") if isinstance(got, dict) else None
    if not isinstance(entries, list):
        return {}, [f"no findings list: {redact(json.dumps(got))[:300]}"]
    fps = {c["fingerprint"] for c in clusters}
    decisions: dict[str, dict[str, Any]] = {}
    rejected = []
    for f in entries:
        if (why := _valid(f, fps)) is not None:
            rejected.append(f"{why}: {redact(json.dumps(f))[:300]}")
        elif f["fingerprint"] not in decisions:
            decisions[f["fingerprint"]] = {k: f.get(k) for k in ("fix_type", "title", "action", "target", "recipe")}
    return decisions, rejected


# --- recipe verification ---------------------------------------------------------------------------------------


def _gh_ok(args: list[str]) -> bool:
    if len(args) >= 2 and args[1] in _GH_READ.get(args[0], set()):
        return True
    return args[:1] == ["api"] and not any(a.startswith(_GH_API_WRITE) for a in args[1:])


def _git_ok(args: list[str]) -> bool:
    read = args[:1] and (args[0] in _GIT_READ or args[:2] == ["remote", "get-url"])
    return bool(read) and not any(a.startswith("--output") for a in args)


def _uv_ok(args: list[str]) -> bool:
    """run --with <pkg>... python3 -c 'import x, y', each <pkg> a plain index name."""
    i = 1
    while i + 1 < len(args) and args[i] == "--with" and _PYPI_NAME.fullmatch(args[i + 1]):
        i += 2
    return (
        args[:1] == ["run"]
        and i > 1
        and args[i : i + 2] == ["python3", "-c"]
        and len(args) == i + 3
        and bool(_IMPORT_ONLY.match(args[i + 2]))
    )


# program -> predicate over its arguments; a program missing here is never run
_ALLOWED: dict[str, Callable[[list[str]], bool]] = {
    "gh": _gh_ok,
    "git": _git_ok,
    "find": lambda args: not _FIND_WRITE & set(args),
    "make": lambda args: len(args) == 2 and args[0] == "-n" and not args[1].startswith("-"),
    "uv": _uv_ok,
    "rg": lambda args: not any(a.startswith("--pre") for a in args),
    **dict.fromkeys(_PLAIN_READ - {"rg"}, lambda _args: True),
}


def verifiable(cmd: str) -> list[str] | None:
    """The argv of a read-only command from the allowlist, else None."""
    if _SHELL_CHARS & set(cmd) or SECRET_PATH.search(cmd):
        return None
    try:
        argv = shlex.split(cmd)
    except ValueError:
        return None
    if not argv:
        return None
    prog, args = argv[0], argv[1:]
    # a bare name only: --version/--help is safe for a known program, not for a path the model picked
    known = "/" not in prog and (prog in _ALLOWED or prog in SUBCOMMANDS)
    ok = known and (
        (len(args) == 1 and args[0] in ("--version", "--help")) or (prog in _ALLOWED and _ALLOWED[prog](args))
    )
    return argv if ok else None


def verify(cmd: str, cwd: Path) -> str:
    argv = verifiable(cmd)
    if argv is None:
        return "not-verifiable"
    try:
        p = subprocess.run(
            argv,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=60,
            stdin=subprocess.DEVNULL,
            env=os.environ | {"GH_PAGER": "", "PAGER": "cat"},
        )
    except subprocess.TimeoutExpired:
        return "failed: timeout"
    except OSError:
        return "failed: exit 127"
    return "verified" if p.returncode == 0 else f"failed: exit {p.returncode}"


def _last_used(calls: list[Call]) -> dict[tuple[str, ...], str]:
    """Newest successful call per first three command tokens."""
    used: dict[tuple[str, ...], str] = {}
    for call in calls:
        if call.exit == 0:
            key = tuple(call.command.split()[:3])
            used[key] = max(used.get(key, ""), call.at)
    return used


def _stale(card: dict[str, Any], now: datetime) -> bool:
    """Created and last used (or never used) more than RETIRE_DAYS ago."""
    cutoff = now - timedelta(days=RETIRE_DAYS)
    last = card.get("last_used")
    return _ts(card["first_seen"]) < cutoff and (last is None or _ts(last) < cutoff)


def update_ledger(project: Path, clusters: list[dict[str, Any]], calls: list[Call]) -> list[dict[str, Any]]:
    """Upsert this run's recipe cards, re-verify every card of the project, retire unused stale ones."""
    f = OUT / "recipes.json"
    ledger: list[dict[str, Any]] = json.loads(f.read_text()) if f.exists() else []
    proj, now = str(project), _now()
    cards = {c["fingerprint"]: c for c in ledger if c["project"] == proj}
    for c in clusters:
        d = c.get("decision") or {}
        if d.get("fix_type") != "recipe":
            continue
        card = cards.get(c["fingerprint"])
        if card is None:
            card = {"fingerprint": c["fingerprint"], "project": proj, "first_seen": now.isoformat(), "last_used": None}
            cards[c["fingerprint"]] = card
            ledger.append(card)
        # decided again: a retired card is live again and verified below
        card |= {k: d["recipe"][k] for k in ("goal", "command", "success")} | {
            "sessions": len(c["sessions"]),
            "status": None,
        }
    used = _last_used(calls)
    present = {c["fingerprint"] for c in clusters}
    for card in cards.values():
        if card.get("status") == "retired":
            continue
        last = max(card.get("last_used") or "", used.get(tuple(card["command"].split()[:3]), "")) or None
        card |= {"status": verify(card["command"], project), "last_verified": now.isoformat(), "last_used": last}
        if card["fingerprint"] not in present and _stale(card, now):
            card["status"] = "retired"
    OUT.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(ledger, indent=1))
    return [c for c in ledger if c["project"] == proj]


# --- compare and publish ---------------------------------------------------------------------------------------


def compare(old: dict[str, Any], new: dict[str, Any]) -> list[dict[str, Any]]:
    """Rate per 1k bash calls for every fingerprint in either run; one missing from the new run is at 0."""
    o = {c["fingerprint"]: c for c in old.get("clusters", [])}
    n = {c["fingerprint"]: c for c in new.get("clusters", [])}
    rows = []
    for fp in sorted(o.keys() | n.keys()):
        c = n.get(fp) or o[fp]
        before, after = o[fp]["rate_per_1k"] if fp in o else 0.0, n[fp]["rate_per_1k"] if fp in n else 0.0
        rows.append(
            {
                "fingerprint": fp,
                "signature": c["signature"],
                "error_key": c["error_key"],
                "old": before,
                "new": after,
                "delta": round(after - before, 3),
            }
        )
    return sorted(rows, key=lambda r: r["delta"])


def github_repo(project: Path) -> str | None:
    try:
        url = _run(["git", "-C", str(project), "remote", "get-url", "origin"], cwd=project).strip()
    except ArbiterExit:
        return None
    m = _GITHUB.match(url)
    return f"{m.group(1)}/{m.group(2)}" if m else None


def _issue_body(c: dict[str, Any], card: dict[str, Any] | None) -> str:
    d = c["decision"]
    lines = [
        f"<!-- mine:{c['fingerprint']} -->",
        "| calls | sessions | first seen | last seen | class | error |",
        "|---|---|---|---|---|---|",
        f"| {c['calls']} | {len(c['sessions'])} | {c['first_seen']} | {c['last_seen']} | {c['class']} | "
        f"{_cell(c['error_key'])} |",
        "",
        f"**Action:** {d.get('action')}",
        f"**Target:** {d.get('target')}",
    ]
    if d.get("recipe"):
        r = d["recipe"]
        status = card["status"] if card else "not-verified"
        lines += ["", f"**Recipe** ({status}): {r['goal']}", f"```\n{r['command']}\n```", f"Success: {r['success']}"]
    # commands only: result tails can hold secret formats redact() does not know, and an issue is published
    lines += ["", "Examples:", *(f"```\n$ {ex['command']}\n```" for ex in c["examples"][:2])]
    return "\n".join(lines)


def publish(project: Path, clusters: list[dict[str, Any]], cards: list[dict[str, Any]]) -> None:
    """One GitHub issue per decided cluster, skipped when an open issue already carries its marker."""
    repo = github_repo(project)
    if repo is None:
        print(f"skip publish: {project} has no GitHub remote")
        return
    by_fp = {c["fingerprint"]: c for c in cards}
    for c in clusters:
        d = c.get("decision") or {}
        if d.get("fix_type") in (None, "ignore", "undecided"):
            continue
        fp = c["fingerprint"]
        search = ["gh", "issue", "list", "-R", repo, "--state", "open", "--search", f"mine:{fp} in:body"]
        if _run([*search, "--json", "number", "-q", "length"], cwd=project).strip() not in ("", "0"):
            continue
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as tmp:
            tmp.write(_issue_body(c, by_fp.get(fp)))
        try:
            title = f"mine: {d.get('title') or c['signature']}"
            print(
                _run(
                    ["gh", "issue", "create", "-R", repo, "--title", title, "--body-file", tmp.name], cwd=project
                ).strip()
            )
        finally:
            Path(tmp.name).unlink()


# --- report ----------------------------------------------------------------------------------------------------


def _cell(v: object) -> str:
    return str(v if v is not None else "").replace("|", "\\|").replace("\n", " ")


def _table(head: list[str], rows: list[list[object]]) -> list[str]:
    return [
        "| " + " | ".join(head) + " |",
        "|" + "---|" * len(head),
        *("| " + " | ".join(_cell(v) for v in r) + " |" for r in rows),
    ]


def report(
    findings: dict[str, Any],
    cards: list[dict[str, Any]],
    rejected: list[str],
    cmp: tuple[str, list[dict[str, Any]]] | None,
) -> str:
    m, rr = findings, findings["rule_rereads"]
    out = [f"# Mined agent failures: {findings['project']} (last {findings['since']})", ""]
    rows: list[list[object]] = [["bash calls", m["bash_calls"]], ["failed", m["failed"]]]
    rows += [[f"failed: {k}", v] for k, v in m["by_class"].items()]
    rows.append(["rule re-reads (calls / agents / chars)", f"{rr['calls']} / {rr['agents']} / {rr['result_chars']}"])
    out += [*_table(["metric", "value"], rows), "", "## Findings", ""]
    out += _table(
        ["fingerprint", "fix type", "title", "calls", "sessions", "rate/1k", "last seen", "action"],
        [
            [
                c["fingerprint"],
                c["decision"]["fix_type"],
                c["decision"].get("title") or f"{c['class']}: {c['signature']}: {c['error_key']}",
                c["calls"],
                len(c["sessions"]),
                c["rate_per_1k"],
                c["last_seen"][:10],
                c["decision"].get("action") or "",
            ]
            for c in findings["clusters"]
        ],
    )
    live = [c for c in cards if c["status"] != "retired"]
    out += ["", "## Recipe cards", ""]
    out += _table(
        ["goal", "command", "success", "status"], [[c["goal"], c["command"], c["success"], c["status"]] for c in live]
    )
    out += ["", "## Retired cards", ""]
    out += [f"- {c['command']} ({c['fingerprint']})" for c in cards if c["status"] == "retired"] or ["none"]
    out += ["", "## Rejected model output", ""]
    out += [f"- {_cell(r)}" for r in rejected] or ["none"]
    if cmp is not None:
        out += ["", f"## Compared with {cmp[0]}", ""]
        out += _table(
            ["fingerprint", "signature", "error", "old rate/1k", "new rate/1k", "delta"],
            [[r["fingerprint"], r["signature"], r["error_key"], r["old"], r["new"], r["delta"]] for r in cmp[1]],
        )
    return "\n".join(out) + "\n"


# --- entry -----------------------------------------------------------------------------------------------------


def _days(text: str) -> timedelta:
    if not (m := re.fullmatch(r"(\d+)d", text)):
        raise ArbiterExit(2, f"arbiter: --since expects Nd (days), got {text!r}")
    return timedelta(days=int(m.group(1)))


def collect(a: argparse.Namespace) -> tuple[Path, dict[str, Any], list[dict[str, Any]]]:
    """The mine pipeline short of publishing: the run dir (findings.json, report.md), the findings and the cards."""
    project = Path(a.project).expanduser().resolve()
    since = _now() - _days(a.since)
    if a.harness:
        os.environ["ARBITER_HARNESS"] = a.harness
    calls = load_calls(session_dir(project), since)
    clusters = cluster(calls, a.min_sessions, a.min_calls)
    docs = project_docs(project)
    top = clusters[: a.max_clusters]
    problems: list[str] = []
    for i, c in enumerate(clusters):
        c["summary"] = None if a.no_llm or i >= a.max_clusters else read_cluster(c, project, problems)
        working = (c["summary"] or {}).get("working_command")
        forms = [working, *c["fixes"]] if isinstance(working, str) else list(c["fixes"])
        c["documented"] = any(documented(f, docs) for f in forms)
    decisions, rejected = ({}, []) if a.no_llm or not top else decide(top, project)
    rejected = problems + rejected
    for c in clusters:
        c["decision"] = decisions.get(c["fingerprint"], {"fix_type": "undecided"})
    cards = update_ledger(project, clusters, calls)
    findings = {"project": str(project), "since": a.since, **metrics(calls), "clusters": clusters}
    cmp = None
    if a.compare:
        old = Path(a.compare).expanduser()
        old_file = old / "findings.json" if old.is_dir() else old
        rows = compare(json.loads(old_file.read_text()), findings)
        for r in rows:
            print(f"{r['fingerprint']} {r['signature']}: {r['old']} -> {r['new']} ({r['delta']:+})")
        cmp = (str(old), rows)
    out = OUT / project.name / _now().strftime("%Y%m%d%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    (out / "findings.json").write_text(json.dumps(findings, indent=1))
    (out / "report.md").write_text(report(findings, cards, rejected, cmp))
    return out, findings, cards


def run(a: argparse.Namespace) -> int:
    out, findings, cards = collect(a)
    if a.publish:
        publish(Path(findings["project"]), findings["clusters"], cards)
    print(out)
    return 0
