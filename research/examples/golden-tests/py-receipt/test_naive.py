from receipt import build
from syrupy.assertion import SnapshotAssertion

ITEMS = [("tea", 3, "0.335"), ("cake", 1, "2.50")]


def test_receipt_naive(snapshot: SnapshotAssertion) -> None:
    # no normalisation: the recorded id and timestamp can never match again
    assert build(ITEMS) == snapshot
