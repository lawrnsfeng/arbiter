"""Plain-text receipts."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Line:
    name: str
    qty: int
    unit_cents: int


def render(lines: list[Line]) -> str:
    """Return the receipt text: one row per line, then the total."""
    rows = [f"{ln.qty} x {ln.name:<12} {ln.qty * ln.unit_cents / 100:>8.2f}" for ln in lines]
    total = sum(ln.qty * ln.unit_cents for ln in lines) / 100
    rows.append(f"{'TOTAL':<16} {total:>8.2f}")
    return "\n".join(rows)
