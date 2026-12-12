"""Provider verification for the event: the orders service builds `order.paid` the way it publishes it."""

import json
import sys
from pathlib import Path
from typing import Any

from pact import Verifier
from pact.types import Message

EVENTS = {
    "v1": {"order_id": "o-1", "amount_cents": 1999},
    # v2 renames the field to a decimal string: JSON still parses, analytics' event["amount_cents"] raises KeyError
    "v2": {"order_id": "o-1", "amount": "19.99"},
}
version = sys.argv[1]


def build(name: str, metadata: dict[str, Any] | None) -> Message:  # pact passes args by name
    del name, metadata
    return Message(contents=json.dumps(EVENTS[version]).encode(), metadata=None, content_type="application/json")


try:
    Verifier("orders").message_handler(build).add_source(Path(__file__).parent / "pacts" / "analytics-orders.json").verify()
    print(f"orders {version}: event pact verified")
except Exception as e:
    print(f"orders {version}: VERIFICATION FAILED\n{e}")
    sys.exit(1)
