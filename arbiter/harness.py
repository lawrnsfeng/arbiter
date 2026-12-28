"""One LLM call through a headless harness CLI (omp -p or claude -p). The prompt always goes on stdin."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import uuid
from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from functools import cache
from pathlib import Path

from . import HOME, ArbiterExit, options


class Tools(StrEnum):
    NONE = ""
    FINDER = "finder"  # read-only search: read, grep, glob
    PROOF = "proof"  # adds bash and file writes, for the proof agent only


TOOL_NAMES = {
    "omp": {Tools.FINDER: "read,grep,glob", Tools.PROOF: "read,grep,glob,bash,edit,write"},
    "claude": {Tools.NONE: "", Tools.FINDER: "Read,Grep,Glob", Tools.PROOF: "Read,Grep,Glob,Bash,Edit,Write"},
}
REFACTOR = "refactor"
VERIFY_ROLES = frozenset({"V", "P", "ST", "SJ", "judge", REFACTOR, "evolve"})
HIGH_THINKING = frozenset({"V", "P", "ST", "SJ"})
HARNESSES = ("omp", "claude", "fake", "replay")
# harnesses that call no model: no preflight, no command line
OFFLINE = frozenset({"fake", "replay"})
# omp model roles tried in order for each arbiter role; a model is then passed explicitly, so the session
# default (often a premium model) is never used. `arbiter-finder` / `arbiter-verify` are optional custom roles.
OMP_ROLES = {"finder": ("arbiter-finder", "smol"), "verify": ("arbiter-verify",)}
# used when no environment variable, flag or omp role picks a model
FALLBACK_MODELS = {
    "omp": ("anthropic/claude-haiku-5-5", "anthropic/claude-sonnet-5-5"),
    "claude": ("haiku", "sonnet"),
    "fake": ("fake", "fake"),
    "replay": ("replay", "replay"),
}
# agent calls of this process per role, and tokens per role (claude harness only; omp does not report them)
CALLS: Counter[str] = Counter()
TOKENS: dict[str, dict[str, int]] = {}
_COUNT_LOCK = threading.Lock()
# finders, A0 and SPEC are read-only and make most of the calls: never Sonnet-class or above (owner rule 2026-12-03)
FINDER_BLOCKED = ("sonnet",)
THINKING_SUFFIXES = frozenset({"off", "minimal", "low", "medium", "high", "xhigh", "max", "auto", "inherit"})
ROLE_DEPTH = 5
OVERLAY = Path(__file__).with_name("omp-overlay.yml")
DECIDE = "decide"
DECIDE_MAX_USD_LIMIT = 5.0
# evolve tick: the fix-writer and its reviewer; tools-less and Opus-only like decide, each call capped
MINE_FIX, MINE_REVIEW = "mine-fix", "mine-review"
MINE_LOCATE = "mine-locate"  # the finder model, no tools, capped at the mine-fix cap
CAPPED_ROLES = frozenset({DECIDE, MINE_FIX, MINE_REVIEW})


class HarnessError(Exception):
    pass


PROMPT_SECTION = "\n\n---\n\n"  # agents.build_prompt joins its sections with this
RETRY_NOTE = "\n\nYour previous output was invalid:"  # agents.run appends this on the second attempt


@dataclass(frozen=True, slots=True)
class Settings:
    harness: str
    model: str  # finders, A0, SPEC
    verify_model: str  # verifier, proof agent, eval judge
    model_source: str = ""  # where each model came from, for the report's Coverage section
    verify_source: str = ""

    def model_for(self, role: str) -> str:
        return self.verify_model if role in VERIFY_ROLES else self.model


def parse_roles(stdout: str) -> dict[str, str]:
    """`omp config get modelRoles --json` output -> {role: selector}; {} for anything else."""
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError:
        return {}
    roles = data.get("value", data) if isinstance(data, dict) else {}
    return {k: v for k, v in roles.items() if isinstance(v, str)} if isinstance(roles, dict) else {}


@cache
def omp_roles() -> dict[str, str]:
    """omp's configured model roles, or {} when omp cannot report them."""
    try:
        p = subprocess.run(
            ["omp", "config", "get", "modelRoles", "--json"],
            capture_output=True,
            text=True,
            timeout=120,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {}
    return parse_roles(p.stdout) if p.returncode == 0 else {}


def resolve_selector(selector: str, roles: dict[str, str]) -> str:
    """A role value to one concrete model id: first candidate, `@role` aliases followed, thinking suffix dropped."""
    for _ in range(ROLE_DEPTH):
        first = selector.split(",", maxsplit=1)[0].strip()
        if not first.startswith("@"):
            head, sep, suffix = first.rpartition(":")
            return head if sep and suffix in THINKING_SUFFIXES else first
        selector = roles.get(first[1:], "")
    return ""


def _pick(harness: str, explicit: str, role_key: str, fallback: str) -> tuple[str, str]:
    if explicit.startswith("@") and harness == "omp":  # an omp role named on the command line
        if model := resolve_selector(explicit, omp_roles()):
            return model, f"omp role {explicit[1:]}"
        raise ArbiterExit(2, f"arbiter: omp role {explicit} is not configured (omp config get modelRoles)")
    if explicit:
        return explicit, "flag or environment"
    if harness == "omp":
        roles = omp_roles()
        for role in OMP_ROLES[role_key]:
            if role in roles and (model := resolve_selector(roles[role], roles)):
                return model, f"omp role {role}"
    return fallback, "arbiter default"


@cache
def _resolve(harness: str, model: str, verify_model: str, blocked: str) -> Settings:
    if harness not in HARNESSES:
        raise ArbiterExit(2, f"arbiter: unknown harness {harness}")
    finder_fallback, verify_fallback = FALLBACK_MODELS[harness]
    m, m_src = _pick(harness, model, "finder", finder_fallback)
    v, v_src = _pick(harness, verify_model, "verify", verify_fallback)
    tiers = [t.strip().lower() for t in blocked.split(",") if t.strip()]
    if any(t in m.lower() for t in FINDER_BLOCKED):
        raise ArbiterExit(
            2,
            f"arbiter: finder model {m} ({m_src}) is too expensive for the read-only finders; "
            "use Haiku (or another cheap model) with --model, and Sonnet only with --verify-model",
        )
    for name, src in ((m, m_src), (v, v_src)):
        if any(t in name.lower() for t in tiers):
            raise ArbiterExit(
                2,
                f"arbiter: model {name} ({src}) is above the cost ceiling ({', '.join(tiers)}); "
                "pick a cheaper model with --model / --verify-model or ARBITER_BLOCKED_MODELS",
            )
    return Settings(harness, m, v, m_src, v_src)


def settings() -> Settings:
    """Models for this run: flag or environment, else an omp role, else Haiku (finders) and Sonnet (verify)."""
    v = options.value
    return _resolve(v("harness"), v("model"), v("verify_model"), v("blocked_models"))


PREFLIGHT_TIMEOUT_S = 300


def preflight(s: Settings) -> None:
    """Before any review work: each model must answer through the harness, use the read tool and return JSON.

    An unconfigured model or one without tool use would otherwise fail every agent call. Skipped for the fake
    harness and when ARBITER_PREFLIGHT_OK already names these models (set by a parent eval process).
    """
    key = f"{s.harness}|{s.model}|{s.verify_model}"
    if s.harness in OFFLINE or os.environ.get("ARBITER_PREFLIGHT_OK") == key:
        return
    from .agents import extract_json  # agents imports harness

    with tempfile.TemporaryDirectory(prefix="arbiter-preflight-") as d:
        token = uuid.uuid4().hex[:12]
        (Path(d) / "token.txt").write_text(token)
        prompt = (
            "Use your read tool to read the file token.txt in the current directory. "
            'Reply with only this JSON, filling in the file content: {"token": "<content>"}'
        )
        for role, model in (("finder", s.model), ("V", s.verify_model)):
            try:
                value = extract_json(call(role, prompt, tools=Tools.FINDER, cwd=Path(d), timeout=PREFLIGHT_TIMEOUT_S))
            except (HarnessError, ValueError) as e:
                raise ArbiterExit(
                    2, f"arbiter: model {model} failed the preflight through {s.harness}: {str(e)[:300]}"
                ) from None
            if not isinstance(value, dict) or value.get("token") != token:
                raise ArbiterExit(
                    2,
                    f"arbiter: model {model} answered the preflight without reading the file "
                    f"(got {str(value)[:120]}); it needs tool use and JSON output",
                )
    os.environ["ARBITER_PREFLIGHT_OK"] = key


def decide_model() -> str:
    """The one model allowed above the cost ceiling, for the single decide call: an Opus model through omp."""
    if options.value("harness") == "claude":
        raise ArbiterExit(2, "arbiter: --decide needs --harness omp (it enforces a cost cap)")
    m = options.value("decide_model")
    if "opus" not in m.lower() or "fable" in m.lower():
        raise ArbiterExit(2, f"arbiter: decide model {m} is not allowed (only an opus model)")
    return m


def _max_usd(key: str) -> str:
    raw = options.value(key)
    try:
        ok = 0.01 <= float(raw) <= DECIDE_MAX_USD_LIMIT  # below a cent, a cap rounds to nothing in a budget
    except ValueError:
        ok = False
    if not ok:
        raise ArbiterExit(2, f"arbiter: {options.OPTIONS[key].env} must be a number in [0.01, 5]")
    return raw


def decide_max_usd() -> str:
    return _max_usd("decide_max_usd")


def mine_fix_max_usd() -> str:
    """The cap of each mine-fix and mine-review call."""
    return _max_usd("mine_fix_max_usd")


def argv(role: str, tools: Tools | str) -> list[str]:
    s, tools = settings(), Tools(tools)
    match s.harness:
        case "omp":
            # no skills, rules, context files or extensions: repo instruction files must not steer agents;
            # the overlay turns omp's advisor off, which would otherwise add premium-model calls and retries
            cmd = [
                "omp",
                "-p",
                "--no-skills",
                "--no-session",
                "--no-rules",
                "--no-context-files",
                "--no-extensions",
                "--config",
                str(OVERLAY),
            ]
            if role in CAPPED_ROLES:
                cap = decide_max_usd() if role == DECIDE else mine_fix_max_usd()
                cmd += ["--thinking", "medium", "--no-tools", "--max-cost", cap]
                return [*cmd, "--model", decide_model()]
            cmd += ["--thinking", "high" if role in HIGH_THINKING else "medium" if role == REFACTOR else "low"]
            cmd += ["--tools", TOOL_NAMES["omp"][tools], "--approval-mode", "yolo"] if tools else ["--no-tools"]
            if role == MINE_LOCATE:  # evolve tick reserves this cap against --max-usd
                cmd += ["--max-cost", mine_fix_max_usd()]
        case "claude":
            if role in CAPPED_ROLES:
                decide_model()  # raises: no cost cap through claude -p
            # json: the reply plus its token usage (code.claude.com/docs/en/headless)
            cmd = ["claude", "-p", "--output-format", "json", "--tools", TOOL_NAMES["claude"][tools]]
            if tools:
                cmd += ["--permission-mode", "bypassPermissions"]
        case other:
            raise HarnessError(f"no command line for harness {other}")
    return [*cmd, "--model", s.model_for(role)]


def reply_key(role: str, prompt: str, cwd: Path) -> str:
    """Record/replay key: role + prompt, with the run's own paths (which differ per run) normalised. For an agent
    prompt (agents.build_prompt) only its inputs and any retry note count: the brief, references and schema are
    tunable text that `arbiter evolve` edits, and a brief edit must not invalidate the recorded replies."""
    norm = prompt.replace(str(cwd), "<CWD>").replace(str(cwd.parent), "<RUN>")
    # the proof agent's sandbox command names this interpreter and checkout, which differ between machines
    norm = norm.replace(sys.executable, "<PYTHON>").replace(str(HOME), "<HOME>")
    if norm.startswith("TASK: "):
        parts = norm.split(PROMPT_SECTION)
        retry = parts[-1].partition(RETRY_NOTE)[2]
        norm = "\n".join([*(p for p in parts if p.startswith("# Inputs")), retry])
    return hashlib.sha256(f"{role}\0{norm}".encode()).hexdigest()


def call(role: str, prompt: str, *, tools: Tools | str = Tools.NONE, cwd: Path, timeout: int = 600) -> str:
    harness = settings().harness
    with _COUNT_LOCK:
        CALLS[role] += 1
    # a tool-using agent (the proof agent) leaves sandbox exec records that its reply cites by id; they are recorded
    # with the reply and restored on replay, so the replayed proof checks against the same records
    execs = cwd.parent / "exec"
    if harness == "replay":
        key = reply_key(role, prompt, cwd)
        f = Path(options.value("replay_dir")) / f"{key}.json"
        if not f.exists():
            raise HarnessError(f"replay miss {role} {key[:12]}")
        rec = json.loads(f.read_text())
        for name, text in rec.get("exec", {}).items():
            execs.mkdir(parents=True, exist_ok=True)
            (execs / name).write_text(text.replace("<CWD>", str(cwd)).replace("<RUN>", str(cwd.parent)))
        return rec["reply"]
    before = {f.name for f in execs.iterdir()} if execs.is_dir() and tools != Tools.NONE else set()
    reply = _fake(role) if harness == "fake" else _run(role, prompt, tools, cwd, timeout)
    if d := options.value("record_dir"):
        made = sorted({f.name for f in execs.iterdir()} - before) if execs.is_dir() and tools != Tools.NONE else []
        rec = {"role": role, "reply": reply}
        if made:
            norm = {
                n: (execs / n).read_text().replace(str(cwd), "<CWD>").replace(str(cwd.parent), "<RUN>") for n in made
            }
            rec["exec"] = norm
        Path(d).mkdir(parents=True, exist_ok=True)
        (Path(d) / f"{reply_key(role, prompt, cwd)}.json").write_text(json.dumps(rec))
    return reply


def _run(role: str, prompt: str, tools: Tools | str, cwd: Path, timeout: int) -> str:
    try:
        p = subprocess.run(
            argv(role, tools), input=prompt, capture_output=True, text=True, errors="replace", cwd=cwd, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        raise HarnessError(f"timeout after {timeout}s") from None
    if p.returncode:
        out = " | ".join(x.strip().replace("\n", " ")[-400:] for x in (p.stderr, p.stdout) if x.strip())
        raise HarnessError(f"exit {p.returncode}: {out}")
    if settings().harness != "claude":
        return p.stdout
    try:
        data = json.loads(p.stdout)
    except json.JSONDecodeError:
        raise HarnessError(f"claude: no JSON output: {p.stdout.strip()[-400:]}") from None
    if data.get("is_error"):  # API errors (sign-in, rate limit) keep subtype "success"
        raise HarnessError(f"claude: {str(data.get('result', ''))[-400:]}")
    usage = data.get("usage") or {}
    with _COUNT_LOCK:
        t = TOKENS.setdefault(role, {"input": 0, "output": 0})
        t["input"] += usage.get("input_tokens", 0)
        t["output"] += usage.get("output_tokens", 0)
    return data["result"]


FAKE_DEFAULTS = {
    "V": '{"verdict": "FALSE_POSITIVE", "severity": "nit", "reason": "fake", "cited": ["x:1"]}',
    "A0": '{"claims": [], "spec_source": "none", "threat_model_path": "none", "unit_notes": {}}',
    "P": '{"rung": "E3", "result": "not_reproduced", "before": {"exec_id": "", "cmd": "", "exit_code": 0, '
    '"output_excerpt": ""}, "artifact": ""}',
    "judge": '{"match": false}',
    "ST": '{"target": "s01", "stateless": true, "stateless_reason": "fake", "branch_map": []}',
    "SJ": '{"target": "s01", "faithful": true, "defects": []}',
    "decide": '{"summary": "fake", "next_action": "none", "links": {}, "dismiss": [], "challenge": [], "missed": []}',
}


def _fake(role: str) -> str:
    """Test-only harness: canned replies from ARBITER_FAKE_DIR/<role>.json, or a numbered sequence <role>.<n>.json."""
    d = Path(os.environ.get("ARBITER_FAKE_DIR", HOME / "tests" / "fixtures" / "harness"))
    counter = d / f".{role}.count"
    n = int(counter.read_text()) + 1 if counter.exists() else 1
    if (seq := d / f"{role}.{n}.json").exists():
        counter.write_text(str(n))
        return seq.read_text()
    if (f := d / f"{role}.json").exists():
        return f.read_text()
    return FAKE_DEFAULTS.get(role, '{"findings": []}')
