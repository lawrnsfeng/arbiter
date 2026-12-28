"""arbiter evolve: a gated self-improvement loop for the agent briefs (issue #31).

aa      A/A noise: the unmodified briefs reviewed K times on the dev split (flip rate, spread, MDE).
cycle   propose brief edits from anonymised feedback, pre-screen, screen and gate them on dev, confirm once on
        held-out, then open one PR per confirmed edit and one ledger PR for the dropped ones; nothing auto-merges.
null    the gate's false-accept rate on the stored A/A runs (no model calls).
guard   a loop branch may touch only the allowlisted briefs and the loop's own outputs.
status  the A/A files and every cycle's candidates.
mine    recurring shell failures of coding agents, mined from omp session transcripts.
tick    mine, then turn each decided finding into a reviewed, signed fix PR (or an issue), within a cost cap."""

import argparse
import json
import math
import os
import random
import re
import statistics
import subprocess
import sys
import time
from collections.abc import Callable, Generator, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from itertools import product
from pathlib import Path, PurePosixPath
from typing import Any

from . import HOME, ArbiterExit, harness
from .agents import extract_json
from .eval import aacr, common, seeded, splits

EVOLVE_DIR = HOME / "eval" / "evolve"
SCORES = HOME / "eval" / "scores"
CACHE = Path.home() / ".cache" / "arbiter" / "evolve"
LANGS = ("python", "ts", "go", "rust")
ALLOWLIST = (
    "skills/arbiter-review/references/agents/*.md",
    *(f"skills/{lang}-review/references/*.md" for lang in LANGS),
)
# what a loop branch writes besides the brief: ledger (and its renders), changelog, scores and cycle state
LOOP_OUTPUTS = (
    "docs/decisions.jsonl",
    "docs/decisions.md",
    "docs/lessons/ledger.html",
    "CHANGELOG.md",
    "eval/scores/*.json",
    "eval/evolve/**",
    "README.md",
)
GROWTH = 1.10  # an edit may grow its brief by at most 10%
MAX_ON_ONE_BRIEF = 3  # consecutive cycles proposing on one brief
ALPHA = 0.01  # the gate's one-sided level
POWER = 0.80
BOOTSTRAP = 10_000
LEDGER_ROWS = 20
CLAIM_CHARS = 300
URL = re.compile(r"https?://\S+")
# what git prints when it cannot sign a commit (gpg, or ssh-keygen for SSH signing)
SIGNING_ERROR = re.compile(r"(?i)gpg failed|error: gpg|gpg: |failed to sign|signing failed|ssh-keygen|signingkey")

Run = dict[str, dict[str, Any]]  # PR URL -> compact aacr row


class CommandFailed(ArbiterExit):
    """A failed external command, with its whole output for callers that report more than the message holds."""

    def __init__(self, message: str, output: str) -> None:
        super().__init__(2, message)
        self.output = output


def _run(cmd: list[str], cwd: Path = HOME) -> str:
    """Every external command (git, uv, gh) goes through here, so a test can replace it and never push."""
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode:
        message = f"arbiter: {' '.join(cmd[:4])}: {(p.stderr or p.stdout).strip()[-300:]}"
        raise CommandFailed(message, f"{p.stdout}{p.stderr}")
    return p.stdout


# --- scores ---------------------------------------------------------------------------------------------------


def _ok(row: dict[str, Any] | None) -> bool:
    return row is not None and row.get("status") == "ok"


def covered(row: dict[str, Any] | None) -> int:
    """References covered; an unavailable or failed review covers none."""
    return row["covered"] if row is not None and _ok(row) else 0


def fp(row: dict[str, Any] | None) -> int:
    """Findings that matched no new reference."""
    return row["findings"] - row["matched_new"] if row is not None and _ok(row) else 0


def _compact(row: dict[str, Any]) -> dict[str, Any]:
    return {k: row[k] for k in ("status", "covered", "refs", "findings", "matched_new", "unjudged") if k in row}


def sign_flip_p(d: list[float]) -> float:
    """Exact one-sided paired sign-flip test: the share of all 2^n sign assignments whose sum reaches the observed
    one. A zero difference keeps its weight (both of its signs count)."""
    obs = sum(d)
    hits = sum(
        sum(s * x for s, x in zip(signs, d, strict=True)) >= obs - 1e-9 for signs in product((1, -1), repeat=len(d))
    )
    return hits / 2 ** len(d)


def bootstrap_low(d: list[float], n: int = BOOTSTRAP, seed: int = 0) -> float:
    """The 2.5% bound of the case-level bootstrap of mean(d), seeded so it is reproducible."""
    rng = random.Random(seed)
    means = sorted(statistics.fmean(rng.choices(d, k=len(d))) for _ in range(n))
    return means[int(0.025 * n)]


def mde(per_case: list[list[float]], alpha: float = ALPHA) -> float | None:
    """Smallest per-case shift the paired gate detects at 80% power: the gate compares K-run means case by case, so
    between-case spread cancels and each difference has variance 2·within/K. A lower bound: it assumes an edit
    shifts every case alike. None when K < 2 (no within estimate) or n is too small for the sign-flip test to
    reach alpha at all (2^-n > alpha)."""
    n, k = len(per_case), len(per_case[0])
    if k < 2 or 2.0**-n > alpha:
        return None
    within = statistics.fmean(statistics.variance(c) for c in per_case)
    z = statistics.NormalDist().inv_cdf(1 - alpha) + statistics.NormalDist().inv_cdf(POWER)
    return round(z * math.sqrt(2 * within / (k * n)), 3)


def gate(base: list[Run], cand: list[Run], urls: list[str], fp_spread: float, alpha: float) -> dict[str, Any]:
    """Step 6: accept only on a paired sign-flip p <= alpha, no case regressed in >= 2 reps, and fp within noise."""
    bmean = {u: statistics.fmean(covered(r.get(u)) for r in base) for u in urls}
    d = [round(statistics.fmean(covered(r.get(u)) for r in cand) - bmean[u], 4) for u in urls]
    p = sign_flip_p(d)
    regressed = [u for u in urls if sum(covered(r.get(u)) < bmean[u] for r in cand) >= 2]
    base_fp = statistics.fmean(sum(fp(r.get(u)) for u in urls) for r in base)
    cand_fp = statistics.fmean(sum(fp(r.get(u)) for u in urls) for r in cand)
    fp_ok = cand_fp <= base_fp + fp_spread
    return {
        "p": p,
        "d": dict(zip(urls, d, strict=True)),
        "regressed": regressed,
        "base_fp": round(base_fp, 3),
        "cand_fp": round(cand_fp, 3),
        "accepted": p <= alpha and not regressed and fp_ok,
    }


