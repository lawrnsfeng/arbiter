"""One option registry: every ARBITER_* setting, its flag, default and help, plus named presets.

The registry drives `arbiter run --help`, `arbiter options` and the option tables in README.md and the arbiter-review
skill. Precedence: flag > environment > --preset > repo .arbiter.toml > the user's default preset > built-in default.
Presets reach the run as environment variables (setdefault), so flags and the environment always win.
"""

import argparse
import json
import os
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from . import HOME, SKILLS, ArbiterExit


@dataclass(frozen=True, slots=True)
class Option:
    key: str
    default: str
    help: str
    choices: tuple[str, ...] = ()
    flag: str = ""
    scope: Literal["run", "eval", "install"] = "run"
    ledger: str = ""

    @property
    def env(self) -> str:
        return "ARBITER_" + self.key.upper()


ON_OFF = ("0", "1")
OPTIONS: dict[str, Option] = {
    o.key: o
    for o in (
        Option(
            "effort",
            "standard",
            "review depth: finders, panel, proof rungs",
            ("quick", "standard", "deep"),
            "--effort",
        ),
        Option(
            "decompose",
            "ocr",
            "how the diff is split into review units",
            ("ocr", "hier", "hier-split"),
            "--decompose",
        ),
        Option("harness", "omp", "agent harness", ("omp", "claude", "fake", "replay"), "--harness"),
        Option("record_dir", "", "record every agent reply here (key: role + prompt hash)", ledger="E-29"),
        Option("replay_dir", "", "replay recorded replies from here (harness replay)", ledger="E-29"),
        Option(
            "model", "", "finders, A0, SPEC (empty: omp role arbiter-finder, then smol, then Haiku)", flag="--model"
        ),
        Option(
            "verify_model",
            "",
            "verifier, proof agent, eval judge (empty: omp role arbiter-verify, then Sonnet)",
            flag="--verify-model",
        ),
        # Sonnet-class is the most expensive model arbiter calls by default
        Option("blocked_models", "opus,fable", "model-name parts refused (cost ceiling)", ledger="M-04"),
        Option("decide", "0", "one capped Opus decision call at the end", ON_OFF, "--decide"),
        Option("decide_model", "anthropic/claude-opus-5-5", "model of the decide call (Opus only)"),
        Option("decide_max_usd", "1.00", "cost cap of the decide call, [0.01, 5]"),
        Option("mine_fix_max_usd", "1", "cost cap of each evolve tick fix and review call, [0.01, 5]"),
        Option("finder_passes", "2", "per-unit finder passes", ("1", "2"), "--finder-passes", ledger="T-03"),
        Option("state", "enforce", "state-machine gate", ("enforce", "report", "off"), "--state"),
        Option(
            "state_max_targets",
            "20",
            "state targets modelled by agents, likeliest stateful first; stateless modules do not count",
            flag="--state-max-targets",
            ledger="A-30",
        ),
        Option(
            "gates",
            "enforce",
            "gates with no result withhold a pass",
            ("enforce", "report"),
            "--gates",
            ledger="A-18",
        ),
        Option("jobs", "8", "agent calls at once", flag="--jobs"),
        # 150: the existing cap (units.CHUNK); 75 is the §5 B=75 arm
        Option("unit_budget", "150", "churn per unit in hier modes"),
        Option("base_reads", "0", "finders may read the base checkout", ON_OFF, ledger="T-19"),
        Option("cochange", "0", "co-change neighbour map", ON_OFF, ledger="T-04"),
        Option("sast_candidates", "0", "unreported analyzer hits become verifier candidates", ON_OFF, ledger="T-01"),
        Option("diffcov", "0", "changed lines no test runs", ON_OFF, ledger="T-72"),
        Option("unslop", "1", "unslop-anything UI detector on changed TS/JS", ON_OFF, ledger="T-76"),
        Option(
            "unslop_wiring",
            "0",
            "links, fields, handlers and ids the PR drops (unslop-anything)",
            ON_OFF,
            ledger="T-76",
        ),
        Option(
            "uipbt",
            "0",
            "run e2e/bombadil UI specs on HEAD in the sandbox ([uipbt] serve, origin in .arbiter.toml)",
            ON_OFF,
            "--uipbt",
            ledger="T-77",
        ),
        Option("preset", "", "named preset; `none` disables presets", flag="--preset", ledger="A-29"),
        Option("cache", "~/.cache/arbiter", "tool cache; environment only", scope="install"),
        Option("judge", "auto", "eval judge", ("auto", "sonnet"), "--judge", "eval"),
        Option("clef_model", "clef", "Clef model name", scope="eval"),
        Option("clef_min_conf", "0.8", "minimum Clef confidence", scope="eval"),
        Option("review_from", "", "arbiter checkout that reviews (A/B arm)", flag="--review-from", scope="eval"),
    )
}
# environment variables arbiter sets for its own children; not options
INTERNAL = frozenset(
    {
        "ARBITER_ISSUES",
        "ARBITER_PREFLIGHT_OK",
        "ARBITER_COV_OUT",
        "ARBITER_COV_FILES",
        "ARBITER_OBSERVE",
        "ARBITER_OBSERVE_OUT",
        "ARBITER_FAKE_DIR",
    }
)
BUILTIN_PRESETS: dict[str, dict[str, str]] = {
    "balanced": {},
    "fast": {"effort": "quick", "finder_passes": "1", "state": "report", "gates": "report"},
    "thorough": {
        "effort": "deep",
        "base_reads": "1",
        "cochange": "1",
        "sast_candidates": "1",
        "diffcov": "1",
    },
}
REPO_FILE = ".arbiter.toml"
PRESET_NAME = re.compile(r"[A-Za-z0-9_-]+")
BEGIN, END = "<!-- options:begin (arbiter options render) -->", "<!-- options:end -->"
TARGETS = (HOME / "README.md", SKILLS / "arbiter-review" / "SKILL.md")
PRECEDENCE = (
    "Precedence: flag > environment > --preset > repo .arbiter.toml > your default preset > built-in default. "
    "Presets: balanced (built-in defaults), fast, thorough; arbiter preset list shows yours."
)

