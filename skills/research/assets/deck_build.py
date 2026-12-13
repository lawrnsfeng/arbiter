"""Build lessons decks in place and lint them.

    uv run --with pygments --with beautifulsoup4 python skills/research/assets/deck_build.py docs/lessons/<slug>.html

Each run, idempotent:
- replaces the deck's <style> with deck.css plus the subset JetBrains Mono fonts (OFL, fonts/OFL.txt) as data URIs,
  and its inline <script> with deck.js; a `<style data-extra>` block is kept as the deck's own additions;
- re-highlights every `<pre data-lang="...">` from its plain text with Pygments, one `<span class="ln">` per line;
  `data-hl`, `data-bad`, `data-ok`, `data-dim` take 1-based line lists ("3,5-7") and mark those lines;
  `data-file` (and optional `data-exit`) adds a caption bar; `data-term` styles it as a terminal;
- prints lint findings: code lines longer than the column allows, blocks with no `data-lang`, overlong blocks.

`--migrate` converts hand-highlighted decks: it keeps the lines that held a `hl` span, guesses `data-lang`, and drops
the old spans. `--check` exits 1 when any lint finding is an error.
"""

import argparse
import base64
import html
import json
import re
import sys
from pathlib import Path
from typing import cast

from bs4 import BeautifulSoup, Tag
from pygments.lexer import Lexer, RegexLexer, words
from pygments.lexers import get_lexer_by_name
from pygments.token import (
    Comment,
    Generic,
    Keyword,
    Literal,
    Name,
    Number,
    Operator,
    String,
    Text,
    Whitespace,
    _TokenType,
)

ASSETS = Path(__file__).parent
FONTS = (("Regular", 400, "normal"), ("Bold", 700, "normal"), ("Italic", 400, "italic"))
# longest code line that fits without wrapping, by the narrowest layout the block sits in
LIMITS = (("cols3", 34), ("steps", 34), ("compare", 58), ("cols", 58), ("grid", 58))
FULL_LIMIT = 108
MAX_LINES = 24
ALIAS = {
    "py": "python", "ts": "typescript", "js": "javascript", "rs": "rust", "sh": "bash", "shell": "bash",
    "smt2": "smt", "lean": "lean4", "rocq": "coq", "out": "text", "txt": "text", "proto": "protobuf",
    "yml": "yaml", "tlaplus": "tla",
}  # fmt: skip
LABEL = {
    "python": "Python", "typescript": "TypeScript", "javascript": "JavaScript", "go": "Go", "rust": "Rust",
    "json": "JSON", "yaml": "YAML", "toml": "TOML", "bash": "shell", "console": "terminal", "pycon": "Python REPL",
    "smt": "SMT-LIB", "tla": "TLA+", "lean4": "Lean 4", "coq": "Rocq", "protobuf": "Protobuf", "graphql": "GraphQL",
    "promql": "PromQL", "sql": "SQL", "diff": "diff", "text": "output", "ini": "INI", "http": "HTTP", "dot": "DOT",
}  # fmt: skip
TOKEN_CLASS: tuple[tuple[_TokenType, str], ...] = (
    (Comment.Preproc, "dec"),  # Rust #[attr], C #include: code, not commentary
    (Comment, "cm"),
    (String, "str"),
    (Number, "num"),
    (Keyword.Type, "ty"),
    (Keyword, "kw"),
    (Operator.Word, "kw"),
    (Name.Decorator, "dec"),
    (Name.Function, "fn"),
    (Name.Class, "ty"),
    (Name.Builtin, "bi"),
    (Name.Tag, "kw"),
    (Name.Attribute, "fn"),
    (Generic.Deleted, "del"),
    (Generic.Inserted, "ins"),
    (Generic.Prompt, "pr"),
    (Generic.Error, "err"),
    (Generic.Traceback, "err"),
    (Generic.Heading, "kw"),
    (Generic.Subheading, "kw"),
    (Generic.Strong, "em"),
    (Literal, "num"),
)


TLA_WORDS = (
    "EXTENDS", "VARIABLE", "VARIABLES", "CONSTANT", "CONSTANTS", "ASSUME", "THEOREM", "LET", "IN", "IF", "THEN",
    "ELSE", "CASE", "OTHER", "CHOOSE", "EXCEPT", "UNCHANGED", "ENABLED", "DOMAIN", "SUBSET", "UNION", "TRUE", "FALSE",
    "BOOLEAN", "WF_vars", "SF_vars", "INIT", "NEXT", "SPECIFICATION", "INVARIANT", "INVARIANTS", "PROPERTY",
    "PROPERTIES", "CHECK_DEADLOCK",
)  # fmt: skip


