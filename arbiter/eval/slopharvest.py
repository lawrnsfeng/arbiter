"""What deslop (ledger MA-10) and unslop (ledger T-76) would report on real PRs: `harvest` runs the pinned tools on
the base and head of each AACR-Bench Python/TypeScript/JavaScript PR, with no LLM; `label` asks the judge whether each
finding is a real problem and writes a seeded sample for human spot-checking."""

import argparse
import json
import math
import random
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, cast

from .. import HOME, ArbiterExit, agents, diff, harness, slop, tools, units
from ..model import DiffFile
from . import aacr
from .common import NON_WORD, PR_URL, RESULTS, apply_models, models, provenance, stamp, write_summary

LANGS = ("Python", "TypeScript", "JavaScript")
DESLOP_EXT = {"python": (".py",), "typescript": slop.TS_EXT}
DIR = RESULTS / "slop"
STATE = DIR / "harvest-state.json"
WT = DIR / "wt"
RETRY = frozenset({"unavailable", "error"})  # a rerun scans these PRs again
CONTEXT_LINES = 20
DIFF_CAP = 300  # lines of the anchor file's diff kept for the judge
_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _repo_lock(url: str) -> threading.Lock:
    """One lock per cached repo: _prepare checks out its head and `git worktree` edits its admin files."""
    key = "/".join(m.groups()[:2]) if (m := PR_URL.match(url)) else url
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(key, threading.Lock())


def _key(url: str) -> str:
    return NON_WORD.sub("-", url.split("github.com/")[1])


def _drop(repo: Path, paths: tuple[Path, ...]) -> None:
    for p in paths:
        diff.git(repo, "worktree", "remove", "--force", str(p), check=False)
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        else:
            p.unlink(missing_ok=True)
    diff.git(repo, "worktree", "prune", check=False)


def _changes(repo: Path, base: str, head: str) -> list[DiffFile]:
    """The PR's files as partial DiffFiles (path, old_path, hunks), enough for slop.wiring_anchor."""
    fields = diff.git(repo, "diff", "--no-ext-diff", "--name-status", "-z", "-M", base, head).split("\0")
    hunks = diff._parse_hunks(diff.git(repo, "diff", "--no-ext-diff", "--no-color", "-U0", "-M", base, head))
    out: list[dict[str, Any]] = []
    i = 0
    while i + 1 < len(fields):
        if fields[i][:1] in "RC":
            old, new, i = fields[i + 1], fields[i + 2], i + 3
        else:
            old, new, i = None, fields[i + 1], i + 2
        out.append({"path": new, "old_path": old, "hunks": hunks.get(new) or hunks.get(old or "") or []})
    return cast(list[DiffFile], out)


def new_detector(
    head: list[dict[str, Any]], base: list[dict[str, Any]], renamed: dict[str, str]
) -> list[dict[str, Any]]:
    """unslop-anything findings at head whose (file, rule, message) the base lacks; a base file the PR renamed is
    keyed by its head path."""
    seen = {(renamed.get(f["file"], f["file"]), f["rule"], f["message"]) for f in base}
    return [f for f in head if (f["file"], f["rule"], f["message"]) not in seen]


def deslop_roots(changed: set[str], tree: set[str]) -> list[tuple[str, str]]:
    """(deslop lang, project root) of each changed file, rooted at its nearest marker like the review's tools."""
    return sorted(
        {
            (lang, units.project_root(p, tree, (tools.MARKER[lg],)))
            for lg, lang in slop.DESLOP_LANG.items()
            for p in changed
            if p.endswith(DESLOP_EXT[lang])
        }
    )


def _deslop(
    wb: Path, wh: Path, lang: str, root: str, *, changed: set[str], ran: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[str]]:
    head, base = slop._deslop(wh / root, lang), slop._deslop(wb / root, lang)
    if isinstance(head, str) or isinstance(base, str):
        return [], [f"{x} (root {root or '.'})" for x in (head, base) if isinstance(x, str)]
    ran[f"deslop-{lang}:{root or '.'}"] = {"head": len(head), "base": len(base)}
    return [
        {
            "detector": "deslop",
            "rule": d["lint"],
            "file": path,
            "line": line,
            "message": d["message"],
            "key": d["key"],
            "notes": d.get("notes", []),
            "lang": lang,
        }
        for d, path, line in slop.new_findings(head, base, changed, root)
    ], []