def aa_summary(runs: list[Run], urls: list[str]) -> dict[str, Any]:
    """Per-run scores, per-case covered/fp and flips, spreads and the MDE of K runs on n cases."""
    per_run = []
    for r in runs:
        ok = [r[u] for u in urls if _ok(r.get(u))]
        precision = common.ratio(
            sum(x["matched_new"] for x in ok), sum(x["findings"] - x.get("unjudged", 0) for x in ok)
        )
        recall = common.ratio(sum(x["covered"] for x in ok), sum(x["refs"] for x in ok))
        per_run.append(
            {"precision": round(precision, 3), "recall": round(recall, 3), "f1": common.fbeta(precision, recall, 1)}
        )
    cases: dict[str, dict[str, Any]] = {}
    for u in urls:
        cov = [covered(r.get(u)) for r in runs]
        refs = max((r[u].get("refs", 0) for r in runs if u in r), default=0)
        cases[u] = {"covered": cov, "fp": [fp(r.get(u)) for r in runs], "refs": refs, "flip": len(set(cov)) > 1}
    flips = sum(c["flip"] for c in cases.values())

    def spread(key: str) -> tuple[float, float]:
        xs = [r[key] for r in per_run]
        return round(max(xs) - min(xs), 3), round(statistics.stdev(xs), 3) if len(xs) > 1 else 0.0

    (rs, rsd), (fs, fsd) = spread("recall"), spread("f1")
    fps = [sum(fp(r.get(u)) for u in urls) for r in runs]
    return {
        "runs": per_run,
        "cases": cases,
        "flip_rate": round(flips / len(urls), 3),
        "flips": flips,
        "spread": {"recall": rs, "f1": fs, "recall_sd": rsd, "f1_sd": fsd},
        "fp_spread": max(fps) - min(fps),
        "mde": mde([[x / max(c["refs"], 1) for x in c["covered"]] for c in cases.values()]),
        "n": len(urls),
        "k": len(runs),
        "rows": runs,
    }


# --- state and arms ---------------------------------------------------------------------------------------------


def _load(d: Path) -> dict[str, Any] | None:
    return json.loads(f.read_text()) if (f := d / "state.json").exists() else None


def _save(d: Path, state: dict[str, Any]) -> None:
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / "state.json.tmp"
    tmp.write_text(json.dumps(state, indent=2))
    tmp.replace(d / "state.json")


def _items(split: str) -> list[dict[str, Any]]:
    """The AACR items of a split, in split order."""
    if not (f := aacr.DATA / "positive_samples.json").exists():
        raise ArbiterExit(2, "arbiter: run `arbiter eval aacr fetch` first")
    by_url = {i["githubPrUrl"]: i for i in json.loads(f.read_text())}
    return [by_url[u] for u in splits.members(split, "aacr")]


@contextmanager
def _review_from(wt: Path | None) -> Generator[None]:
    """Reviews use the candidate worktree's briefs (ARBITER_REVIEW_FROM), or this checkout when wt is None."""
    old = os.environ.pop("ARBITER_REVIEW_FROM", None)
    if wt:
        os.environ["ARBITER_REVIEW_FROM"] = str(wt)
    try:
        yield
    finally:
        os.environ.pop("ARBITER_REVIEW_FROM", None)
        if old is not None:
            os.environ["ARBITER_REVIEW_FROM"] = old


def _arm(items: list[dict[str, Any]], effort: str, out: Path, run: Run, save: Callable[[], None]) -> Run:
    """One review per PR not yet in run; the state is saved after each so an interrupted arm resumes."""
    for item in items:
        if (url := item["githubPrUrl"]) in run:
            continue
        [row] = aacr.run_items([item], effort, out)
        run[url] = _compact(row)
        save()
    return run


def _newest_aa() -> dict[str, Any]:
    if not (files := sorted(SCORES.glob("aa-*.json"))):
        raise ArbiterExit(2, "arbiter: run arbiter evolve aa first")
    return json.loads(files[-1].read_text())


def _require_comparable(a: dict[str, Any], b: dict[str, Any]) -> None:
    if not common.comparable(a, b):
        va, vb = (x.get("provenance", {}).get("eval_version") for x in (a, b))
        raise ArbiterExit(2, f"arbiter: eval versions differ ({va} vs {vb}): scores are not comparable")


# --- aa -------------------------------------------------------------------------------------------------------


def aa(a: argparse.Namespace) -> int:
    stamp = a.resume or common.stamp()
    d = EVOLVE_DIR / f"aa-{stamp}"
    state = _load(d)
    if state is None:
        if a.resume:
            raise ArbiterExit(2, f"arbiter: no A/A state in {d}")
        state = {"runs": {}}
    items = _items("dev")
    urls = [i["githubPrUrl"] for i in items]
    common.apply_models(a)
    with _review_from(None):
        for k in range(a.runs):
            run = state["runs"].setdefault(str(k), {})
            _arm(items, a.effort, common.RESULTS / "aacr" / f"aa-{stamp}-{k}", run, lambda: _save(d, state))
    summary: dict[str, Any] = {"stamp": stamp, **aa_summary([state["runs"][str(k)] for k in range(a.runs)], urls)}
    summary["provenance"] = common.provenance("aacr")
    SCORES.mkdir(parents=True, exist_ok=True)
    (SCORES / f"aa-{stamp}.json").write_text(json.dumps(summary, indent=2))
    print(
        f"A/A: flip rate {summary['flips']}/{summary['n']}, recall spread ±{summary['spread']['recall']}, "
        f"MDE {summary['mde']} (n={summary['n']}, K={summary['k']}) · {SCORES / f'aa-{stamp}.json'}"
    )
    return 0


