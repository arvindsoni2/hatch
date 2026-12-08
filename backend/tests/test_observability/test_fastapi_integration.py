from __future__ import annotations

from importlib.util import find_spec
from types import SimpleNamespace

import pytest

from app import main
from app.observability import runtime
from app.observability.runtime import TelemetryRuntime
from app.routers import jobs


try:
    _HAS_OTEL_SDK = find_spec("opentelemetry.sdk.trace") is not None
except ModuleNotFoundError:
    _HAS_OTEL_SDK = False

try:
    _HAS_FASTAPI_INSTRUMENTATION = (
        find_spec("opentelemetry.instrumentation.fastapi") is not None
    )
except ModuleNotFoundError:
    _HAS_FASTAPI_INSTRUMENTATION = False

_HTTP_SEMCONV = pytest.mark.skipif(
    not _HAS_OTEL_SDK,
    reason="optional OpenTelemetry SDK is not installed in the core profile",
)


def test_create_app_initializes_and_instruments_telemetry_once(monkeypatch) -> None:
    telemetry = TelemetryRuntime(status="active")
    initialized: list[object] = []
    instrumented: list[tuple[object, object]] = []
    monkeypatch.setattr(
        main,
        "initialize_telemetry",
        lambda settings: initialized.append(settings) or telemetry,
        raising=False,
    )
    monkeypatch.setattr(
        main,
        "instrument_fastapi_app",
        lambda app, configured: instrumented.append((app, configured)) or True,
        raising=False,
    )

    built = main.create_app()

    assert initialized == [main.settings]
    assert instrumented == [(built, telemetry)]


def test_fastapi_instrumentation_uses_explicit_providers_and_no_headers(
    monkeypatch,
) -> None:
    calls: list[tuple[object, dict[str, object]]] = []

    class Instrumentor:
        @classmethod
        def instrument_app(cls, app, **kwargs) -> None:
            calls.append((app, kwargs))

    monkeypatch.setattr(
        runtime,
        "_load_fastapi_instrumentor",
        lambda: Instrumentor,
    )
    monkeypatch.setattr(
        runtime,
        "configure_log_correlation",
        lambda *, enabled: enabled,
    )
    app = object()
    tracer_provider = object()
    meter_provider = object()
    telemetry = TelemetryRuntime(
        status="active",
        tracer_provider=tracer_provider,
        meter_provider=meter_provider,
    )

    assert runtime.instrument_fastapi_app(app, telemetry) is True
    assert calls == [
        (
            app,
            {
                "tracer_provider": tracer_provider,
                "meter_provider": meter_provider,
                "exclude_spans": ["receive", "send"],
                "server_request_hook": runtime.strip_query_from_server_span,
            },
        )
    ]


def test_fastapi_instrumentation_failure_is_degraded_and_fail_open(
    monkeypatch,
) -> None:
    telemetry = TelemetryRuntime(status="active")
    monkeypatch.setattr(
        runtime,
        "_load_fastapi_instrumentor",
        lambda: (_ for _ in ()).throw(ImportError("missing")),
    )

    assert runtime.instrument_fastapi_app(object(), telemetry) is False
    assert telemetry.status == "degraded"


@_HTTP_SEMCONV
@pytest.mark.skipif(
    not _HAS_FASTAPI_INSTRUMENTATION,
    reason="optional FastAPI instrumentation is not installed in the core profile",
)
def test_server_span_drops_query_string(monkeypatch) -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
        InMemorySpanExporter,
    )
    from opentelemetry.trace import SpanKind

    exporter = InMemorySpanExporter()
    provider = TracerProvider(shutdown_on_exit=False)
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    telemetry = TelemetryRuntime(
        status="active",
        tracer=provider.get_tracer("hatch.tests"),
        tracer_provider=provider,
    )
    monkeypatch.setattr(
        runtime,
        "configure_log_correlation",
        lambda *, enabled: enabled,
    )
    app = FastAPI()

    @app.get("/api/items/{item_id}")
    def read_item(item_id: str) -> dict[str, str]:
        return {"item_id": item_id}

    assert runtime.instrument_fastapi_app(app, telemetry) is True
    with TestClient(app) as client:
        response = client.get("/api/items/x?search=synthetic-search-text")

    assert response.status_code == 200
    spans = exporter.get_finished_spans()
    assert spans
    for span in spans:
        for value in (span.attributes or {}).values():
            assert "synthetic-search-text" not in str(value)
    server_span = next(span for span in spans if span.kind is SpanKind.SERVER)
    assert server_span.attributes["http.url"].endswith("/api/items/x")


def test_query_hook_covers_stable_http_attributes() -> None:
    class RecordingSpan:
        def __init__(self, attributes: dict[str, str]) -> None:
            self.attributes = dict(attributes)

        def is_recording(self) -> bool:
            return True

        def set_attribute(self, key: str, value: str) -> None:
            self.attributes[key] = value

    class NonRecordingSpan(RecordingSpan):
        def is_recording(self) -> bool:
            return False

    span = RecordingSpan(
        {
            "http.url": "http://server/api/items?search=synthetic-search-text",
            "http.target": "/api/items?search=synthetic-search-text",
            "url.query": "search=synthetic-search-text",
        }
    )

    runtime.strip_query_from_server_span(span, {"type": "http"})

    for value in span.attributes.values():
        assert "synthetic-search-text" not in value
    assert span.attributes["url.query"] == ""
    assert span.attributes["http.url"] == "http://server/api/items"
    assert span.attributes["http.target"] == "/api/items"

    untouched = NonRecordingSpan(
        {
            "http.url": "http://server/api/items?search=synthetic-search-text",
            "http.target": "/api/items?search=synthetic-search-text",
            "url.query": "search=synthetic-search-text",
        }
    )
    runtime.strip_query_from_server_span(untouched, {"type": "http"})
    runtime.strip_query_from_server_span(None, {"type": "http"})

    assert untouched.attributes["url.query"] == "search=synthetic-search-text"
    assert "synthetic-search-text" in untouched.attributes["http.url"]


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["disabled", "active", "degraded"])
async def test_health_exposes_only_telemetry_status(monkeypatch, status) -> None:
    monkeypatch.setattr(
        jobs,
        "get_telemetry",
        lambda: SimpleNamespace(
            status=status,
            endpoint="http://user:secret@collector:4317",
        ),
        raising=False,
    )

    response = await jobs.health_check()

    assert response["telemetry"] == {"status": status}
    assert "endpoint" not in str(response)
