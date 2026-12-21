"""Detect gates (build, lint, type, test) and analyzers per language; parse their diagnostics."""

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Literal, TypedDict, Unpack

from . import HOME, ArbiterExit, options
from .model import Lang, ToolKind, ToolSpec
from .units import project_root

CACHE = Path(options.value("cache"))
BIN = CACHE / "bin"
SEMGREP_RULES = CACHE / "semgrep"
# pinned upstream tools (docs/upstream.json; `arbiter upstream check` reports drift)
UPSTREAM = {u["name"]: u for u in json.loads((HOME / "docs" / "upstream.json").read_text())}
# name -> (installer, package); installed into CACHE, never into the reviewed project
EPHEMERAL = {
    "ruff": ("uv", "ruff"),
    "bandit": ("uv", "bandit"),
    "semgrep": ("uv", "semgrep"),
    "staticcheck": ("go", "honnef.co/go/tools/cmd/staticcheck@latest"),
    "gosec": ("go", "github.com/securego/gosec/v2/cmd/gosec@latest"),
    "everystate": ("cargo", "everystate@0.4.6 --features sqlite"),  # TLA+ checker for the state gate (ledger T-39)
    # TS/JS parser for the state gate, run as a subprocess (ledger T-48); venv: the pinned packages
    "tsparse": ("venv", "tree-sitter==0.27.0 tree-sitter-typescript==0.23.2"),
    # test-name reader for `arbiter behaviours` (ledger PL-08); venv: the pinned packages
    "testnames": (
        "venv",
        "tree-sitter==0.27.0 tree-sitter-rust==0.24.2 tree-sitter-go==0.25.0 tree-sitter-typescript==0.23.2",
    ),
    # SMT solver for the state gate's symbolic rungs (ledger T-43); the release keeps libz3 beside the binary.
    # zip: "<url> <sha256>", the digest GitHub lists for the asset
    "z3": (
        "zip",
        "https://github.com/Z3Prover/z3/releases/download/z3-5.3.3/z3-5.3.3-x64-glibc-2.39.zip "
        "d56f60b06f432f33de5810f7f1a384a339131f361e2d54d08ea83eea14326880",
    ),
    # structural linter (ledger MA-10, MA-11)
    "deslop-please": ("cargo", f"deslop-please@{UPSTREAM['deslop-please']['tag'].lstrip('v')}"),
    # UI detector and wiring recorder (ledger T-76); npm: launchers in NPM_LAUNCHERS
    "unslop-anything": ("npm", f"unslop-anything@{UPSTREAM['unslop-anything']['tag'].lstrip('v')}"),
}
# npm package -> launcher name in BIN -> script inside the package
NPM_LAUNCHERS = {
    "unslop-anything": {
        "unslop-anything": "skills/unslop-anything/scripts/detect.js",
        "unslop-wiring": "skills/unslop-anything/scripts/record.js",
    }
}
INSTALLED = ("golangci-lint", "govulncheck", "cargo-deny")
SEMGREP_PACKS = {Lang.PYTHON: "p/python", Lang.RUST: "p/rust", Lang.TYPESCRIPT: "p/typescript"}
MARKER = {Lang.PYTHON: "pyproject.toml", Lang.GO: "go.mod", Lang.RUST: "Cargo.toml", Lang.TYPESCRIPT: "package.json"}
PY_TEST_FILE = re.compile(r"(^|/)(test_[^/]*|[^/]*_test)\.py$")
TS_TEST_FILE = re.compile(r"(^|/)(__tests__/.*|[^/]*\.(test|spec)\.[cm]?[jt]sx?)$")
GOLANGCI_CONFIG = re.compile(r"\.golangci\.(ya?ml|toml|json)")
ESLINT_CONFIG = re.compile(r"(eslint\.config\.[cm]?[jt]s|\.eslintrc(\.\w+)?)")

type Reader = Callable[[str], str | None]


class Diagnostic(TypedDict):
    path: str
    line: int
    msg: str
    rule: str | None