_APPLIED: dict[str, tuple[str, str]] = {}


def value(key: str) -> str:
    o = OPTIONS[key]
    v = os.environ.get(o.env, o.default)
    return str(Path(v).expanduser()) if key == "cache" else v


def user_file() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "arbiter" / "presets.toml"


def _load(path: Path) -> dict[str, Any]:
    try:
        return tomllib.loads(path.read_text())
    except FileNotFoundError:
        return {}
    except tomllib.TOMLDecodeError as e:
        raise ArbiterExit(2, f"arbiter: {path}: {e}") from None


def _table(data: dict[str, Any], key: str, source: Path) -> dict[str, Any]:
    t = data.get(key, {})
    if not isinstance(t, dict):
        raise ArbiterExit(2, f"arbiter: {source}: {key} must be a table")
    return t


def _check(source: str, items: dict[str, Any]) -> dict[str, str]:
    """Preset or repo option values, validated against the registry, as strings."""
    out = {}
    for k, v in items.items():
        if (o := OPTIONS.get(k)) is None:
            raise ArbiterExit(2, f"arbiter: {source}: unknown option {k}")
        if o.scope != "run" or k == "preset":
            raise ArbiterExit(2, f"arbiter: {source}: {k} cannot be set in a preset")
        if o.choices and str(v) not in o.choices:
            raise ArbiterExit(2, f"arbiter: {source}: {k} must be one of {', '.join(o.choices)}")
        out[k] = str(v)
    return out


def _preset(name: str, user: dict[str, Any], path: Path) -> dict[str, Any]:
    presets = _table(user, "presets", path)
    if name not in BUILTIN_PRESETS and name not in presets:
        raise ArbiterExit(2, f"arbiter: unknown preset {name} (arbiter preset list)")
    return BUILTIN_PRESETS.get(name, {}) | presets.get(name, {})


def apply(preset: str | None, repo: Path) -> None:
    """Export the chosen preset and the repo's .arbiter.toml as ARBITER_* defaults (never over a set variable)."""
    _APPLIED.clear()
    explicit = preset or os.environ.get("ARBITER_PRESET")
    if explicit == "none":
        return
    upath, rpath = user_file(), repo / REPO_FILE
    user, repo_data = _load(upath), _load(rpath)
    name = explicit or repo_data.get("preset") or user.get("default") or "balanced"
    src = f"preset {name}"
    values = {k: (v, src) for k, v in _check(src, _preset(name, user, upath)).items()}
    repo_opts = {k: (v, str(rpath)) for k, v in _check(str(rpath), _table(repo_data, "options", rpath)).items()}
    merged = {**repo_opts, **values} if explicit else {**values, **repo_opts}
    for k, (v, source) in merged.items():
        env = OPTIONS[k].env
        if env not in os.environ:
            os.environ[env] = v
            _APPLIED[k] = (v, source)


def applied() -> dict[str, dict[str, str]]:
    return {k: {"value": v, "source": s} for k, (v, s) in _APPLIED.items()}


def current() -> list[dict[str, str]]:
    rows = []
    for o in OPTIONS.values():
        source = _APPLIED[o.key][1] if o.key in _APPLIED else "env" if o.env in os.environ else "default"
        rows.append(
            {
                "key": o.key,
                "env": o.env,
                "flag": o.flag,
                "default": o.default,
                "choices": ",".join(o.choices),
                "scope": o.scope,
                "ledger": o.ledger,
                "help": o.help,
                "value": value(o.key),
                "source": source,
            }
        )
    return rows


def _code(v: str) -> str:
    return f"`{v}`" if v else ""


