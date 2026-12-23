from shop.gateway import Gateway
from shop.orders import Order


class PaymentDeclined(Exception):
    pass


def capture(ref: str, cents: int, gateway: Gateway) -> None:
    """Capture `cents` against `ref`; raise PaymentDeclined when the gateway refuses."""
    if cents <= 0:
        raise ValueError(f"nothing to capture for {ref}")
    if not gateway.capture(ref, cents):
        raise PaymentDeclined(ref)


def receipt_line(order: Order) -> str:
    state = "paid" if order.paid else "due"
    return f"{order.id}: {order.total_cents / 100:.2f} ({state})"