@dataclass(frozen=True, slots=True)
class Project:
    """One project root of one language, as the detectors see it at HEAD."""

    tree: set[str]
    read: Reader
    root: str
    changed: list[str]  # changed files, relative to root
    affected: list[str]  # affected test files, relative to root

    def path(self, p: str) -> str:
        return f"{self.root}/{p}" if self.root else p

    def has(self, p: str) -> bool:
        return self.path(p) in self.tree

    def any_name(self, rx: re.Pattern[str]) -> bool:
        return any(rx.fullmatch(PurePosixPath(p).name) for p in self.tree)


def _rel(files: list[str], root: str) -> list[str]:
    return [f.removeprefix(f"{root}/") if root else f for f in files]


class _SpecExtras(TypedDict, total=False):
    """ToolSpec's optional keys, as _spec's keyword arguments."""

    source: str
    needs: str
    parse: str
    net: bool


def _spec(name: str, kind: ToolKind, cmd: list[str], **extra: Unpack[_SpecExtras]) -> ToolSpec:
    return ToolSpec(name=name, kind=kind, cmd=cmd, **extra)


def _semgrep(lang: Lang, files: list[str]) -> ToolSpec:
    pack = SEMGREP_PACKS[lang]
    rules = SEMGREP_RULES / f"{pack.replace('/', '-')}.yml"
    return _spec(
        f"semgrep {pack}",
        ToolKind.ANALYZER,
        [
            "semgrep",
            "scan",
            "--config",
            str(rules),
            "--json",
            "--dataflow-traces",
            "--metrics=off",
            "--disable-version-check",
            *files,
        ],
        parse="semgrep",
        needs="semgrep",
    )


def _toml(text: str | None, path: str) -> dict[str, Any]:
    try:
        return tomllib.loads(text or "")
    except tomllib.TOMLDecodeError as e:
        print(f"arbiter: {path} is not valid TOML ({e}); its tool settings are ignored", file=sys.stderr)
        return {}


def _declares(pyproject: dict[str, Any], package: str) -> bool:
    """Whether `package` is a dependency anywhere in pyproject (project, optional or dependency groups)."""
    proj = pyproject.get("project", {})
    specs = [
        *proj.get("dependencies", []),
        *(d for ds in proj.get("optional-dependencies", {}).values() for d in ds),
        *(d for ds in pyproject.get("dependency-groups", {}).values() for d in ds if isinstance(d, str)),
        *pyproject.get("tool", {}).get("uv", {}).get("dev-dependencies", []),
    ]
    # the whole distribution name: "ruff>=0.5" declares ruff, "ruff-lsp" does not
    return any(re.match(rf"{re.escape(package)}(?![\w.-])", s.strip(), re.IGNORECASE) for s in specs)


def _python(p: Project) -> list[ToolSpec]:
    pyproject = _toml(p.read(p.path("pyproject.toml")), p.path("pyproject.toml"))
    tool = pyproject.get("tool", {})
    out: list[ToolSpec] = []
    if _declares(pyproject, "ruff") or 'name = "ruff"' in (p.read(p.path("uv.lock")) or ""):
        out.append(_spec("ruff", ToolKind.LINT, ["uv", "run", "ruff", "check", "--output-format=concise", *p.changed]))
    elif "ruff" in tool or p.has("ruff.toml") or p.has(".ruff.toml"):
        out.append(_spec("ruff", ToolKind.LINT, ["ruff", "check", "--output-format=concise", *p.changed], needs="ruff"))
    if "mypy" in tool or p.has("mypy.ini"):
        out.append(_spec("mypy", ToolKind.TYPE, ["uv", "run", "mypy", *p.changed]))
    if "pyright" in tool or p.has("pyrightconfig.json"):
        out.append(_spec("pyright", ToolKind.TYPE, ["uv", "run", "pyright", *p.changed]))
    if any(PY_TEST_FILE.search(f) for f in p.tree):
        out.append(_spec("pytest", ToolKind.TEST, ["uv", "run", "pytest", "-q", "-x", *p.affected]))
    out.append(
        _spec("bandit", ToolKind.ANALYZER, ["bandit", "-f", "json", "-q", *p.changed], parse="bandit", needs="bandit")
    )
    out.append(_semgrep(Lang.PYTHON, p.changed))
    return out


