"""Proof integrity for changed Lean and Rocq files (ledger T-58 P1).

A proof assistant accepts a file whose theorems rest on `sorry`, a custom axiom or `Admitted`, so exit 0 alone proves
nothing. The gate appends `#print axioms T` (Lean) or `Print Assumptions T.` (Rocq) for every theorem of a changed
file, runs the checker in the sandbox, and fails a theorem that uses an axiom outside Lean's three standard ones or
that Rocq does not report closed. It cannot check that a theorem states the intended property (research §03).
"""

import re
from typing import NamedTuple

STANDARD = frozenset({"propext", "Classical.choice", "Quot.sound"})
LEAN_DECL = re.compile(
    r"^\s*(?:@\[[^\]]*\]\s*)?(?:(?:private|protected|noncomputable|nonrec)\s+)*(?:theorem|lemma)\s+([^\s:({\[]+)"
)
LEAN_NAMESPACE = re.compile(r"^\s*(namespace|section)\b\s*(\S*)")
LEAN_END = re.compile(r"^\s*end\b")
# a name may hold primes (`foo'`): it runs to the quote that precedes the axiom phrase
LEAN_AXIOMS = re.compile(
    r"(?:^|\s)'(\S+?)' (?:depends on axioms: \[([^\]]*)\]|does not depend on any axioms)", re.MULTILINE
)
LEAN_ERROR = re.compile(r"^(?:[^\n]*?):(\d+):\d+: error:?\s*(.*)$", re.MULTILINE)
ROCQ_DECL = re.compile(r"^\s*(?:Theorem|Lemma|Corollary|Proposition|Fact|Remark)\s+([\w']+)")
# an interactive module (`Module M.`, `Module M (X : T) : S.`) qualifies names; `Module M := N.` opens nothing
ROCQ_MODULE = re.compile(r"^\s*Module\s+(?!Type\b)(?:(?:Import|Export)\s+)?([\w']+)(?![^.]*:=)[^.]*\.\s*$")
ROCQ_SECTION = re.compile(r"^\s*Section\s+[\w']+\s*\.")
ROCQ_END = re.compile(r"^\s*End\s+[\w']+\s*\.")
ROCQ_ERROR = re.compile(r'^File "[^"]*", line (\d+), characters [^\n]*\nError:\s*(.*)$', re.MULTILINE)
# Verilog shares the .v suffix: a Rocq file has vernacular commands
ROCQ_HINT = re.compile(r"^\s*(?:Require|From|Theorem|Lemma|Definition|Inductive|Fixpoint)\b", re.MULTILINE)
ADMITTED = re.compile(r"\bAdmitted\s*\.")
MARK = "arbiter-assumptions "
DONE = "arbiter-probe-done "
# the checker could not load the project's dependencies, as a checker error line (Lean `file:l:c: error:`, lake
# `error:`, Rocq `Error:`). The reviewed file can print such a line itself, so a match never passes it (see failures)
ENV_ERROR = re.compile(
    r"^(?:\S+:\d+:\d+: )?(?:error|Error):\s*(?:unknown module prefix|object file .* does not exist|unknown package"
    r"|Cannot find a physical path bound to logical path|Unable to locate library|Cannot load)",
    re.MULTILINE,
)
# what a static read of the file shows is unproven, for when the checker gave no result
LEAN_STATIC = re.compile(r"\bsorry\b|\badmit\b|^\s*axiom\s", re.MULTILINE)
ROCQ_STATIC = re.compile(r"\bAdmitted\s*\.|\badmit\b|^\s*(?:Axiom|Parameter|Conjecture)\s", re.MULTILINE)
COMMENT = re.compile(r"--[^\n]*|/-.*?-/|\(\*.*?\*\)", re.DOTALL)


class Failure(NamedTuple):
    line: int
    span: tuple[int, int]  # lines whose change makes the failure this diff's
    claim: str


def theorems(text: str, lean: bool) -> list[tuple[str, int, int]]:
    """(qualified name, first line, last line) of each theorem; a theorem ends where the next one starts."""
    found: list[tuple[str, int]] = []
    scopes: list[str] = []
    for n, line in enumerate(text.splitlines(), 1):
        if not lean:
            if m := ROCQ_MODULE.match(line):
                scopes.append(m[1])
            elif ROCQ_SECTION.match(line):
                scopes.append("")  # a section does not qualify names
            elif ROCQ_END.match(line) and scopes:
                scopes.pop()
            elif m := ROCQ_DECL.match(line):
                found.append((".".join([*filter(None, scopes), m[1]]), n))
            continue
        if m := LEAN_NAMESPACE.match(line):
            scopes.append(m[2] if m[1] == "namespace" else "")
        elif LEAN_END.match(line) and scopes:
            scopes.pop()
        elif m := LEAN_DECL.match(line):
            found.append((".".join([*filter(None, scopes), m[1]]), n))
    last = len(text.splitlines())
    return [
        (name, start, (found[i + 1][1] - 1) if i + 1 < len(found) else last) for i, (name, start) in enumerate(found)
    ]


def is_rocq(text: str) -> bool:
    return bool(ROCQ_HINT.search(text))


