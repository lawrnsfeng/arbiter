"""The seeded case's own tests (eval/seeded/python/08-refund-after-ship), run with the generated invariants installed."""

import pytest

import order_buggy
import order_invariants

Order = order_invariants.install(order_buggy.Order)


def test_pay_then_ship():
    o = Order()
    o.pay()
    o.ship()
    assert o.paid and o.shipped


def test_ship_unpaid_raises():
    with pytest.raises(ValueError):
        Order().ship()


def test_refund_after_pay():
    o = Order()
    o.pay()
    o.refund()
    assert not o.paid
