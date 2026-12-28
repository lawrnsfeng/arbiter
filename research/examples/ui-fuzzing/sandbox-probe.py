"""Q4: can Bombadil drive Chromium inside arbiter's bubblewrap sandbox (network off)?

Builds the sandbox argv with arbiter.sandbox.bwrap_argv(net=False), adds a read-only bind
for the Playwright Chromium (the sandbox puts a tmpfs over $HOME), then starts the fixture
server and a 20 s Bombadil run inside one sandboxed shell. Run from the repo root:
    uv run python research/examples/ui-fuzzing/sandbox-probe.py
"""

import subprocess
import sys
import tempfile
from pathlib import Path

from arbiter.sandbox import bwrap_argv

HERE = Path(__file__).resolve().parent
CHROME_DIR = Path.home() / ".cache/ms-playwright/chromium-1248"
BOMBADIL = Path.home() / ".cache/arbiter/bin/bombadil"


def probe(extra: list[str], label: str) -> int:
    with tempfile.TemporaryDirectory() as run:
        argv = bwrap_argv(Path(run), HERE, net=False)
        cut = argv.index("--clearenv")
        argv[cut:cut] = ["--ro-bind", str(CHROME_DIR), str(CHROME_DIR), "--ro-bind", str(HERE), str(HERE)]
        argv[-2:-2] = ["--setenv", "CHROME", str(CHROME_DIR / "chrome-linux64/chrome")]
        script = (
            "python3 -m http.server 8932 --bind 127.0.0.1 --directory app >/dev/null 2>&1 & sleep 1; "
            f"{BOMBADIL} browser test --headless {' '.join(extra)} --time-limit 20s "
            "--output-path /tmp/sbx http://127.0.0.1:8932 spec.ts 2>&1 | grep -E 'finished|Error|error:'; echo exit: ${PIPESTATUS[0]}"
        )
        print(f"--- {label}: bombadil browser test --headless {' '.join(extra)} (bwrap, --unshare-net)", flush=True)
        return subprocess.run([*argv, "bash", "-c", script], check=False).returncode


if __name__ == "__main__":
    probe([], "default Chromium sandbox")
    probe(["--no-sandbox"], "Chromium sandbox off")
    sys.exit(0)
