from prometheus_client import Counter, Histogram

ORDERS = Counter("checkout_orders_total", "Orders attempted.")
FAILED = Counter("checkout_orders_failed_total", "Orders that failed.", ["reason"])
LATENCY = Histogram("checkout_request_duration_seconds", "Time to place an order.")


def place_order(paid: bool) -> None:
    ORDERS.inc()
    with LATENCY.time():
        if not paid:
            FAILED.labels(reason="payment_declined").inc()
            raise RuntimeError("payment declined")
