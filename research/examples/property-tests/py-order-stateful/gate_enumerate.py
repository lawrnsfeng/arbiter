"""What arbiter's state gate says about the same machines (run from the arbiter repo root with `uv run`).
Prints each violation's trace one step per line: action, then the state after it."""

import json
import sys
from pathlib import Path

from arbiter import statecheck

for path in sys.argv[1:]:
    e = statecheck.enumerate_(json.load(open(path)))
    if not e["violations"]:
        print(f"{Path(path).name}: no violations")
    for v in e["violations"]:
        print(f"{Path(path).name}: {v['kind']} {v['name']}")
        for s in v["trace"]:
            print(f"  {s['action'] or 'init':<7} {json.dumps(s['state'])}")
