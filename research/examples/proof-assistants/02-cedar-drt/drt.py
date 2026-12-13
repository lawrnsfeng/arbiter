"""Differential random testing (DRT) of overlap.py against the proven Lean model.

Usage: python drt.py v1|v2|v3   (needs `lean` on PATH)
"""

import random
import subprocess
import sys
from pathlib import Path

import overlap

CASES = 2000
impl = getattr(overlap, f"overlaps_{sys.argv[1]}")
rng = random.Random(16)
cases = [tuple(rng.randint(-4, 4) for _ in range(4)) for _ in range(CASES)]

here = Path(__file__).parent
run = subprocess.run(
    ["lean", "--run", str(here / "Spec.lean")],
    input="".join(f"{a} {b} {c} {d}\n" for a, b, c, d in cases),
    capture_output=True, text=True, check=True,
)
model = [line == "1" for line in run.stdout.splitlines()[-CASES:]]  # earlier lines: #print axioms

bad = [(c, m) for c, m in zip(cases, model) if impl((c[0], c[1]), (c[2], c[3])) != m]
print(f"{sys.argv[1]}: {CASES} cases, {len(bad)} disagree with the Lean model")
def key(x):  # show non-empty ranges first, then the smallest numbers
    alo, ahi, blo, bhi = x[0]
    return (alo >= ahi or blo >= bhi, sum(map(abs, x[0])))


for (alo, ahi, blo, bhi), m in sorted(set(bad), key=key)[:3]:
    print(f"  a=[{alo},{ahi}) b=[{blo},{bhi}): model {m}, code {not m}")
sys.exit(1 if bad else 0)
