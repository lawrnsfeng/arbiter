import importlib
import os

import pytest
from openfeature import api
from openfeature.provider.in_memory_provider import InMemoryFlag, InMemoryProvider

pricing = importlib.import_module(os.environ.get("PRICING_MODULE", "pricing"))


@pytest.fixture(params=["off", "on"])
def flag(request):
    """Run every test once per flag state (Hodgson: test both sides of a toggle)."""
    api.set_provider(InMemoryProvider({pricing.FLAG: InMemoryFlag(request.param, {"on": True, "off": False})}))
    yield request.param
    api.clear_providers()


def test_coupon_larger_than_subtotal_is_free(flag):
    assert pricing.total_cents(500, 800, member=False) == 0


def test_member_coupon_larger_than_subtotal_is_free(flag):
    assert pricing.total_cents(500, 800, member=True) == 0


def test_member_discount(flag):
    expected = {"off": 9000, "on": 8100}[flag]
    assert pricing.total_cents(10000, 1000, member=True) == expected
