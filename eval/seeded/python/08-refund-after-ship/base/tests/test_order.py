import pytest

from shop.order import Order


def test_pay_then_ship():
    o = Order()
    o.pay()
    o.ship()
    assert o.paid and o.shipped


def test_ship_unpaid_raises():
    with pytest.raises(ValueError):
        Order().ship()
