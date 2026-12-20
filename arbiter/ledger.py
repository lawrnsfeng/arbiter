"""The decision ledger: docs/decisions.jsonl is the source; docs/decisions.md, the README's review-technique table
and the lessons site's ledger page are rendered from it."""

import argparse
import html
import json
import re

from . import HOME, ArbiterExit

LEDGER = HOME / "docs" / "decisions.jsonl"
RENDERED = HOME / "docs" / "decisions.md"
HEADER = HOME / "docs" / "decisions.header.md"
README = HOME / "README.md"
PAGE = HOME / "docs" / "lessons" / "ledger.html"
TECH_BEGIN, TECH_END = "<!-- techniques:begin (arbiter ledger render) -->", "<!-- techniques:end -->"
TECH_AREAS = ("architecture", "models", "units", "accuracy", "leader", "maintainability")  # review technique, not eval

AREAS = {
    "architecture": "1. Architecture and pipeline",
    "models": "2. Models and cost",
    "units": "3. Decomposition (review units)",
    "accuracy": "4. Accuracy techniques (beyond decomposition)",
    "leader": "4b. From the leader study",
    "maintainability": "4c. Maintainability",
    "rules": "5. Learned rules from past PRs and MRs",
    "tools": "6. External tools and platforms",
    "eval": "7. Evaluation and process",
    "planning": "7b. Planning with a human",
    "rejected": "8. Rejected approaches",
}
AREA_INTRO: dict[str, str] = {
    "architecture": "",
    "models": "",
    "units": "",
    "accuracy": "Ranked in `research/research-accuracy-techniques.md`. Every gain is extrapolated from the literature, "
    "not measured on arbiter.",
    "leader": "Source: `research/research-leader-approaches.md` (Augment, Qodo 2.0, cubic, alibaba OpenCodeReview and "
    "AACR-Bench).",
    "maintainability": "",
    "rules": "Design and evidence: `research/research-learned-rules.md`. Verdict: it works mostly through learned "
    "suppression and validated deterministic checks; rule text in prompts is the weakest part.",
    "tools": "Evaluation: `research/research-code-quality-platforms.md`.",
    "eval": "",
    "planning": "Techniques for planning a change with its owner: intent, questions, blast radius, ACs as test paths, "
    "the plan report. Design and evidence: `research/research-planning-intent.md`.",
    "rejected": "Every dropped idea, with where it came from and why that source uses it. "
    "Rows keep their original IDs.",
}
STATUSES = ("adopted", "switch", "proposed", "deferred", "dropped", "open")
REJECTED_FIELDS = ("source", "what", "why_source", "why_dropped")
ID_RE = re.compile(r"^[A-Z]{1,2}-\d{2}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TABLE = "| ID | Date | Idea or concern | Status | Evidence | Where / next |\n|---|---|---|---|---|---|"
REJECTED_TABLE = (
    "| ID | Date | Source (tool, framework or paper) | What it is | Why the source uses it | Why arbiter dropped it |\n"
    "|---|---|---|---|---|---|"
)


def load() -> list[dict[str, str | None]]:
    return [json.loads(line) for line in LEDGER.read_text().splitlines() if line.strip()]


def save(rows: list[dict[str, str | None]]) -> None:
    LEDGER.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def check(rows: list[dict[str, str | None]]) -> list[str]:
    errors, seen = [], set()
    for r in rows:
        rid = r.get("id") or "?"
        if rid in seen:
            errors.append(f"{rid}: duplicate id")
        seen.add(rid)
        if not ID_RE.match(rid):
            errors.append(f"{rid}: id must match {ID_RE.pattern}")
        if r.get("area") not in AREAS:
            errors.append(f"{rid}: unknown area {r.get('area')!r}")
        if r.get("status") not in STATUSES:
            errors.append(f"{rid}: unknown status {r.get('status')!r}")
        if (d := r.get("date")) is not None and not DATE_RE.match(d):
            errors.append(f"{rid}: date must be YYYY-MM-DD or null")
        if not r.get("title"):
            errors.append(f"{rid}: empty title")
        if r.get("area") == "rejected":
            if missing := [k for k in REJECTED_FIELDS if not r.get(k)]:
                errors.append(f"{rid}: rejected row missing {', '.join(missing)}")
            if r.get("status") != "dropped":
                errors.append(f"{rid}: rejected row must have status dropped")
    return errors


def _cell(v: str | None) -> str:
    return (v or "").replace("|", "\\|")


def _line(r: dict[str, str | None]) -> str:
    if r["area"] == "rejected":
        cells = [r["id"], r.get("date") or "—", *(r.get(k) for k in REJECTED_FIELDS)]
    else:
        status = f"{r['status']}" + (f", {note}" if (note := r.get("status_note")) else "")
        where = (r.get("where") or "") + (f" · next: {nxt}" if (nxt := r.get("next")) else "")
        cells = [r["id"], r.get("date") or "—", r["title"], status, r.get("evidence"), where]
    return "| " + " | ".join(_cell(c) for c in cells) + " |"


def render(rows: list[dict[str, str | None]]) -> str:
    out = [HEADER.read_text().rstrip("\n")]
    for area, heading in AREAS.items():
        out += ["", f"## {heading}", ""]
        if intro := AREA_INTRO[area]:
            out += [intro, ""]
        out.append(REJECTED_TABLE if area == "rejected" else TABLE)
        out += [_line(r) for r in rows if r["area"] == area]
    return "\n".join(out) + "\n"


def techniques(rows: list[dict[str, str | None]]) -> str:
    """README table: every adopted or switched review technique, so the README never lags the ledger."""
    out = ["| ID | Technique | Status |", "|---|---|---|"]
    for area in TECH_AREAS:
        for r in rows:
            if r["area"] == area and r["status"] in ("adopted", "switch"):
                status = r["status"] + (f": {n}" if (n := r.get("status_note")) else "")
                out.append("| " + " | ".join(_cell(c) for c in (r["id"], r["title"], status)) + " |")
    return "\n".join(out)


def readme_with(rows: list[dict[str, str | None]], text: str) -> str:
    head, sep, rest = text.partition(TECH_BEGIN)
    _, sep2, tail = rest.partition(TECH_END)
    if not (sep and sep2):
        raise ArbiterExit(2, f"arbiter: README.md lacks the {TECH_BEGIN} … {TECH_END} markers")
    return f"{head}{TECH_BEGIN}\n{techniques(rows)}\n{TECH_END}{tail}"


PAGE_HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>arbiter lessons: decision ledger</title>
<style>
:root { --bg: #fbfaf7; --fg: #1d1f24; --muted: #5d6470; --border: #d5d8de; --surface: #eef0f3; --accent: #2958c7; }
@media (prefers-color-scheme: dark) {
  :root { --bg: #15171b; --fg: #e6e8ec; --muted: #9aa1ad; --border: #343944; --surface: #1f232a; --accent: #7aa2ff; }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--fg); font-family: "JetBrains Mono", "Cascadia Mono", ui-monospace,
  "SF Mono", Menlo, Consolas, monospace; font-size: 14px; line-height: 1.5; }
main { max-width: 1400px; margin: 0 auto; padding: 2.5rem 1.25rem 4rem; }
h1 { font-size: 2rem; margin: 0 0 .3rem; }
h2 { color: var(--accent); font-size: 1.25rem; margin: 2.5rem 0 .3rem; }
h2::before { content: "## "; opacity: .7; }
.sub, .intro { color: var(--muted); margin: 0 0 1rem; }
a { color: var(--accent); }
nav { margin: 0 0 1.5rem; display: flex; flex-wrap: wrap; gap: .3rem 1rem; }
.wrap { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid var(--border); padding: .35rem .5rem; vertical-align: top; text-align: left; }
th { background: var(--surface); }
td:first-child, td:nth-child(2) { white-space: nowrap; }
td:nth-child(2) { color: var(--muted); }
tr:target td { background: var(--surface); }
.s-adopted, .s-switch { color: #2e7d32; }
.s-proposed, .s-open { color: #9a6c00; }
.s-deferred, .s-dropped { color: var(--muted); }
@media (prefers-color-scheme: dark) {
  .s-adopted, .s-switch { color: #7bc67e; } .s-proposed, .s-open { color: #e5b94a; }
}
code { font-size: .9em; background: var(--surface); padding: 0 .2em; border-radius: 3px; }
</style>
</head>
<body>
<main>"""


def _h(v: str | None) -> str:
    """Escape a cell and turn markdown `code` spans into <code>."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(v or "", quote=False))


def page(rows: list[dict[str, str | None]]) -> str:
    """docs/lessons/ledger.html: every row by area, each linkable as ledger.html#<ID>."""
    out = [
        PAGE_HEAD,
        "  <h1>Decision ledger</h1>",
        f'  <p class="sub">{len(rows)} decisions, rendered from <code>docs/decisions.jsonl</code> by '
        '<code>arbiter ledger render</code>. <a href="index.html">Back to the lessons</a>.</p>',
        "  <nav>" + "".join(f'<a href="#{a}">{_h(h)}</a>' for a, h in AREAS.items()) + "</nav>",
    ]
    for area, heading in AREAS.items():
        out.append(f'  <h2 id="{area}">{_h(heading)}</h2>')
        if intro := AREA_INTRO[area]:
            out.append(f'  <p class="intro">{_h(intro)}</p>')
        rejected = area == "rejected"
        head = [c.strip() for c in (REJECTED_TABLE if rejected else TABLE).splitlines()[0].strip("|").split("|")]
        out += ['  <div class="wrap"><table>', "    <tr>" + "".join(f"<th>{_h(c)}</th>" for c in head) + "</tr>"]
        for r in rows:
            if r["area"] != area:
                continue
            if rejected:
                cells = [_h(r.get("date") or "—"), *(_h(r.get(k)) for k in REJECTED_FIELDS)]
            else:
                note = f", {_h(n)}" if (n := r.get("status_note")) else ""
                status = f'<span class="s-{_h(r["status"])}">{_h(r["status"])}</span>{note}'
                where = _h(r.get("where")) + (f" · next: {_h(nxt)}" if (nxt := r.get("next")) else "")
                cells = [_h(r.get("date") or "—"), _h(r["title"]), status, _h(r.get("evidence")), where]
            rid = _h(r["id"])
            tds = "".join(f"<td>{c}</td>" for c in cells)
            out.append(f'    <tr id="{rid}"><td><a href="#{rid}">{rid}</a></td>{tds}</tr>')
        out.append("  </table></div>")
    out += ["</main>", "</body>", "</html>"]
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="arbiter ledger")
    ap.add_argument("action", choices=("list", "show", "render", "check"))
    ap.add_argument("id", nargs="?")
    ap.add_argument("--status", choices=STATUSES)
    ap.add_argument("--area", choices=list(AREAS))
    ap.add_argument("--since", help="YYYY-MM-DD")
    a = ap.parse_args(argv)
    rows = load()
    match a.action:
        case "list":
            for r in rows:
                if (a.status and r["status"] != a.status) or (a.area and r["area"] != a.area):
                    continue
                if a.since and not (r.get("date") and r["date"] >= a.since):
                    continue
                print(f"{r['id']}  {r['status']}  {r['title']}")
        case "show":
            if not (hit := next((r for r in rows if r["id"] == a.id), None)):
                raise ArbiterExit(2, f"arbiter: no ledger row {a.id}")
            print(json.dumps(hit, indent=2, ensure_ascii=False))
        case "render":
            RENDERED.write_text(render(rows))
            README.write_text(readme_with(rows, README.read_text()))
            PAGE.write_text(page(rows))
        case "check":
            errors = check(rows)
            for e in errors:
                print(e)
            stale = not RENDERED.exists() or RENDERED.read_text() != render(rows)
            if stale:
                print("docs/decisions.md is stale: run arbiter ledger render")
            if (readme := README.read_text()) != readme_with(rows, readme):
                stale = True
                print("README.md review techniques are stale: run arbiter ledger render")
            if not PAGE.exists() or PAGE.read_text() != page(rows):
                stale = True
                print("docs/lessons/ledger.html is stale: run arbiter ledger render")
            return 1 if errors or stale else 0
    return 0