def _go(p: Project) -> list[ToolSpec]:
    pkgs = sorted({f"./{PurePosixPath(a).parent}" for a in p.affected}) or ["./..."]
    out = [
        _spec("go build", ToolKind.BUILD, ["go", "build", "./..."]),
        _spec("go vet", ToolKind.TYPE, ["go", "vet", "./..."]),
    ]
    if p.any_name(GOLANGCI_CONFIG):
        out.append(_spec("golangci-lint", ToolKind.LINT, ["golangci-lint", "run"], source="installed"))
    else:
        out.append(_spec("staticcheck", ToolKind.LINT, ["staticcheck", "./..."], needs="staticcheck"))
    if any(f.endswith("_test.go") for f in p.tree):
        out.append(_spec("go test", ToolKind.TEST, ["go", "test", "-count=1", *pkgs]))
    out.append(
        _spec("gosec", ToolKind.ANALYZER, ["gosec", "-fmt=json", "-quiet", "./..."], parse="gosec", needs="gosec")
    )
    out.append(
        _spec(
            "govulncheck",
            ToolKind.ANALYZER,
            ["govulncheck", "-json", "./..."],
            parse="raw",
            net=True,
            source="installed",
        )
    )
    return out


def _rust(p: Project) -> list[ToolSpec]:
    out = [
        _spec("clippy", ToolKind.TYPE, ["cargo", "clippy", "--all-targets", "--locked", "--message-format=short"]),
        _spec("rustfmt", ToolKind.LINT, ["cargo", "fmt", "--check"]),
        _spec("cargo test", ToolKind.TEST, ["cargo", "test", "--locked"]),
    ]
    if p.has("deny.toml"):
        out.append(
            _spec(
                "cargo-deny", ToolKind.ANALYZER, ["cargo", "deny", "check"], parse="raw", net=True, source="installed"
            )
        )
    out.append(_semgrep(Lang.RUST, p.changed))
    return out


