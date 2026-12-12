"""A tiny quote service in three releases.

v1 is live. v2 is the release candidate with two defects:
  - a coupon lookup that crashes when the coupon field is an empty string;
  - an N+1 price lookup (one DB call per line item instead of one per cart).
v3 is v2 with both defects fixed.
"""

from collections.abc import Callable


class Db:
    """Counts calls, so the canary can compare work per request across versions."""

    PRICES = {"apple": 120, "pear": 90, "fig": 300}
    COUPONS = {"TEN": 10}

    def __init__(self) -> None:
        self.calls = 0

    def prices(self, skus: list[str]) -> dict[str, int]:
        self.calls += 1
        return {s: self.PRICES[s] for s in skus}

    def coupon(self, code: str) -> int:
        self.calls += 1
        return self.COUPONS[code]


def quote_v1(db: Db, cart: dict) -> int:
    prices = db.prices([i["sku"] for i in cart["items"]])
    return sum(prices[i["sku"]] * i["qty"] for i in cart["items"])


def quote_v2(db: Db, cart: dict) -> int:
    total = 0
    for i in cart["items"]:  # defect: one DB call per item
        total += db.prices([i["sku"]])[i["sku"]] * i["qty"]
    if "coupon" in cart:  # defect: "" is present but not a known code -> KeyError
        total -= total * db.coupon(cart["coupon"]) // 100
    return total


def quote_v3(db: Db, cart: dict) -> int:
    prices = db.prices([i["sku"] for i in cart["items"]])
    total = sum(prices[i["sku"]] * i["qty"] for i in cart["items"])
    if cart.get("coupon"):
        total -= total * db.coupon(cart["coupon"]) // 100
    return total


VERSIONS: dict[str, Callable[[Db, dict], int]] = {"v1": quote_v1, "v2": quote_v2, "v3": quote_v3}
