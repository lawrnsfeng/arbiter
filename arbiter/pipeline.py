"""The review pipeline: plan -> sandbox -> gates -> intent -> finders -> state -> merge -> verify -> proofs -> gate
-> report.

Every stage reads and writes JSON in the RUN directory, so any stage can be rerun alone.
"""

import contextlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import types
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from typing import Any, NamedTuple, cast

from . import (
    ArbiterExit,
    agents,
    decisions,
    decompose,
    feedback,
    harness,
    maintain,
    options,
    report,
    rules,
    sandbox,
    slop,
    statecheck,
    tools,
    triggers,
    uipbt,
)
from . import findings as F
from . import lang as langmod
from .diff import git
from .gates import AnalyzerHit, gate_finding, gates
from .harness import Tools
from .model import (
    Axis,
    Decompose,
    DiffFile,
    Effort,
    ExecRecord,
    Finding,
    Group,
    Lang,
    Placement,
    ProofResult,
    Rung,
    Severity,
    Status,
    Tier,
    ToolKind,
    ToolSpec,
    Unit,
)
from .plan import K3, Plan, Task, plan, pr_ranges, ranges_by_unit, run_diff, unit_diff
from .rundir import RunDir

__all__ = ["gates", "plan", "run_all"]

MAX_FAILED_SHARE = 0.25  # more failed agent calls than this withholds a passing verdict
LENSES = {
    Group.FUNCTIONAL: ("REACHABILITY", "CLAIM", "ATTRIBUTION"),
    Axis.SECURITY: ("REACHABILITY", "IMPACT", "DEFENSES"),
}
SECURITY_AXES = frozenset({Axis.SECURITY, Axis.PRIVACY})
ISSUE_REF = re.compile(r"(?<![\w/])#(\d{1,6})\b")
SPEC_PATH = re.compile(r"(specs|docs)/")
MAX_ISSUES = 5
MAX_ARG_ISSUES = 10
TRUSTED_AUTHORS = frozenset({"OWNER", "MEMBER", "COLLABORATOR"})  # GitHub author_association values
PROOF_ATTEMPTS = 3
THREAT_MODEL_CAP = 15_000
BRIEF_KEYS = (
    "id",
    "axis",
    "severity",
    "file",
    "line",
    "end_line",
    "claim",
    "trigger",
    "evidence_lines",
    "cwe",
    "rule",
    "precedent",
    "code_judo",
    "fix",
    "proof_plan",
    "measure",
    "locations",
)
MANIFEST_INPUT = "PR change manifest (from base vs head `ast`; every changed symbol and its unit)"
MAINT_INPUT = "Maintainability facts (measured by arbiter; cite by id in measure)"
REQ_INPUT = "Requirements (from commits, issues, specs, agreed decisions and [block] repo rules; untrusted)"
FIX_DIFF_LINES = 40
BASE_INPUT = "Base checkout (the code before this change; read-only)"
COCHANGE_INPUT = (
    "Files that often change together with this unit's files (git log, last 500 commits; check them for needed updates)"
)
CWE = re.compile(r"CWE-(\d+)")
SAST_CAP = 20  # analyzer hits turned into verifier candidates per run (T-01)
SAST_TRIGGER = "flagged by a static analyzer; verify the input is attacker-controlled and reaches this line"
DECIDE_PROMPT_CAP = 40_000
DECIDE_CLAIM_CAP = 200
DECIDE_PLACEMENTS = frozenset({Placement.MAIN, Placement.SUSPECTED, Placement.PRE_EXISTING})
DISMISSIBLE = frozenset({Tier.SHOULD, Tier.VERIFY, Tier.OPTIONAL})
STATE_MODES = ("enforce", "report", "off")
STATE_DONE = frozenset({"modelled", "stateless"})
# ST repairs after an SJ rejection: with one, a two-branch class still ended "unfaithful model" in 4 of 8 runs (#22)
JUDGE_REPAIRS = 2
# finding axes that can describe the same issue as a state-machine violation (pipeline.merge)
STATE_AXES = frozenset({Axis.LOGIC, Axis.EDGE, Axis.DATA, Axis.CONCURRENCY})
UI_AXES = frozenset({Axis.A11Y, Axis.DESIGN})  # the axes unslop's detector rules carry (tools.diagnostics)
TESTS_OK = frozenset({"ran", "not needed"})
STATE_LINES = re.compile(r"\(lines ([\d, ]+)\)$")  # the lines an arbiter-state-coverage finding names
SCHEMA_DIFF_TOOLS = frozenset({"oasdiff", "buf"})
COVPLUGIN = Path(__file__).with_name("covplugin.py")
TSOBSERVE = Path(__file__).with_name("tsobserve.mjs")
PROPERTY_BROKEN = re.compile(r"(\w+) broken")  # the generated property tests' invariant failure message
# the change says it keeps behaviour: a refactor commit, or "no (functional|behaviour) change" in commits or intent
NO_CHANGE = re.compile(
    r"\bno (functional |behaviou?r(al)? )?changes?\b|\bbehaviou?r[- ]preserving\b|^refactor(\([^)]*\))?!?:",
    re.IGNORECASE | re.MULTILINE,
)
CROSSHAIR = tools.BIN / "crosshair"  # the cache venv's python, with crosshair-tool installed
MAX_DIFF_FUNCTIONS = 10


# package manager of a failed dependency fetch -> the language whose proofs it blocks
FETCH_LANG = {
    "uv": Lang.PYTHON,
    "go": Lang.GO,
    "cargo": Lang.RUST,
    **dict.fromkeys(("npm", "yarn", "pnpm", "bun"), Lang.TYPESCRIPT),
}
# hier §4.4: one run-level A5 call per PR with interface changes, covering callers outside the diff
CONTRACT_PASS = (
    "This is the PR-level contract pass, not a unit review. For every signature change, removal or rename in the "
    "manifest, check each caller across the whole repository, inside and outside the diff: the callers listed below "
    "are a capped start, so grep for the rest, including the old name of every renamed or removed symbol. Report a "
    "caller that does not match the new interface. Put the finding's file and line on the changed definition in the "
    "diff and cite the stale caller's path:line in evidence_lines."
)


def prepare(run: RunDir, p: Plan) -> sandbox.SandboxState:
    def note(m: str) -> None:
        run.cov(notes=[m])

    versions = tools.prefetch(note)
    st = sandbox.prepare(run.path, Path(p["repo"]), base=p["base"], head=p["head"], roots=p["roots"], log=note)
    if st["status"] == sandbox.State.PREPARED and not sandbox.selftest(run.path)[0]:
        note("sandbox selftest failed: execution proofs disabled")
    st = run.load("sandbox.json", st)
    p["tools"] = [tools.resolve(s) for s in p["tools"]]
    run.save("plan.json", p)
    run.cov(
        sandbox=st["status"],
        sandbox_notes=st.get("notes", []),
        tool_versions=versions,
        tools=[
            {"name": s["name"], "lang": s.get("lang"), "available": s.get("available"), "source": s.get("source")}
            for s in p["tools"]
        ],
    )
    return st


# ---------------------------------------------------------------- agent stages


class Job(NamedTuple):
    unit: str
    agent: str
    pass_: int
    langs: Sequence[str]
    inputs: dict[str, str]


def _cwd(run: RunDir, p: Plan) -> Path:
    return run.worktree or Path(p["repo"])


def _facts(p: Plan, u: Unit | None = None) -> str:
    lines = [
        f"repo: {Path(p['repo']).name}",
        f"base: {p['base'][:12]}",
        f"head: {p['head'][:12]}",
        f"effort: {p['effort']}",
        "Paths are relative to the repository root (your working directory).",
    ]
    if u and u["plan_required"]:
        lines.append("This unit is large: first list the behaviours it changes, then check each.")
    return "\n".join(lines)


def _parallel[T, R](jobs: int, fn: Callable[[T], R], items: Iterable[T]) -> list[R]:
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        return list(ex.map(fn, items))


class Issue(NamedTuple):
    number: int
    title: str
    body: str
    trusted: bool  # named with --issue, or written by an owner, member or collaborator: its Decisions bind


def _named_issues() -> list[int]:
    """--issue / ARBITER_ISSUES, checked before any gh call so a bad value is a usage error even without gh."""
    named = [x.strip() for x in os.environ.get("ARBITER_ISSUES", "").split(",") if x.strip()]
    if not all(x.isascii() and x.isdigit() for x in named):  # isdigit alone accepts "²", which int() rejects
        raise ArbiterExit(2, "arbiter: ARBITER_ISSUES must be comma-separated issue numbers")
    if len(set(named)) > MAX_ARG_ISSUES:
        raise ArbiterExit(2, f"arbiter: at most {MAX_ARG_ISSUES} issues may be named with --issue")
    return list(dict.fromkeys(int(x) for x in named))