LOCK_TO_PM = (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lock", "bun"), ("bun.lockb", "bun"))


def _package_manager(p: Project) -> str:
    return next((pm for lock, pm in LOCK_TO_PM if p.has(lock)), "npm")


def ts_runner(script: str) -> Literal["vitest", "jest", "node"] | None:
    """The test runner a package.json `test` script invokes, as far as the gate can drive it."""
    if "vitest" in script:
        return "vitest"
    if "jest" in script:
        return "jest"
    if re.match(r"\s*node\s+(.*\s)?--test\b", script):
        return "node"
    return None


def _typescript(p: Project) -> list[ToolSpec]:
    pm = _package_manager(p)
    out: list[ToolSpec] = []
    if p.has("tsconfig.json"):
        out.append(_spec("tsc", ToolKind.TYPE, ["npx", "--no-install", "tsc", "--noEmit", "-p", "."]))
    if p.any_name(ESLINT_CONFIG):
        out.append(
            _spec("eslint", ToolKind.LINT, ["npx", "--no-install", "eslint", "-f", "json", *p.changed], parse="eslint")
        )
    try:
        manifest = json.loads(p.read(p.path("package.json")) or "{}")
    except json.JSONDecodeError:
        manifest = {}
    scripts = manifest.get("scripts") if isinstance(manifest, dict) else None
    test = scripts.get("test") if isinstance(scripts, dict) else None
    if test:
        runner = ts_runner(test) if isinstance(test, str) else None
        if runner == "vitest" and p.affected:
            cmd = ["npx", "--no-install", "vitest", "run", *p.affected]
        elif runner == "jest" and p.affected:
            cmd = ["npx", "--no-install", "jest", *p.affected]
        else:
            cmd = [pm, "test"]
        out.append(_spec(f"{pm} test", ToolKind.TEST, cmd))
    out.append(_semgrep(Lang.TYPESCRIPT, p.changed))
    if options.value("unslop") == "1" and (ui := [f for f in p.changed if not TS_TEST_FILE.search(f)]):
        # T-76: the UI detector; it skips files it cannot read (plain .ts modules)
        out.append(
            _spec(
                "unslop-anything",
                ToolKind.LINT,
                ["unslop-anything", "--json", *ui],
                needs="unslop-anything",
                parse="unslop",
            )
        )
    for s in out:
        s.setdefault("pm", pm)
    return out


DETECTORS: dict[Lang, Callable[[Project], list[ToolSpec]]] = {
    Lang.PYTHON: _python,
    Lang.GO: _go,
    Lang.RUST: _rust,
    Lang.TYPESCRIPT: _typescript,
}


def detect(tree: set[str], read: Reader, changed: dict[str, list[str]], affected: list[str]) -> list[ToolSpec]:
    """tree: HEAD paths; read(path): file text at HEAD or None; changed: lang -> changed file paths;
    affected: test files from codegraph (may be empty). Returns tool specs whose cmd runs from `root`."""
    out: list[ToolSpec] = []
    for lang_name, files in changed.items():
        if lang_name not in DETECTORS:
            continue
        lang = Lang(lang_name)
        roots: dict[str, list[str]] = {}
        for f in files:
            roots.setdefault(project_root(f, tree, (MARKER[lang],)), []).append(f)
        for root, fs in sorted(roots.items()):
            aff = [a for a in _rel([a for a in affected if a.startswith(root)], root) if a]
            for s in DETECTORS[lang](Project(tree, read, root, _rel(fs, root), aff)):
                s["lang"], s["root"] = lang, root
                s.setdefault("source", "ephemeral" if s.get("needs") else "project")
                out.append(s)
    return out


def resolve(spec: ToolSpec) -> ToolSpec:
    """Mark a spec available or not, now that ephemeral tools may be installed."""
    if needs := spec.get("needs"):
        spec["available"] = (BIN / needs).exists()
        if spec["available"]:
            spec["cmd"] = [str(BIN / spec["cmd"][0]), *spec["cmd"][1:]]
    else:
        spec["available"] = shutil.which(spec["cmd"][0], path=os.environ.get("PATH")) is not None
    return spec


def _install_zip(name: str, url: str, sha256: str) -> str | None:
    """Download a release zip, check its digest, unpack it into CACHE/name and link its bin/<name> into BIN; None or
    the error text."""
    import hashlib
    import urllib.request
    import zipfile

    dl, dst = CACHE / "dl" / f"{name}.zip", CACHE / name
    dl.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(url, timeout=300) as r:
            data = r.read()
        if (got := hashlib.sha256(data).hexdigest()) != sha256:
            return f"sha256 {got} does not match the pinned {sha256}"
        dl.write_bytes(data)
        shutil.rmtree(dst, ignore_errors=True)
        with zipfile.ZipFile(dl) as z:
            z.extractall(dst)
            members = [m for m in z.namelist() if m.endswith(f"/bin/{name}")]
        if len(members) != 1:
            return f"expected one */bin/{name} in the archive, found {len(members)}"
        exe = (dst / members[0].lstrip("/")).resolve()
        if not exe.is_relative_to(dst.resolve()) or not exe.is_file():
            return f"archive member {members[0]} is outside {dst}"
        exe.chmod(0o755)
        (BIN / name).unlink(missing_ok=True)
        (BIN / name).symlink_to(exe)
    except (OSError, zipfile.BadZipFile) as e:
        return str(e)
    return None


def _install_venv(name: str, pkgs: str, env: dict[str, str]) -> str | None:
    """Build a venv at CACHE/name with the pinned packages and put a launcher for its python at BIN/name; None or the
    error tail."""
    venv = CACHE / name
    for cmd in (
        ["uv", "venv", "--quiet", "--clear", "--python", "3.13", str(venv)],
        ["uv", "pip", "install", "--quiet", "--python", str(venv / "bin" / "python"), *pkgs.split()],
    ):
        try:
            p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=900)
        except OSError as e:  # uv not on PATH
            return str(e)
        if p.returncode:
            return p.stderr.strip()[-300:]
    # a launcher, not a symlink: Python finds pyvenv.cfg beside the path it was started by, so a link in BIN would
    # start the base interpreter without the venv's packages
    (BIN / name).unlink(missing_ok=True)
    (BIN / name).write_text(f'#!/bin/sh\nexec {shlex.quote(str(venv / "bin" / "python"))} "$@"\n')
    (BIN / name).chmod(0o755)
    return None


