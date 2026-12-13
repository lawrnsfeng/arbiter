"""Order lifecycle. Contract: a shipped order is always paid. The invariant written by hand as plain asserts."""


class Order:
    def __init__(self) -> None:
        self.paid = False
        self.shipped = False

    def _check(self) -> None:
        assert not (self.shipped and not self.paid), "ShippedPaid: a shipped order is always paid"

    def pay(self) -> None:
        if self.shipped:
            raise ValueError("already shipped")
        self.paid = True
        self._check()

    def ship(self) -> None:
        if not self.paid:
            raise ValueError("unpaid")
        self.shipped = True
        self._check()

    def refund(self) -> None:
        self.paid = False
        self._check()