def render() -> str:
    out = [
        PRECEDENCE,
        "",
        "| Option | Flag | Env | Default | Values | Ledger | What |",
        "|---|---|---|---|---|---|---|",
    ]
    for o in OPTIONS.values():
        default = _code(o.default) or '`""`'
        cells = (o.key, _code(o.flag), _code(o.env), default, ", ".join(o.choices), o.ledger, o.help)
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def epilog() -> str:
    rows = (
        f"  {o.key:<16} {o.flag or '-':<16} {o.env:<26} default {o.default or '""'}  {o.help}"
        for o in OPTIONS.values()
        if o.scope == "run"
    )
    return "\n".join(["options (arbiter options shows current values):", *rows])


def with_block(text: str, path: Path) -> str:
    head, sep, rest = text.partition(BEGIN)
    _, sep2, tail = rest.partition(END)
    if not (sep and sep2):
        raise ArbiterExit(2, f"arbiter: {path} lacks the {BEGIN} … {END} markers")
    return f"{head}{BEGIN}\n{render()}\n{END}{tail}"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="arbiter options", description=PRECEDENCE)
    ap.add_argument("action", nargs="?", choices=("render", "check"))
    ap.add_argument("--repo", type=Path, default=Path())
    ap.add_argument("--preset")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    match a.action:
        case "render":
            for t in TARGETS:
                t.write_text(with_block(t.read_text(), t))
        case "check":
            stale = [t for t in TARGETS if (text := t.read_text()) != with_block(text, t)]
            for t in stale:
                print(f"arbiter: options table stale in {t} (arbiter options render)")
            return 1 if stale else 0
        case _:
            apply(a.preset, a.repo)
            rows = current()
            if a.json:
                print(json.dumps(rows, indent=1))
            else:
                kw, vw = max(len(r["key"]) for r in rows), max(len(r["value"]) for r in rows)
                for r in rows:
                    print(f"{r['key']:<{kw}}  {r['value'] or '""':<{vw}}  {r['source']}")
    return 0


def _write_user(data: dict[str, Any]) -> None:
    lines = [f"default = {json.dumps(data['default'])}"] if data.get("default") else []
    for name, values in data.get("presets", {}).items():
        lines += ["", f"[presets.{name}]", *(f"{k} = {json.dumps(str(v))}" for k, v in values.items())]
    path = user_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")


def preset_main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="arbiter preset", description=f"presets in {user_file()}")
    sub = ap.add_subparsers(dest="action", required=True)
    sub.add_parser("list")
    sub.add_parser("show").add_argument("name")
    sv = sub.add_parser("save", help="save NAME from --from BASE plus KEY=VALUE overrides")
    sv.add_argument("name")
    sv.add_argument("--default", action="store_true", help="also make it your default preset")
    sv.add_argument("--from", dest="base")
    sv.add_argument("values", nargs="*", metavar="KEY=VALUE")
    sub.add_parser("use", help="make NAME your default preset").add_argument("name")
    sub.add_parser("delete").add_argument("name")
    a = ap.parse_args(argv)
    path = user_file()
    user = _load(path)
    presets = user.setdefault("presets", {})
    match a.action:
        case "list":
            for name in [*BUILTIN_PRESETS, *(n for n in presets if n not in BUILTIN_PRESETS)]:
                kind = "built-in" if name in BUILTIN_PRESETS else "user"
                mark = "  (default)" if user.get("default") == name else ""
                values = " ".join(f"{k}={v}" for k, v in _preset(name, user, path).items())
                print(f"{name}  {kind}{mark}  {values}".rstrip())
        case "show":
            for k, v in _preset(a.name, user, path).items():
                print(f"{k} = {v}")
        case "save":
            if not PRESET_NAME.fullmatch(a.name) or a.name == "none":
                raise ArbiterExit(2, f"arbiter: preset name {a.name!r} must match [A-Za-z0-9_-]+ and not be none")
            base = _preset(a.base, user, path) if a.base else {}
            if bad := [kv for kv in a.values if "=" not in kv]:
                raise ArbiterExit(2, f"arbiter: expected KEY=VALUE, got {' '.join(bad)}")
            pairs = {k: v for k, _, v in (kv.partition("=") for kv in a.values)}
            presets[a.name] = _check(f"preset {a.name}", base | pairs)
            if a.default:
                user["default"] = a.name
            _write_user(user)
            print(f"saved preset {a.name} in {path}")
        case "use":
            _preset(a.name, user, path)
            user["default"] = a.name
            _write_user(user)
        case "delete":
            if a.name in BUILTIN_PRESETS:
                raise ArbiterExit(2, f"arbiter: {a.name} is a built-in preset")
            if presets.pop(a.name, None) is None:
                raise ArbiterExit(2, f"arbiter: unknown preset {a.name} (arbiter preset list)")
            if user.get("default") == a.name:
                del user["default"]
            _write_user(user)
    return 0