def _wiring(
    wb: Path, wh: Path, ui: list[DiffFile], files: list[DiffFile], *, store: Path, ran: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[str]]:
    base_files = sorted({b for f in ui if (wb / (b := f["old_path"] or f["path"])).is_file()})
    head_files = sorted({f["path"] for f in ui if (wh / f["path"]).is_file()})
    if not base_files:
        return [], []
    missing, why, _ = slop.wiring_check(tools.BIN / "unslop-wiring", store, (wb, base_files), (wh, head_files))
    if why:
        return [], [f"unslop wiring: {why}"]
    ran["unslop-wiring"] = {"base_files": len(base_files), "head_files": len(head_files), "missing": len(missing)}
    out = []
    for m in missing:
        if m["kind"] == "file" or (at := slop.wiring_anchor(files, m["was"][0], "")) is None:
            continue
        out.append(
            {
                "detector": "unslop-wiring",
                "rule": m["kind"],
                "file": at[0],
                "line": at[1],
                "message": f"the PR removes {m['kind']} `{m['value']}` (was {', '.join(m['was'])}); "
                f"{m['before']} on base, {m['after']} on HEAD",
                "value": m["value"],
                "was": m["was"],
            }
        )
    return out, []


def _detector(wb: Path, wh: Path, ui: list[DiffFile], ran: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    if not (head_files := [f["path"] for f in ui if (wh / f["path"]).is_file()]):
        return [], []
    old = [(o, f["path"]) for f in ui if (wb / (o := f["old_path"] or f["path"])).is_file()]
    head = slop._unslop(wh, head_files)
    base = slop._unslop(wb, [o for o, _ in old]) if old else []
    if isinstance(head, str) or isinstance(base, str):
        return [], [x for x in (head, base) if isinstance(x, str)]
    ran["unslop"] = {"head": len(head), "base": len(base)}
    keys = ("rule", "severity", "line", "message", "fix")
    return [
        {"detector": "unslop", "file": f["file"], **{k: f.get(k) for k in keys}}
        for f in new_detector(head, base, dict(old))
    ], []


def _context(repo: Path, base: str, head: str, *, wh: Path, f: dict[str, Any], old: str | None) -> dict[str, str]:
    """The anchor file's diff in the PR and the head lines around the anchor, for the judge and the spot-check."""
    patch = diff.git(
        repo, "diff", "--no-ext-diff", "--no-color", "-M", base, head, "--", f["file"], *filter(None, [old])
    )
    try:
        lines = (wh / f["file"]).read_text(errors="replace").splitlines()
    except OSError:
        lines = []
    lo = max(f["line"] - CONTEXT_LINES, 1)
    window = "\n".join(f"{n:>6}  {lines[n - 1]}" for n in range(lo, min(f["line"] + CONTEXT_LINES, len(lines)) + 1))
    return {"diff": "\n".join(patch.splitlines()[:DIFF_CAP]), "head": window}


def _scan(repo: Path, base: str, head: str, *, wb: Path, wh: Path, store: Path) -> dict[str, Any]:
    files = _changes(repo, base, head)
    changed = {f["path"] for f in files}
    tree = set(diff.git(repo, "ls-tree", "-r", "--name-only", head).splitlines())
    found: list[dict[str, Any]] = []
    notes: list[str] = []
    ran: dict[str, Any] = {}  # per detector that ran: its diagnostics on head and base, before keying
    for lang, root in deslop_roots(changed, tree):
        got, why = _deslop(wb, wh, lang, root, changed=changed, ran=ran)
        found, notes = found + got, notes + why
    if ui := [f for f in files if f["path"].endswith(slop.TS_EXT) and not tools.TS_TEST_FILE.search(f["path"])]:
        for got, why in (_wiring(wb, wh, ui, files, store=store, ran=ran), _detector(wb, wh, ui, ran)):
            found, notes = found + got, notes + why
    old = {f["path"]: f["old_path"] for f in files}
    for f in found:
        f["context"] = _context(repo, base, head, wh=wh, f=f, old=old.get(f["file"]))
    status = "partial" if notes else "ok"
    return {"status": status, "changed": len(files), "ran": ran, "findings": found, "notes": notes}


def harvest_pr(item: dict[str, Any]) -> dict[str, Any]:
    """One PR: base and head worktrees (removed again, also after a killed run), the three detectors, a row."""
    url, t0 = item["githubPrUrl"], time.monotonic()
    key, lock = _key(url), _repo_lock(url)
    paths = (WT / f"{key}-base", WT / f"{key}-head", WT / f"{key}-wiring.json")
    row: dict[str, Any] = {"url": url, "lang": item["project_main_language"]}
    repo = None
    try:
        with lock:
            if not (prep := aacr._prepare(item)):
                return row | {"status": "unavailable", "findings": [], "notes": ["prepare failed"]}
            repo, base = prep
            _drop(repo, paths)
            WT.mkdir(parents=True, exist_ok=True)
            for p, rev in zip(paths[:2], (base, item["target_commit"]), strict=True):
                diff.git(repo, "worktree", "add", "--detach", "-f", str(p), rev)
        row |= _scan(repo, base, item["target_commit"], wb=paths[0], wh=paths[1], store=paths[2])
    except (ArbiterExit, OSError) as e:
        row |= {"status": "error", "findings": [], "notes": [str(e)[:300]]}
    finally:
        if repo is not None:
            with lock:
                _drop(repo, paths)
        row["wall_s"] = round(time.monotonic() - t0)
    return row


def _load_state(fresh: bool) -> dict[str, Any]:
    return json.loads(STATE.read_text()) if STATE.exists() and not fresh else {"rows": {}}


def _save_state(state: dict[str, Any]) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2))
    tmp.replace(STATE)


