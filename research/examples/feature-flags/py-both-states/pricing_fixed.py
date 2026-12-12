"""Order pricing. Contract: a total is never negative."""

from openfeature import api

FLAG = "new-coupon-rules"  # release flag: off = legacy rules, on = new rules


def total_cents(subtotal: int, coupon: int, member: bool) -> int:
    client = api.get_client()
    if client.get_boolean_value(FLAG, False):
        # new rules: coupon first, then a 10% member discount
        net = max(subtotal - coupon, 0)
        return net * 9 // 10 if member else net
    return max(subtotal - coupon, 0)
