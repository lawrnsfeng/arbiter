"""What arbiter's state gate says about the same machines (run from the arbiter repo root with `uv run`)."""

import json
import sys

from arbiter import statecheck

for path in sys.argv[1:]:
    e = statecheck.enumerate_(json.load(open(path)))
    print(path, json.dumps(e["violations"]))