def todo(items: list[dict[str, Any]], state: dict[str, Any]) -> list[dict[str, Any]]:
    """The PRs a rerun still has to scan: never scanned, or the last try could not prepare or crashed."""
    rows = state["rows"]
    return [i for i in items if (r := rows.get(i["githubPrUrl"])) is None or r["status"] in RETRY]


def totals(rows: list[dict[str, Any]]) -> dict[str, Any]:
    found = [f for r in rows for f in r["findings"]]
    by_rule: dict[str, int] = {}
    by_detector: dict[str, int] = {}
    for f in found:
        by_detector[f["detector"]] = by_detector.get(f["detector"], 0) + 1
        by_rule[f"{f['detector']}/{f['rule']}"] = by_rule.get(f"{f['detector']}/{f['rule']}", 0) + 1
    return {
        "prs": len(rows),
        "scanned": sum(r["status"] in ("ok", "partial") for r in rows),
        "with_findings": sum(bool(r["findings"]) for r in rows),
        "findings": len(found),
        "by_detector": dict(sorted(by_detector.items())),
        "by_rule": dict(sorted(by_rule.items())),
        "by_status": {s: sum(r["status"] == s for r in rows) for s in sorted({r["status"] for r in rows})},
    }


def _items(prs: list[str] | None) -> list[dict[str, Any]]:
    if not (f := aacr.DATA / "positive_samples.json").exists():
        raise ArbiterExit(2, "arbiter: run `arbiter eval aacr fetch` first")
    items = [i for i in json.loads(f.read_text()) if i["project_main_language"] in LANGS]
    return [i for i in items if any(i["githubPrUrl"].endswith(s) for s in prs)] if prs else items


def harvest(a: argparse.Namespace) -> int:
    items = _items(a.pr)
    versions = tools.prefetch(lambda m: print(m, file=sys.stderr), only=frozenset({"deslop-please", "unslop-anything"}))
    state = _load_state(a.fresh)
    save = threading.Lock()
    with ThreadPoolExecutor(max_workers=max(a.parallel, 1)) as ex:
        for fut in as_completed(ex.submit(harvest_pr, i) for i in todo(items, state)):
            row = fut.result()
            with save:
                state["rows"][row["url"]] = row
                _save_state(state)
            print(f"{row['url']}: {row['status']} findings {len(row['findings'])} {row['wall_s']}s", flush=True)
    rows = [state["rows"][i["githubPrUrl"]] for i in items if i["githubPrUrl"] in state["rows"]]
    summary = {
        "benchmark": "slop harvest (AACR-Bench positive samples)",
        "source": json.loads((aacr.DATA / "SOURCE.json").read_text()),
        "tools": {k: v for k, v in versions.items() if k in ("deslop-please", "unslop-anything")},
        "deslop_ignore": slop.DESLOP_IGNORE,
        "totals": totals(rows),
        "rows": rows,
    }
    path = write_summary(f"slop-{stamp()}", summary)
    print(json.dumps(summary["totals"], indent=1))
    print(f"wrote {path}")
    return 0