def probe(text: str, lean: bool, nonce: str) -> str:
    """The file with an axiom query appended for each theorem, then a line printing `nonce`, which the reviewed file
    cannot know: its presence shows the queries ran to the end. Line numbers of the original stay valid."""
    names = [t[0] for t in theorems(text, lean)]
    if lean:
        return text + "\n" + "".join(f"#print axioms {n}\n" for n in names) + f'#print "{DONE}{nonce}"\n'
    queries = "".join(f'Goal True. idtac "{MARK}{n}". Abort.\nPrint Assumptions {n}.\n' for n in names)
    return text + "\n" + queries + f'Goal True. idtac "{DONE}{nonce}". Abort.\n'


def static(text: str, lean: bool) -> list[Failure]:
    """Lines that declare an axiom or leave a proof open, read without running the checker (comments skipped)."""
    code = COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m[0]), text)
    rx = LEAN_STATIC if lean else ROCQ_STATIC
    lines = sorted({code.count("\n", 0, m.start()) + 1 for m in rx.finditer(code)})
    src = text.splitlines()
    return [Failure(n, (n, n), f"`{src[n - 1].strip()[:80]}` leaves a proof open or adds an axiom") for n in lines]


def lean_axioms(out: str) -> dict[str, list[str]]:
    """Theorem name -> axioms, from `#print axioms` output."""
    return {m[1]: [a.strip() for a in m[2].split(",") if a.strip()] if m[2] else [] for m in LEAN_AXIOMS.finditer(out)}


def rocq_assumptions(out: str) -> dict[str, list[str]]:
    """Theorem name -> assumptions (axioms, section variables) from `Print Assumptions` output; [] when closed."""
    found: dict[str, list[str]] = {}
    name = None
    for line in out.splitlines():
        if MARK in line:
            name = line.split(MARK, 1)[1].strip().strip('"')
            found[name] = []
        elif name and (m := re.match(r"^([\w'.]+) :", line)):
            found[name].append(m[1])
    return found


def _file_errors(text: str, out: str, lean: bool, *, env: bool) -> tuple[dict[int, Failure], bool]:
    """Checker errors inside the file (line -> failure) and whether the checker reported any error at all. An error
    past the original lines is the probe's own query (a name it could not resolve), not the proof's; with `env`,
    dependency-load errors are left out too."""
    whole = (1, len(text.splitlines()))
    reported = list((LEAN_ERROR if lean else ROCQ_ERROR).finditer(out))
    found = {
        int(m[1]): Failure(int(m[1]), whole, f"proof does not check: {m[2].strip()[:200]}")
        for m in reported
        if int(m[1]) <= whole[1] and not (env and ENV_ERROR.search(m[0]))
    }
    return found, bool(reported)


def _verdict(name: str, span: tuple[int, int], axioms: list[str], lean: bool) -> Failure | None:
    """A theorem's failure from its axiom result, or None when it rests on nothing but the allowed axioms."""
    if lean and (bad := sorted(set(axioms) - STANDARD)):
        why = "`sorry` (sorryAx)" if "sorryAx" in bad else f"non-standard axioms {', '.join(bad)}"
        return Failure(span[0], span, f"theorem {name} is unproven: it depends on {why}")
    if not lean and axioms:
        claim = f"theorem {name} is not closed under the global context: it assumes {', '.join(axioms)}"
        return Failure(span[0], span, claim)
    return None


def _theorem_failures(text: str, out: str, lean: bool, *, unresolved: str | None) -> dict[int, Failure]:
    """Each theorem's failure from the axiom results; a theorem with no result fails with "could not check" when
    `unresolved` gives the reason, and is skipped when it is None."""
    used = lean_axioms(out) if lean else rocq_assumptions(out)
    found: dict[int, Failure] = {}
    for name, start, end in theorems(text, lean):
        if (axioms := used.get(name)) is not None:
            if fl := _verdict(name, (start, end), axioms, lean):
                found[start] = fl
        elif unresolved:
            found[start] = Failure(start, (start, end), f"could not check {name}: {unresolved} its axiom query")
    return found


def failures(text: str, out: str, exit_code: int, lean: bool, nonce: str) -> list[Failure] | None:
    """What the checker's output says is wrong with a probed file. A theorem with no axiom result fails (closed).
    None only when the checker reports a dependency-load error and neither its output nor a static read of the file
    shows any other failure."""
    done = f"{DONE}{nonce}" in out
    if exit_code and not done and ENV_ERROR.search(out):
        # the reviewed file may have printed the dependency error itself: every other failure still counts
        errors, _ = _file_errors(text, out, lean, env=True)
        found = errors | _theorem_failures(text, out, lean, unresolved=None) | {f.line: f for f in static(text, lean)}
        return sorted(found.values()) or None
    errors, reported = _file_errors(text, out, lean, env=False)
    # the checker stopped at an error in the file: that whole-file failure already covers the unchecked theorems
    unresolved = (
        None
        if errors and not done
        else "the checker printed no axiom result for"
        if done
        else "the checker stopped before"
    )
    found = _theorem_failures(text, out, lean, unresolved=unresolved) | errors
    if exit_code and not reported:
        found[1] = Failure(1, (1, len(text.splitlines())), f"proof checker exits {exit_code}: {out.strip()[-200:]}")
    return sorted(found.values())


def admitted(text: str) -> list[Failure]:
    """Rocq proofs closed with `Admitted`: the theorem becomes an axiom and the file still compiles."""
    return [
        Failure(n, (n, n), "proof ends in `Admitted`: the theorem is assumed, not proved")
        for n, line in enumerate(text.splitlines(), 1)
        if ADMITTED.search(line)
    ]
