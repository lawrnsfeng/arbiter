from dataclasses import dataclass, field

from shop.gateway import Gateway


@dataclass
class Order:
    id: str
    total_cents: int
    paid: bool = False
    skus: list[str] = field(default_factory=list)

    def pay(self, gateway: Gateway) -> None:
        """Capture the total once; paying a paid order does nothing."""
        from shop.billing import capture  # imported here: billing imports orders

        if self.paid:
            return
        capture(self.id, self.total_cents, gateway)
        self.paid = True
