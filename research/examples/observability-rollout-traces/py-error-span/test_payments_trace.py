"""Trace-based test: the gateway-failure branch must leave an error on the charge span (OTel recording-errors rules)."""

import importlib
import os

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

EXPORTER = InMemorySpanExporter()
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(EXPORTER))
trace.set_tracer_provider(provider)
payments = importlib.import_module(os.environ.get("PAYMENTS", "payments"))


class Refusing:
    def charge(self, order_id: str, cents: int) -> str:
        raise payments.GatewayError("card declined")


class Accepting:
    def charge(self, order_id: str, cents: int) -> str:
        return "tx-1"


@pytest.fixture(autouse=True)
def clear() -> None:
    EXPORTER.clear()


def test_success_span_has_no_error() -> None:
    assert payments.charge(Accepting(), "o-1", 500) == "tx-1"
    (span,) = EXPORTER.get_finished_spans()
    assert span.status.status_code == StatusCode.UNSET
    assert "error.type" not in span.attributes


def test_gateway_failure_is_visible_on_the_span() -> None:
    assert payments.charge(Refusing(), "o-2", 500) is None
    (span,) = EXPORTER.get_finished_spans()
    assert span.attributes["order.id"] == "o-2"
    assert span.status.status_code == StatusCode.ERROR
    assert span.attributes.get("error.type") == "GatewayError"
