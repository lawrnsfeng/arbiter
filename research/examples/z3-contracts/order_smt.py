import sys, subprocess, tempfile
from pathlib import Path
sys.path.insert(0, "tests")
from arbiter import statecheck as sc
from test_statecheck import order, GUARDED
m = order()
for v in m["variables"]: v.pop("observe")
base = sc.render_smt(m, 3, "base")
print("=== BASE k=3"); print(base)
Path("/tmp/z3l/order3.smt2").write_text(base)
print("=== z3"); print(subprocess.run([str(sc.Z3), "-smt2", "/tmp/z3l/order3.smt2"], capture_output=True, text=True).stdout)
d = Path(tempfile.mkdtemp())
print("=== bmc trace", [(s["action"], s["state"]) for v in sc.bmc(d, m, 3) for s in v["trace"]])
print("=== bmc k=2 (too short)", sc.bmc(d, m, 2))
g = order(GUARDED)
for v in g["variables"]: v.pop("observe")
print("=== guarded induct k =", sc.induct(d, g))
print("=== unguarded induct k =", sc.induct(d, m))
step = sc.render_smt(g, 1, "step")
print("=== STEP k=1 guarded"); print(step)
Path("/tmp/z3l/gstep.smt2").write_text(step)
print(subprocess.run([str(sc.Z3), "-smt2", "/tmp/z3l/gstep.smt2"], capture_output=True, text=True).stdout)