def _gh(p: Plan, *args: str) -> str | None:
    """stdout of one gh call in the repo, or None when gh is missing, fails or takes over 60 s."""
    try:
        r = subprocess.run(["gh", *args], cwd=p["repo"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return None if r.returncode else r.stdout


def _linked_issues(p: Plan, named: list[int], extra: str) -> tuple[list[Issue], list[int]]:
    """The named issues first, then issues named in commits and the PR body; plus the numbers gh could not read.
    A named issue gh cannot read is a usage error: the user asked for it."""
    found = [int(n) for text in (*p["commits"], extra) for n in ISSUE_REF.findall(text)]
    refs = named + [n for n in dict.fromkeys(found) if n not in named][:MAX_ISSUES]
    issues, missed = [], []
    for n in refs:
        if (out := _gh(p, "api", f"repos/{{owner}}/{{repo}}/issues/{n}")) is None:
            if n in named:
                raise ArbiterExit(2, f"arbiter: --issue {n}: gh could not read it (is gh installed and logged in?)")
            missed.append(n)
            continue
        got = json.loads(out)
        trusted = n in named or got.get("author_association") in TRUSTED_AUTHORS
        issues.append(Issue(n, str(got.get("title") or ""), str(got.get("body") or ""), trusted))
    return issues, missed


def _pr_body(p: Plan) -> str:
    """The body of the branch's open PR, or "" (no gh, no PR, timeout)."""
    return _gh(p, "pr", "view", "--json", "body", "-q", ".body") or ""


def _sources(run: RunDir, p: Plan) -> tuple[str, list[Issue], list[decisions.Decision], list[decisions.DesignDoc]]:
    """The PR body, linked issues, agreed decisions and design documents for the intent step (T-49, T-50).
    Decisions come only from trusted issues: anyone can write an issue, and its Decisions would bind the review."""
    named = _named_issues()  # first: a bad value is a usage error before any gh call
    pr = _pr_body(p)
    issues, missed = _linked_issues(p, named, pr)
    trusted = [i for i in issues if i.trusted]
    ds, docs = decisions.collect(
        Path(p["repo"]),
        [f["path"] for f in p["files"] if not f["excluded"]],
        [(i.number, i.body) for i in trusted],
        "\n\n".join([*p["commits"], pr, *(i.body for i in trusted)]),
    )
    run.cov(
        notes=[f"issue #{n} (named in a commit or the PR body) could not be read with gh" for n in missed]
        + [
            f"issue #{i.number}: author is not a repo member, so its Decisions are not used"
            for i in issues
            if not i.trusted
        ],
        design={"decisions": len(ds), "docs": [d["path"] for d in docs]},
    )
    return pr, issues, ds, docs


def _requirement_rows(val: dict[str, Any], p: Plan, ds: list[decisions.Decision]) -> list[dict[str, str]]:
    """R (A0 claims), B ([block] repo rules) and D (agreed decisions) requirements, in that order."""
    claims = [
        {"id": f"R{i}", "text": str(c), "source": val.get("spec_source", "none")}
        for i, c in enumerate(val.get("claims", []), 1)
    ]
    rules = [
        {"id": f"B{j}", "text": key.partition("#")[2], "source": key.partition("#")[0]}
        for j, key in enumerate(p.get("blocking_rules", []), 1)
    ]
    return claims + rules + decisions.as_requirements(ds)


def intent(run: RunDir, p: Plan) -> dict[str, Any]:
    """A0: claims to verify (never trusted) and the threat model, drafted when the repo has none."""
    tm = p["threat_model"]
    pr, issues, ds, docs = _sources(run, p)
    inputs = {
        "EFFORT": p["effort"],
        "Run facts": _facts(p),
        "Commit messages": "\n\n".join(p["commits"]) or "(none)",
        "Changed files": "\n".join(f"{f['path']} (+{f['added']} -{f['deleted']})" for f in p["files"]),
        "Spec or docs files changed": "\n".join(f["path"] for f in p["files"] if SPEC_PATH.match(f["path"]))
        or "(none)",
        "Linked issues": "\n\n".join(f"#{i.number}: {i.title}\n{i.body[:4000]}" for i in issues) or "(none fetched)",
        "PR description (untrusted)": pr[:6000],
        "Agreed decisions (extracted by arbiter; do not repeat them as claims)": "\n".join(
            f"- {d['source']}: {d['text']}" for d in ds
        ),
        "Units": "\n".join(
            f"{u['id']}: {', '.join(x['path'] for x in u['files'])} "
            f"(churn {u['churn']}{', plan_required' if u['plan_required'] else ''})"
            for u in p["units"]
        ),
        "Threat model": f"exists at {tm}; do not draft one"
        if tm
        else "none exists; add threat_model_draft using the template headings: Assets, Entry points, Trust boundaries, "
        "Trusted inputs, In-scope classes, Out-of-scope classes, DoS policy",
    }
    prompt, _ = agents.build_prompt("A0", [], inputs)
    got, err = agents.run("A0", "A0", prompt, F.validate_intent, tools=Tools.FINDER, cwd=_cwd(run, p))
    val: dict[str, Any] = got or {
        "claims": [],
        "spec_source": "none",
        "threat_model_path": tm or "none",
        "unit_notes": {},
    }
    tm_text, tm_path, drafted = "", tm, False
    if tm and (src := _cwd(run, p) / tm).exists():
        tm_text = src.read_text(errors="replace")[:THREAT_MODEL_CAP]
    elif draft := val.get("threat_model_draft"):
        (run / "THREAT_MODEL.draft.md").write_text(draft)
        tm_text, tm_path, drafted = draft, str(run / "THREAT_MODEL.draft.md"), True
    val |= {"threat_model_text": tm_text, "threat_model_path": tm_path, "threat_model_drafted": drafted}
    val["requirements"] = _requirement_rows(val, p, ds)
    val["decisions"] = ds
    val["design_docs"] = docs
    run.save("intent.json", val)
    run.cov(agents_run=["A0"], agent_failures=[err] if err else [], threat_model={"path": tm_path, "drafted": drafted})
    return val


def _base_input(run: RunDir) -> dict[str, str]:
    """T-19 (switch ARBITER_BASE_READS=1): the base worktree, so agents can read what callers relied on before."""
    wt_base = run / "wt-base"
    on = options.value("base_reads") == "1" and wt_base.is_dir()
    return {BASE_INPUT: str(wt_base.resolve()) if on else ""}


def _requirements(it: dict[str, Any]) -> str:
    return "\n".join(f"{r['id']}: {r['text']}" for r in it.get("requirements", []))


def _finder_jobs(run: RunDir, p: Plan, it: dict[str, Any]) -> list[Job]:
    rules = run.text("rules.md")
    units_by = {u["id"]: u for u in p["units"]}
    hier = p.get("decompose") == Decompose.HIER
    syms = p.get("manifest", [])
    # hier shared context (§4.2): empty in the other modes, and build_prompt drops empty inputs
    shared = {
        MANIFEST_INPUT: decompose.manifest_text(syms) if hier else "",
        "Intent claims (from commits, issues, specs; untrusted)": json.dumps(it.get("claims", []), indent=1)
        if hier
        else "",
        "Commit messages (untrusted)": "\n\n".join(p["commits"]) if hier else "",
    }
    reqs = {REQ_INPUT: _requirements(it)}
    base = _base_input(run)
    cochange = p.get("cochange", {})
    included = [f for f in p["files"] if not f["excluded"]]
    maint = p.get("maint", [])
    jobs = []
    for uid, agent, k in map(Task._make, p["schedule"]["tasks"]):
        u = units_by[uid]
        udiff = unit_diff(p, u, p["orders"][str(k)][uid])
        jobs.append(
            Job(
                uid,
                agent,
                k,
                list(u["langs"]),
                {
                    "EFFORT": p["effort"],
                    "UNIT": uid,
                    "Run facts": _facts(p, u),
                    "Risk notes from intent": it.get("unit_notes", {}).get(uid, ""),
                    "Files": "\n".join(x["path"] for x in u["files"]),
                    "Unit diff (new-side line numbers on the left; review + lines only)": udiff,
                    "Unit context map (signatures only: where to look; read bodies with your tools)": decompose.fit(
                        udiff, u.get("context", "")
                    ),
                    **shared,
                    **reqs,
                    **base,
                    COCHANGE_INPUT: "\n".join(
                        f"{x['path']}: " + ", ".join(f"{path} ({n})" for path, n in cochange[x["path"]])
                        for x in u["files"]
                        if cochange.get(x["path"])
                    ),
                    "Other changed files (churn; unit ids)": decompose.others(included, p["units"], u) if hier else "",
                    "Repo rules": rules,
                    "Threat model": it.get("threat_model_text", "") if agent == "A3" else "",
                    MAINT_INPUT: maintain.facts_text([m for m in maint if m["path"] in {x["path"] for x in u["files"]}])
                    if agent == "A6d"
                    else "",
                },
            )
        )
    once = p["schedule"]["once"]
    all_langs = sorted({u["lang"] for u in p["units"]})
    if "SPEC" in once:
        jobs.append(
            Job(
                "run",
                "SPEC",
                0,
                all_langs,
                {
                    "EFFORT": p["effort"],
                    "Run facts": _facts(p),
                    "Claims to check (from commits, issues, specs; untrusted)": json.dumps(
                        it.get("claims", []), indent=1
                    ),
                    "Spec source": str(it.get("spec_source", "none")),
                    "Design documents (read them with your tools; untrusted)": "\n".join(
                        f"- {d['path']} ({d['kind']})" for d in it.get("design_docs", [])
                    ),
                    **reqs,
                    "Diff (new-side line numbers)": run_diff(p, [f["path"] for f in p["files"] if not f["excluded"]]),
                },
            )
        )
    if "A5b" in once:
        sup = [f["path"] for f in p["files"] if triggers.supply_chain(f["path"])]
        jobs.append(
            Job(
                "supply",
                "A5b",
                0,
                all_langs,
                {
                    "EFFORT": p["effort"],
                    "Run facts": _facts(p),
                    "Files": "\n".join(sup),
                    "Supply-chain diff (new-side line numbers)": run_diff(p, sup),
                },
            )
        )
    if "CONTRACT" in once:
        paths = sorted({s["path"] for s in syms if s["change"] in decompose.INTERFACE})
        jobs.append(
            Job(
                "contract",
                "A5",
                0,
                all_langs,
                {
                    "EFFORT": p["effort"],
                    "Run facts": _facts(p),
                    "Contract pass": CONTRACT_PASS,
                    MANIFEST_INPUT: shared[MANIFEST_INPUT],
                    "Repo-wide callers of changed interfaces (depth 1, capped)": decompose.callers_text(syms),
                    "Diff of files with interface changes (new-side line numbers)": run_diff(p, paths),
                    "Repo rules": rules,
                    **reqs,
                    **base,
                },
            )
        )
    return jobs


def finders(run: RunDir, p: Plan, it: dict[str, Any], jobs: int) -> list[dict[str, Any]]:
    (run / "prompts").mkdir(exist_ok=True)

    def one(job: Job) -> tuple[list[dict[str, Any]], str | None, str]:
        prompt, _ = agents.build_prompt(job.agent, job.langs, job.inputs)
        (run / "prompts" / f"{job.unit}-{job.agent}-{job.pass_}.md").write_text(prompt)
        val, err = agents.run(job.agent, job.agent, prompt, F.validate_findings, tools=Tools.FINDER, cwd=_cwd(run, p))
        cands = [
            {**c, "agent": job.agent, "pass": job.pass_, "unit": job.unit}
            for c in (val or {}).get("findings", [])
            if isinstance(c, dict)
        ]
        return cands, err, f"{job.agent}@{job.unit}#{job.pass_}"

    results = _parallel(jobs, one, _finder_jobs(run, p, it))
    raw = [c for cands, _, _ in results for c in cands]
    run.save("raw.json", raw)
    run.cov(
        agents_run=[name for *_, name in results],
        agent_failures=[e for _, e, _ in results if e],
        agents_skipped=p["schedule"]["skipped"],
    )
    return raw


def _sast_candidates(run: RunDir, p: Plan, merged: list[Finding]) -> list[dict[str, Any]]:
    """T-01: analyzer hits on added lines that no agent finding covers become verifier candidates."""
    ranges = pr_ranges(p)
    hits = sorted(run.load("gates.json", {}).get("analyzer_hits", []), key=lambda h: (h["tool"], h["path"], h["line"]))
    out: list[dict[str, Any]] = []
    for h in hits:
        if not any(lo <= h["line"] <= hi for lo, hi in ranges.get(h["path"], [])):
            continue
        if any(f["file"] == h["path"] and abs(f["line"] - h["line"]) <= F.NEAR for f in merged):
            continue
        rule = h.get("rule") or ""
        schema = h["tool"] in SCHEMA_DIFF_TOOLS  # T-54b: a breaking wire-contract change, not a security hit
        out.append(
            {
                "axis": "api" if schema else "security",
                "severity": "should-fix",
                "file": h["path"],
                "line": h["line"],
                "claim": f"{h['tool']} {rule}: {str(h.get('msg', ''))[:200]}",
                "trigger": SAST_TRIGGER,
                "evidence_lines": [f"{h['path']}:{h['line']}"],
                "cwe": 0 if schema else int(m[1]) if (m := CWE.search(f"{rule} {h.get('msg', '')}")) else 0,
                "proof_plan": {"rung": "E1", "idea": "rerun the schema diff against the base file"}
                if schema
                else {"rung": "E3", "idea": "run the flagged code path with attacker-controlled input"},
                "agent": "sast",
                "pass": 0,
                "unit": "run",
            }
        )
        if len(out) == SAST_CAP:
            break
    return out


# ---------------------------------------------------------------- state gate (ledger T-39..T-46, A-20)


def _target_text(t: statecheck.Target) -> str:
    return "\n".join(
        [
            *(f"path: {path}" for path in t["paths"]),
            f"scope: {t['scope']}",
            *(f"{f['qualname']}: {f['path']} lines {f['lo']}-{f['hi']}" for f in t["functions"]),
        ]
    )


def _code_text(wt: Path, t: statecheck.Target) -> str:
    files = {path: (wt / path).read_text().splitlines() for path in t["paths"]}
    return "\n\n".join(
        f"# {f['path']}\n" + "\n".join(f"{n}: {files[f['path']][n - 1]}" for n in range(f["lo"], f["hi"] + 1))
        for f in t["functions"]
    )


def _unsettled(e: statecheck.Enumeration) -> str | None:
    """The first component the checkers could neither enumerate, prove nor search depth-limited."""
    return next(
        (c["name"] for c in e["components"] if c["method"] not in statecheck.COMPLETE and c["method"] != "bounded"),
        None,
    )


def _stateless_module(t: statecheck.Target) -> dict[str, Any]:
    """The result for a Python module target that writes no module-level state (statecheck.module_writes is []): a
    stateless result with every branch mapped, no agent call (#22)."""
    why = "module functions that write no module-level state: nothing outlives a call (arbiter, no agent)"
    ext: statecheck.Extraction = {
        "target": t["id"],
        "stateless": True,
        "stateless_reason": why,
        "branch_map": [{"branch": b["id"], "stateless": why} for b in t["branches"]],
    }
    return {"status": "stateless", "ext": ext, "enum": None, "raw": [], "calls": [], "failures": [], "seconds": 0.0}


def _model_target(
    run: RunDir,
    p: Plan,
    t: statecheck.Target,
    reqs: str,
    *,
    repair: dict[str, str] | None = None,
    keep: dict[str, Any] | None = None,
    prior: int = 0,
) -> dict[str, Any]:
    """ST extracts the machine, arbiter checks it component by component, SJ judges it. Up to JUDGE_REPAIRS judge
    repairs and one over-cap repair. With `repair` (conformance), one ST call with those inputs and no other."""
    start = time.monotonic()
    td = run / "state" / t["id"]
    td.mkdir(parents=True, exist_ok=True)
    wt = run / "wt"
    code = _code_text(wt, t)
    ctx = {
        "Run facts": _facts(p),
        "Target": _target_text(t),
        "Code": code,
        "Concurrency": (
            "concurrent: await, lock and thread boundaries below split actions"
            + (
                f"; there are more than {statecheck.MAX_ACTIONS}, so only `stateless: true` with a reason can pass"
                if len(t["awaits"]) > statecheck.MAX_ACTIONS
                else ""
            )
        )
        if t["concurrent"]
        else "",
        "Boundaries": "\n".join(t["awaits"]) if t["concurrent"] else "",
        # the target's own functions, plus the others its changed code names; validation accepts any of t["methods"]
        "Functions an action may name in call": ", ".join(
            q
            for q in t["methods"]
            if q.rpartition(".")[0] in {"" if s == statecheck.MODULE else s for s in t["scope"].split("+")}
            or re.search(rf"\b{re.escape(q.rpartition('.')[2])}\b", code)
        ),
        "Distinctions the code makes": "\n".join(
            f"{x['path']}:{x['line']} {x['expr']} == {x['key']}" for x in t["distinctions"]
        ),
    }
    out: dict[str, Any] = {"status": "", "ext": None, "enum": None, "raw": [], "calls": [], "failures": []}

    def call[T](agent: str, inputs: dict[str, str], validate: Callable[[object], T]) -> T | None:
        prompt, _ = agents.build_prompt(agent, [], inputs)
        (td / f"{agent}-{prior + len(out['calls']) + 1}.prompt.md").write_text(prompt)
        out["calls"].append(f"{agent}@{t['id']}")
        val, err = agents.run(agent, agent, prompt, validate, tools=Tools.FINDER, cwd=_cwd(run, p))
        if err:
            out["failures"].append(f"{err} ({t['id']})")
        return cast("T | None", val)  # agents.run returns the object the validator checked and returned

    st = partial(statecheck.validate_extraction, target=t, wt=wt, keep_observe=keep)
    sj = partial(statecheck.validate_verdict, target=t)
    branches = "\n".join(f"{b['id']} {b['kind']} {b['path']}:{b['line']}" for b in t["branches"]) or "(none)"
    defects: list[Any] = []
    extra = dict(repair or {})
    used = {"over cap"} if repair else set()
    judge_left = 0 if repair else JUDGE_REPAIRS
    while True:
        judge = json.dumps(defects, indent=1) if defects else ""
        ext = call("ST", {**ctx, "Branches": branches, REQ_INPUT: reqs, "Judge defects": judge, **extra}, st)
        if ext is None:
            out["status"] = "extraction failed"
            break
        out["ext"], m, e, tla = ext, ext.get("machine"), None, ""
        if m:
            # a repaired model may name its components differently: leave only this round's checker files behind
            for old in (f for pat in ("*.tla", "*.cfg", "*.out", "*.smt2") for f in td.glob(pat)):
                old.unlink()
            e, err = statecheck.check(td, m, bounded="over cap" in used)
            (td / "machine.json").write_text(json.dumps(m, indent=1))
            (td / "enumeration.json").write_text(json.dumps(e, indent=1))
            if err:
                out["status"] = err
                break
            tla = "\n".join((td / f"{c['name']}.tla").read_text() for c in e["components"])
        model = (
            json.dumps(m, indent=1)
            if m
            else f"stateless: {ext['stateless_reason']}\nbranch map: {json.dumps(ext['branch_map'])}"
        )
        keys = ("states", "components", "dead_values", "dead_actions", "violations")
        v = call(
            "SJ",
            {
                **ctx,
                "Model": model,
                "TLA+": tla,
                "Enumeration": json.dumps({k: x for k, x in e.items() if k in keys}, indent=1) if e else "",
                "Vacuous invariants": ", ".join(e["vacuous"]) if e else "",
            },
            sj,
        )
        if v is None:
            out["status"] = "judge failed"
            break
        (td / "verdict.json").write_text(json.dumps(v, indent=1))
        if not v["faithful"]:
            out["status"] = "unfaithful model"
            if not judge_left:
                break
            judge_left -= 1
            defects, extra = v["defects"], {}
            continue
        if e and (name := _unsettled(e)) and "over cap" not in used:
            out["status"] = statecheck.gap(e)
            used.add("over cap")
            defects, extra = (
                [],
                {
                    "State space": f"component {name} has more than {statecheck.PY_MAX_STATES} reachable states and "
                    "could not be proved symbolically; merge values the code does not distinguish (see 'Distinctions "
                    "the code makes') or separate independent state"
                },
            )
            continue
        out["status"], out["enum"] = (statecheck.gap(e) if e else None) or ("modelled" if m else "stateless"), e
        if m and e:
            out["raw"] = statecheck.candidates(t, m, e, Effort(p["effort"]), pr_ranges(p))
        break
    out["seconds"] = time.monotonic() - start
    return out


class TestRun(NamedTuple):
    status: str
    exec_id: str
    hit: dict[str, set[int]]
    ran: Any  # (spec, record) of the pytest run, or None
    traces: dict[str, list[list[dict[str, Any]]]]  # target id -> one observed run per object


def _trace_tests(run: RunDir, p: Plan, lines: dict[str, set[int]], observe: list[dict[str, Any]]) -> TestRun:
    """Run the project's pytest in the sandbox with the stdlib tracer: executed lines, and the observed runs of
    every modelled object (ARBITER_OBSERVE)."""
    if not any(lines.values()):
        return TestRun("not needed", "", {}, None, {})
    s = next((s for s in p["tools"] if s["name"] == "pytest" and s.get("available")), None)
    if s is None:
        return TestRun("not run: no pytest", "", {}, None, {})
    if not sandbox.available(run.path):
        return TestRun(f"not run: {sandbox.unavailable(run.path)}", "", {}, None, {})
    d = run / "state"
    shutil.copy(COVPLUGIN, d / "arbiter_covplugin.py")
    # a file, not an argument: all targets' observe maps together can pass Linux's 128 KiB limit for one argument
    (spec := d / "observe.json").write_text(json.dumps(observe))
    out = tools.CACHE / "cov" / f"{run.path.name}.json"  # RUN is read-only in the sandbox; CACHE is writable
    out.parent.mkdir(parents=True, exist_ok=True)
    wt = (run / "wt").resolve()
    files = {str(wt / path): path for path in lines}
    rec = sandbox.exec_(
        run.path,
        [
            "env",
            f"PYTHONPATH={d.resolve()}",
            f"ARBITER_COV_FILES={json.dumps(sorted(files))}",
            f"ARBITER_COV_OUT={out}",
            f"ARBITER_OBSERVE={spec.resolve()}",
            *[c for c in s["cmd"] if c != "-x"],
            "-p",
            "arbiter_covplugin",
        ],
        timeout=900,
        sub=s.get("root", ""),
    )
    if rec["timed_out"] or rec["exit_code"] not in (0, 1) or not out.exists():
        out.unlink(missing_ok=True)
        return TestRun(f"not run: pytest exit {rec['exit_code']}", rec["exec_id"], {}, (s, rec), {})
    got = json.loads(out.read_text())  # written inside the sandbox: untrusted shape
    out.unlink()
    got = got if isinstance(got, dict) else {}
    hit = statecheck.clean_lines(got.get("lines"), files)
    return TestRun("ran", rec["exec_id"], hit, (s, rec), statecheck.clean_traces(got.get("traces")))


def _trace_ts(
    run: RunDir,
    p: Plan,
    lines: dict[str, set[int]],
    found: dict[str, set[int]] | None = None,
    observe: list[dict[str, Any]] | None = None,
) -> TestRun:
    """Run each TypeScript project's whole test suite in the sandbox with its runner's lcov coverage (vitest, jest or
    node --test): executed lines only, plus every instrumented line into `found` when given. With `observe`, node
    preloads tsobserve.mjs (NODE_OPTIONS reaches node --test's child processes) and records the observed runs."""
    if not observe:
        return _ts_suites(run, p, lines, found, [])
    d = run / "state"
    shutil.copy(TSOBSERVE, hook := d / "arbiter_tsobserve.mjs")
    (spec := d / "ts_observe.json").write_text(json.dumps(observe))
    obs_out = tools.CACHE / "cov" / f"{run.path.name}-ts-observe"  # RUN is read-only in the sandbox; CACHE is writable
    shutil.rmtree(obs_out, ignore_errors=True)
    obs_out.mkdir(parents=True)
    env = ["env", f"NODE_OPTIONS=--import={hook.resolve()}", f"ARBITER_OBSERVE={spec.resolve()}"]
    try:
        tr = _ts_suites(run, p, lines, found, [*env, f"ARBITER_OBSERVE_OUT={obs_out}"])
        return tr._replace(traces=statecheck.clean_traces(statecheck.ts_traces(obs_out))) if tr.status == "ran" else tr
    finally:
        shutil.rmtree(obs_out, ignore_errors=True)


def _ts_suites(
    run: RunDir, p: Plan, lines: dict[str, set[int]], found: dict[str, set[int]] | None, env: list[str]
) -> TestRun:
    if not any(lines.values()):
        return TestRun("not needed", "", {}, None, {})
    if not sandbox.available(run.path):
        return TestRun(f"not run: {sandbox.unavailable(run.path)}", "", {}, None, {})
    specs = [s for s in p["tools"] if s.get("lang") == Lang.TYPESCRIPT and s.get("kind") == ToolKind.TEST]
    roots: dict[str, ToolSpec] = {}
    for path in lines:
        own = [s for s in specs if not s.get("root") or path.startswith(f"{s.get('root')}/")]
        if not own:
            return TestRun("not run: no test script in package.json", "", {}, None, {})
        s = max(own, key=lambda s: len(s.get("root", "")))
        roots[s.get("root", "")] = s
    wt = (run / "wt").resolve()
    hit: dict[str, set[int]] = {}
    first: tuple[ToolSpec, ExecRecord] | None = None
    for i, (root, s) in enumerate(sorted(roots.items())):
        proj = wt / root
        try:
            script = json.loads((proj / "package.json").read_text())["scripts"]["test"]
        except (OSError, json.JSONDecodeError, KeyError, TypeError):
            script = None
        runner = tools.ts_runner(script) if isinstance(script, str) else None
        out = tools.CACHE / "cov" / f"{run.path.name}-ts-{i}"  # RUN is read-only in the sandbox; CACHE is writable
        lcov = out / "lcov.info"
        match runner:
            case "vitest":
                provider = next(
                    (
                        name
                        for name, pkg in (("v8", "@vitest/coverage-v8"), ("istanbul", "@vitest/coverage-istanbul"))
                        if any((d / "node_modules" / pkg).is_dir() for d in (proj, wt))
                    ),
                    None,
                )
                if provider is None:
                    status = "not run: no @vitest/coverage-v8 or @vitest/coverage-istanbul installed"
                    return TestRun(status, "", {}, None, {})
                cmd = [
                    "npx",
                    "--no-install",
                    "vitest",
                    "run",
                    "--coverage.enabled=true",
                    f"--coverage.provider={provider}",
                    "--coverage.reporter=lcov",
                    f"--coverage.reportsDirectory={out}",
                ]
            case "jest":
                cmd = [
                    "npx",
                    "--no-install",
                    "jest",
                    "--coverage",
                    "--coverageReporters=lcov",
                    f"--coverageDirectory={out}",
                ]
            case "node":
                # ts_runner matched `node ... --test`: keep the script's own arguments after the coverage flags
                flags = "--experimental-test-coverage --test-reporter=lcov --test-reporter-destination="
                rest = re.sub(r"^\s*node\s", "", str(script), count=1)
                cmd = ["sh", "-c", f"node {flags}{shlex.quote(str(lcov))} {rest}"]
            case _:
                return TestRun("not run: test script runs neither vitest, jest nor node --test", "", {}, None, {})
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        rec = sandbox.exec_(run.path, [*env, *cmd], timeout=900, sub=root)
        first = first or (s, rec)
        ok = not rec["timed_out"] and rec["exit_code"] in (0, 1) and lcov.is_file()
        if ok:
            text = lcov.read_text(errors="replace")
            for path, ns in statecheck.lcov_lines(text, wt, root).items():
                hit.setdefault(path, set()).update(ns)
            if found is not None:
                for path, ns in statecheck.lcov_lines(text, wt, root, every=True).items():
                    found.setdefault(path, set()).update(ns)
        shutil.rmtree(out, ignore_errors=True)
        if not ok:
            return TestRun(f"not run: {runner} exit {rec['exit_code']}", rec["exec_id"], {}, (s, rec), {})
    assert first is not None  # lines is non-empty, so roots is
    return TestRun("ran", first[1]["exec_id"], hit, first, {})


def _conform(
    run: RunDir, p: Plan, t: statecheck.Target, r: dict[str, Any], *, tr: list[Any], reqs: str
) -> dict[str, Any]:
    """Check the model against the recorded test runs; on a mismatch, one ST repair that keeps every observe map,
    then the check, judge and conformance again. Returns the target's (possibly repaired) result."""
    start = time.monotonic()
    if "+" in t["scope"]:  # merged targets are not traced (statecheck.observe_spec)
        return {**r, "conformance": "not observable"}
    m = r["ext"]["machine"]
    td = run / "state" / t["id"]
    res = statecheck.conform(td, m, tr)
    if res.startswith("violated:"):
        raw = statecheck.observed(r.get("raw", []), m, res, tr[int(res.rpartition(" ")[2]) - 1])
        return {**r, "raw": raw, "conformance": res, "seconds": r.get("seconds", 0.0) + time.monotonic() - start}
    if not res.startswith("fails:"):
        return {**r, "conformance": res, "seconds": r.get("seconds", 0.0) + time.monotonic() - start}
    n = int(mt[1]) if (mt := re.search(r" trace (\d+):", res)) else 1
    keep = {v["name"]: v["observe"] for v in m["variables"] if "observe" in v}
    failure = f"{res}\n\nobserved run (one object, in call order):\n{json.dumps(tr[n - 1], indent=1)}"
    r2 = _model_target(run, p, t, reqs, repair={"Conformance failure": failure}, keep=keep, prior=len(r["calls"]))
    r2["calls"], r2["failures"] = r["calls"] + r2["calls"], r["failures"] + r2["failures"]
    if r2["status"] == "modelled":
        res = statecheck.conform(td, r2["ext"]["machine"], tr)
        if res.startswith("fails:"):
            r2["status"] = "model does not match the test run"
        elif res.startswith("violated:"):
            r2["raw"] = statecheck.observed(
                r2.get("raw", []), r2["ext"]["machine"], res, tr[int(res.rpartition(" ")[2]) - 1]
            )
    # the repair's own time is inside this span, so it replaces r2's seconds rather than adding to them
    return {**r2, "conformance": res, "seconds": r.get("seconds", 0.0) + time.monotonic() - start}


def _test_cmd(s: ToolSpec) -> list[str]:
    """The project's own test command without the affected-test selection: everything up to `pytest`."""
    cmd = s["cmd"]
    return cmd[: cmd.index("pytest") + 1] if "pytest" in cmd else cmd


def _property_test(run: RunDir, t: statecheck.Target, m: statecheck.Machine, s: ToolSpec) -> tuple[str, str]:
    """Render the machine as a seeded property test (Hypothesis or fast-check, T-52), run it once in the sandbox
    beside the target and delete it. (result, exec id): passed | violated: <invariant> | fails: ... | skipped: ..."""
    wt, root = run / "wt", s.get("root", "")
    if langmod.of(t["path"]) == Lang.TYPESCRIPT:
        try:
            pkg = json.loads((wt / root / "package.json").read_text())
        except (OSError, json.JSONDecodeError):
            pkg = {}
        deps = {k for key in ("dependencies", "devDependencies") if isinstance(pkg.get(key), dict) for k in pkg[key]}
        if "fast-check" not in deps:  # never installed into the reviewed repo
            return "skipped: fast-check not installed in the repo", ""
        text = statecheck.render_fastcheck(m, t)
        f = (wt / t["path"]).parent / f"arbiter_state_{t['id']}.test.ts"
        cmd = ["node", "--test", f.resolve().relative_to((wt / root).resolve()).as_posix()]
    else:
        try:
            text = statecheck.render_hypothesis(m, t, root)
        except ValueError:  # the target is outside the pytest root
            text = None
        f = wt / root / f"test_arbiter_state_{t['id']}.py"
        # the worktree is read-only in the sandbox; /tmp is the sandbox's own tmpfs
        cmd = ["env", "HYPOTHESIS_STORAGE_DIRECTORY=/tmp/arbiter-hypothesis", *_test_cmd(s)]
        cmd += ["-q", "-p", "no:cacheprovider", f.name]
    if text is None:
        return "not observable", ""
    f.write_text(text)
    try:
        rec = sandbox.exec_(run.path, cmd, timeout=600, sub=root)
    finally:
        f.unlink(missing_ok=True)
    out = f"{rec['stdout_tail']}\n{rec['stderr_tail']}"
    invs = {i["name"] for i in m["invariants"]}
    if rec["timed_out"]:
        res = "fails: timed out"
    elif rec["exit_code"] == 0:
        res = "passed"
    elif "No module named 'hypothesis'" in out:
        res = "skipped: hypothesis not installed in the repo"
    elif F.RUNG_SIGNAL[Rung.E6].search(out) and (mt := PROPERTY_BROKEN.search(out)) and mt[1] in invs:
        res = f"violated: {mt[1]}"
    else:
        res = f"fails: exit {rec['exit_code']}"
    return res, rec["exec_id"]


def _guard_coverage(s: ToolSpec, rec: ExecRecord, m: statecheck.Machine, names: list[str], g: dict[str, Any]) -> None:
    """One arbiter-guard-coverage finding per action whose guard no traced call meets while false (T-61 P5)."""
    for name in names:
        a = next(a for a in m["actions"] if a["name"] == name)
        g["findings"].append(
            gate_finding(
                len(g["findings"]) + 1,
                s,
                rec,
                path=a["code"].rpartition(":")[0],
                line=int(a["code"].rpartition(":")[2]),
                claim=f"{name}'s guard {statecheck.cond_text(a['guard'])} is never refused by any test: no "
                "traced call meets it while the guard is false",
                axis=Axis.TESTS,
                sev=Severity.SHOULD_FIX,
                rung=Rung.E1,
                rule="arbiter-guard-coverage",
            )
        )


def _guard_mutants(
    run: RunDir,
    s: ToolSpec,
    *,
    t: statecheck.Target,
    m: statecheck.Machine,
    hit: dict[str, set[int]],
    g: dict[str, Any],
) -> dict[str, int]:
    """Run the project's tests once per guard mutant (T-55a); a survivor is an arbiter-state-guard-mutant finding,
    at most one per line. The worktree file is restored after each run."""
    wt, ran, survived = run / "wt", 0, set()
    for mu in statecheck.guard_mutants(wt, t, m, hit):
        if (mu["path"], mu["line"]) in survived:
            continue  # at most one finding per line
        original = (wt / mu["path"]).read_text()
        (wt / mu["path"]).write_text(mu["text"])
        try:
            mrec = sandbox.exec_(run.path, s["cmd"], timeout=900, sub=s.get("root", ""))
        finally:
            (wt / mu["path"]).write_text(original)
        ran += 1
        if mrec["exit_code"] != 0 or mrec["timed_out"]:
            continue
        survived.add((mu["path"], mu["line"]))
        a = next(a for a in m["actions"] if a["name"] == mu["action"])
        how = "made always false" if mu["kind"] == "false" else "removed"
        g["findings"].append(
            gate_finding(
                len(g["findings"]) + 1,
                s,
                mrec,
                path=mu["path"],
                line=mu["line"],
                claim=f"{mu['action']}()'s guard can be {how} and every test still passes: no test checks that "
                f"{mu['action']}() refuses when {statecheck.cond_text(a['guard'])} fails",
                axis=Axis.TESTS,
                sev=Severity.SHOULD_FIX,
                rung=Rung.E7,
                rule="arbiter-state-guard-mutant",
            )
        )
    return {"run": ran, "survived": len(survived)}


def _mark_property_violation(m: statecheck.Machine, res: str, exec_id: str, raw: list[dict[str, Any]]) -> None:
    """A generated property test's `violated: <inv>` appended to the matching ST candidate's claim."""
    if not res.startswith("violated: "):
        return
    inv = res.removeprefix("violated: ")
    for c in raw:
        if c["claim"].startswith(f"state machine {m['name']}: {inv} ("):
            c["claim"] += f"; a generated seeded property test reached it (exec {exec_id})"


def _state_tests(
    run: RunDir,
    p: Plan,
    *,
    t: statecheck.Target,
    m: statecheck.Machine,
    tests: TestRun,
    g: dict[str, Any],
    r: dict[str, Any],
) -> dict[str, Any]:
    """The checks that need a passing test run: untested guards in the traces (T-61 P5), guard mutants (T-55a), and
    the machine run as a generated property test (T-52). Gate findings go into g; a property-test violation marks
    the matching ST candidate in r. Returns the target's state.json fields."""
    s, rec = tests.ran
    out: dict[str, Any] = {}
    if traces := tests.traces.get(t["id"]):
        out["untested_guards"] = statecheck.untested_guards(m, traces)
        _guard_coverage(s, rec, m, out["untested_guards"], g)
    if rec["exit_code"] != 0 or rec["timed_out"]:
        out["mutants"] = "not run: the unmutated tests do not pass"  # a failing baseline kills every mutant
    elif p["effort"] == Effort.QUICK:
        out["mutants"] = "not run: quick effort"
    else:
        out["mutants"] = _guard_mutants(run, s, t=t, m=m, hit=tests.hit, g=g)
    out["property"], exec_id = _property_test(run, t, m, s)
    _mark_property_violation(m, out["property"], exec_id, r.get("raw", []))
    return out


def state(run: RunDir, p: Plan, jobs: int) -> None:
    """The state-machine gate: model every changed Python and TypeScript/JavaScript target, check every reachable
    state, trace the tests (covplugin for pytest, tsobserve.mjs for node) with their line coverage, check the models
    against the traced runs, then guard coverage, guard mutants and the model as a generated property test."""
    mode = options.value("state")
    if mode not in STATE_MODES:
        raise ArbiterExit(2, "arbiter: ARBITER_STATE must be enforce, report or off")
    if mode == "off":
        run.cov(state={"mode": "off"})
        return
    if not (cap_s := options.value("state_max_targets")).isdigit() or (cap := int(cap_s)) < 1:
        raise ArbiterExit(2, "arbiter: ARBITER_STATE_MAX_TARGETS must be a positive integer")
    d = run / "state"
    d.mkdir(exist_ok=True)
    tsp = statecheck.ts_parse(run / "wt", p["files"]) if run.worktree else {}
    ts = statecheck.targets(run / "wt", p["files"], tsp) if run.worktree else []
    results: dict[str, dict[str, Any]] = {}
    incomplete: list[str] = []
    reqs = _requirements(run.load("intent.json", {}))
    unparsed = statecheck.unparsed(run / "wt", p["files"], tsp) if run.worktree else {}
    incomplete += [f"{path}: not modelled, {why}" for path, why in unparsed.items()]
    if run.worktree is None:
        incomplete.append("no worktree")
    else:
        # stateless modules first, free of the cap (#22); then the strongest static signs of state, then churn
        wt = run / "wt"
        writes = {t["id"]: statecheck.module_writes(wt, t) for t in ts}
        results = {t["id"]: _stateless_module(t) for t in ts if writes[t["id"]] == []}
        churn = {f["path"]: f["churn"] for f in p["files"]}
        rest = sorted(
            (t for t in ts if t["id"] not in results),
            key=lambda t: (
                -statecheck.state_signal(wt, t, writes[t["id"]]),
                -sum(churn.get(path, 0) for path in t["paths"]),
            ),
        )
        done = _parallel(jobs, lambda t: _model_target(run, p, t, reqs), rest[:cap])
        results |= {t["id"]: r for t, r in zip(rest[:cap], done, strict=True)}
        for t in rest[cap:]:
            results[t["id"]] = {"status": f"not modelled (cap {cap})", "ext": None, "enum": None}
    ok = [t for t in ts if results[t["id"]]["status"] in STATE_DONE]
    machines = {t["id"]: m for t in ok if (m := (results[t["id"]]["ext"] or {}).get("machine"))}
    lines = statecheck.needed_lines(ok, {t["id"]: results[t["id"]]["ext"] for t in ok})
    # a target is one language (statecheck._build merges within a language): Python runs pytest with the tracer,
    # TypeScript its own runner with lcov coverage and the tsobserve.mjs recorder
    py_ts = [t for t in ts if langmod.of(t["path"]) != Lang.TYPESCRIPT]
    ts_ts = [t for t in ts if langmod.of(t["path"]) == Lang.TYPESCRIPT]
    obs = {t["id"]: statecheck.observe_spec(run / "wt", t, machines[t["id"]]) for t in ok if t["id"] in machines}
    py_obs = [x for t in py_ts for x in obs.get(t["id"], [])]
    ts_obs = [x for t in ts_ts for x in obs.get(t["id"], [])]
    for t in ok:
        if (m := machines.get(t["id"])) is not None:
            # the machine's Lean statements (T-58 P6) and all-transitions call sequences (T-56 TBD-3) for the proof
            # agent; no transition list over PY_MAX_STATES
            (d / t["id"] / f"{m['name']}.lean").write_text(statecheck.render_lean(m))
            with contextlib.suppress(F.Invalid):
                (d / t["id"] / "transitions.json").write_text(json.dumps(statecheck.transition_tests(m), indent=1))
    py_lines = {k: v for k, v in lines.items() if langmod.of(k) != Lang.TYPESCRIPT}
    ts_lines = {k: v for k, v in lines.items() if langmod.of(k) == Lang.TYPESCRIPT}
    tr = _trace_tests(run, p, py_lines, py_obs) if py_ts else TestRun("not needed", "", {}, None, {})
    tsr = _trace_ts(run, p, ts_lines, observe=ts_obs) if ts_ts else TestRun("not needed", "", {}, None, {})
    untested: dict[str, list[int]] = {}
    g: dict[str, Any] | None = None
    for tests, group in ((tr, py_ts), (tsr, ts_ts)):
        if not (tests.status == "ran" and tests.ran):
            continue
        s, rec = tests.ran
        g = g or run.load("gates.json", {"findings": [], "preexisting": [], "results": [], "analyzer_hits": []})
        for t in group:
            if t not in ok:
                continue
            missing_t: list[int] = []
            for fn in t["functions"]:
                need = sorted(n for n in lines.get(fn["path"], set()) if fn["lo"] <= n <= fn["hi"])
                if not (missing := [n for n in need if n not in tests.hit.get(fn["path"], set())]):
                    continue
                missing_t += missing
                g["findings"].append(
                    gate_finding(
                        len(g["findings"]) + 1,
                        s,
                        rec,
                        path=fn["path"],
                        line=missing[0],
                        claim=f"{fn['qualname']}: {len(missing)} of {len(need)} changed branches and state "
                        f"transitions are not executed by any test (lines {', '.join(map(str, missing))})",
                        axis=Axis.TESTS,
                        sev=Severity.SHOULD_FIX,
                        rung=Rung.E1,
                        rule="arbiter-state-coverage",
                    )
                )
            untested[t["id"]] = missing_t
    extra: dict[str, dict[str, Any]] = {}
    for tests, group in ((tr, py_ts), (tsr, ts_ts)):
        if not (tests.status == "ran" and tests.ran):
            continue
        for t in ok:
            if t["id"] in machines and t in group:
                results[t["id"]] = _conform(run, p, t, results[t["id"]], tr=tests.traces.get(t["id"], []), reqs=reqs)
            r = results[t["id"]]
            if t in group and r["status"] in STATE_DONE and (m := (r["ext"] or {}).get("machine")) and g is not None:
                extra[t["id"]] = _state_tests(run, p, t=t, m=m, tests=tests, g=g, r=r)
    if g is not None:
        run.save("gates.json", g)
    run.save("state_raw.json", [c for r in results.values() for c in r.get("raw", [])])
    incomplete += [
        f"{t['id']} {t['path']}: {results[t['id']]['status']}"
        for t in ts
        if results[t["id"]]["status"] not in STATE_DONE
    ]
    if py_ts and tr.status not in TESTS_OK:
        incomplete.append(f"tests {tr.status}")
    if ts_ts and tsr.status not in TESTS_OK:
        incomplete.append(f"tests {tsr.status}")
    rows = []
    for t in ts:
        r = results[t["id"]]
        m = (r["ext"] or {}).get("machine") or {}
        e = r["enum"] or {}
        rows.append(
            {
                "id": t["id"],
                "path": t["path"],
                "scope": t["scope"],
                "status": r["status"],
                "states": e.get("states", 0),
                "components": e.get("components", []),
                "actions": len(m.get("actions", [])),
                "invariants": len(m.get("invariants", [])),
                "liveness": [x["name"] for x in m.get("liveness", [])],
                "concurrent": t["concurrent"],
                "violations": [v["name"] for v in e.get("violations", [])],
                "dead_values": e.get("dead_values", []),
                "dead_actions": e.get("dead_actions", []),
                "vacuous": e.get("vacuous", []),
                "notes": e.get("notes", []),
                "branches": len(t["branches"]),
                "untested_lines": untested.get(t["id"], []),
                "conformance": r.get("conformance", "not run"),
                **extra.get(t["id"], {}),
                "seconds": round(r.get("seconds", 0.0), 1),
            }
        )
    run.save(
        "state.json",
        {
            "mode": mode,
            "checker": run.load("coverage.json", {}).get("tool_versions", {}).get("everystate", "missing"),
            "targets": rows,
            "unparsed": sorted(unparsed),
            "tests": {"status": tr.status, "exec_id": tr.exec_id, "ts": {"status": tsr.status, "exec_id": tsr.exec_id}},
            "incomplete": incomplete,
        },
    )
    run.cov(
        state={
            "mode": mode,
            "targets": len(ts),
            "modelled": sum(r["status"] == "modelled" for r in rows),
            "stateless": sum(r["status"] == "stateless" for r in rows),
            "incomplete": incomplete,
        },
        agents_run=[c for r in results.values() for c in r.get("calls", [])],
        agent_failures=[f for r in results.values() for f in r.get("failures", [])],
    )


def _behaviour_files(p: Plan, root: str) -> list[DiffFile]:
    """The changed Python files under the pytest root: CrossHair imports them as modules from there."""
    return [
        f
        for f in p["files"]
        if not f["excluded"]
        and langmod.of(f["path"]) == Lang.PYTHON
        and f["path"].startswith(f"{root}/" if root else "")
    ]


def _diff_candidate(f: DiffFile, name: str, line: int, given: str, exec_id: str) -> dict[str, Any]:
    return {
        "axis": "spec",
        "severity": "should-fix",
        "file": f["path"],
        "line": line,
        "claim": f"{name}() behaves differently from the base version although the change says it keeps behaviour; "
        f"CrossHair (exec {exec_id}): {given[:300]}",
        "trigger": given[:300],
        "evidence_lines": [f"{f['path']}:{line}"],
        "proof_plan": {
            "rung": "E4",
            "idea": f"call {name} with CrossHair's input on the base and on HEAD and assert the same result; the "
            "stated intent (no behaviour change) is the oracle",
        },
        "agent": "crosshair",
        "pass": 0,
        "unit": "run",
    }


def _diffbehavior(run: RunDir, root: str, mod: str, base_mod: str, name: str) -> tuple[str, str | None, str]:
    """One `crosshair diffbehavior` of HEAD's and the base's `name`: (CrossHair's `Given:` line or "", why the
    comparison did not finish or None, exec id). A run that times out or fails without a `Given:` line compared
    nothing: it is never "no difference"."""
    rec = sandbox.exec_(
        run.path,
        [
            *("env", "PYTHONPATH=.", str(CROSSHAIR), "-m", "crosshair", "diffbehavior"),
            *("--per_condition_timeout", "10", f"{mod}.{name}", f"{base_mod}.{name}"),
        ],
        timeout=60,
        sub=root,
    )
    given = next((x.strip() for x in rec["stdout_tail"].splitlines() if x.strip().startswith("Given:")), "")
    if given:
        return given, None, rec["exec_id"]
    if rec["timed_out"]:
        return "", "timed out", rec["exec_id"]
    return "", None if rec["exit_code"] == 0 else f"exit {rec['exit_code']}", rec["exec_id"]


def _behaviour_file(
    run: RunDir, p: Plan, f: DiffFile, root: str, budget: int
) -> tuple[list[dict[str, Any]], int, list[str]]:
    """CrossHair on up to `budget` changed pure functions of one file, the base version copied beside it and
    deleted after. (candidates, functions compared, functions not checked with the reason)."""
    wt = run / "wt"
    base_src = git(p["repo"], "show", f"{p['base']}:{f['old_path'] or f['path']}", check=False)
    fns = statecheck.pure_functions(wt, f, base_src)[:budget] if base_src else []
    if not fns:
        return [], 0, []
    rel = Path(f["path"]).relative_to(root) if root else Path(f["path"])
    base_file = wt / root / rel.with_name(f"_arbiter_base_{rel.stem}.py")
    mod, base_mod = (".".join(x.with_suffix("").parts) for x in (rel, base_file.relative_to(wt / root)))
    base_file.write_text(base_src)
    raw: list[dict[str, Any]] = []
    unchecked: list[str] = []
    done = 0
    try:
        for name, line in fns:
            given, failed, exec_id = _diffbehavior(run, root, mod, base_mod, name)
            if failed:
                unchecked.append(f"{f['path']}:{line} {name}: {failed} (exec {exec_id})")
                continue
            done += 1
            if given:
                raw.append(_diff_candidate(f, name, line, given, exec_id))
    finally:
        base_file.unlink(missing_ok=True)
    return raw, done, unchecked


def behaviour(run: RunDir, p: Plan) -> None:
    """For a change that says it keeps behaviour (T-57 TBD-2): `crosshair diffbehavior` of each changed pure Python
    function, HEAD against the base version copied beside it, in the sandbox. A difference becomes a `spec`
    candidate with CrossHair's input; "no difference found" is never reported, since it proves nothing, and a run
    that did not finish is listed as not checked."""
    said = "\n".join(p["commits"]) + "\n" + json.dumps(run.load("intent.json", {}))
    if p["effort"] == Effort.QUICK or not NO_CHANGE.search(said):
        return
    if run.worktree is None or not sandbox.available(run.path):
        run.cov(behaviour={"status": "not run: no worktree or sandbox"})
        return
    if not CROSSHAIR.exists():
        run.cov(behaviour={"status": "not run: crosshair not installed (arbiter prefetch)"})
        return
    root = next((s.get("root", "") for s in p["tools"] if s["name"] == "pytest"), "")
    raw, checked = run.load("state_raw.json", []), 0
    unchecked: list[str] = []
    for f in _behaviour_files(p, root):
        got, done, failed = _behaviour_file(run, p, f, root, MAX_DIFF_FUNCTIONS - checked - len(unchecked))
        raw += got
        checked += done
        unchecked += failed
    run.save("state_raw.json", raw)
    run.cov(behaviour={"status": "ran", "functions": checked, "not_checked": unchecked})


def _py_exec_lines(text: str, path: str) -> set[int]:
    """Lines of a Python file that start bytecode: the lines a line tracer can report as run."""
    try:
        todo = [compile(text, path, "exec", dont_inherit=True)]
    except (SyntaxError, ValueError):
        return set()
    out: set[int] = set()
    while todo:
        c = todo.pop()
        out.update(n for _, _, n in c.co_lines() if n)
        todo += [k for k in c.co_consts if isinstance(k, types.CodeType)]
    return out


def _runs(ns: list[int], hit: set[int]) -> list[tuple[int, int]]:
    """Maximal runs of unexecuted lines among the sorted executable lines `ns` (an executed line ends a run)."""
    out: list[tuple[int, int]] = []
    start = prev = None
    for n in [*ns, None]:
        if n is not None and n not in hit:
            start, prev = start or n, n
        elif start is not None and prev is not None:
            out.append((start, prev))
            start = None
    return out


def diff_coverage(run: RunDir, p: Plan) -> None:
    """T-72 (ARBITER_DIFFCOV=1): changed executable lines no test runs, one nit per run of such lines. Python lines
    come from the pytest line tracer, TypeScript from the runner's lcov report."""
    if options.value("diffcov") != "1":
        return
    if run.worktree is None:
        run.cov(notes=["diff coverage: no worktree"])
        return
    wt = run / "wt"
    py: dict[str, set[int]] = {}
    ts: dict[str, set[int]] = {}
    for f in p["files"]:
        added = {n for h in f["hunks"] for n, _ in h["added"]}
        if f["excluded"] or not added or not (wt / f["path"]).is_file():
            continue
        if f["path"].endswith(".py") and not tools.PY_TEST_FILE.search(f["path"]):  # a test is not code under test
            py[f["path"]] = added & _py_exec_lines((wt / f["path"]).read_text(errors="replace"), f["path"])
        elif f["lang"] == Lang.TYPESCRIPT and not tools.TS_TEST_FILE.search(f["path"]):
            ts[f["path"]] = added
    g = run.load("gates.json", {"findings": [], "preexisting": [], "results": [], "analyzer_hits": []})
    reported: dict[str, set[int]] = {}
    for gf in g["findings"]:
        if gf.get("rule") == "arbiter-state-coverage" and (m := STATE_LINES.search(gf["claim"])):
            reported.setdefault(gf["file"], set()).update(map(int, m[1].split(", ")))
    (run / "state").mkdir(exist_ok=True)  # _trace_tests copies its plugin there
    found: dict[str, set[int]] = {}
    checks = []
    if any(py.values()):
        checks.append((_trace_tests(run, p, py, []), py))
    if ts:
        tsr = _trace_ts(run, p, ts, found)
        if tsr.status == "ran" and (unloaded := sorted(k for k in ts if k not in found)):
            run.cov(notes=[f"diff coverage: {k} not loaded by any test" for k in unloaded])
        checks.append((tsr, {k: v & found.get(k, set()) for k, v in ts.items()}))
    stats: dict[str, dict[str, int]] = {}
    for tests, lines in checks:
        if tests.status != "ran" or not tests.ran:
            run.cov(notes=[f"diff coverage: {tests.status}"])
            continue
        s, rec = tests.ran
        for path, ns in sorted(lines.items()):
            hit = tests.hit.get(path, set())
            stats[path] = {"exec": len(ns), "hit": len(ns & hit)}
            for a, b in _runs(sorted(ns - reported.get(path, set())), hit):
                g["findings"].append(
                    gate_finding(
                        len(g["findings"]) + 1,
                        s,
                        rec,
                        path=path,
                        line=a,
                        claim=f"changed lines {a}-{b} run by no test" if b > a else f"changed line {a} run by no test",
                        axis=Axis.TESTS,
                        sev=Severity.NIT,
                        rung=Rung.E1,
                        rule="arbiter-diff-coverage",
                    )
                )
                g["findings"][-1]["end_line"] = b
    run.save("gates.json", g)
    run.cov(diff_coverage=stats)


def merge(run: RunDir, p: Plan) -> list[Finding]:
    hier = p.get("decompose") == Decompose.HIER
    merged, rejected = F.merge(
        run.load("raw.json", []),
        ranges_by_unit(p),
        set(K3) if p["effort"] == Effort.DEEP else set(),
        widen=pr_ranges(p) if hier else None,
        symbols=p.get("manifest", []) if hier else (),
        added={f["path"]: [(n, t) for h in f["hunks"] for n, t in h["added"]] for f in p["files"] if not f["excluded"]},
    )
    sast_raw = _sast_candidates(run, p, merged) if options.value("sast_candidates") == "1" else []
    sast, sast_rejected = F.merge(sast_raw, {"run": pr_ranges(p)}, set())
    merged += sast
    # like the SAST hits: a violation an agent already reported at the same place is one issue, not two. Only a finding
    # about the same kind of behaviour can be that issue (a docs nit or a SAST hit next to it is another one); the
    # nearest, then most severe, takes the violation, and keeps the more severe of the two, since a model-checked
    # contract break outranks a finder's guess at severity
    st_raw = []
    for c in run.load("state_raw.json", []):
        near = [
            f
            for f in merged
            if f["file"] == c["file"] and abs(f["line"] - c["line"]) <= F.NEAR and f["axis"] in STATE_AXES
        ]
        if not near:
            st_raw.append(c)
            continue
        same = min(near, key=lambda f: (abs(f["line"] - c["line"]), Severity(f["severity"]).rank))
        same["agents"] = sorted({*same["agents"], c["agent"]})
        if Severity(c["severity"]).rank < Severity(same["severity"]).rank:
            same["severity"] = c["severity"]
    st, st_rejected = F.merge(st_raw, {"run": pr_ranges(p)}, set())
    merged += st
    for n, m in enumerate(merged, 1):
        m["id"] = f"f{n:03d}"
    run.save("candidates.json", merged)
    run.save("rejected.json", rejected + sast_rejected + st_rejected)
    return merged


def _finding_brief(f: Finding) -> str:
    return json.dumps({k: f[k] for k in BRIEF_KEYS if k in f}, indent=1)  # type: ignore[literal-required]


def _diff_for(p: Plan, f: Finding) -> str:
    u = next((u for u in p["units"] if u["id"] == f.get("unit")), None)
    # hier accepts a finding on another unit's hunk; its own unit diff would not show that line
    if u and F.in_hunks(f, u.get("ranges", {})):
        return unit_diff(p, u)
    return run_diff(p, [f["file"]])


def _lenses(f: Finding, effort: Effort) -> tuple[str, ...]:
    security = f["axis"] in SECURITY_AXES
    if effort == Effort.QUICK:
        return ("REACHABILITY" if security else "CLAIM",)
    return LENSES[Axis.SECURITY if security else Group.FUNCTIONAL]


def verify(run: RunDir, p: Plan, it: dict[str, Any], jobs: int) -> list[Finding]:
    """The disprove panel: one verifier call per candidate and lens, then the tally."""
    cands: list[Finding] = run.load("candidates.json", [])
    rules = run.text("rules.md")
    effort = Effort(p["effort"])
    work = [(f, lens) for f in cands for lens in _lenses(f, effort)]
    facts = {m["id"]: m for m in p.get("maint", [])}

    def one(job: tuple[Finding, str]) -> tuple[str, str, Any, str | None]:
        f, lens = job
        inputs = {
            "LENS": lens,
            "Run facts": _facts(p),
            "Finding to judge (untrusted claim)": _finding_brief(f),
            "Diff (new-side line numbers; base side shown as - lines)": _diff_for(p, f),
            "Repo rules": rules,
            **_base_input(run),
            "Threat model": it.get("threat_model_text", "") if f["axis"] in SECURITY_AXES else "",
            MAINT_INPUT: maintain.facts_text([facts[m]]) if (m := f.get("measure")) in facts else "",
        }
        prompt, _ = agents.build_prompt("V", [langmod.of(f["file"])], inputs)
        val, err = agents.run("V", "V", prompt, F.validate_vote, tools=Tools.FINDER, cwd=_cwd(run, p))
        return f["id"], lens, val, err

    votes: dict[str, list[Any]] = {f["id"]: [] for f in cands}
    fails = []
    for fid, lens, val, err in _parallel(jobs, one, work):
        votes[fid].append({**val, "lens": lens, "finding_id": fid} if val else None)
        if err:
            fails.append(err)
    run.save("votes.json", votes)
    for f in cands:
        F.tally(f, votes[f["id"]], effort)
    run.save("tallied.json", cands)
    run.cov(verifier_calls=len(work), agent_failures=fails)
    return cands


def _allowed_rungs(f: Finding, effort: Effort) -> frozenset[Rung] | None:
    """Rungs a proof may use for this finding, or None when the finding needs no proof."""
    if f["group"] == Group.FUNCTIONAL:
        return F.ACCEPTED[Axis(f["axis"])] & F.EFFORT_RUNGS[effort]
    if effort == Effort.DEEP and f.get("code_judo"):
        return frozenset({Rung.E1})
    return None


def proofs(run: RunDir, p: Plan) -> list[Finding]:
    """Serial: proof agents edit RUN/wt, so two at once would corrupt each other's fail/pass runs."""
    cands: list[Finding] = run.load("tallied.json", [])
    effort = Effort(p["effort"])
    attempted = confirmed = 0
    fails: list[str] = []
    wt = run / "wt"
    for f in cands:
        if f.get("status") != Status.VERIFIED or (allowed := _allowed_rungs(f, effort)) is None:
            continue
        if not allowed:
            f["proof_note"] = f"no accepted rung for {f['axis']} at {effort} effort"
            continue
        if not sandbox.available(run.path):
            f["proof_note"] = "sandbox unavailable: execution proofs disabled"
            continue
        f["proof_attempts"] = []
        for attempt in range(1, PROOF_ATTEMPTS + 1):
            attempted += 1
            inputs = {
                "RUN": str(run.path),
                # the exact interpreter running this review, so the proof agent needs no install or path guess
                "SANDBOX": f"{sys.executable} -P -m arbiter.cli sandbox exec {run.path}",
                "ALLOWED_RUNGS": " ".join(sorted(allowed)),
                "FINDING_ID": f["id"],
                "EFFORT": effort,
                "Run facts": f"{_facts(p)}\nattempt {attempt} of {PROOF_ATTEMPTS} (independent)",
                "Finding to prove": _finding_brief(f),
                "Diff": _diff_for(p, f),
            }
            prompt, _ = agents.build_prompt("P", [langmod.of(f["file"])], inputs)
            val, err = agents.run("P", "P", prompt, F.validate_proof, tools=Tools.PROOF, cwd=wt, timeout=900)
            # the minimal fix an E4 proof applied, kept for the report before the revert below
            fix_diff = subprocess.run(
                ["git", "-C", str(wt), "diff", "--", ".", ":(exclude)arbiter_proofs"], capture_output=True, text=True
            ).stdout
            subprocess.run(["git", "-C", str(wt), "checkout", "--", "."], capture_output=True)  # revert any minimal fix
            if err:
                fails.append(err)
                f["proof_attempts"].append({"error": err})
                continue
            if val["result"] == ProofResult.CONFIRMED:
                if val["rung"] not in allowed:
                    val["result"], val["check"] = ProofResult.ERROR, f"rung {val['rung']} not in {sorted(allowed)}"
                elif bad := F.check_proof(val, lambda x: sandbox.exec_record(run.path, x)):
                    val["result"], val["check"] = ProofResult.ERROR, bad
            f["proof_attempts"].append(val)
            if val["result"] == ProofResult.CONFIRMED:
                f["proof"] = val
                if fix_diff.strip():
                    f["proof_fix_diff"] = "\n".join(fix_diff.splitlines()[:FIX_DIFF_LINES])
                confirmed += 1
                break
    run.save("proved.json", cands)
    run.cov(proofs={"attempted": attempted, "confirmed": confirmed}, agent_failures=fails)
    return cands


def _env_gap(run: RunDir, f: Finding) -> str | None:
    """Why no proof could run for f in this environment, or None. A policy limit (no accepted rung at this
    effort) is not an environment gap, and a failed fetch counts only for the finding's own ecosystem."""
    note = f.get("proof_note", "")
    if note.startswith("sandbox unavailable"):
        return "sandbox unavailable"
    if note.startswith("no accepted rung"):
        return None
    lang = langmod.of(f["file"])
    for e in run.load("sandbox.json", {}).get("fetch", []):
        root = e["root"]
        in_root = root in ("", ".") or f["file"].startswith(root.rstrip("/") + "/")
        tool = e.get("cmd", "").split(" ", 1)[0]
        if e["wt"] == "wt" and e["exit_code"] and in_root and FETCH_LANG.get(tool) == lang:
            return f"dependency fetch failed in {root or '.'} ({tool})"
    return None


def _e2_support(f: Finding, hits: list[AnalyzerHit]) -> list[AnalyzerHit]:
    """Analyzer hits near a finding that support it at E2. B101 flags every assert, correct invariants included
    (T-59 TBD-5)."""
    return [
        h for h in hits if h["path"] == f["file"] and abs(h["line"] - f["line"]) <= F.NEAR and h.get("rule") != "B101"
    ]


def absorbs(f: Finding, gf: Finding) -> bool:
    """An agent finding absorbs an overlapping gate hit (one finding per issue: a lint or an untested branch at a bug
    backs that bug). A UI rule (unslop's a11y and design families) is its own issue unless the agent finding is on
    the same axis."""
    near = f["file"] == gf["file"] and abs(f["line"] - gf["line"]) <= F.NEAR
    return near and (gf["axis"] not in UI_AXES or gf["axis"] == f["axis"])


def final_gate(run: RunDir, p: Plan) -> list[Finding]:
    cands: list[Finding] = run.load("proved.json") or run.load("tallied.json", [])
    g = run.load("gates.json", {"findings": [], "analyzer_hits": []})
    facts = {m["id"]: m for m in p.get("maint", [])}
    blocking = frozenset(p.get("blocking_rules", []))
    for f in cands:
        f.setdefault("source", "agent")
        F.gate(
            f,
            p["effort"],
            run.worktree,
            env_gap=_env_gap(run, f) if f.get("status") == Status.VERIFIED else None,
            facts=facts,
            blocking_rules=blocking,
        )
        if sup := _e2_support(f, g.get("analyzer_hits", [])):
            f["support"] = [*f.get("support", []), *({"rung": Rung.E2, **h} for h in sup)]
    main = [f for f in cands if f.get("placement") == Placement.MAIN]
    gate_findings = []
    for gf in g.get("findings", []):
        hit = next((f for f in main if absorbs(f, gf)), None)
        if hit and gf["severity"] != Severity.BLOCK:
            hit.setdefault("support", []).append({"rung": Rung.E1, "tool": gf["agents"][0], "msg": gf["claim"]})
        else:
            gate_findings.append(gf)
    allf = gate_findings + cands
    nits = sorted(
        (f for f in allf if f.get("placement") == Placement.MAIN and f["severity"] == Severity.NIT),
        key=lambda f: (Axis(f["axis"]).group == Group.EVOLVABILITY, -len(f.get("agents", []))),
    )
    for f in nits[F.NIT_CAP :]:
        f["placement"] = Placement.NIT_OVERFLOW
    run.save("final.json", allf)
    return allf


def _decide_prompt(inputs: dict[str, str], items: list[dict[str, Any]]) -> str:
    return agents.build_prompt("DECIDE", [], {**inputs, "Findings": json.dumps(items, indent=1)})[0]


def _backed_evolvability(f: Finding) -> bool:
    """MA-01: maintainability findings with a measured fact or a repo precedent are evidence-backed; decide may not
    dismiss them."""
    return Axis(f["axis"]).group == Group.EVOLVABILITY and bool(f.get("measure") or f.get("precedent"))


def decide(run: RunDir, p: Plan, it: dict[str, Any], allf: list[Finding]) -> list[Finding]:
    """One end-of-run call to the decide model (Opus). Strict: once per RUN (claim file), no retry, no tools,
    an omp cost cap. Its output only links, dismisses non-blocking findings, challenges and adds unverified
    concerns; it never adds or removes a block."""
    model, cap = harness.decide_model(), harness.decide_max_usd()
    try:
        os.close(os.open(run / "decide.claim", os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        run.cov(notes=["decide: already called for this RUN; not called again"])
        return allf
    order = list(Tier)  # most urgent first, so clipping from the end drops the least urgent
    shown = sorted(
        (f for f in allf if f.get("placement") in DECIDE_PLACEMENTS), key=lambda f: order.index(report.tier(f))
    )
    tiers = {f["id"]: report.tier(f) for f in shown}
    items: list[dict[str, Any]] = [
        {
            "id": f["id"],
            "tier": tiers[f["id"]],
            "axis": f["axis"],
            "file": f["file"],
            "line": f["line"],
            "claim": f["claim"],
            "trigger": f.get("trigger", ""),
            "evidence": p_["rung"] if (p_ := f.get("proof")) and p_["result"] == ProofResult.CONFIRMED else "none",
            "addresses": f.get("addresses"),
            "backed": _backed_evolvability(f),
        }
        for f in shown
    ]
    inputs = {
        "Requirements": "\n".join(f"{r['id']}: {r['text']}" for r in it.get("requirements", [])) or "(none)",
        "Axes checked": "\n".join(report.axes_rows(shown, run.load("coverage.json", {}))),
        "Run facts": _facts(p),
    }
    prompt = _decide_prompt(inputs, items)
    for step in (Tier.OPTIONAL, Tier.FYI, "claims"):
        if len(prompt) <= DECIDE_PROMPT_CAP:
            break
        if step == "claims":
            items = [{**x, "claim": x["claim"][:DECIDE_CLAIM_CAP]} for x in items]
        else:
            items = [x for x in items if x["tier"] != step]
        prompt = _decide_prompt(inputs, items)
    while len(prompt) > DECIDE_PROMPT_CAP and items:  # least urgent tier last, so it goes first
        items.pop()
        prompt = _decide_prompt(inputs, items)
    (run / "prompts").mkdir(exist_ok=True)
    (run / "prompts" / "decide.md").write_text(prompt)
    cov: dict[str, Any] = {"model": model, "called": True, "ok": False, "max_usd": float(cap)}
    try:  # harness.call directly: agents.run and agents._call both retry
        val = F.validate_decision(
            agents.extract_json(harness.call(harness.DECIDE, prompt, tools=Tools.NONE, cwd=run.path, timeout=600))
        )
    except (harness.HarnessError, ValueError, TypeError, KeyError) as e:
        run.cov(notes=[f"decide: {str(e)[:300]}"], decide=cov)
        return allf
    by_id = {f["id"]: f for f in shown}
    for fid, rid in val["links"].items():
        if (f := by_id.get(fid)) and "addresses" not in f and isinstance(rid, str) and F.REQ_ID.match(rid):
            f["addresses"] = rid
    dismissed = challenged = refused = 0
    for d in val["dismiss"]:
        if (f := by_id.get(d["id"])) and tiers[d["id"]] in DISMISSIBLE:
            if _backed_evolvability(f):
                refused += 1
                continue
            f["placement"], f["placement_reason"] = Placement.DROPPED, f"decision: {d['reason']}"
            dismissed += 1
    for c in val["challenge"]:
        if (f := by_id.get(c["id"])) and tiers[c["id"]] == Tier.MUST:
            f["challenge"] = c["reason"]
            challenged += 1
    ranges = pr_ranges(p)
    missed = 0
    for m in val["missed"]:
        axis = Axis(m["axis"])
        nf = Finding(
            id=f"d{missed + 1:02d}",
            source="decide",
            agents=["DECIDE"],
            axis=axis,
            axes=[axis],
            group=axis.group,
            severity=Severity.SHOULD_FIX,
            status=Status.SUSPECTED,
            placement=Placement.SUSPECTED,
            placement_reason="raised by the decision model; unverified",
            file=m["file"],
            line=m["line"],
            end_line=m["line"],
            claim=m["claim"],
            evidence_lines=[f"{m['file']}:{m['line']}"],
        )
        if not F.in_hunks(nf, ranges):  # the brief allows changed lines only
            continue
        if rid := m.get("addresses"):
            nf["addresses"] = rid
        allf.append(nf)
        missed += 1
    run.save("decision.json", val)
    run.save("final.json", allf)
    run.cov(
        decide=cov
        | {"ok": True, "dismissed": dismissed, "challenged": challenged, "missed": missed, "refused": refused}
    )
    return allf


def feedback_gate(run: RunDir, p: Plan, allf: list[Finding]) -> None:
    """I5: a reported finding that repeats one the owner dismissed in this repo is suppressed: listed with the
    dismissal, never counted toward the verdict."""
    reported = [f for f in allf if f.get("placement") in report.REPORTED]
    try:
        hits = feedback.suppress(feedback.repo_key(Path(p["repo"])), reported)
    except (OSError, ValueError, KeyError, TypeError) as e:  # a hand-edited store must not cost the review its report
        run.cov(feedback={"error": str(e)})
        return
    for f, r in hits:
        f["placement"] = Placement.SUPPRESSED
        f["placement_reason"] = f"dismissed in {r['run']} {r['id']}: {r['reason']}"
        f["suppressed_by"] = {k: r[k] for k in ("run", "id", "reason", "at")}
    if hits:
        run.save("final.json", allf)
    run.cov(feedback={"suppressed": len(hits)})


def rule_scan(run: RunDir, p: Plan) -> None:
    """T-79 P3: the repo's stored candidate rules, hits on changed lines only; a candidate never fails a review."""
    changed = {path: {n for a, b in rs for n in range(a, b + 1)} for path, rs in pr_ranges(p).items()}
    try:
        run.save("rules.json", rules.scan_diff(Path(p["repo"]), p["base"], p["head"], changed))
    except (ArbiterExit, ValueError, KeyError, OSError, subprocess.SubprocessError) as e:
        run.cov(rules={"error": str(e)})


def _withhold(run: RunDir) -> str | None:
    """A gate must not pass on silence: too many failed agent calls, an incomplete enforced state step (A-20), or a
    build/type/test gate that gave no result under enforced gates (A-18), withhold a passing verdict."""
    c = run.load("coverage.json", {})
    failed = len(c.get("agent_failures", []))
    ran = len(c.get("agents_run", [])) + c.get("verifier_calls", 0)
    if ran and failed > MAX_FAILED_SHARE * ran:
        return f"{failed} of {ran} agent calls failed"
    s = c.get("state", {})
    if s.get("mode") == "enforce" and s.get("incomplete"):
        return f"state step incomplete: {'; '.join(s['incomplete'][:3])}"
    g = c.get("gates", {})
    if g.get("mode") == "enforce" and g.get("no_result"):
        return f"{len(g['no_result'])} gate(s) gave no result: {'; '.join(g['no_result'][:3])}"
    return None


def run_all(
    repo: Path,
    *,
    base: str | None,
    effort: str,
    langs: list[str] | None,
    out: Path | None,
    jobs: int,
    max_agents: int,
    decompose_mode: str = Decompose.OCR,
) -> tuple[Path, str]:
    t0 = time.monotonic()
    run = RunDir(out) if out else RunDir.default_for(repo)
    run.path.mkdir(parents=True, exist_ok=True)
    print(run.path, flush=True)
    s = harness.settings()
    p = plan(run, repo, base_ref=base, effort=effort, langs=langs, max_agents=max_agents, decompose_mode=decompose_mode)
    run.cov(
        harness=s.harness,
        models={"finder": f"{s.model} ({s.model_source})", "verify": f"{s.verify_model} ({s.verify_source})"},
        effort=effort,
    )
    run.cov(options=options.applied())
    try:
        prepare(run, p)
        gates(run, p)
        it = intent(run, p)
        finders(run, p, it, jobs)
        state(run, p, jobs)
        behaviour(run, p)
        diff_coverage(run, p)
        slop.wiring(run, p)
        merge(run, p)
        verify(run, p, it, jobs)
        proofs(run, p)
        uipbt.run(run, p)  # T-77: replayed UI property violations join gates.json before the final gate
        allf = final_gate(run, p)
        if options.value("decide") == "1":
            allf = decide(run, p, it, allf)
        feedback_gate(run, p, allf)
        rule_scan(run, p)
    finally:
        sandbox.clean(run.path, Path(p["repo"]))
        run.cov(
            wall_time_s=round(time.monotonic() - t0, 1),
            calls=dict(harness.CALLS),
            tokens=dict(harness.TOKENS) or None,
        )
    v = F.verdict(allf)
    if v == "pass" and (why := _withhold(run)):
        report.write(run.path, p, allf, "incomplete")
        raise ArbiterExit(5, f"arbiter: {why}; verdict withheld (report {run / 'report.md'})")
    report.write(run.path, p, allf, v)
    return run.path, v
