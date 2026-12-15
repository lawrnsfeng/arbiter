"""Agreed decisions and design documents for a change (T-49, T-50).

Decisions come from the `## Decisions` sections of linked issues and of binding design documents (specs and
accepted ADRs the change edits or names). They become requirements `D1..Dn`. Design documents that mention a
changed file are listed for SPEC, which checks them for drift.
"""

import re
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Literal, TypedDict

from . import diff

DESIGN_PATH = re.compile(
    r"^(?:docs/)?(?:specs?|designs?|rfcs?|adrs?|decisions)/.+\.md$|(?:^|/)ADR-[^/]*\.md$", re.IGNORECASE
)
ADR_PATH = re.compile(r"(?:^|/)(?:ADR-[^/]*|adrs?/.*)$", re.IGNORECASE)
# "## Decisions", "### Decision log", "## Decision"
SECTION = re.compile(r"^(#{2,3})\s+Decisions?\b.*$", re.MULTILINE | re.IGNORECASE)
ITEM = re.compile(r"^(?:[-*]|\d+\.)\s+", re.MULTILINE)
LABEL = re.compile(r"^\**(D\d+)\**\s*(\([^)]*\))?\s*[:.\-\u2013]\s*")  # separator may be an en dash
STATUS = re.compile(r"^(?:#+\s*)?\**Status\**\s*:?\s*\**\s*(\w+)", re.MULTILINE | re.IGNORECASE)
HEADING = re.compile(r"^#{1,6}\s")
BINDING_STATUS = frozenset({"accepted", "approved", "adopted", "final"})
GENERIC = frozenset({"index", "mod", "main", "lib", "__init__", "utils", "types", "config", "README"})
MAX_DECISIONS, MAX_TEXT, MAX_BINDING, MAX_DESIGN, MAX_DOC_CHARS = 30, 600, 6, 4, 300_000


class Decision(TypedDict):
    label: str  # "D3", or "" when the item has no D label
    text: str
    source: str  # "#1074 D3" or "specs/012-retry.md:12 D1"


class DesignDoc(TypedDict):
    path: str
    kind: Literal["binding", "design"]
    mentions: int


def _items(lines: list[str]) -> list[tuple[int, list[str]]]:
    """(index of first line, lines) per item: bullets with their continuations, else blank-separated paragraphs."""
    bullets = any(ITEM.match(x) for x in lines)
    items: list[tuple[int, list[str]]] = []
    cur: list[str] | None = None
    gap = False
    for i, x in enumerate(lines):
        if not x.strip() or HEADING.match(x):
            gap, cur = True, (None if HEADING.match(x) or not bullets else cur)
            continue
        if bullets and ITEM.match(x):
            cur = [ITEM.sub("", x, count=1)]
            items.append((i, cur))
        elif cur is not None and (not gap or x[:1].isspace()):
            cur.append(x)
        elif not bullets:
            cur = [x]
            items.append((i, cur))
        else:
            cur = None  # a paragraph after the list is not part of the last item
        gap = False
    return items


def parse(text: str, source: str) -> list[Decision]:
    """Decisions under every `## Decisions` heading; a file source gets the item's 1-based line."""
    lines = text.splitlines()
    starts = [0]
    for x in lines:
        starts.append(starts[-1] + len(x) + 1)
    out: list[Decision] = []
    done = -1
    for m in SECTION.finditer(text):
        if m.start() < done:
            continue  # a "### Decision log" inside a "## Decisions" section already parsed
        level = len(m[1])
        first = text.count("\n", 0, m.start()) + 1
        end = next(
            (j for j in range(first, len(lines)) if re.match(rf"^#{{1,{level}}}\s", lines[j])),
            len(lines),
        )
        done = starts[end]
        for i, body in _items(lines[first:end]):
            t = " ".join(" ".join(body).split())
            label = ""
            if lm := LABEL.match(t):
                label, t = lm[1], t[lm.end() :]
            if not t:
                continue
            if len(t) > MAX_TEXT:
                t = t[: MAX_TEXT - 1] + "…"
            where = source if source.startswith("#") else f"{source}:{first + i + 1}"
            out.append(Decision(label=label, text=t, source=f"{where} {label}".strip()))
    return out


