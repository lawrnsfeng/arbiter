"""Which lines of py-both-states/pricing.py does arbiter's state gate require a test to execute? Run from the arbiter repo root."""
import shutil, sys
from pathlib import Path
sys.path.insert(0, ".")
sys.path.insert(0, "tests")
from arbiter import statecheck
from test_statecheck import _files
src = Path("research/examples/feature-flags/py-both-states/pricing.py").read_text()
wt = Path("/tmp/ff-wt"); shutil.rmtree(wt, ignore_errors=True); wt.mkdir()
files = _files(wt, {"pricing.py": src})
for t in statecheck.targets(wt, files):
    print(t["id"], t["path"], t["scope"], [f["qualname"] if isinstance(f, dict) else f for f in t["functions"]])
    for b in t["branches"]:
        print("  branch", b)
print("needed lines:", statecheck.needed_lines(statecheck.targets(wt, files), {}))
