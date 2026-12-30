"""`arbiter rules` (ledger T-79): candidate ast-grep rules mined from one repo's accepted findings (the feedback store,
roadmap I5), each proved without a model before it is stored, and a diff-scoped scan of the stored rules in a review.
A human applies a rule; arbiter never writes one into the reviewed repo."""

import argparse
import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any, TypedDict

from . import ArbiterExit, diff, feedback, harness, tools
from .agents import extract_json

# file extension -> ast-grep language; `ast-grep scan` picks a rule's files by these extensions
LANGUAGE = {
    ".py": "Python",
    ".pyi": "Python",
    ".go": "Go",
    ".rs": "Rust",
    **dict.fromkeys((".ts", ".mts", ".cts"), "TypeScript"),
    ".tsx": "Tsx",
    **dict.fromkeys((".js", ".jsx", ".mjs", ".cjs"), "JavaScript"),
}
ROLE = "rules"  # not a verify role: the finder model, no tools
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")  # the rule id names a directory: no path characters
WORD = re.compile(r"[a-z0-9_]{3,}")
STOP = frozenset({
    "the", "and", "for", "that", "this", "with", "are", "not", "from", "but", "can", "has", "its", "into", "when",
    "then", "now", "than", "was", "which", "will", "any", "all", "one", "use", "instead", "also", "only", "still",
    "they", "them", "their", "there", "here", "been", "being", "each",
})  # fmt: skip
# two locations whose claim and fix words overlap this much (of the smaller set) are taken as one code shape: two
# cal.com rewordings of one forEach(async) mistake share 5 of 25 words (0.2), unrelated claims there share none
SHARED = 0.15
# shortcut: a large chained group shows the model its first locations only; split groups if rules come back too wide
PROMPT_LOCATIONS = 8
MIN_LOCATIONS = 2  # pstack /correct: a class counts once it has happened twice
SCAN_TIMEOUT = 600  # seconds per ast-grep scan
PROMPT = """Accepted code-review findings in one repository flag the {language} code below. They may share one code \
shape. Write one ast-grep rule (https://ast-grep.github.io/guide/rule-config.html) that matches that shape in the \
locations' code and not in correct code, so a linter catches the mistake from now on.

Reply with only this JSON:
{{"id": "<kebab-case rule id>",
 "rule": "<rule YAML with keys id (the same id), language: {language}, severity: error, message (one line naming \
what to use instead, in backticks), note (one line: why the code is wrong), rule>",
 "bad": "<{language} code holding at least two of the locations' code, wrapped so it parses>",
 "good": "<the same code rewritten as the fixes say; the rule must not match it>"}}

If the locations share no shape a tree pattern can match, reply {{"id": ""}}."""


class Location(TypedDict):
    """One flagged place, whatever agents and axes reported it."""

    file: str
    line: int
    code: str
    claims: list[str]
    fixes: list[str]
    refs: list[list[str]]  # [run, finding id] of each accepted record here


class Group(TypedDict):
    language: str
    ext: str
    locations: list[Location]


class Hit(TypedDict):
    file: str
    line: int
    end_line: int


class Result(TypedDict):
    id: str
    path: str
    base_count: int
    head_count: int
    hits: list[Hit]  # head hits on changed lines


def root(key: str) -> Path:
    return feedback.state_dir() / "rules" / key


def locations(records: list[feedback.Record]) -> list[Location]:
    """Accepted, model-found records deduped by (file, line): one mistake is one location. Tool findings are already
    deterministic, and a record without code cannot prove a rule."""
    by: dict[tuple[str, int], Location] = {}
    for r in records:
        if r["verdict"] != "accepted" or r.get("tool") or not r.get("code"):
            continue
        loc = by.setdefault(
            (r["file"], r["line"]),
            Location(file=r["file"], line=r["line"], code=r["code"], claims=[], fixes=[], refs=[]),
        )
        loc["claims"] += [r["claim"]] if r["claim"] not in loc["claims"] else []
        loc["fixes"] += [r["fix"]] if r.get("fix") and r["fix"] not in loc["fixes"] else []
        loc["refs"].append([r["run"], r["id"]])
    return list(by.values())


def _words(loc: Location) -> set[str]:
    return set(WORD.findall(" ".join(loc["claims"] + loc["fixes"]).lower())) - STOP


