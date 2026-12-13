"""The same Seats race found by frontrun (DPOR over await boundaries), with no hand-written simulator.

Run: /tmp/deterministic-simulation-venv/bin/python frontrun_seats.py
"""

import asyncio

import frontrun

from seats import Seats, SeatsFixed, SoldOut


class Pay:
    async def charge(self) -> None:
        await asyncio.sleep(0)  # an await is a scheduling point for frontrun


async def book(s: Seats) -> None:
    try:
        await s.book()
    except SoldOut:
        pass


async def main() -> None:
    for impl in (Seats, SeatsFixed):
        result = await frontrun.explore(
            setup=lambda impl=impl: impl(Pay()),
            workers=book,
            count=2,
            invariant=lambda s: s.left >= 0,  # contract: a seat is never sold twice
        )
        print(f"== {impl.__name__}: property_holds={result.property_holds} explored={result.num_explored}")
        if not result.property_holds:
            print(result.explanation)


asyncio.run(main())
