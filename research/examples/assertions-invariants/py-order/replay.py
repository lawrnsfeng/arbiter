"""Replay the state gate's counterexample (model.out) on a real Order class with the generated invariants installed.

Usage: python replay.py order_buggy|order_fixed
"""

import importlib
import json
import sys

import icontract

import order_invariants

mod = importlib.import_module(sys.argv[1])
Order = order_invariants.install(mod.Order)
trace = json.load(open("model.out"))[0]["trace"]
o = Order()
for step in trace[1:]:
    try:
        getattr(o, step["action"])()
        print(f"{step['action']:7} ok        paid={o.paid} shipped={o.shipped}")
    except ValueError as e:  # the code's own guard refused the call
        print(f"{step['action']:7} refused   {e}; paid={o.paid} shipped={o.shipped}")
    except icontract.ViolationError as e:
        print(f"{step['action']:7} VIOLATION {e}")
        sys.exit(1)
print(f"final state paid={o.paid} shipped={o.shipped} (assertions enabled: {__debug__})")