class TlaLexer(RegexLexer):
    """TLA+ as the state gate renders it (Pygments ships none)."""

    name = "TLA+"
    tokens = {  # noqa: RUF012 - Pygments reads this class attribute
        "root": [
            (r"\\\*.*$", Comment.Single),
            (r"\(\*", Comment.Multiline, "comment"),
            (r'"[^"]*"', String),
            (r"-{4,}\s*MODULE\b|-{4,}|={4,}", Keyword),
            (words(TLA_WORDS, suffix=r"\b"), Keyword),
            (r"\\(in|notin|union|intersect|subseteq|E|A|X|o)\b", Operator.Word),
            (r"/\\|\\/|<=>|=>|==|~>|\[\]|<>|'|~", Operator),
            (r"\b\d+\b", Number),
            (r"^[A-Za-z_][A-Za-z0-9_]*(?=\s*==)", Name.Function),
            (r"\s+", Whitespace),
            (r"[A-Za-z_][A-Za-z0-9_]*", Name),
            (r".", Text),
        ],
        "comment": [(r"\*\)", Comment.Multiline, "#pop"), (r"[^*]+|\*", Comment.Multiline)],
    }


def _lexer(lang: str) -> Lexer:
    if lang == "tla":
        return TlaLexer(stripnl=False, ensurenl=False)
    return get_lexer_by_name("scheme" if lang == "smt" else lang, stripnl=False, ensurenl=False)


def _cls(ttype: _TokenType) -> str | None:
    return next((c for t, c in TOKEN_CLASS if ttype in t), None)


def highlight(text: str, lang: str) -> list[str]:
    """One HTML string per source line, with token spans closed at each line end."""
    lines: list[list[str]] = [[]]
    # some lexers (Bash Session) drop a last line that has no newline
    for ttype, value in _lexer(lang).get_tokens(text + "\n"):
        cls = _cls(ttype)
        for i, part in enumerate(value.split("\n")):
            if i:
                lines.append([])
            if part:
                esc = html.escape(part, quote=False)
                lines[-1].append(f'<span class="{cls}">{esc}</span>' if cls else esc)
    while len(lines) > text.count("\n") + 1:
        lines.pop()
    return ["".join(x) for x in lines]


def parse_lines(spec: str | None) -> set[int]:
    out: set[int] = set()
    for part in (spec or "").replace(" ", "").split(","):
        if m := re.fullmatch(r"(\d+)(?:-(\d+))?", part):
            lo, hi = int(m[1]), int(m[2] or m[1])
            out |= set(range(lo, hi + 1))
    return out


def format_lines(ns: set[int]) -> str:
    runs: list[list[int]] = []
    for n in sorted(ns):
        if runs and n == runs[-1][1] + 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return ",".join(f"{a}" if a == b else f"{a}-{b}" for a, b in runs)


def guess_lang(text: str) -> str:
    rules = (
        (r"^\s*\(declare-|\(check-sat\)|\(assert ", "smt"),
        (r"-{4,}\s*MODULE|^\s*VARIABLES?\b|\\in \{|UNCHANGED", "tla"),
        (r"^\s*(theorem|lemma|def|structure|inductive)\b.*:=|:= by\b|#print axioms", "lean4"),
        (r"^\s*(Theorem|Lemma|Inductive|Definition|Proof\.|Qed\.)", "coq"),
        (r"^\s*\$ ", "console"),
        (r"^\s*(func |package \w+)", "go"),
        (r"^\s*(fn |let mut |impl |use std|#\[)", "rust"),
        (r"^\s*(def |class \w+.*:$|import \w+$|from \w+ import|@\w+|assert )", "python"),
        (r"^\s*(export |import .* from |const |let |interface |type \w+ =|test\(|describe\()", "typescript"),
        (r"^\s*[{\[]\s*\"", "json"),
        (r"^\s*syntax = \"proto|^\s*message \w+ \{", "protobuf"),
    )
    return next((lang for rx, lang in rules if re.search(rx, text, re.MULTILINE)), "text")