# --- null -----------------------------------------------------------------------------------------------------


def null_rate(aa_file: dict[str, Any], permutations: int, alpha: float, seed: int = 0) -> dict[str, Any]:
    """Per permutation and case, one stored A/A run plays the candidate and the others the baseline; the gate
    must accept at about rate alpha, since no arm differs."""
    runs, urls = aa_file["rows"], list(aa_file["cases"])
    k, rng, accepts = len(runs), random.Random(seed), 0
    for _ in range(permutations):
        pick = [rng.randrange(k) for _ in urls]
        cand = [{u: runs[pick[i]].get(u, {}) for i, u in enumerate(urls)}]
        base = [
            {u: runs[[j for j in range(k) if j != pick[i]][m]].get(u, {}) for i, u in enumerate(urls)}
            for m in range(k - 1)
        ]
        accepts += gate(base, cand, urls, aa_file["fp_spread"], alpha)["accepted"]
    rate = accepts / permutations
    bound = alpha + 2 * math.sqrt(alpha * (1 - alpha) / permutations)
    return {
        "permutations": permutations,
        "alpha": alpha,
        "accepts": accepts,
        "rate": rate,
        "bound": round(bound, 4),
        "consistent": rate <= bound,
    }


def null(a: argparse.Namespace) -> int:
    aa_file = _newest_aa()
    out = null_rate(aa_file, a.permutations, a.alpha) | {
        "aa": aa_file["stamp"],
        "provenance": aa_file.get("provenance"),
    }
    SCORES.mkdir(parents=True, exist_ok=True)
    path = SCORES / f"null-{common.stamp()}.json"
    path.write_text(json.dumps(out, indent=2))
    print(f"null: accept rate {out['rate']:.3f} ({out['accepts']}/{a.permutations}), bound {out['bound']} · {path}")
    return 0 if out["consistent"] else 1


# --- feedback and proposal ------------------------------------------------------------------------------------


def feedback(summary: dict[str, Any], members: list[str]) -> dict[str, Any]:
    """The proposer's only view of results: per finding its agents, axis, severity, claim and matched/unmatched;
    per case the count of missed must-items and their axes (a recall gap the proposer can aim at without seeing the
    bug). Case ids become case-1..N; expected text, files and lines never leave here."""
    rows = {r["case"]: r for r in summary["rows"]}
    out = []
    for n, m in enumerate(sorted(members), 1):
        case = seeded.CORPUS / m
        name, row = seeded.case_name(case), rows.get(seeded.case_name(case), {})
        expected = json.loads((case / "expected.json").read_text())
        rep = Path(summary["runs"]) / name / "report.json"
        main = (
            [f for f in json.loads(rep.read_text()).get("findings", []) if f.get("placement") == "main"]
            if rep.exists()
            else []
        )
        hits = [seeded._matches(f, expected) for f in main]
        findings = [
            {
                "agents": f.get("agents", []),
                "axis": f["axis"],
                "severity": f["severity"],
                "claim": f["claim"][:CLAIM_CHARS],
                "outcome": "matched" if h else "unmatched",
            }
            for f, h in zip(main, hits, strict=True)
        ]
        found = {i for h in hits for i in h}
        missed = [e for i, e in enumerate(expected) if e.get("must") and i not in found]
        out.append(
            {
                "case": f"case-{n}",
                "missed_must": row.get("must", 0) - row.get("must_hit", 0),
                "missed_axes": sorted({a for e in missed for a in e["axes"]}),
                "findings": findings,
            }
        )
    return {"cases": out}


def _feedback_run() -> tuple[str, dict[str, Any]] | None:
    """The newest seeded run covering the feedback split whose run directory still exists: (stamp, summary)."""
    names = {seeded.case_name(seeded.CORPUS / m) for m in splits.members("feedback", "seeded")}
    for f in sorted(common.RESULTS.glob("seeded-*.json"), reverse=True):
        s = json.loads(f.read_text())
        if names <= {r["case"] for r in s.get("rows", [])} and Path(s.get("runs", "")).exists():
            return f.stem.removeprefix("seeded-"), s
    return None


def _feedback(a: argparse.Namespace) -> dict[str, Any]:
    """Feedback from the newest seeded run covering the feedback split; else one run of it (not a benchmark)."""
    members = splits.members("feedback", "seeded")
    if run := _feedback_run():
        return feedback(run[1], members)
    cs = [seeded.CORPUS / m for m in members]
    seeded.build(cs)
    return feedback(seeded.run(cs, argparse.Namespace(**vars(a), parallel=2)), members)


def briefs() -> dict[str, str]:
    return {str(p.relative_to(HOME)): p.read_text() for g in ALLOWLIST for p in sorted(HOME.glob(g))}


def _ledger_rows(paths: list[str]) -> list[str]:
    from .ledger import load

    names = [*paths, *("/" + Path(p).name for p in paths)]
    hits = [r for r in load() if any(n in (r.get("where") or "") for n in names)]
    return [
        URL.sub("<url>", f"- {r['id']} [{r['status']}] {r['title']} (where: {r['where']})") for r in hits[-LEDGER_ROWS:]
    ]


PROPOSE = """You improve arbiter's code-review agent briefs. Below are the briefs you may edit, the ledger rows that
name them, and anonymised feedback: each reviewed case's findings (agents, axis, severity, claim, matched or
unmatched against the bug key) and how many key bugs it missed.

Rules:
- A case's missed_axes are the axes of key bugs no finding caught: a recall gap. Aim edits at gaps several cases
  share.
- Propose at most {k} edits. Each edits one brief from the list: op "replace" (find -> text), "add" (text inserted
  after find, or appended when find is empty) or "delete" (find removed). find must occur exactly once.
- "No change" is a valid answer: {{"candidates": []}}.
- Never name a case, file, repository or bug id. Edits must generalise; a brief may grow by at most 10%.
- A problem no brief can fix goes in "issues" as {{"title", "body"}}.

Answer with only JSON: {{"candidates": [{{"brief": "<path>", "op": "replace|add|delete", "find": "...", "text":
"...", "hypothesis": "..."}}], "issues": []}}"""


