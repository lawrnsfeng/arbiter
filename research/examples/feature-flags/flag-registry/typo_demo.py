"""Turn new-checkout on in the flag service and call the buggy and fixed code."""

import sys

from openfeature import api
from openfeature.provider.in_memory_provider import InMemoryFlag, InMemoryProvider

api.set_provider(InMemoryProvider({"new-checkout": InMemoryFlag("on", {"on": True, "off": False})}))
for pkg in ("app", "app_fixed"):
    sys.path.insert(0, pkg)
    import checkout

    print(f"{pkg}: flag new-checkout is on, checkout_flow() -> {checkout.checkout_flow()!r}")
    sys.path.pop(0)
    del sys.modules["checkout"]
d = api.get_client().get_boolean_details("new-chekout", False)
print(f"evaluating 'new-chekout': value={d.value} reason={d.reason} error_code={d.error_code}")