def _old_marks(pre: Tag) -> set[int]:
    """1-based lines that hold a hand-written `hl` span (migration)."""
    marks: set[int] = set()
    line = 1
    for node in pre.descendants:
        if isinstance(node, Tag):
            if "hl" in (node.get("class") or []):
                body = node.get_text().rstrip("\n")
                marks |= set(range(line, line + body.count("\n") + 1))
        else:
            line += str(node).count("\n")
    return marks


# ---------------------------------------------------------------- JSON viewer

JSON_TOKEN = re.compile(
    r'\s+|(?P<str>"(?:\\.|[^"\\])*")|(?P<num>-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|(?P<lit>true|false|null)'
    r"|(?P<punct>[{}\[\]:,])|(?P<ell>\.\.\.|…)"
)
type JsonNode = tuple[str, object]  # ("obj", [(key|None, node)]) | ("arr", [node]) | ("ell", None) | (kind, raw)


def json_tokens(text: str) -> list[tuple[str, str]] | None:
    """Tokens of a JSON excerpt; `...` stands for elided members or values. None when it is not JSON-like."""
    out, pos = [], 0
    while pos < len(text):
        m = JSON_TOKEN.match(text, pos)
        if not m:
            return None
        pos = m.end()
        if m.lastgroup:
            out.append((m.lastgroup, m.group()))
    return out


def json_parse(tokens: list[tuple[str, str]]) -> list[JsonNode] | None:
    """Every top-level value (JSONL gives several). Tolerates elisions and an excerpt that ends unclosed."""
    pos = 0

    def peek() -> tuple[str, str] | None:
        return tokens[pos] if pos < len(tokens) else None

    def take() -> tuple[str, str]:
        nonlocal pos
        pos += 1
        return tokens[pos - 1]

    def value() -> JsonNode:
        kind, raw = take()
        if kind == "ell":
            return ("ell", None)
        if raw in "{[" and kind == "punct":
            close = "}" if raw == "{" else "]"
            items: list[tuple[str | None, JsonNode]] = []
            # an excerpt may cut the closer off, or close an outer level first: stop at any closer
            while (t := peek()) is not None and t[1] not in "}]":
                if t[1] == ",":
                    take()
                    continue
                key = None
                # keys are allowed in arrays too: an excerpt that dropped "{" still shows "name": value
                if t[0] == "str" and pos + 1 < len(tokens) and tokens[pos + 1][1] == ":":
                    key = take()[1]
                    take()
                items.append((key, value() if peek() is not None else ("ell", None)))
            if (t := peek()) is not None and t[1] == close:
                take()
            return ("obj" if raw == "{" else "arr", items)
        if kind in ("str", "num", "lit"):
            return (kind, raw)
        raise ValueError(f"unexpected {raw}")

    nodes = []
    try:
        while (t := peek()) is not None:
            if t[1] in ",}]":  # separators, and closers left over from an excerpt
                take()
                continue
            nodes.append(value())
    except (ValueError, IndexError):
        return None
    return nodes or None


def json_html(node: JsonNode, key: str | None, depth: int, *, open_depth: int, marks: set[str], last: bool) -> str:
    comma = "" if last else '<span class="jp">,</span>'
    mark = " mark" if key is not None and json.loads(key) in marks else ""
    k = f'<span class="jk">{html.escape(key)}</span><span class="jp">: </span>' if key is not None else ""
    kind, payload = node
    if kind == "ell":
        return f'<div class="jl{mark}">{k}<span class="ell">…</span></div>'
    if kind in ("obj", "arr"):
        items = cast(list[tuple[str | None, JsonNode]], payload)
        o, c = ("{", "}") if kind == "obj" else ("[", "]")
        if not items:
            return f'<div class="jl{mark}">{k}<span class="jp">{o}{c}</span>{comma}</div>'
        real = sum(n[0] != "ell" for _, n in items)
        count = f"{real} {'key' if kind == 'obj' else 'item'}{'' if real == 1 else 's'}"
        body = "".join(
            json_html(n, kk, depth + 1, open_depth=open_depth, marks=marks, last=i == len(items) - 1)
            for i, (kk, n) in enumerate(items)
        )
        op = " open" if depth < open_depth else ""
        return (
            f'<details class="jn"{op}><summary class="jl{mark}" data-close="{c}">{k}<span class="jp">{o}</span>'
            f'<span class="jc">{count}</span></summary><div class="jb">{body}</div>'
            f'<div class="jl"><span class="jp">{c}</span>{comma}</div></details>'
        )
    cls = {"str": "str", "num": "num", "lit": "kw"}[kind]
    return f'<div class="jl{mark}">{k}<span class="{cls}">{html.escape(str(payload))}</span>{comma}</div>'


