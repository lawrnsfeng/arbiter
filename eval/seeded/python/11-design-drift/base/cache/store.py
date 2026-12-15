"""In-memory cache (docs/designs/cache.md)."""

from collections import OrderedDict


class Store:
    def __init__(self, max_entries: int = 128) -> None:
        self.max_entries = max_entries
        self._d: OrderedDict[str, object] = OrderedDict()

    def get(self, key: str) -> object | None:
        if key not in self._d:
            return None
        self._d.move_to_end(key)
        return self._d[key]

    def put(self, key: str, value: object) -> None:
        self._d[key] = value
        self._d.move_to_end(key)
        if len(self._d) > self.max_entries:
            self._d.popitem(last=False)