def adr_binding(text: str) -> bool:
    """An ADR binds when it has no status, or its status is Accepted, Approved, Adopted or Final."""
    m = STATUS.search(text)
    return m is None or m[1].lower() in BINDING_STATUS


def _kind(repo: Path, path: str, named: bool) -> Literal["binding", "design"]:
    """A named or edited doc binds, and so does an ADR naming a changed file, unless the ADR's status says not."""
    adr = ADR_PATH.search(path) is not None
    if adr and not adr_binding(diff.git(repo, "show", f"HEAD:{path}", check=False)):
        return "design"
    return "binding" if named or adr else "design"


def design_docs(repo: Path, changed: list[str], refs_text: str) -> list[DesignDoc]:
    """Binding docs (edited by the change, named in its refs, or accepted ADRs naming a changed file), then design
    docs that name a changed file."""
    sizes: dict[str, int] = {}
    for row in diff.git(repo, "ls-tree", "-r", "-l", "HEAD").splitlines():
        meta, _, path = row.partition("\t")
        size = meta.split()[-1]
        sizes[path] = int(size) if size.isdigit() else 0
    cands = [x for x in sizes if DESIGN_PATH.search(x)]
    if not cands:
        return []
    names = Counter(PurePosixPath(x).name for x in cands)
    binding = {
        x
        for x in cands
        if x in changed or x in refs_text or (names[PurePosixPath(x).name] == 1 and PurePosixPath(x).name in refs_text)
    }
    tree_names = Counter(PurePosixPath(x).name for x in sizes)
    needles: list[str] = []
    for x in changed:
        if DESIGN_PATH.search(x):
            continue
        needles.append(x)
        pp = PurePosixPath(x)
        if pp.stem not in GENERIC and tree_names.get(pp.name) == 1:
            needles.append(pp.name)
    rest = [x for x in cands if x not in binding]
    mentions: dict[str, int] = {}
    if needles and rest:
        args = [a for n in dict.fromkeys(needles) for a in ("-e", n)]
        try:
            got = diff.git(repo, "grep", "-c", "-F", *args, "HEAD", "--", *rest, check=False)
            for row in got.splitlines():
                path, _, n = row.removeprefix("HEAD:").rpartition(":")
                if n.isdigit():
                    mentions[path] = int(n)
        except OSError:  # E2BIG: too many needles for one command line
            for x in rest:
                body = diff.git(repo, "show", f"HEAD:{x}", check=False)
                if c := sum(body.count(n) for n in needles):
                    mentions[x] = c
    docs = [DesignDoc(path=x, kind=_kind(repo, x, True), mentions=mentions.get(x, 0)) for x in binding]
    docs += [DesignDoc(path=x, kind=_kind(repo, x, False), mentions=n) for x, n in mentions.items()]
    docs = [d for d in docs if sizes.get(d["path"], 0) <= MAX_DOC_CHARS]
    pos = {x: i for i, x in enumerate(changed)}
    bind = sorted(
        (d for d in docs if d["kind"] == "binding"),
        key=lambda d: (pos.get(d["path"], len(pos)), -d["mentions"], d["path"]),
    )
    rest_docs = sorted((d for d in docs if d["kind"] == "design"), key=lambda d: (-d["mentions"], d["path"]))
    return bind[:MAX_BINDING] + rest_docs[:MAX_DESIGN]


def collect(
    repo: Path, changed: list[str], issues: list[tuple[int, str]], refs_text: str
) -> tuple[list[Decision], list[DesignDoc]]:
    """Decisions from the issues' bodies and the binding docs, deduped and capped, plus the design docs."""
    docs = design_docs(repo, changed, refs_text)
    found = [d for n, body in issues for d in parse(body, f"#{n}")]
    for doc in docs:
        if doc["kind"] == "binding":
            found += parse(diff.git(repo, "show", f"HEAD:{doc['path']}", check=False), doc["path"])
    seen: set[str] = set()
    out: list[Decision] = []
    for d in found:
        key = " ".join(d["text"].lower().split())
        if key not in seen:
            seen.add(key)
            out.append(d)
    return out[:MAX_DECISIONS], docs


def as_requirements(ds: list[Decision]) -> list[dict[str, str]]:
    return [{"id": f"D{i}", "text": d["text"], "source": d["source"]} for i, d in enumerate(ds, 1)]