def proposer_prompt(fb: dict[str, Any], texts: dict[str, str], ledger: list[str], k: int) -> str:
    listing = "\n\n".join(f"## {p}\n\n{t}" for p, t in texts.items())
    return (
        f"{PROPOSE.format(k=k)}\n\n# Briefs\n\n{listing}\n\n# Ledger\n\n{chr(10).join(ledger) or '(none)'}\n\n"
        f"# Feedback\n\n{json.dumps(fb, indent=1)}"
    )


def propose(fb: dict[str, Any], k: int, cwd: Path) -> dict[str, Any]:
    texts = briefs()
    reply = harness.call(
        "evolve", proposer_prompt(fb, texts, _ledger_rows(list(texts)), k), tools=harness.Tools.NONE, cwd=cwd
    )
    got = extract_json(reply)
    if not isinstance(got, dict) or not isinstance(got.get("candidates"), list):
        raise ArbiterExit(5, f"arbiter: evolve proposer reply is not the JSON schema: {reply[:200]}")
    return {"candidates": got["candidates"][:k], "issues": got.get("issues") or []}


# --- pre-screen -----------------------------------------------------------------------------------------------


def allowed_brief(path: str) -> bool:
    return any(PurePosixPath(path).full_match(g) for g in ALLOWLIST)


def apply_edit(old: str, c: dict[str, Any]) -> str | None:
    """The brief after the edit, or None when find does not occur exactly once (or the op is unknown)."""
    find, text, op = c.get("find") or "", c.get("text") or "", c.get("op")
    if op == "add" and not find:
        return f"{old.rstrip(chr(10))}\n{text}\n"
    if not find or old.count(find) != 1 or op not in ("replace", "add", "delete"):
        return None
    new = {"replace": text, "add": f"{find}\n{text}", "delete": ""}[op]
    return old.replace(find, new)


def id_pattern(items: list[dict[str, Any]], seeded_members: list[str]) -> re.Pattern[str]:
    """What an edit must never name: split repos and PR numbers, seeded case slugs, files the split PRs changed,
    and any #N reference."""
    words: set[str] = set()
    for i in items:
        if m := common.PR_URL.match(i["githubPrUrl"]):
            words |= {m[2], m[3]}
        comments = aacr._comments(i)
        words |= {Path(c["path"]).name for c in comments if "." in Path(c.get("path", "")).name}
    for member in seeded_members:
        slug = member.rsplit("/", 1)[-1]
        words |= {slug, slug.split("-", 1)[-1]}
    alts = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    return re.compile(rf"#\d+|(?<![\w.-])(?:{alts})(?![\w-])", re.IGNORECASE)


def prescreen(c: dict[str, Any], texts: dict[str, str], ids: re.Pattern[str]) -> tuple[str | None, str | None]:
    """(reason it is dropped, None) or (None, the edited brief)."""
    brief = c.get("brief") or ""
    if not allowed_brief(brief) or brief not in texts:
        return "outside the allowlist", None
    old = texts[brief]
    if (new := apply_edit(old, c)) is None:
        return "bad find", None
    if " ".join(new.split()) == " ".join(old.split()):
        return "no-op", None
    if ids.search(f"{c.get('text', '')}\n{c.get('hypothesis', '')}"):
        return "names an id", None
    if len(new.encode()) > GROWTH * len(old.encode()):
        return "grows the brief", None
    return None, new


# --- cycle ----------------------------------------------------------------------------------------------------


def _cycles() -> list[dict[str, Any]]:
    return [json.loads(f.read_text()) for f in sorted(EVOLVE_DIR.glob("c*/state.json"))]


def _stop_rules() -> None:
    if not (prev := _cycles()):
        return
    last = prev[-1]
    accepted = any(c.get("gate", {}).get("accepted") for c in last.get("candidates", []))
    briefs_changed = _run(["git", "log", "--format=%H", f"{last['head']}..HEAD", "--", *ALLOWLIST]).strip()
    # a feedback run made after the last cycle began reflects code that cycle never saw
    new_feedback = (run := _feedback_run()) is not None and run[0] > last["cycle"].removeprefix("c")
    if not accepted and not briefs_changed and not new_feedback:
        raise ArbiterExit(2, "arbiter: previous cycle accepted nothing; change briefs or wait for new feedback")
    if len(prev) >= MAX_ON_ONE_BRIEF:
        sets = [{c["brief"] for c in s.get("candidates", []) if c.get("brief")} for s in prev[-MAX_ON_ONE_BRIEF:]]
        if same := set.intersection(*sets):
            raise ArbiterExit(2, f"arbiter: {MAX_ON_ONE_BRIEF} consecutive cycles on {', '.join(sorted(same))}; stop")


def _drop(c: dict[str, Any], reason: str) -> None:
    c["status"], c["reason"] = "dropped", reason


OPS = ("replace", "add", "delete")
FIELDS = ("brief", "op", "find", "text", "hypothesis")


def candidate(n: int, raw: object) -> dict[str, Any]:
    """A proposed edit with its fields checked: anything malformed (not an object, a field that is not a string,
    an unknown op, no brief or no hypothesis) is dropped here, before any worktree or branch exists."""
    c: dict[str, Any] = {"n": n, "status": "proposed", "runs": {}}
    if not isinstance(raw, dict):
        _drop(c, "malformed")
        return c
    fields = {k: raw.get(k, "" if k in ("find", "text") else None) for k in FIELDS}
    c |= {k: v for k, v in fields.items() if isinstance(v, str)}
    if len(c) - 3 < len(FIELDS) or c["op"] not in OPS or not c["brief"] or not c["hypothesis"].strip():
        _drop(c, "malformed")
    return c


def _sync(wt: Path) -> None:
    try:
        _run(["uv", "sync", "--frozen"], cwd=wt)
    except ArbiterExit as e:  # the lockfile moved on this branch
        print(f"arbiter: uv sync --frozen failed in {wt}: {e.message}; retrying without --frozen", file=sys.stderr)
        _run(["uv", "sync"], cwd=wt)


