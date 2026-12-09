"""Answer keys for PRs no benchmark has labelled: the PR's own human review threads, labelled by Opus.

Each root review comment by someone other than the PR author becomes one thread (with its replies and any later
commit in the PR that touched the same file). One Opus round per PR (the capped decide call, so it carries omp's cost
cap) labels the threads; it only classifies and restates what the humans raised, it adds no issue of its own. Only
threads it calls a real issue enter the key, in the Martian golden format, so `arbiter eval martian run` scores
against it.

Reviewers comment on the commit they saw, and the PR head usually has their points fixed already. So the key is
pinned to the review commit (the most-commented commit GitHub still has): only that commit's threads enter the key,
and `martian run` checks the PR out at that commit, not at its head. Opus is not a model the review itself uses, so
the key is not graded by its own reviewer.
"""

import json
import time
from collections import Counter
from typing import Any

from .. import HOME, agents, harness
from .common import PR_URL, gh

BATCH = 80  # threads per Opus call: one call labels a whole PR
CATEGORIES = ("bug", "security", "concurrency", "data", "api", "perf", "test_gap", "doc_defect", "style")
SEVERITIES = ("Critical", "High", "Medium", "Low")
LABELS = ("issue", "nit", "question", "not_an_issue")
HUNK_LINES, PATCH_LINES = 14, 40

PROMPT = """You label code-review threads from one pull request, to build the answer key of a review benchmark.
For each thread decide whether the reviewer raised a real problem in the change.

- label: "issue" (a real defect, risk, missing test or worthwhile improvement the author should act on), "nit"
  (cosmetic or personal preference), "question" (asks without asserting a problem), "not_an_issue" (praise, chat,
  or the reviewer was wrong, as the replies or later commits show).
- category (for issues): one of {categories}. style = maintainability or readability.
- severity (for issues): one of {severities}.
- summary: one sentence stating the problem in the code's own names, so another reviewer's finding can be matched
  to it. Do not say who raised it.
- addressed: true when a reply or a later commit shows the author fixed it.

Reply with only JSON: {{"threads": [{{"id": ..., "label": ..., "category": ..., "severity": ..., "summary": ...,
"addressed": ...}}]}}, one entry per thread, in order.

PR: {title}

{threads}"""


def _items(*args: str) -> list[dict[str, Any]]:
    """Every element of a paginated GitHub list endpoint."""
    out = gh("--paginate", *args, "--jq", ".[] | tojson")
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def _threads(owner: str, name: str, n: str, author: str) -> list[dict[str, Any]]:
    comments = [c for c in _items(f"repos/{owner}/{name}/pulls/{n}/comments") if c["user"]["type"] != "Bot"]
    replies: dict[int, list[dict[str, Any]]] = {}
    for c in comments:
        if c.get("in_reply_to_id"):
            replies.setdefault(c["in_reply_to_id"], []).append(c)
    commits = _items(f"repos/{owner}/{name}/pulls/{n}/commits")
    patches: dict[str, list[tuple[str, str]]] = {}  # path -> [(commit date, patch)]
    for c in commits:
        files = json.loads(gh(f"repos/{owner}/{name}/commits/{c['sha']}")).get("files", [])
        for f in files:
            patches.setdefault(f["filename"], []).append((c["commit"]["committer"]["date"], f.get("patch") or ""))
    out = []
    for c in comments:
        if c.get("in_reply_to_id") or c["user"]["login"] == author:
            continue
        later = [p for d, p in patches.get(c["path"], []) if d > c["created_at"]]
        out.append(
            {
                "id": c["id"],
                "commit": c.get("original_commit_id") or c.get("commit_id") or "",
                "path": c["path"],
                "line": c.get("line") or c.get("original_line") or 0,
                "hunk": "\n".join(c.get("diff_hunk", "").splitlines()[-HUNK_LINES:]),
                "comment": c["body"],
                "replies": [f"{r['user']['login']}: {r['body']}" for r in replies.get(c["id"], [])],
                "later_change": "\n".join("\n".join(later).splitlines()[:PATCH_LINES]),
            }
        )
    return out


