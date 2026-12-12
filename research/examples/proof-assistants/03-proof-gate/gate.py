"""What a review gate can check mechanically about a Lean proof.

Usage: python gate.py FILE.lean THEOREM   (needs `lean` on PATH)
PASS needs: lean exits 0, and THEOREM uses only Lean's three standard axioms.
It cannot check that THEOREM states the intended property.
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

STANDARD = {"propext", "Classical.choice", "Quot.sound"}

src, thm = Path(sys.argv[1]), sys.argv[2]
with tempfile.TemporaryDirectory() as tmp:
    probe = Path(tmp) / src.name
    probe.write_text(src.read_text() + f"\n#print axioms {thm}\n")
    run = subprocess.run(["lean", str(probe)], capture_output=True, text=True)

out = run.stdout + run.stderr
m = re.search(rf"'{re.escape(thm)}' depends on axioms: \[(.*)\]", out)
axioms = {a.strip() for a in m.group(1).split(",")} if m else set()
extra = sorted(axioms - STANDARD)
if run.returncode != 0:
    verdict = f"FAIL lean exit {run.returncode} (proof does not check)"
elif extra:
    verdict = f"FAIL non-standard axioms {extra}"
else:
    verdict = f"PASS axioms {sorted(axioms)}"
print(f"{src.name} {thm}: {verdict}")
sys.exit(0 if verdict.startswith("PASS") else 1)