def _worktree(cycle: str, c: dict[str, Any], head: str) -> Path:
    """A synced checkout at the cycle's HEAD with the candidate's edit applied, for ARBITER_REVIEW_FROM. A
    checkout whose sync never finished is removed and rebuilt; a candidate never runs in an unsynced one."""
    wt = CACHE / cycle / str(c["n"])
    if not c.get("synced"):
        if wt.exists():  # left by an interrupted run
            _run(["git", "worktree", "remove", "--force", str(wt)])
        _run(["git", "worktree", "add", "--detach", str(wt), head])
        try:
            _sync(wt)
        except ArbiterExit:
            print(f"arbiter: candidate {c['n']}: uv sync failed; removed {wt} so a resume rebuilds it", file=sys.stderr)
            _run(["git", "worktree", "remove", "--force", str(wt)])
            raise
        c["synced"] = True
    (wt / c["brief"]).write_text(c["new"])
    return wt


def _summed(run: Run, urls: list[str], f: Callable[[dict[str, Any] | None], int]) -> int:
    return sum(f(run.get(u)) for u in urls)


def _open(a: argparse.Namespace) -> tuple[Path, dict[str, Any]]:
    """The cycle's directory and state: resumed, or new once the stop rules allow it."""
    if a.resume:
        d = EVOLVE_DIR / a.resume
        if (state := _load(d)) is None:
            raise ArbiterExit(2, f"arbiter: no cycle state in {d}")
        return d, state
    _stop_rules()
    name = f"c{common.stamp()}"
    head = _run(["git", "rev-parse", "HEAD"]).strip()
    return EVOLVE_DIR / name, {"cycle": name, "head": head, "control": a.control, "candidates": []}


@dataclass
class _Cycle:
    """One cycle's steps over its candidates; every step saves the state, so a resume skips what is done."""

    a: argparse.Namespace
    d: Path
    state: dict[str, Any]
    aa_file: dict[str, Any]
    dev: list[dict[str, Any]]
    heldout: list[dict[str, Any]]

    def __post_init__(self) -> None:
        self.name = self.state["cycle"]
        self.urls = [i["githubPrUrl"] for i in self.dev]
        self.base = self.aa_file["rows"]
        self.base_cov = statistics.fmean(_summed(r, self.urls, covered) for r in self.base)
        self.base_fp = statistics.fmean(_summed(r, self.urls, fp) for r in self.base)

    def save(self) -> None:
        _save(self.d, self.state)

    def propose(self) -> None:
        if "proposal" in self.state:
            return
        self.state["proposal"] = propose(_feedback(self.a), self.a.candidates, self.d)
        self.state["probed"] = len(self.state["proposal"]["candidates"])
        self.state["candidates"] = [candidate(n, c) for n, c in enumerate(self.state["proposal"]["candidates"], 1)]
        self.save()

    def prescreen(self, c: dict[str, Any], ids: re.Pattern[str]) -> None:
        reason, new = prescreen(c, briefs(), ids)
        if reason:
            _drop(c, reason)
            c["hypothesis"] = ids.sub("<id>", c["hypothesis"])
        else:
            c["new"], c["status"] = new, "screen"
        self.save()

    def _arm(self, c: dict[str, Any], k: str, wt: Path) -> Run:
        with _review_from(wt):
            out = common.RESULTS / "aacr" / f"{self.name}-{c['n']}-{k}"
            return _arm(self.dev, self.a.effort, out, c["runs"].setdefault(k, {}), self.save)

    def screen(self, c: dict[str, Any], wt: Path) -> None:
        run = self._arm(c, "0", wt)
        if _summed(run, self.urls, covered) <= self.base_cov and _summed(run, self.urls, fp) >= self.base_fp:
            _drop(c, "screen")
        else:
            c["status"] = "gate"
        self.save()

    def gate(self, c: dict[str, Any], wt: Path, probed: int) -> None:
        runs = [c["runs"]["0"], self._arm(c, "1", wt), self._arm(c, "2", wt)]
        c["gate"] = gate(self.base, runs, self.urls, self.aa_file["fp_spread"], self.a.alpha) | {"probed": probed}
        if c["gate"]["accepted"]:
            c["status"] = "accepted"
        else:
            _drop(c, "gate")
        self.save()

    def advance(self, c: dict[str, Any], ids: re.Pattern[str], probed: int) -> None:
        if c["status"] == "proposed":
            self.prescreen(c, ids)
        if c["status"] not in ("screen", "gate", "accepted"):
            return
        wt = _worktree(self.name, c, self.state["head"])
        self.save()
        if c["status"] == "screen":
            self.screen(c, wt)
        if c["status"] == "gate":
            self.gate(c, wt, probed)
        if c["status"] == "accepted":
            _confirm(self.a, self.state, c, heldout=self.heldout, wt=wt, aa_file=self.aa_file, save=self.save)


def cycle(a: argparse.Namespace) -> int:
    d, state = _open(a)
    aa_file = _newest_aa()
    _require_comparable(aa_file, {"provenance": common.provenance("aacr")})
    state.setdefault("baseline", aa_file["stamp"])
    state.setdefault("heldout_scorings", [])
    _save(d, state)
    common.apply_models(a)
    dev = _items("dev")
    if state.get("control") == "best-of-n":
        return _best_of_n(a, state, d, dev=dev, aa_file=aa_file)
    cy = _Cycle(a, d, state, aa_file, dev, _items("heldout"))
    cy.propose()
    probed = sum(s.get("probed", 0) for s in _cycles() if s["cycle"] != cy.name) + state["probed"]
    ids = id_pattern(dev + cy.heldout, splits.members("feedback", "seeded"))
    for c in state["candidates"]:
        cy.advance(c, ids, probed)
    _publish(state, aa_file, cy.save)
    for c in state["candidates"]:
        print(f"candidate {c['n']} {c.get('brief')}: {c['status']}{f' ({c["reason"]})' if c.get('reason') else ''}")
    return 0


