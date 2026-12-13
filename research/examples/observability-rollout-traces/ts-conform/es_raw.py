"""Show everystate's raw verdict (exit code and JSON) on trace 4 of the buggy run, for two models of the same code."""

import json
import subprocess
import sys
from pathlib import Path

sys.argv = ["check.py", "traces-buggy.json", "faithful"]
exec(Path("check.py").read_text().split("traces, model =")[0])  # reuse machine() and GUARDS, not the run part
trace = json.loads(Path("traces-buggy.json").read_text())[3]
for model in ("optimistic", "faithful"):
    d = Path("es") / model
    d.mkdir(parents=True, exist_ok=True)
    (d / "trace4.jsonl").write_text("".join(json.dumps(s) + "\n" for s in trace))
    tla, cfg = statecheck.render_tla(machine(GUARDS[model]))
    (d / "Order.tla").write_text(tla)
    (d / "Order.cfg").write_text(cfg)
    p = subprocess.run(
        [str(statecheck.CHECKER), "conform", "-json", "-stutter", "-trace", "trace4.jsonl", "-config", "Order.cfg", "Order.tla"],
        cwd=d, capture_output=True, text=True,
    )
    print(f"## {model}: everystate conform exit {p.returncode}\n{p.stdout.strip()}")
