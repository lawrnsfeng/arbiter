"""Cost of one checked call: Order.pay() bare, with an inline assert, and with the generated icontract invariant."""

import timeit

import order_buggy
import order_invariants
import order_with_assert

N = 200_000
for name, cls in [
    ("bare", order_buggy.Order),
    ("inline assert", order_with_assert.Order),
    ("icontract invariant", order_invariants.install(order_buggy.Order)),
]:
    o = cls()
    best = min(timeit.repeat(o.pay, number=N, repeat=5))
    print(f"{name:20} {best / N * 1e9:8.0f} ns per pay()")
