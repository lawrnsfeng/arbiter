"""Consumer of the `order.paid` event: analytics sums revenue in cents."""

from typing import Any


def revenue_cents(event: dict[str, Any]) -> int:
    return int(event["amount_cents"])
