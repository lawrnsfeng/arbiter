from prometheus_client import Counter

REFUNDS = Counter("refunds_total", "Refunds attempted.")
REFUND_FAILURES = Counter("refund_failures_total", "Refunds that failed.", ["reason"])


def refund(gateway_ok: bool) -> bool:
    REFUNDS.inc()
    if not gateway_ok:
        return False  # new failure path: no log, no metric, the caller ignores the result
    return True