def groups(records: list[feedback.Record]) -> list[Group]:
    """Locations that plausibly share one code shape, largest first; only groups of two or more."""
    locs = [loc for loc in locations(records) if PurePosixPath(loc["file"]).suffix in LANGUAGE]
    # Findings carry no pattern key. Their claims and fixes name the API and the mistake (forEach, async, awaited), so
    # shared wording within one ast-grep language is the cheapest proxy for one shape; a wrong grouping costs one model
    # call, because the rule must still match two accepted locations to be kept.
    words = [_words(loc) for loc in locs]
    lang = [LANGUAGE[PurePosixPath(loc["file"]).suffix] for loc in locs]
    parent = list(range(len(locs)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(locs)):
        for j in range(i):
            small = min(len(words[i]), len(words[j]))
            if lang[i] == lang[j] and small and len(words[i] & words[j]) >= SHARED * small:
                parent[find(i)] = find(j)
    by: dict[int, list[Location]] = {}
    for i, loc in enumerate(locs):
        by.setdefault(find(i), []).append(loc)
    out = [
        Group(language=LANGUAGE[ext], ext=ext, locations=g)
        for g in by.values()
        if len(g) >= MIN_LOCATIONS and (ext := PurePosixPath(g[0]["file"]).suffix)
    ]
    return sorted(out, key=lambda g: -len(g["locations"]))


def mine(key: str) -> list[Group]:
    """P2: the repo's candidate groups, counted by location, not by agent or axis."""
    return groups(feedback.load(key))


def binary() -> str:
    """The pinned ast-grep in the tool cache, installed on first use."""
    sg = tools.BIN / "ast-grep"
    if not sg.exists():
        tools.prefetch(lambda m: print(m, file=sys.stderr), only=frozenset({"ast-grep"}))
    if not sg.exists():
        raise ArbiterExit(2, "arbiter: ast-grep is not installed (arbiter tools install ast-grep)")
    return str(sg)


def scan(rule: Path, cwd: Path, paths: list[str]) -> list[dict[str, Any]]:
    """ast-grep hits of one rule file over `paths` (relative to cwd); a rule ast-grep cannot load, or a scan that
    times out, raises ValueError."""
    try:
        p = subprocess.run(
            [binary(), "scan", "--rule", str(rule), "--json=stream", *paths],
            cwd=cwd,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=SCAN_TIMEOUT,
        )
    except subprocess.TimeoutExpired as e:
        raise ValueError(f"ast-grep timed out after {SCAN_TIMEOUT}s") from e
    if p.returncode not in (0, 1):  # 1: error-severity hits found
        raise ValueError(p.stderr.strip()[-400:] or f"ast-grep exit {p.returncode}")
    return [json.loads(ln) for ln in p.stdout.splitlines() if ln.strip()]


def _span(h: dict[str, Any]) -> tuple[str, int, int]:
    r = h["range"]
    return h["file"].removeprefix("./"), r["start"]["line"] + 1, r["end"]["line"] + 1


def _prompt(g: Group) -> str:
    parts = [PROMPT.format(language=g["language"])]
    for loc in g["locations"][:PROMPT_LOCATIONS]:
        claims = "\n".join(f"- {c}" for c in loc["claims"][:3])
        fixes = "\n".join(f"- {f}" for f in loc["fixes"][:3]) or "- (none given)"
        parts.append(
            f"## {loc['file']}:{loc['line']}\n\nClaims:\n{claims}\n\nFixes:\n{fixes}\n\n```\n{loc['code']}\n```"
        )
    return harness.PROMPT_SECTION.join(parts)


def message_gap(rule: str, good: str) -> str | None:
    """TP2 (T-80): why the rule's message or note fails, or None. Every YAML document needs a one-line
    `message:` naming the replacement in backticks, that replacement in the good code, and a `note:`."""
    for doc in re.split(r"(?m)^---\s*$", rule):
        if not any(ln.strip() and not ln.lstrip().startswith("#") for ln in doc.splitlines()):
            continue
        if not (msg := re.search(r"(?m)^message:\s*(.+)$", doc)):
            return "rule lacks a message"
        if not (spans := re.findall(r"`([^`]+)`", msg[1])):
            return "message names no replacement in backticks"
        tokens = re.findall(r"[A-Za-z_]\w{2,}", " ".join(spans))
        if not any(re.search(rf"\b{re.escape(t)}\b", good) for t in tokens):
            return f"message's replacement `{spans[0]}` is not in the good code"
        if not re.search(r"(?m)^note:\s*\S", doc):
            return "rule lacks a note giving the reason"
    return None


def prove(
    g: Group, reply: object, accepted: list[Location], dismissed: list[feedback.Record], work: Path
) -> tuple[dict[str, Any] | None, str]:
    """P1 check without a model: the rule must match at least two accepted locations and the bad snippet twice, and
    never the good snippet or a dismissed record's code. Returns (proof, reason); proof is None when rejected."""
    if not isinstance(reply, dict) or not reply.get("id"):
        return None, "the model found no shared shape"
    rid, rule, bad, good = (reply.get(k) for k in ("id", "rule", "bad", "good"))
    if not (isinstance(rid, str) and ID.fullmatch(rid)):
        return None, f"bad rule id {str(rid)[:40]!r}"
    if not all(isinstance(x, str) and x.strip() for x in (rule, bad, good)):
        return None, "reply lacks rule, bad or good"
    for d in ("acc", "dis"):
        (work / d).mkdir()
    (work / "rule.yml").write_text(str(rule))
    (work / f"bad{g['ext']}").write_text(str(bad))
    (work / f"good{g['ext']}").write_text(str(good))
    for i, loc in enumerate(accepted):
        (work / "acc" / f"{i}{PurePosixPath(loc['file']).suffix}").write_text(loc["code"])
    for i, r in enumerate(dismissed):
        (work / "dis" / f"{i}{PurePosixPath(r['file']).suffix}").write_text(r["code"])
    try:
        hits = scan(work / "rule.yml", work, [f"bad{g['ext']}", f"good{g['ext']}", "acc", "dis"])
    except ValueError as e:
        return None, f"ast-grep rejects the rule: {e}"
    files = [_span(h)[0] for h in hits]
    matched = sorted({int(PurePosixPath(f).stem) for f in files if f.startswith("acc/")})
    counts = {
        "bad_hits": files.count(f"bad{g['ext']}"),
        "good_hits": files.count(f"good{g['ext']}"),
        "dismissed_hits": len({f for f in files if f.startswith("dis/")}),
    }
    why = f"{len(matched)} accepted locations, " + ", ".join(f"{k} {v}" for k, v in counts.items())
    if (
        len(matched) < MIN_LOCATIONS
        or counts["bad_hits"] < MIN_LOCATIONS
        or counts["good_hits"]
        or counts["dismissed_hits"]
    ):
        return None, f"{rid}: {why}"
    if gap := message_gap(str(rule), str(good)):
        return None, f"{rid}: {gap}"
    proof = {
        "v": 1,
        "id": rid,
        "language": g["language"],
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "findings": [ref for i in matched for ref in accepted[i]["refs"]],
        **counts,
        "status": "candidate",
    }
    return proof, why


def stored(key: str) -> list[dict[str, Any]]:
    """proof.json of every stored candidate of the repo, by id."""
    d = root(key)
    return [json.loads(p.read_text()) for p in sorted(d.glob("*/proof.json"))] if d.is_dir() else []


def generate(repo: Path, limit: int, log: Callable[[str], None] = print) -> list[dict[str, Any]]:
    """P1: one finder-model call per uncovered candidate group, proved and stored under the state dir. Returns the
    kept proofs."""
    key = feedback.repo_key(repo)
    records = feedback.load(key)
    accepted = [loc for loc in locations(records) if PurePosixPath(loc["file"]).suffix in LANGUAGE]
    dismissed = [
        r
        for r in records
        if r["verdict"] == "dismissed" and r.get("code") and PurePosixPath(r["file"]).suffix in LANGUAGE
    ]
    covered = {tuple(ref) for p in stored(key) for ref in p["findings"]}
    kept: list[dict[str, Any]] = []
    todo = [g for g in groups(records) if any(tuple(r) not in covered for loc in g["locations"] for r in loc["refs"])]
    if not todo:
        log(f"no new candidate group in {key} (two or more accepted locations sharing wording)")
    for g in todo[:limit]:
        where = ", ".join(f"{loc['file']}:{loc['line']}" for loc in g["locations"])
        with tempfile.TemporaryDirectory(prefix="arbiter-rules-") as d:
            work = Path(d)
            try:
                reply = extract_json(harness.call(ROLE, _prompt(g), tools=harness.Tools.NONE, cwd=work, timeout=600))
            except (harness.HarnessError, ValueError) as e:
                log(f"rejected {where}: model call failed: {str(e)[:200]}")
                continue
            proof, why = prove(g, reply, accepted, dismissed, work)
            if proof is None:
                log(f"rejected {where}: {why}")
                continue
            dst = root(key) / proof["id"]
            if dst.exists():
                log(f"rejected {where}: rule id {proof['id']} is already stored")
                continue
            dst.mkdir(parents=True)
            for name in ("rule.yml", f"bad{g['ext']}", f"good{g['ext']}"):
                (dst / name).write_text((work / name).read_text())
            (dst / "proof.json").write_text(json.dumps(proof, indent=1) + "\n")
            kept.append(proof)
            log(f"kept {proof['id']} ({why}): {dst}")
    if todo[limit:]:
        log(f"{len(todo) - limit} more groups left (--max {limit})")
    return kept


def scan_diff(repo: Path, base: str, head: str, changed: dict[str, set[int]]) -> list[Result]:
    """P3: every stored candidate whose language has a changed file, scanned at base and head; `hits` are the head
    matches whose line range meets a changed line, so a pre-existing match the change edits counts too."""
    key = feedback.repo_key(repo)
    langs = {LANGUAGE.get(PurePosixPath(f).suffix) for f in changed}
    rules = [p for p in stored(key) if p["language"] in langs]
    if not rules:
        return []
    out: list[Result] = []
    with tempfile.TemporaryDirectory(prefix="arbiter-rules-") as d:
        trees = {"head": Path(d) / "head", "base": Path(d) / "base"}
        try:
            for name, rev in (("head", head), ("base", base)):
                diff.git(repo, "worktree", "add", "--detach", str(trees[name]), rev)
            for p in rules:
                rule = root(key) / p["id"] / "rule.yml"
                at_head = [_span(h) for h in scan(rule, trees["head"], ["."])]
                hits = [
                    Hit(file=f, line=s, end_line=e)
                    for f, s, e in sorted(set(at_head))
                    if not changed.get(f, set()).isdisjoint(range(s, e + 1))
                ]
                base_count = len(scan(rule, trees["base"], ["."]))
                out.append(
                    Result(id=p["id"], path=str(rule.parent), base_count=base_count, head_count=len(at_head), hits=hits)
                )
        finally:
            for t in trees.values():
                diff.git(repo, "worktree", "remove", "--force", str(t), check=False)
    return out


def render_md(results: list[Result]) -> list[str]:
    """The report's `## Rule candidates` section; empty when no candidate matches a changed line."""
    shown = [r for r in results if r["hits"]]
    if not shown:
        return []
    md = [
        "## Rule candidates",
        "",
        "Rules mined from this repo's accepted findings match changed lines. arbiter never adds a rule to the repo: "
        "a human reviews it and copies `rule.yml` into the repo's ast-grep config.",
        "",
    ]
    for r in shown:
        md.append(f"- `{r['id']}` · base {r['base_count']} → head {r['head_count']} · `{r['path']}/rule.yml`")
        md += [f"  - `{h['file']}:{h['line']}`" for h in r["hits"]]
    return [*md, ""]


def _rule_dir(repo: Path, rid: str) -> Path:
    d = root(feedback.repo_key(repo)) / rid
    if not ID.fullmatch(rid) or not (d / "proof.json").exists():
        raise ArbiterExit(2, f"arbiter: no stored rule {rid} for {feedback.repo_key(repo)} (arbiter rules list)")
    return d


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="arbiter rules")
    sub = ap.add_subparsers(dest="action", required=True)
    mn = sub.add_parser("mine", help="propose and prove ast-grep rules from the repo's accepted findings")
    mn.add_argument("--repo", type=Path, default=Path())
    mn.add_argument("--max", type=int, default=5, help="model calls at most (one per candidate group)")
    ls = sub.add_parser("list", help="stored candidate rules of the repo")
    ls.add_argument("--repo", type=Path, default=Path())
    sh = sub.add_parser("show", help="one stored rule: rule.yml and proof.json")
    sh.add_argument("id")
    sh.add_argument("--repo", type=Path, default=Path())
    a = ap.parse_args(argv)
    match a.action:
        case "mine":
            generate(a.repo, a.max)
            print("A human applies a rule: arbiter never writes one into the repo.")
        case "list":
            key = feedback.repo_key(a.repo)
            for p in stored(key):
                where = len({tuple(f) for f in p["findings"]})
                print(f"{p['id']}  {p['language']}  {where} findings  {p['created']}  {root(key) / p['id']}")
        case _:
            d = _rule_dir(a.repo, a.id)
            print(f"# {d}\n\n{(d / 'rule.yml').read_text()}\n{(d / 'proof.json').read_text()}", end="")
    return 0
