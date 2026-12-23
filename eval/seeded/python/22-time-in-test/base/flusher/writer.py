import threading
from collections.abc import Callable


class BatchWriter:
    """Buffers lines and hands them to `sink` in batches of up to `batch`."""

    def __init__(self, sink: Callable[[list[str]], None], batch: int = 100) -> None:
        self._sink = sink
        self._batch = batch
        self._pending: list[str] = []
        self._lock = threading.Lock()

    def write(self, line: str) -> None:
        with self._lock:
            self._pending.append(line)
            full = len(self._pending) >= self._batch
        if full:
            self.flush()

    def flush(self) -> None:
        with self._lock:
            out, self._pending = self._pending, []
        if out:
            self._sink(out)

    def close(self) -> None:
        self.flush()