def _confirm(
    a: argparse.Namespace,
    state: dict[str, Any],
    c: dict[str, Any],
    *,
    heldout: list[dict[str, Any]],
    wt: Path,
    aa_file: dict[str, Any],
    save: Callable[[], None],
) -> None:
    """Held-out, scored at most once per candidate: a paired case bootstrap of the covered differences against
    HEAD; confirmed when its 2.5% bound stays above minus the A/A recall spread in references per case."""
    name, hurls = state["cycle"], [i["githubPrUrl"] for i in heldout]
    with _review_from(None):
        _arm(
            heldout,
            a.effort,
            common.RESULTS / "aacr" / f"{name}-heldout-base",
            state.setdefault("heldout_base", {}),
            save,
        )
    if "heldout" not in c:
        c["heldout"] = {}
        state["heldout_scorings"].append(
            {"candidate": c["n"], "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        )
        save()
    with _review_from(wt):
        _arm(heldout, a.effort, common.RESULTS / "aacr" / f"{name}-heldout-{c['n']}", c["heldout"], save)
    hb = state["heldout_base"]
    d = [covered(c["heldout"].get(u)) - covered(hb.get(u)) for u in hurls]
    refs = statistics.fmean(hb[u].get("refs", 0) for u in hurls)
    low, floor = bootstrap_low([float(x) for x in d]), -aa_file["spread"]["recall"] * refs
    c["confirm"] = {"d": dict(zip(hurls, d, strict=True)), "low": round(low, 3), "floor": round(floor, 3)}
    if low > floor:
        c["status"] = "confirmed"
    else:
        _drop(c, "held-out")
    save()


def _best_of_n(
    a: argparse.Namespace,
    state: dict[str, Any],
    d: Path,
    *,
    dev: list[dict[str, Any]],
    aa_file: dict[str, Any],
) -> int:
    """Matched-budget control: the unmodified briefs rerun as often as the candidates would run (screen plus two
    gate reps each); the best run by covered goes through the same gate."""
    urls = [i["githubPrUrl"] for i in dev]
    runs = state.setdefault("control_runs", {})
    with _review_from(None):
        for k in range(a.candidates * 3):
            _arm(
                dev,
                a.effort,
                common.RESULTS / "aacr" / f"{state['cycle']}-control-{k}",
                runs.setdefault(str(k), {}),
                lambda: _save(d, state),
            )
    best = max(runs.values(), key=lambda r: _summed(r, urls, covered))
    state["control_gate"] = gate(aa_file["rows"], [best], urls, aa_file["fp_spread"], a.alpha)
    _save(d, state)
    g = state["control_gate"]
    print(f"best-of-{len(runs)} control: p {g['p']:.4f}, accepted {g['accepted']}")
    return 0


# --- outputs --------------------------------------------------------------------------------------------------


def _next_ids(state: dict[str, Any]) -> Iterator[str]:
    if "next_id" not in state:
        rows = _run(["git", "show", "origin/master:docs/decisions.jsonl"])
        state["next_id"] = 1 + max((int(m) for m in re.findall(r'"id": "E-(\d+)"', rows)), default=0)
    while True:
        yield f"E-{state['next_id']:02d}"
        state["next_id"] += 1


def _row(rid: str, title: str, status: str, *, note: str, evidence: str, where: str) -> dict[str, str]:
    date = time.strftime("%Y-%m-%d", time.gmtime())
    return {
        "id": rid,
        "area": "eval",
        "date": date,
        "title": title,
        "status": status,
        "status_note": note,
        "evidence": evidence,
        "where": where,
        "next": "",
    }


def _changelog(text: str, line: str) -> str:
    """The line goes under `### Changed` of `## [Unreleased]`, which is added if missing."""
    head = "## [Unreleased]"
    start = text.index(head)
    end = text.find("\n## [", start + len(head))
    end = len(text) if end < 0 else end
    section = text[start:end]
    if (i := section.find("### Changed\n\n")) >= 0:
        at = start + i + len("### Changed\n\n")
        return f"{text[:at]}{line}\n{text[at:]}"
    return f"{text[:end].rstrip()}\n\n### Changed\n\n{line}\n\n{text[end:].lstrip()}"


def worktree(repo: Path, wt: Path, branch: str, *, fresh: bool = False) -> Path:
    """A worktree of `repo` on a new `branch` off origin/master, kept when it exists; `fresh` rebuilds it and
    resets the branch, so a retried run never builds on what an interrupted one left."""
    if wt.resolve().is_relative_to(repo.resolve()):
        raise AssertionError(f"worktree {wt} inside the checkout {repo}")
    if fresh and wt.exists():
        _run(["git", "worktree", "remove", "--force", str(wt)], cwd=repo)
    if not wt.exists():
        _run(["git", "fetch", "origin", "master"], cwd=repo)
        _run(["git", "worktree", "add", "-B" if fresh else "-b", branch, str(wt), "origin/master"], cwd=repo)
    return wt


def signed_commit(wt: Path, subject: str, paths: list[str] | None = None) -> bool:
    """Commit every change (or only `paths`) with the user's signing key; False when there was nothing to commit.
    A commit that git cannot sign, or that does not verify as good, raises exit 3 and leaves no unsigned commit;
    any other commit failure (a hook rejecting the change) is re-raised as it is."""
    if not _run(["git", "status", "--porcelain"], cwd=wt).strip():
        return False
    _run(["git", "add", "--", *paths] if paths else ["git", "add", "-A"], cwd=wt)
    try:
        _run(["git", "commit", "-S", "-q", "-m", subject], cwd=wt)
    except ArbiterExit as e:
        if SIGNING_ERROR.search(e.output if isinstance(e, CommandFailed) else e.message):
            raise ArbiterExit(3, f"arbiter: signing failed in {wt}: {e.message}") from None
        raise
    if (got := _run(["git", "log", "-1", "--format=%G?"], cwd=wt).strip()) != "G":
        _run(["git", "reset", "-q", "--soft", "HEAD~1"], cwd=wt)
        raise ArbiterExit(3, f"arbiter: signing failed in {wt}: signature status {got or 'none'}, not G")
    return True


def push_pr(
    wt: Path, branch: str, *, title: str, body: str, repo: str | None = None, state: str = "all", lease: bool = False
) -> str:
    """Push the branch and open its PR, or return the branch's PR in `state` (all: any PR ever opened for it);
    `repo` is OWNER/NAME. `lease` replaces the remote branch (one whose PR is closed, for a branch rebuilt from
    scratch) only if it is still where a fetch just saw it, so a push someone made since is never overwritten."""
    on = ["-R", repo] if repo else []
    push = ["git", "push", "-u", "origin", branch]
    if lease:
        with suppress(ArbiterExit):  # no such remote branch yet: the lease then requires that it still not exist
            _run(["git", "fetch", "origin", f"+refs/heads/{branch}:refs/remotes/origin/{branch}"], cwd=wt)
        push[2:2] = [f"--force-with-lease={branch}"]
    _run(push, cwd=wt)
    pr_list = ["gh", "pr", "list", *on, "--head", branch, "--state", state, "--json", "url"]
    if url := _run([*pr_list, "--jq", ".[0].url // empty"], cwd=wt).strip():
        return url
    pr_create = ["gh", "pr", "create", *on, "--base", "master", "--head", branch, "--title", title, "--body", body]
    return _run(pr_create, cwd=wt).strip()


def _branch(state: dict[str, Any], branch: str) -> Path:
    wt = worktree(HOME, CACHE / state["cycle"] / branch.replace("/", "-"), branch)
    # the cycle's evidence travels with the branch, without the text of any failed edit or the publishing
    # bookkeeping (so a resumed publish writes the same file and has nothing new to commit)
    public = json.loads(json.dumps(state))
    for k in ("proposal", "published", "next_id"):
        public.pop(k, None)
    for c in public["candidates"]:
        if c["status"] == "dropped":
            for k in ("find", "text", "new"):
                c.pop(k, None)
    _save(wt / "eval" / "evolve" / state["cycle"], public)
    return wt


def _ship(wt: Path, branch: str, rows: list[dict[str, str]], *, subject: str, title: str, body: str) -> str:
    """Ledger rows, render, signed commit, push and PR; each step is skipped when a resumed publish finds it done
    (row id already in the ledger, nothing to commit, a PR already open for the branch)."""
    ledger = wt / "docs" / "decisions.jsonl"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    lines = ledger.read_text().splitlines() if ledger.exists() else []
    have = {json.loads(x)["id"] for x in lines if x.strip()}
    with ledger.open("a") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows if r["id"] not in have)
    _run(["uv", "run", "arbiter", "ledger", "render"], cwd=wt)
    signed_commit(wt, subject)
    return push_pr(wt, branch, title=title, body=body)


def _stamps(c: dict[str, Any], cycle: str) -> str:
    return ", ".join(f"{cycle}-{c['n']}-{k}" for k in sorted(c.get("runs", {})))


def _ledger_id(obj: dict[str, Any], ids: Iterator[str]) -> str:
    """A ledger id fixed on first use and kept in the state, so a resumed publish writes the same rows."""
    if "ledger_id" not in obj:
        obj["ledger_id"] = next(ids)
    return obj["ledger_id"]


def _publish_edit(state: dict[str, Any], c: dict[str, Any], aa_file: dict[str, Any], ids: Iterator[str]) -> None:
    """The PR for one confirmed edit; an edit that no longer applies on origin/master is dropped and reported."""
    name, brief = state["cycle"], c["brief"]
    _run(["git", "fetch", "origin", "master"])
    if (new := apply_edit(_run(["git", "show", f"origin/master:{brief}"]), c)) is None:
        print(
            f"arbiter: candidate {c['n']} ({brief}): the confirmed edit no longer applies on origin/master; "
            "recorded as dropped (apply failed)",
            file=sys.stderr,
        )
        _drop(c, "apply failed")
        return
    rid = _ledger_id(c, ids)
    branch = f"evolve/{name}-{Path(brief).stem}"
    wt = _branch(state, branch)
    (wt / brief).write_text(new)
    (wt / "eval" / "scores").mkdir(parents=True, exist_ok=True)
    (wt / "eval" / "scores" / f"aa-{aa_file['stamp']}.json").write_text(json.dumps(aa_file, indent=2))
    g = c["gate"]
    evidence = f"sign-flip p={g['p']:.4f} after {g['probed']} probed; d={json.dumps(g['d'])}; runs {_stamps(c, name)}"
    row = _row(rid, c["hypothesis"], "adopted", note=f"evolve cycle {name}", evidence=evidence, where=f"`{brief}`")
    cl, line = wt / "CHANGELOG.md", f"- **{brief}** ({rid}): {c['hypothesis']}"
    if cl.exists() and line not in (text := cl.read_text()):
        cl.write_text(_changelog(text, line))
    table = "\n".join(
        f"| {u.split('github.com/')[-1]} | {[covered(r.get(u)) for r in aa_file['rows']]} | "
        f"{[covered(c['runs'][k].get(u)) for k in ('0', '1', '2')]} | {g['d'][u]} |"
        for u in g["d"]
    )
    body = (
        f"{c['hypothesis']}\n\n"
        f"Gate: one-sided sign-flip p = {g['p']:.4f} ({g['probed']} candidates probed so far); "
        f"held-out bootstrap 2.5% bound {c['confirm']['low']} > {c['confirm']['floor']}.\n\n"
        f"| case | base covered (3 reps) | cand covered (3 reps) | d |\n|---|---|---|---|\n{table}\n\nLedger {rid}."
    )
    subject, title = f"feat(evolve): {c['hypothesis'][:60]}", f"evolve: {c['hypothesis'][:70]}"
    state["published"][str(c["n"])] = _ship(wt, branch, [row], subject=subject, title=title, body=body)


def _publish(state: dict[str, Any], aa_file: dict[str, Any], save: Callable[[], None]) -> None:
    """One PR per confirmed edit; one ledger PR for the dropped candidates and proposed issues. Never merges."""
    name, done = state["cycle"], state.setdefault("published", {})
    ids = _next_ids(state)
    for c in state["candidates"]:
        if c["status"] == "confirmed" and str(c["n"]) not in done:
            _publish_edit(state, c, aa_file, ids)
            save()
    if "ledger" in done:
        return
    rows = [
        _row(
            _ledger_id(c, ids),
            c.get("hypothesis") or "(no hypothesis)",
            "dropped",
            note=c["reason"],
            evidence=f"target {c.get('brief')}; reason {c['reason']}; runs {_stamps(c, name) or 'none'}",
            where=f"`{c.get('brief')}`",
        )
        for c in state["candidates"]
        if c["status"] == "dropped"
    ]
    issues = done.setdefault("issues", {})  # a created issue is never created again on resume
    for k, issue in enumerate(state.get("proposal", {}).get("issues", [])):
        rec = issues.setdefault(str(k), {})
        if "url" not in rec:
            rec["url"] = _run(["gh", "issue", "create", "--title", issue["title"], "--body", issue["body"]]).strip()
            save()
        evidence = f"evolve cycle {name}: {rec['url']}"
        rows.append(_row(_ledger_id(rec, ids), issue["title"], "proposed", note="", evidence=evidence, where="issue"))
    save()
    if rows:
        branch = f"evolve/{name}-ledger"
        wt = _branch(state, branch)
        listing = "\n".join(f"- {r['id']} {r['status']}: {r['title']} ({r['status_note']})" for r in rows)
        subject, title = f"docs(ledger): evolve cycle {name} outcomes", f"evolve: cycle {name} ledger"
        body = f"Ledger rows from evolve cycle {name}:\n\n{listing}"
        done["ledger"] = _ship(wt, branch, rows, subject=subject, title=title, body=body)
    else:
        done["ledger"] = "nothing to record"
    save()


# --- guard and status -----------------------------------------------------------------------------------------


def outside(paths: list[str]) -> list[str]:
    return [p for p in paths if not any(PurePosixPath(p).full_match(g) for g in (*ALLOWLIST, *LOOP_OUTPUTS))]


def guard(base: str, repo: Path) -> int:
    # NUL-separated: a path with whitespace must stay one path, or its pieces could each pass the allowlist
    changed = [p for p in _run(["git", "diff", "--name-only", "-z", f"{base}...HEAD"], cwd=repo).split("\0") if p]
    if bad := outside(changed):
        print("evolve guard: paths outside the brief allowlist:")
        print("\n".join(f"  {p}" for p in bad))
        return 1
    print(f"evolve guard: {len(changed)} changed paths, all allowlisted")
    return 0


def status() -> int:
    for f in sorted(SCORES.glob("aa-*.json")):
        s = json.loads(f.read_text())
        print(f"{f.name}: flip rate {s['flips']}/{s['n']}, recall spread ±{s['spread']['recall']}, MDE {s['mde']}")
    for s in _cycles():
        print(f"{s['cycle']}: baseline aa-{s.get('baseline')}, {len(s.get('candidates', []))} candidates")
        for c in s.get("candidates", []):
            print(f"  {c['n']} {c.get('brief')}: {c['status']}{' (' + c['reason'] + ')' if c.get('reason') else ''}")
    return 0


def _model_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--effort", default="standard", choices=("quick", "standard", "deep"))
    p.add_argument("--harness", help="omp (default), claude, fake or replay")


def _usd(text: str) -> float:
    """A finite, positive dollar amount."""
    try:
        v = float(text)
    except ValueError:
        v = math.nan
    if not (math.isfinite(v) and v > 0):
        raise argparse.ArgumentTypeError(f"needs a positive dollar amount, got {text!r}")
    return v


def _mine_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--project", default=".", help="project whose omp sessions are mined (default: cwd)")
    p.add_argument("--since", default="30d", help="window in days, e.g. 30d")
    p.add_argument("--min-sessions", type=int, default=3)
    p.add_argument("--min-calls", type=int, default=10)
    p.add_argument("--max-clusters", type=int, default=15, help="clusters the models read and decide")
    p.add_argument("--no-llm", action="store_true", help="mechanical mining only; every cluster undecided")
    p.add_argument("--compare", metavar="RUN_DIR", help="rate per 1k calls against an earlier run")
    p.add_argument("--harness", help="omp (default), claude, fake or replay")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        prog="arbiter evolve", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="action", required=True)
    p = sub.add_parser("aa", help="A/A noise: K runs of the unmodified briefs on the dev split")
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--resume", metavar="STAMP", help="continue eval/evolve/aa-STAMP")
    _model_args(p)
    p = sub.add_parser("cycle", help="propose, screen, gate and confirm brief edits")
    p.add_argument("--resume", metavar="CYCLE", help="continue eval/evolve/CYCLE")
    p.add_argument("--candidates", type=int, default=2)
    p.add_argument("--alpha", type=float, default=ALPHA)
    p.add_argument("--control", choices=("best-of-n",), help="matched-budget control instead of proposing")
    _model_args(p)
    p = sub.add_parser("null", help="gate false-accept rate on the stored A/A runs (no model calls)")
    p.add_argument("--permutations", type=int, default=200)
    p.add_argument("--alpha", type=float, default=ALPHA)
    p = sub.add_parser("guard", help="exit 1 when the branch touches a path outside the allowlist")
    p.add_argument("--base", required=True, help="git ref the branch is compared against (REF...HEAD)")
    p.add_argument("--repo", type=Path, default=Path())
    sub.add_parser("status", help="A/A files and every cycle's candidates")
    p = sub.add_parser("mine", help="recurring agent shell failures from omp sessions: findings, report, recipes")
    _mine_args(p)
    p.add_argument("--publish", action="store_true", help="open one GitHub issue per decided cluster")
    from .tick import CONFIG_TEMPLATE

    p = sub.add_parser(
        "tick",
        help="mine, then one reviewed, signed fix PR (or issue) per decided finding, within --max-usd",
        epilog=f"<project>/.arbiter/tick.toml:\n{CONFIG_TEMPLATE}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    _mine_args(p)
    p.add_argument("--max-usd", type=_usd, default=10.0, help="cap on the reserved cost of all capped calls")
    p.add_argument("--root", action="append", default=[], metavar="PATH", help="a root to fix in (repeatable)")
    p.add_argument("--check", action="append", default=[], metavar="ROOT=CMD", help="a root's check command")
    a = ap.parse_args(argv)
    match a.action:
        case "aa":
            return aa(a)
        case "cycle":
            return cycle(a)
        case "null":
            return null(a)
        case "guard":
            return guard(a.base, a.repo)
        case "mine":
            from .mine import run as mine_run

            return mine_run(a)
        case "tick":
            from .tick import run as tick_run

            return tick_run(a)
        case _:
            return status()
