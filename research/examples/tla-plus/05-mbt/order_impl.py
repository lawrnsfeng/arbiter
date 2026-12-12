"""The implementation under test. FIXED=1 restores refund()'s guard."""

import os


class Order:
    def __init__(self) -> None:
        self.paid = False
        self.shipped = False

    def pay(self) -> None:
        if self.shipped:
            raise ValueError("already shipped")
        self.paid = True

    def ship(self) -> None:
        if not self.paid:
            raise ValueError("unpaid")
        self.shipped = True

    def refund(self) -> None:
        if os.environ.get("FIXED") == "1" and self.shipped:
            raise ValueError("already shipped")
        self.paid = False