def _install_npm(name: str, pkg: str, env: dict[str, str]) -> str | None:
    """npm-install the pinned package into CACHE/name and put a node launcher per script at BIN/<launcher>; None or
    the error text."""
    prefix = CACHE / name
    try:
        p = subprocess.run(
            ["npm", "install", "--silent", "--no-audit", "--no-fund", "--prefix", str(prefix), pkg],
            env=env,
            capture_output=True,
            text=True,
            timeout=900,
        )
    except (OSError, subprocess.TimeoutExpired) as e:  # npm not on PATH, or a hung registry
        return str(e)
    if p.returncode:
        return p.stderr.strip()[-300:]
    pkg_dir = prefix / "node_modules" / pkg.rpartition("@")[0]
    for launcher, script in NPM_LAUNCHERS[name].items():
        if not (pkg_dir / script).is_file():
            return f"{script} not in the package"
        (BIN / launcher).unlink(missing_ok=True)
        (BIN / launcher).write_text(f'#!/bin/sh\nexec node {shlex.quote(str(pkg_dir / script))} "$@"\n')
        (BIN / launcher).chmod(0o755)
    return None


def prefetch(log: Callable[[str], None], *, only: frozenset[str] | None = None) -> dict[str, str]:
    """Install ephemeral analyzers into CACHE (network on, outside the reviewed repo). Returns name -> version.
    `only`: install just these EPHEMERAL names (no semgrep packs, no INSTALLED versions)."""
    BIN.mkdir(parents=True, exist_ok=True)
    SEMGREP_RULES.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "UV_TOOL_DIR": str(CACHE / "uvtools"), "UV_TOOL_BIN_DIR": str(BIN), "GOBIN": str(BIN)}
    versions = {}
    for name, (installer, pkg) in EPHEMERAL.items():
        if only is not None and name not in only:
            continue
        marker = CACHE / "installed" / name
        # cargo, zip, venv and npm installs record their spec, so a changed spec (version, features) reinstalls once
        stale = installer in ("cargo", "zip", "venv", "npm") and (not marker.exists() or marker.read_text() != pkg)
        if stale or not (BIN / name).exists():
            match installer:
                case "uv":
                    cmd = ["uv", "tool", "install", "--quiet", pkg]
                case "go":
                    cmd = ["go", "install", pkg]
                case "cargo":  # --root CACHE installs into CACHE/bin, which is BIN
                    cmd = ["cargo", "install", "--quiet", "--locked", "--root", str(CACHE), *pkg.split()]
                case _:
                    cmd = []
            if cmd:
                try:
                    p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=900)
                    err = p.stderr.strip()[-300:] if p.returncode else None
                except OSError as e:  # the installer (uv, go, cargo) is not on PATH
                    err = str(e)
            elif installer == "venv":
                err = _install_venv(name, pkg, env)
            elif installer == "npm":
                err = _install_npm(name, pkg, env)
            else:
                err = _install_zip(name, *pkg.split())
            if err is not None:
                log(f"prefetch {name} failed: {err}")
                continue
            if installer in ("cargo", "zip", "venv", "npm"):
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.write_text(pkg)
        # venv and npm launchers do not answer --version for the package; the pinned spec names what is installed
        versions[name] = pkg if installer in ("venv", "npm") else _version([str(BIN / name)])
    if only is not None:
        return versions
    for pack in SEMGREP_PACKS.values():
        dst = SEMGREP_RULES / f"{pack.replace('/', '-')}.yml"
        if dst.exists():
            continue
        if subprocess.run(
            ["curl", "-sfL", "--max-time", "120", "-o", str(dst), f"https://semgrep.dev/c/{pack}"], capture_output=True
        ).returncode:
            dst.unlink(missing_ok=True)
            log(f"prefetch semgrep rules {pack} failed")
    versions |= {name: _version([name]) for name in INSTALLED if shutil.which(name)}
    return versions


def main(argv: list[str]) -> int:
    """`arbiter tools install NAME...`: install pinned ephemeral tools now and print each binary's path."""
    ap = argparse.ArgumentParser(prog="arbiter tools")
    sub = ap.add_subparsers(dest="action", required=True)
    sub.add_parser("install", help="install ephemeral tools into the cache").add_argument("names", nargs="+")
    a = ap.parse_args(argv)
    if bad := [n for n in a.names if n not in EPHEMERAL]:
        raise ArbiterExit(2, f"arbiter: unknown tool {', '.join(bad)} (one of {', '.join(EPHEMERAL)})")
    prefetch(lambda m: print(m, file=sys.stderr), only=frozenset(a.names))
    missing = False
    for n in a.names:
        if (BIN / n).exists():
            print(BIN / n)
        else:
            missing = True
    return 1 if missing else 0


