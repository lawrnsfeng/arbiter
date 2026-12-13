"""Receipts. Contract: each line total rounds half up to whole cents, and the total is the sum of line totals."""

from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

CENT = Decimal("0.01")


def build(items: list[tuple[str, int, str]]) -> dict[str, object]:
    lines = []
    total = Decimal(0)
    for name, qty, unit in items:
        amount = (qty * Decimal(unit)).quantize(CENT, ROUND_HALF_UP)
        total += amount
        lines.append(f"{name} {qty} x {unit} = {amount}")
    return {"id": uuid4(), "issued_at": datetime.now(UTC), "lines": lines, "total": str(total)}
