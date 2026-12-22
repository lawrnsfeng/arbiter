from typing import Protocol


class Gateway(Protocol):
    def capture(self, ref: str, cents: int) -> bool: ...
