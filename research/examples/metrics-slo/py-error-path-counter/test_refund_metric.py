"""A failure branch must move its failure counter, so the error ratio and its alert can see it."""

import importlib
import os

from prometheus_client import REGISTRY

mod = importlib.import_module(os.environ["REFUND_MODULE"])


def value(name: str, labels: dict[str, str] | None = None) -> float:
    return REGISTRY.get_sample_value(name, labels or {}) or 0.0


def test_gateway_failure_is_counted() -> None:
    before = value("refund_failures_total", {"reason": "gateway"})
    assert mod.refund(gateway_ok=False) is False
    assert value("refund_failures_total", {"reason": "gateway"}) == before + 1


def test_success_is_not_counted_as_failure() -> None:
    before = value("refund_failures_total", {"reason": "gateway"})
    assert mod.refund(gateway_ok=True) is True
    assert value("refund_failures_total", {"reason": "gateway"}) == before
