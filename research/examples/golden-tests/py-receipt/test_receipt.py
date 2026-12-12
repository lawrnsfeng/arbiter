from datetime import datetime
from uuid import UUID

from receipt import build
from syrupy.assertion import SnapshotAssertion
from syrupy.matchers import path_type

ITEMS = [("tea", 3, "0.335"), ("cake", 1, "2.50")]


def test_receipt(snapshot: SnapshotAssertion) -> None:
    # id and issued_at change every run: the matcher checks their type and writes the type name instead of the value
    assert build(ITEMS) == snapshot(matcher=path_type({"id": (UUID,), "issued_at": (datetime,)}))
