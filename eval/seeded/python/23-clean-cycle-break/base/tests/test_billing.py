import pytest

from shop.billing import PaymentDeclined, capture, receipt_line
from shop.orders import Order


class FakeGateway:
    def __init__(self, ok: bool = True) -> None:
        self.ok = ok
        self.captured: list[tuple[str, int]] = []

    def capture(self, ref: str, cents: int) -> bool:
        self.captured.append((ref, cents))
        return self.ok


def test_capture_records_amount():
    gw = FakeGateway()
    capture("o-1", 1250, gw)
    assert gw.captured == [("o-1", 1250)]


def test_declined_raises():
    with pytest.raises(PaymentDeclined):
        capture("o-2", 900, FakeGateway(ok=False))


def test_receipt_line():
    assert receipt_line(Order("o-3", 400)) == "o-3: 4.00 (due)"


def test_order_pays_once():
    gw = FakeGateway()
    order = Order("o-4", 400)
    order.pay(gw)
    order.pay(gw)
    assert order.paid
    assert gw.captured == [("o-4", 400)]
