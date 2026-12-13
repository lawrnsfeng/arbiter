"""Consumer test for an event payload (message pact): what analytics needs from `order.paid`."""

import json
from pathlib import Path
from typing import Any

from pact import Pact, match

from analytics import revenue_cents

PACTS = Path(__file__).parent / "pacts"


def test_order_paid_event_has_amount_in_cents() -> None:
    pact = Pact("analytics", "orders").with_specification("V4")
    pact.upon_receiving("an order.paid event", "Async").with_body(
        {"order_id": match.str("o-1"), "amount_cents": match.int(1999)}, content_type="application/json"
    )

    def handler(body: str | bytes | None, _metadata: dict[str, Any]) -> None:
        assert revenue_cents(json.loads(body or "{}")) == 1999

    pact.verify(handler, "Async")  # raises if the handler rejects the example message
    pact.write_file(PACTS, overwrite=True)
