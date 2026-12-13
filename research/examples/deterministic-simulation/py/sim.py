"""A seeded deterministic simulation of concurrent Seats.book() calls on plain asyncio (stdlib only).

The simulator owns every source of nondeterminism in the test: which buyer arrives next, which pending charge
settles next, and whether a charge is declined (fault injection). All three come from one random.Random(seed),
so a seed is a complete, replayable description of a run.

Usage:
  python sim.py find <Seats|SeatsFixed> [N]   # run seeds 0..N-1, print the first failing seed and its trace
  python sim.py replay <Seats|SeatsFixed> SEED  # rerun one seed twice; the traces must match
"""

import asyncio
import contextvars
import hashlib
import random
import sys

from seats import Seats, SeatsFixed, SoldOut

CAPACITY = 1
BUYERS = 3
DECLINE = 0.25
BUYER: contextvars.ContextVar[int] = contextvars.ContextVar("buyer")


class Declined(Exception):
    pass


class Sim:
    def __init__(self, seed: int, impl: type[Seats]) -> None:
        self.rng = random.Random(seed)
        self.trace: list[str] = []
        self.pending: list[tuple[int, asyncio.Future[None]]] = []
        self.seats = impl(self)
        self.sold = 0

    async def charge(self) -> None:
        """The simulated payment service: the charge stays pending until the simulator settles it."""
        fut: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self.pending.append((BUYER.get(), fut))
        self.trace.append(f"buyer {BUYER.get()} passed the check (left={self.seats.left}), charge pending")
        await fut

    async def buyer(self, b: int) -> None:
        BUYER.set(b)
        try:
            await self.seats.book()
            self.sold += 1
            outcome = "booked"
        except SoldOut:
            outcome = "sold out"
        except Declined:
            outcome = "declined"
        self.trace.append(f"buyer {b} {outcome} (left={self.seats.left})")

    async def run(self) -> None:
        waiting = list(range(BUYERS))
        tasks: list[asyncio.Task[None]] = []
        while True:
            for _ in range(5):  # let every runnable task reach its next await; FIFO ready queue, so deterministic
                await asyncio.sleep(0)
            choices = [("arrive", b) for b in waiting] + [("settle", i) for i in range(len(self.pending))]
            if not choices:
                break
            kind, x = self.rng.choice(choices)
            if kind == "arrive":
                waiting.remove(x)
                self.trace.append(f"buyer {x} arrives")
                tasks.append(asyncio.create_task(self.buyer(x)))
            else:
                b, fut = self.pending.pop(x)
                if self.rng.random() < DECLINE:
                    self.trace.append(f"charge for buyer {b} declined")
                    fut.set_exception(Declined())
                else:
                    self.trace.append(f"charge for buyer {b} ok")
                    fut.set_result(None)
        await asyncio.gather(*tasks)

    def broken(self) -> str | None:
        """Contract: a seat is never sold twice and never lost: left >= 0 and left + sold == capacity."""
        left = self.seats.left
        return None if left >= 0 and left + self.sold == CAPACITY else f"left={left} sold={self.sold}"


def simulate(seed: int, impl: type[Seats]) -> tuple[str | None, list[str]]:
    sim = Sim(seed, impl)
    asyncio.run(sim.run())
    return sim.broken(), sim.trace


def show(seed: int, why: str | None, trace: list[str]) -> None:
    print(f"seed={seed} result={'VIOLATION ' + why if why else 'ok'}")
    for i, line in enumerate(trace, 1):
        print(f"  {i:2}. {line}")
    print(f"  trace sha256={hashlib.sha256(chr(10).join(trace).encode()).hexdigest()[:16]}")


def main() -> int:
    mode, name = sys.argv[1], sys.argv[2]
    impl = {"Seats": Seats, "SeatsFixed": SeatsFixed}[name]
    if mode == "replay":
        seed = int(sys.argv[3])
        first, second = simulate(seed, impl), simulate(seed, impl)
        show(seed, *first)
        print(f"replayed twice, identical traces: {first == second}")
        return 1 if first[0] else 0
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
    bad = [s for s in range(n) if simulate(s, impl)[0]]
    print(f"{name}: {len(bad)} of {n} seeds break the seat contract")
    if bad:
        print(f"first failing seeds: {bad[:10]}")
        show(bad[0], *simulate(bad[0], impl))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
