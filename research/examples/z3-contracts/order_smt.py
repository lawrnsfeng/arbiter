"""Regenerate order3.smt2 and gstep.smt2 from arbiter's Order fixtures; run from the repo root:
uv run python research/examples/z3-contracts/order_smt.py > research/examples/z3-contracts/order_smt.out"""

import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "tests")
from arbiter import statecheck as sc  # noqa: E402
from test_statecheck import GUARDED, order  # noqa: E402

OUT = Path(__file__).parent


def z3(path: Path) -> str:
    return subprocess.run([str(sc.Z3), "-smt2", str(path)], capture_output=True, text=True).stdout


m = order()
for v in m["variables"]:
    v.pop("observe")
(OUT / "order3.smt2").write_text(sc.render_smt(m, 3, "base"))
print("=== z3 order3.smt2\n" + z3(OUT / "order3.smt2"))
d = Path(tempfile.mkdtemp())
print("=== bmc trace", [(s["action"], s["state"]) for v in sc.bmc(d, m, 3) for s in v["trace"]])
print("=== bmc k=2 (too short)", sc.bmc(d, m, 2))
g = order(GUARDED)
for v in g["variables"]:
    v.pop("observe")
print("=== guarded induct k =", sc.induct(d, g))
print("=== unguarded induct k =", sc.induct(d, m))
(OUT / "gstep.smt2").write_text(sc.render_smt(g, 1, "step"))
print("=== z3 gstep.smt2\n" + z3(OUT / "gstep.smt2"))
