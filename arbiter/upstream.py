"""Pinned upstream tools (docs/upstream.json) against their latest releases.

`arbiter upstream check` exits 1 when a pin lags its repo's latest release, 2 when `gh` fails. Bump procedure:
1. edit `tag` and `commit` in docs/upstream.json (`gh api repos/<repo>/commits/<tag> --jq .sha`);
2. `arbiter tools install <name>`;
3. `deslop-please --lang py --json` on arbiter; compare the count with the baseline in
   research/research-deslop-unslop.md §1 (10 diagnostics on 2026-12-22);
4. open a PR.
"""

import argparse
import subprocess

from . import ArbiterExit
from .tools import UPSTREAM


def drift(pins: list[dict[str, str]], latest: dict[str, str]) -> list[str]:
    """Names whose pinned tag differs from the latest release tag."""
    return [p["name"] for p in pins if latest.get(p["name"]) != p["tag"]]


def _latest(repo: str) -> str:
    cmd = ["gh", "api", f"repos/{repo}/releases/latest", "--jq", ".tag_name"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ArbiterExit(2, f"arbiter: gh api repos/{repo}/releases/latest: {str(e)[:200]}") from e
    if p.returncode:
        raise ArbiterExit(2, f"arbiter: gh api repos/{repo}/releases/latest: {p.stderr.strip()[:200]}")
    return p.stdout.strip()


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="arbiter upstream")
    ap.add_argument("action", choices=("check",))
    ap.parse_args(argv)
    pins = list(UPSTREAM.values())
    latest = {p["name"]: _latest(p["repo"]) for p in pins}
    drifting = drift(pins, latest)
    width = max(len(p["name"]) for p in pins)
    for p in pins:
        print(f"{p['name']:<{width}}  {p['tag']}  {latest[p['name']]}  {'DRIFT' if p['name'] in drifting else 'ok'}")
    return 1 if drifting else 0