# --- label ---------------------------------------------------------------------------------------------------------


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """Wilson score interval for k successes in n trials (95% at z=1.96); None for n=0."""
    if n <= 0:
        return None
    p, z2 = k / n, z * z
    d = 1 + z2 / n
    c = (p + z2 / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / d
    return round(max(c - h, 0.0), 3), round(min(c + h, 1.0), 3)


def judge_prompt(f: dict[str, Any], refs: list[tuple[int, dict[str, Any]]]) -> str:
    listing = "\n".join(f"{k}. {aacr._ref_text(c)}" for k, (_, c) in enumerate(refs, 1)) or "(none on this file)"
    notes = "\n".join(f.get("notes") or []) or "(none)"
    return (
        "You judge one finding of a deterministic code-structure detector on a merged pull request. Answer with "
        'only {"valid": true|false, "reason": "<one sentence>", "matches": [numbers]}.\n'
        "valid: true only if the finding names a real problem that this PR introduced and a senior reviewer would "
        "want it flagged before merge; false if it is noise, a matter of taste, already there before the PR, or "
        "wrong.\nmatches: the numbers of the reference review comments below that express the same concern; an "
        "empty list if none.\n\n"
        f"Finding: {f['detector']}/{f['rule']} at {f['file']}:{f['line']}\n{f['message']}\n"
        f"Detector notes:\n{notes}\n\n"
        f"The PR's diff of {f['file']}:\n```diff\n{f['context']['diff']}\n```\n\n"
        f"{f['file']} at the PR head, around line {f['line']}:\n```\n{f['context']['head']}\n```\n\n"
        f"Reference review comments on this file:\n{listing}"
    )


def label_one(f: dict[str, Any], refs: list[tuple[int, dict[str, Any]]]) -> dict[str, Any]:
    """The judge's label; valid None when it failed twice (unjudged, not a false positive). matches index the PR's
    AACR comments."""
    prompt = judge_prompt(f, refs)
    for _ in range(2):
        try:
            v = agents.extract_json(harness.call("judge", prompt, cwd=HOME, timeout=300))
        except (harness.HarnessError, ValueError):
            continue
        if isinstance(v, dict) and isinstance(v.get("valid"), bool):
            m: list[Any] = v["matches"] if isinstance(v.get("matches"), list) else []
            return {
                "valid": v["valid"],
                "reason": str(v.get("reason", ""))[:500],
                "matches": [refs[k - 1][0] for k in m if isinstance(k, int) and 1 <= k <= len(refs)],
            }
    return {"valid": None, "reason": "unjudged", "matches": []}


def precision(found: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Per detector and per detector/rule: judged findings, valid ones, precision with a Wilson 95% interval."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for f in found:
        for g in (f["detector"], f"{f['detector']}/{f['rule']}"):
            groups.setdefault(g, []).append(f["label"])
    out = {}
    for g, labels in sorted(groups.items()):
        judged = [lab for lab in labels if lab["valid"] is not None]
        k = sum(lab["valid"] for lab in judged)
        out[g] = {
            "findings": len(labels),
            "judged": len(judged),
            "valid": k,
            "precision": round(k / len(judged), 3) if judged else None,
            "ci95": wilson(k, len(judged)),
            "matched_reference": sum(bool(lab["matches"]) for lab in judged),
        }
    return out


def cap_sample(rows: list[dict[str, Any]], cap: int, seed: int) -> None:
    """Mark at most cap findings per PR and detector `sampled` (seeded), so one PR cannot dominate the labels."""
    for r in rows:
        by: dict[str, list[int]] = {}
        for i, f in enumerate(r["findings"]):
            by.setdefault(f["detector"], []).append(i)
        for det, idx in by.items():
            keep = set(random.Random(f"{seed}:{r['url']}:{det}").sample(idx, min(cap, len(idx))))
            for i in idx:
                r["findings"][i]["sampled"] = i in keep


def macro(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Per detector: the mean over PRs of each PR's precision on its judged sampled findings."""
    per: dict[str, list[float]] = {}
    for r in rows:
        by: dict[str, list[bool]] = {}
        for f in r["findings"]:
            if f.get("sampled") and (lab := f.get("label")) and lab["valid"] is not None:
                by.setdefault(f["detector"], []).append(lab["valid"])
        for det, v in by.items():
            per.setdefault(det, []).append(sum(v) / len(v))
    return {d: {"prs": len(p), "precision": round(sum(p) / len(p), 3)} for d, p in sorted(per.items())}


def spotcheck(rows: list[dict[str, Any]], n: int, seed: int) -> str:
    """A seeded sample of n findings (harvest order) as a Markdown checklist for a human; the judge's labels are
    left out so the human labels blind."""
    found = [(r["url"], f) for r in rows for f in r["findings"]]
    pick = sorted(random.Random(seed).sample(range(len(found)), min(n, len(found))))
    out = [f"# Slop spot-check: {len(pick)} of {len(found)} findings (seed {seed})\n"]
    for k, i in enumerate(pick, 1):
        url, f = found[i]
        notes = "".join(f"\n    {x}" for x in f.get("notes") or [])
        out += [
            f"## {k}. {f['detector']}/{f['rule']} — {f['file']}:{f['line']}\n",
            f"PR: {url}\n",
            f"> {f['message']}{notes}\n",
            f"```diff\n{f['context']['diff']}\n```\n",
            f"```\n{f['context']['head']}\n```\n",
            "- [ ] real problem the PR introduced (flag before merge)\n- [ ] not a problem\n- note:\n",
        ]
    return "\n".join(out)


def label(a: argparse.Namespace) -> int:
    if not a.results:
        raise ArbiterExit(2, "arbiter: label needs --results eval/results/slop-<stamp>.json")
    path = Path(a.results)
    data = json.loads(path.read_text())
    spot = path.with_name(f"{path.stem}-spotcheck.md")
    spot.write_text(spotcheck(data["rows"], a.sample, a.seed))
    print(f"wrote {spot}")
    comments = {
        i["githubPrUrl"]: aacr._comments(i) for i in json.loads((aacr.DATA / "positive_samples.json").read_text())
    }
    settings = apply_models(a)

    def refs(url: str, f: dict[str, Any]) -> list[tuple[int, dict[str, Any]]]:
        return [(i, c) for i, c in enumerate(comments.get(url, [])) if aacr._norm(c["path"]) == aacr._norm(f["file"])]

    cap_sample(data["rows"], a.cap, a.seed)
    for r in data["rows"]:
        for f in r["findings"]:
            if not f["sampled"]:
                f.pop("label", None)  # left by an earlier run with a larger cap
    jobs = [(r["url"], f) for r in data["rows"] for f in r["findings"] if f["sampled"]]
    with ThreadPoolExecutor(max_workers=max(a.parallel, 1)) as ex:
        for (_, f), lab in zip(jobs, ex.map(lambda j: label_one(j[1], refs(*j)), jobs), strict=True):
            f["label"] = lab
    data["label_provenance"] = provenance("slop") | models(settings) | {"cap": a.cap, "seed": a.seed}
    data["precision"] = {"pooled": precision([f for _, f in jobs]), "macro": macro(data["rows"])}
    path.write_text(json.dumps(data, indent=2))
    print("| Group | Sampled | Judged | Valid | Precision | 95% CI | Matched ref |\n|---|---|---|---|---|---|---|")
    for g, s in data["precision"]["pooled"].items():
        cells = [g, *(s[k] for k in ("findings", "judged", "valid", "precision", "ci95", "matched_reference"))]
        print("| " + " | ".join(map(str, cells)) + " |")
    print("\n| Detector | PRs | Macro precision |\n|---|---|---|")
    for d, s in data["precision"]["macro"].items():
        print(f"| {d} | {s['prs']} | {s['precision']} |")
    print(f"labels written to {path}")
    return 0


def main(a: argparse.Namespace) -> int:
    return harvest(a) if a.action == "harvest" else label(a)
