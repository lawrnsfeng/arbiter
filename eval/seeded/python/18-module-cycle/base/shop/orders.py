from dataclasses import dataclass, field


@dataclass
class Order:
    id: str
    total_cents: int
    paid: bool = False
    skus: list[str] = field(default_factory=list)
