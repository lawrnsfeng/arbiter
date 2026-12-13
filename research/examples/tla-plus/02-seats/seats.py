"""Seats.book(): the check-then-act across await that Seats.tla models. FIXED=1 holds a lock across it."""

import asyncio
import os


class Seats:
    def __init__(self) -> None:
        self.left = 1
        self._lock = asyncio.Lock()

    async def _charge(self) -> None:
        await asyncio.sleep(0)  # the payment call: another task may run here

    async def _book(self) -> None:
        if self.left == 0:
            raise RuntimeError("sold out")
        await self._charge()
        self.left -= 1

    async def book(self) -> None:
        if os.environ.get("FIXED") == "1":
            async with self._lock:
                return await self._book()
        return await self._book()


async def main() -> None:
    s = Seats()
    results = await asyncio.gather(s.book(), s.book(), return_exceptions=True)
    print("results:", [type(r).__name__ if r else "ok" for r in results])
    print("left:", s.left)
    assert s.left >= 0, "NeverOversold violated"


asyncio.run(main())
