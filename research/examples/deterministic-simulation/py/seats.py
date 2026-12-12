"""Seats.book: check-then-act across an await (the same defect as ../ts/seats.ts)."""

from typing import Protocol


class Payments(Protocol):
    async def charge(self) -> None: ...


class SoldOut(Exception):
    pass


class Seats:
    def __init__(self, pay: Payments) -> None:
        self.left = 1
        self.pay = pay

    async def book(self) -> None:
        if self.left == 0:
            raise SoldOut
        await self.pay.charge()  # another book() can run here and pass the same check
        self.left -= 1


class SeatsFixed(Seats):
    async def book(self) -> None:
        if self.left == 0:
            raise SoldOut
        self.left -= 1  # take the seat before the await
        try:
            await self.pay.charge()
        except Exception:
            self.left += 1  # give it back if the charge fails
            raise
