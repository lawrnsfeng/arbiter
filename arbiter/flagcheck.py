"""Flag keys read in code against the repo's flag registry (ledger T-63e).

Ported from research/examples/feature-flags/flag-registry/flagcheck.py; the four rules are unchanged: an unknown key
read in code, a temporary flag with no owner, a temporary flag with no expiry, and an expired temporary flag still
read. A registry is a list of {key, kind, owner, expires} objects or a flagd file ({"flags": {key: {...}}}).
"""

import datetime
import json
import re
from pathlib import Path
from typing import Any, TypedDict

from .triggers import FLAG_CALL

# OpenFeature evaluation calls in Python (snake_case) and TypeScript (camelCase) with a literal key
CALL = re.compile(
    r"\b(?:get|Get)_?(?:boolean|string|integer|float|number|object)_?(?:value|details)(?:_async)?\(\s*[\"']([^\"']+)[\"']",
    re.IGNORECASE,
)
# triggers.FLAG_CALL's methods (LaunchDarkly variation, isEnabled helpers), with the first string-literal argument
KEY_CALL = re.compile(FLAG_CALL.pattern + r"""\s*["'`]([^"'`]+)["'`]""")
PERMANENT = {"kill-switch", "permission"}  # long-lived by design (Hodgson; Unleash flag types)
CODE = frozenset({".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".rs"})
REGISTRY_NAMES = re.compile(r"(^|.*\.)flags\.json$|^feature-flags\.json$|\.flagd\.json$")
MAX_JSON = 1_000_000  # bytes; a registry is small, lockfiles and fixtures are not


class Flag(TypedDict):
    key: str
    kind: str
    owner: str | None
    expires: str | None
    malformed: str  # why the entry's values are unusable ("" when they are fine)


class Diagnostic(TypedDict):
    path: str
    line: int  # 0: the registry file, as a whole
    key: str
    msg: str


def load(path: Path) -> list[Flag] | None:
    """The flags of a registry file, or None when the file is not a registry."""
    try:
        data: Any = json.loads(path.read_text(errors="replace"))
    except (OSError, ValueError, RecursionError):  # RecursionError: deeply nested repo JSON
        return None
    fields = {"key", "kind", "owner", "expires"}
    if isinstance(data, list) and data and all(isinstance(f, dict) and fields <= f.keys() for f in data):
        return [_flag(f["key"], f["kind"], f["owner"], f["expires"]) for f in data]
    if isinstance(data, dict) and isinstance(flags := data.get("flags"), dict):
        top = data["metadata"] if isinstance(data.get("metadata"), dict) else {}
        out = []
        for key, f in flags.items():
            # flagd: flag-level metadata overrides the flag set's
            own = f.get("metadata") if isinstance(f, dict) else None
            meta = {**top, **own} if isinstance(own, dict) else top
            out.append(_flag(key, meta.get("kind", "release"), meta.get("owner"), meta.get("expires")))
        return out
    return None


def _flag(key: object, kind: object, owner: object, expires: object) -> Flag:
    """A registry entry; values of the wrong JSON type (registry data is repo input) mark it malformed."""
    wrong = [
        name
        for name, v, optional in (
            ("key", key, False),
            ("kind", kind, False),
            ("owner", owner, True),
            ("expires", expires, True),
        )
        if not isinstance(v, str) and not (optional and v is None)
    ]
    problems = [f"{w} must be a string" for w in wrong]
    if isinstance(expires, str) and expires and not _iso_date(expires):
        problems.append("expires must be an ISO date (YYYY-MM-DD)")
    return Flag(
        key=key if isinstance(key, str) else json.dumps(key),
        kind=kind if isinstance(kind, str) else "",
        owner=owner if isinstance(owner, str) else None,
        expires=expires if isinstance(expires, str) else None,
        malformed=", ".join(problems),
    )


def _iso_date(text: str) -> bool:
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return False
    return True


def discover(wt: Path, tracked: list[str]) -> Path | None:
    """The first registry among the tracked files: a flags.json-style name first, then any JSON with a top-level
    "flags" object."""
    named = sorted(p for p in tracked if REGISTRY_NAMES.search(Path(p).name))
    rest = sorted(p for p in tracked if p.endswith(".json") and p not in named)
    for p in [*named, *rest]:
        if (wt / p).is_file() and (wt / p).stat().st_size <= MAX_JSON and load(wt / p) is not None:
            return wt / p
    return None


def keys(line: str) -> list[str]:
    """Flag keys read on one line, in order, each once."""
    return list(dict.fromkeys([*CALL.findall(line), *(m.group(m.re.groups) for m in KEY_CALL.finditer(line))]))


def _expired(expires: object, today: datetime.date) -> bool:
    """Registry data is repo input: a malformed date (a number, a bad string) is not an expiry."""
    if not isinstance(expires, str):
        return False
    try:
        return datetime.date.fromisoformat(expires) < today
    except ValueError:
        return False


type Uses = dict[str, list[tuple[str, int]]]


def _scan(files: list[Path]) -> Uses:
    """Flag key -> (path, line) of each read, in file and line order."""
    used: Uses = {}
    for path in sorted(files):
        if path.suffix in CODE:
            for n, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
                for key in keys(line):
                    used.setdefault(key, []).append((str(path), n))
    return used


def _entry_rules(reg: str, f: Flag, used: Uses, today: datetime.date) -> list[Diagnostic]:
    """The registry rules for one entry: malformed values, no owner, no expiry, expired and still read."""
    key = f["key"]
    if f["malformed"]:
        return [Diagnostic(path=reg, line=0, key=key, msg=f"flag {key!r} is malformed: {f['malformed']}")]
    out = []
    if not f["owner"]:
        out.append(Diagnostic(path=reg, line=0, key=key, msg=f"flag {key!r} has no owner"))
    if f["kind"] in PERMANENT:
        return out
    if not f["expires"]:
        out.append(Diagnostic(path=reg, line=0, key=key, msg=f"{f['kind']} flag {key!r} has no expiry date"))
    elif _expired(f["expires"], today) and key in used:
        at, n = used[key][0]
        msg = f"{f['kind']} flag {key!r} expired {f['expires']} and is still read"
        out.append(Diagnostic(path=at, line=n, key=key, msg=msg))
    return out


def check(registry: Path, files: list[Path], today: datetime.date) -> list[Diagnostic]:
    """Registry rule violations for the flags read in `files` (paths as given)."""
    flags = {f["key"]: f for f in load(registry) or []}
    used = _scan(files)
    msg = "unknown flag {!r}: not in the registry, so it always evaluates to the default"
    out = [
        Diagnostic(path=where[0][0], line=where[0][1], key=key, msg=msg.format(key))
        for key, where in used.items()
        if key not in flags
    ]
    for f in flags.values():
        out += _entry_rules(str(registry), f, used, today)
    return out


def render(d: Diagnostic) -> str:
    return f"{d['path']}:{d['line']}: {d['msg']}" if d["line"] else f"{d['path']}: {d['msg']}"
