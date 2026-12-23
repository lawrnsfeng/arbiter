import heapq


class Timers:
    """Names waiting for a deadline, earliest first."""

    def __init__(self) -> None:
        self._heap: list[tuple[float, str]] = []

    def schedule(self, at: float, name: str) -> None:
        heapq.heappush(self._heap, (at, name))

    def due(self, now: float) -> list[str]:
        out = []
        while self._heap and self._heap[0][0] <= now:
            out.append(heapq.heappop(self._heap)[1])
        return out