def json_viewer(pre: Tag, text: str) -> str | None:
    """A collapsible tree for a JSON (or JSONL, or elided excerpt) block; None when the text is not JSON-like."""
    tokens = json_tokens(text)
    if not tokens:
        return None
    open_depth = int(str(pre.get("data-open") or 3))
    marks = {x.strip() for x in str(pre.get("data-keys") or "").split(",") if x.strip()}
    top: list[tuple[str | None, JsonNode]]
    if (nodes := json_parse(tokens)) is not None:
        top = [(None, n) for n in nodes]
    elif (wrapped := json_parse([("punct", "{"), *tokens])) is not None and wrapped[0][0] == "obj":
        # the excerpt starts inside an object: show its members without inventing the outer brace
        top = cast(list[tuple[str | None, JsonNode]], wrapped[0][1]) + [(None, n) for n in wrapped[1:]]
    else:
        return None
    tree = "".join(
        json_html(n, k, 0, open_depth=open_depth, marks=marks, last=i == len(top) - 1) for i, (k, n) in enumerate(top)
    )
    keep = {k: str(pre[k]) for k in ("data-file", "data-open", "data-keys", "data-exit") if pre.has_attr(k)}
    src_attrs = " ".join(f'{k}="{html.escape(v)}"' for k, v in keep.items())
    src = f'<pre data-lang="json" {src_attrs} hidden>{html.escape(text, quote=False)}</pre>'
    name = html.escape(keep.get("data-file") or "JSON")
    exit_code = keep.get("data-exit")
    chip = ""
    if exit_code is not None:
        chip = f' <span class="chip {"ok" if exit_code == "0" else "bad"}">exit {html.escape(exit_code)}</span>'
    tools = (
        '<span class="jtools"><button type="button" data-json="open">expand</button>'
        '<button type="button" data-json="close">collapse</button></span>'
    )
    cap = f'<figcaption><span class="file">{name}</span><span>JSON{chip} {tools}</span></figcaption>'
    return f'<figure class="codebox json">{cap}<div class="jsonview">{tree}</div>{src}</figure>'


def build_pre(soup: BeautifulSoup, pre: Tag, migrate: bool) -> None:
    text = pre.get_text()
    marks = {k: parse_lines(str(pre.get(f"data-{k}") or "")) for k in ("hl", "bad", "ok", "dim")}
    if migrate and not pre.get("data-lang"):
        marks["hl"] |= _old_marks(pre)
        pre["data-lang"] = guess_lang(text)
    lines = text.split("\n")
    # drop blank edge lines, shifting the marks with them
    lead = next((i for i, x in enumerate(lines) if x.strip()), len(lines))
    lines = lines[lead:]
    while lines and not lines[-1].strip():
        lines.pop()
    marks = {k: {n - lead for n in v if 0 < n - lead <= len(lines)} for k, v in marks.items()}
    lang = ALIAS.get(str(pre["data-lang"]), str(pre["data-lang"]))
    if lang == "json" and (viewer := json_viewer(pre, "\n".join(lines))) is not None:
        target = pre.parent if isinstance(pre.parent, Tag) and "codebox" in (pre.parent.get("class") or []) else pre
        target.replace_with(BeautifulSoup(viewer, "html.parser"))
        return
    rendered = highlight("\n".join(lines), lang)
    body = []
    for i, line in enumerate(rendered, 1):
        cls = " ".join(
            ["ln"] + [n for k, n in (("hl", "hl"), ("bad", "hl-bad"), ("ok", "hl-ok"), ("dim", "dim")) if i in marks[k]]
        )
        body.append(f'<span class="{cls}">{line}</span>')
    attrs = {"class": "code", "data-lang": str(pre["data-lang"]), "data-label": LABEL.get(lang, lang)}
    for k in ("hl", "bad", "ok", "dim"):
        if marks[k]:
            attrs[f"data-{k}"] = format_lines(marks[k])
    for k in ("data-file", "data-exit", "data-term", "data-limit"):
        if pre.has_attr(k):
            attrs[k] = str(pre[k])
    attr_html = " ".join(f'{k}="{html.escape(v)}"' for k, v in attrs.items())
    new_pre = f"<pre {attr_html}><code>" + "\n".join(body) + "</code></pre>"
    exit_code = attrs.get("data-exit")
    chip = ""
    if exit_code is not None:
        chip = f' <span class="chip {"ok" if exit_code == "0" else "bad"}">exit {html.escape(exit_code)}</span>'
    name = html.escape(attrs.get("data-file") or attrs["data-label"])
    cap = f'<figcaption><span class="file">{name}</span><span>{attrs["data-label"]}{chip}</span></figcaption>'
    new_pre = f'<figure class="codebox">{cap}{new_pre}</figure>'
    target = pre.parent if isinstance(pre.parent, Tag) and "codebox" in (pre.parent.get("class") or []) else pre
    target.replace_with(BeautifulSoup(new_pre, "html.parser"))


