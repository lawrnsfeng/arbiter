"""Order with a trace recorder. The spec Order.tla is the intended design (refund refused after ship).
The code has drifted: refund() lost its guard unless FIXED=1."""

import json
import os
import sys

TRACE: list[dict[str, object]] = []


class Order:
    def __init__(self) -> None:
        self.paid = False
        self.shipped = False
        self._log(None)

    def _log(self, action: str | None) -> None:
        step: dict[str, object] = {"state": {"paid": self.paid, "shipped": self.shipped}}
        if action:
            step = {"action": action, **step}
        TRACE.append(step)

    def pay(self) -> None:
        if self.shipped:
            raise ValueError("already shipped")
        self.paid = True
        self._log("Pay")

    def ship(self) -> None:
        if not self.paid:
            raise ValueError("unpaid")
        self.shipped = True
        self._log("Ship")

    def refund(self) -> None:
        if os.environ.get("FIXED") == "1" and self.shipped:
            raise ValueError("already shipped")
        self.paid = False
        self._log("Refund")


def scenario() -> None:
    """What an ordinary test suite does: it never asserts the contract, it only calls the API."""
    o = Order()
    o.pay()
    o.ship()
    try:
        o.refund()  # a test of "refund is idempotent-safe", say
    except ValueError:
        pass


scenario()
sys.stdout.write("".join(json.dumps(s) + "\n" for s in TRACE))
