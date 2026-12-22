"""In-process job scheduler: jobs run in the order they become ready."""

from collections import deque

from jobs.timers import Timers


class Scheduler:
    def __init__(self) -> None:
        self._ready: deque[str] = deque()
        self._timers = Timers()

    def enqueue(self, name: str) -> None:
        self._ready.append(name)

    def after(self, at: float, name: str) -> None:
        """Make `name` ready once the clock passed to `tick` reaches `at`."""
        self._timers.schedule(at, name)

    def tick(self, now: float) -> None:
        for name in self._timers.due(now):
            self.enqueue(name)

    def next(self) -> str | None:
        return self._ready.popleft() if self._ready else None