def css() -> str:
    faces = []
    for name, weight, style in FONTS:
        data = base64.b64encode((ASSETS / "fonts" / f"JetBrainsMono-{name}.subset.woff2").read_bytes()).decode()
        faces.append(
            f'@font-face{{font-family:"JetBrains Mono";font-weight:{weight};font-style:{style};font-display:block;'
            f'src:url(data:font/woff2;base64,{data}) format("woff2")}}'
        )
    return (
        "/* JetBrains Mono, SIL Open Font License 1.1 (skills/research/assets/fonts/OFL.txt) */\n"
        + "\n".join(faces)
        + "\n"
        + (ASSETS / "deck.css").read_text()
    )


def limit_for(pre: Tag) -> int:
    if pre.has_attr("data-limit"):
        return int(str(pre["data-limit"]))
    for parent in pre.parents:
        classes = (parent.get("class") or []) if isinstance(parent, Tag) else []
        for name, n in LIMITS:
            if name in classes:
                return n
    return FULL_LIMIT


def lint(soup: BeautifulSoup) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for si, sec in enumerate(soup.select("main.deck > section"), 1):
        for pre in sec.find_all("pre"):
            if pre.has_attr("hidden"):  # a JSON viewer keeps its source here
                continue
            where = f"slide {si} ({pre.get('data-file') or pre.get('data-lang') or 'pre'})"
            if not pre.get("data-lang"):
                out.append(("error", f"{where}: no data-lang"))
                continue
            lines = pre.get_text().split("\n")
            lim = limit_for(pre)
            long = [(i, len(x)) for i, x in enumerate(lines, 1) if len(x) > lim]
            if long:
                shown = ", ".join(f"L{i}={n}" for i, n in long[:6])
                out.append(("error", f"{where}: {len(long)} line(s) over {lim} chars ({shown})"))
            if len(lines) > MAX_LINES:
                out.append(("warn", f"{where}: {len(lines)} lines (over {MAX_LINES}); trim with ... or split"))
    return out


def build(path: Path, migrate: bool) -> list[tuple[str, str]]:
    soup = BeautifulSoup(path.read_text(), "html.parser")
    head = soup.head
    assert head is not None, f"{path}: no <head>"
    for style in head.find_all("style"):
        if not style.has_attr("data-extra"):
            style.decompose()
    new_style = soup.new_tag("style")
    new_style.string = css()
    head.append(new_style)
    for script in soup.find_all("script"):
        if not script.has_attr("src"):
            script.decompose()
    script = soup.new_tag("script")
    script.string = (ASSETS / "deck.js").read_text()
    assert soup.body is not None
    soup.body.append(script)
    for pre in soup.select("main.deck pre"):
        if pre.get("data-lang") or migrate:
            build_pre(soup, pre, migrate)
    path.write_text(soup.decode(formatter="minimal"))
    return lint(BeautifulSoup(path.read_text(), "html.parser"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("decks", nargs="+", type=Path)
    ap.add_argument("--migrate", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    errors = 0
    for path in a.decks:
        findings = build(path, a.migrate)
        errors += sum(level == "error" for level, _ in findings)
        print(f"{path}: {len(findings)} finding(s)")
        for level, msg in findings:
            print(f"  {level}: {msg}")
    sys.exit(1 if a.check and errors else 0)


if __name__ == "__main__":
    main()
