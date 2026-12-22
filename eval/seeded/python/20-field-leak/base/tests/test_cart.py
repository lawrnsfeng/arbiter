import pytest

from cart.model import MAX_PER_SKU, Cart
from checkout.login import cart_after_login


def test_add_caps_each_line():
    c = Cart()
    c.add("tea", MAX_PER_SKU)
    c.add("tea", 3)
    assert c.count() == MAX_PER_SKU


def test_add_rejects_non_positive():
    with pytest.raises(ValueError):
        Cart().add("tea", 0)


def test_login_keeps_user_cart_when_guest_empty():
    user = Cart()
    user.add("tea", 1)
    assert cart_after_login(Cart(), user) is user
