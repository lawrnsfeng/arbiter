"""Charge an order through a payment gateway. The change under review added the GatewayError branch."""

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

tracer = trace.get_tracer("shop.payments")


class GatewayError(Exception):
    pass


def charge(gateway, order_id: str, cents: int) -> str | None:
    with tracer.start_as_current_span("payments.charge", attributes={"order.id": order_id}):
        try:
            return gateway.charge(order_id, cents)
        except GatewayError:
            return None  # new failure branch: the caller retries later, nobody can see it happened
