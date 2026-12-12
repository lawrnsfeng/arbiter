"""Print every sample name a checkout module exposes after one good and one failed order."""

import importlib
import sys

from prometheus_client import REGISTRY

mod = importlib.import_module(sys.argv[1])
mod.place_order(paid=True)
try:
    mod.place_order(paid=False)
except RuntimeError:
    pass
names = {s.name for fam in REGISTRY.collect() for s in fam.samples}
print("\n".join(sorted(n for n in names if n.startswith("checkout_"))))