def _exists(owner: str, name: str, sha: str) -> bool:
    try:
        gh(f"repos/{owner}/{name}/commits/{sha}", "--jq", ".sha")
    except RuntimeError:
        return False
    return True


def _label(title: str, batch: list[dict[str, Any]]) -> list[dict[str, Any]]:
    text = "\n\n".join(
        f"### thread {t['id']} at {t['path']}:{t['line']}\ncode:\n{t['hunk']}\nreviewer: {t['comment']}\n"
        + "".join(f"reply: {r}\n" for r in t["replies"])
        + (f"later change to this file in the PR:\n{t['later_change']}\n" if t["later_change"] else "")
        for t in batch
    )
    prompt = PROMPT.format(
        categories=", ".join(CATEGORIES), severities=", ".join(SEVERITIES), title=title, threads=text
    )
    for _ in range(2):
        try:
            v = agents.extract_json(harness.call(harness.DECIDE, prompt, cwd=HOME, timeout=900))
        except (harness.HarnessError, ValueError):
            continue
        rows = v.get("threads") if isinstance(v, dict) else None
        if isinstance(rows, list):  # matched by id: a reordered or short answer must not shift labels
            by_id = {str(r.get("id")): r for r in rows if isinstance(r, dict)}
            return [by_id.get(str(t["id"]), {}) for t in batch]
    return [{} for _ in batch]  # the judge failed: these threads stay out of the key, and are counted below


def build(url: str) -> dict[str, Any]:
    """One golden entry ({pr_title, url, comments, ...}) for a PR, from its review threads."""
    m = PR_URL.match(url)
    if not m:
        raise ValueError(f"not a GitHub PR URL: {url}")
    owner, name, n = m.groups()
    pr = json.loads(gh(f"repos/{owner}/{name}/pulls/{n}"))
    every = _threads(owner, name, n, pr["user"]["login"])
    # the most-commented commit GitHub still has: a force-pushed-over commit is usually garbage-collected
    ranked = Counter(t["commit"] for t in every if t["commit"]).most_common()
    review_commit = next((c for c, _ in ranked if _exists(owner, name, c)), pr["head"]["sha"])
    threads = [t for t in every if t["commit"] == review_commit]
    labels = [lab for i in range(0, len(threads), BATCH) for lab in _label(pr["title"], threads[i : i + BATCH])]
    comments, tally = [], dict.fromkeys((*LABELS, "unlabelled"), 0)
    for t, lab in zip(threads, labels, strict=True):
        kind = str(lab["label"]) if lab.get("label") in LABELS else "unlabelled"
        tally[kind] += 1
        if kind != "issue":
            continue
        comments.append(
            {
                "comment": f"{lab.get('summary') or t['comment'][:300]} ({t['path']}:{t['line']})",
                "severity": lab.get("severity") if lab.get("severity") in SEVERITIES else "Medium",
                "category": lab.get("category") if lab.get("category") in CATEGORIES else "bug",
                "path": t["path"],
                "line": t["line"],
                "addressed": bool(lab.get("addressed")),
                "thread": t["id"],
            }
        )
    return {
        "pr_title": pr["title"],
        "url": url,
        "review_commit": review_commit,
        "comments": comments,
        "threads": tally | {"on_other_commits": len(every) - len(threads)},
    }


def build_all(urls: list[str]) -> dict[str, Any]:
    """Golden entries for every URL, plus provenance for the SOURCE file."""
    entries = [build(u) for u in urls]
    source = {
        "built_from": "the PRs' human review threads, labelled by one Opus round per PR (arbiter eval martian golden)",
        "labeller": harness.decide_model(),
        "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "threads": {e["url"]: e["threads"] for e in entries},
    }
    return {"entries": entries, "source": source}
