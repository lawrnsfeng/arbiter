MAX_PER_SKU = 10


class Cart:
    def __init__(self) -> None:
        self.items: dict[str, int] = {}
        self.coupon: str | None = None

    def add(self, sku: str, qty: int) -> None:
        """Add `qty` of `sku`, capped at MAX_PER_SKU per line."""
        if qty <= 0:
            raise ValueError(f"quantity must be positive, got {qty}")
        self.items[sku] = min(self.items.get(sku, 0) + qty, MAX_PER_SKU)

    def count(self) -> int:
        return sum(self.items.values())

    def apply(self, coupon: str) -> None:
        if self.coupon is None:
            self.coupon = coupon