def _version(cmd: list[str]) -> str:
    for flag in ("--version", "-version", "version"):
        try:
            p = subprocess.run([*cmd, flag], capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if p.returncode == 0 and (lines := (p.stdout or p.stderr).strip().splitlines()):
            return lines[0][:80]
    return "unknown"


DIAG_RE = re.compile(
    r"^\s*(?:Diff in )?(?P<path>[^\s:()][^:()]*?)"
    r"(?::(?P<line>\d+)(?::\d+)?|\((?P<line2>\d+),\d+\))\s*(?:[:\-]\s*)?(?P<msg>.*)$"
)
HAS_EXT = re.compile(r"\.\w+$")
LINT_CODE = re.compile(r"([A-Z]{1,4}\d{3,4})\b")
LINT_TAG = re.compile(r"\(([a-z][\w-]+)\)$")


def _repo_path(path: str, wt: str, root: str) -> str:
    """A tool-reported path made repo-relative (tools run from the project root inside the worktree)."""
    path = path.removeprefix(wt.rstrip("/") + "/").removeprefix("./")
    return f"{root}/{path}" if root and not path.startswith(f"{root}/") else path


def diagnostics(spec: ToolSpec, stdout: str, stderr: str, wt: str) -> list[Diagnostic]:
    """Gate output as repo-relative diagnostics."""
    root = spec.get("root", "")

    def diag(path: str, line: int, msg: str, rule: str | None) -> Diagnostic:
        return Diagnostic(path=_repo_path(path, wt, root), line=line, msg=msg.strip()[:300], rule=rule)

    if spec.get("parse") == "eslint":
        try:
            return [
                diag(f["filePath"], m.get("line") or 0, m.get("message", ""), m.get("ruleId"))
                for f in json.loads(stdout or "[]")
                for m in f.get("messages", [])
            ]
        except (json.JSONDecodeError, TypeError, KeyError):
            return []
    if spec.get("parse") == "unslop":
        try:
            return [
                diag(f["file"], f["line"], f"{f['message']} Fix: {f['fix']}", f["rule"])
                for f in json.loads(stdout or "{}").get("findings", [])
                if f.get("severity") in ("critical", "noticeable")
            ]
        except (json.JSONDecodeError, TypeError, KeyError, AttributeError):
            return []
    out = []
    for ln in (*stdout.splitlines(), *stderr.splitlines()):
        if (m := DIAG_RE.match(ln)) and HAS_EXT.search(m["path"]):
            msg = m["msg"]
            rule = c[1] if (c := LINT_CODE.match(msg)) else t[1] if (t := LINT_TAG.search(msg)) else None
            out.append(diag(m["path"], int(m["line"] or m["line2"]), msg, rule))
    return out


def analyzer_hits(spec: ToolSpec, stdout: str, wt: str) -> list[Diagnostic]:
    """Findings of semgrep, bandit or gosec JSON output, as repo-relative diagnostics."""
    try:
        data = json.loads(stdout or "{}")
    except json.JSONDecodeError:
        return []
    match spec.get("parse"):
        case "semgrep":
            rows = [
                (r["path"], r["start"]["line"], r.get("check_id"), r.get("extra", {}).get("message", ""))
                for r in data.get("results", [])
            ]
        case "bandit":
            rows = [
                (r["filename"], r["line_number"], r.get("test_id"), r.get("issue_text", ""))
                for r in data.get("results", [])
            ]
        case "gosec":
            rows = [
                (r["file"], int(str(r["line"]).split("-")[0]), r.get("rule_id"), r.get("details", ""))
                for r in data.get("Issues") or []
            ]
        case _:
            rows = []
    root = spec.get("root", "")
    return [
        Diagnostic(path=_repo_path(path, wt, root), line=int(line), rule=rule, msg=str(msg)[:300])
        for path, line, rule, msg in rows
    ]
