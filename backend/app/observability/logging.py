"""Trace correlation for application logs without enabling log export."""
from __future__ import annotations

import logging
from typing import Any


class TraceContextFilter(logging.Filter):
    """Ensure correlation fields exist without attaching span attributes."""

    def filter(self, record: Any) -> bool:
        if not getattr(record, "otelTraceID", None):
            record.otelTraceID = "0"
        if not getattr(record, "otelSpanID", None):
            record.otelSpanID = "0"
        return True


class AccessLogQueryFilter(logging.Filter):
    """Remove the URL query string from uvicorn access-log records."""

    def filter(self, record: Any) -> bool:
        args = getattr(record, "args", None)
        if isinstance(args, tuple) and len(args) >= 3 and isinstance(args[2], str):
            record.args = args[:2] + (args[2].split("?", 1)[0],) + args[3:]
        return True


def install_access_log_query_filter() -> None:
    """Install the access-log query filter once on the uvicorn access logger."""
    access_logger = logging.getLogger("uvicorn.access")
    if not any(
        isinstance(item, AccessLogQueryFilter) for item in access_logger.filters
    ):
        access_logger.addFilter(AccessLogQueryFilter())


def _load_logging_instrumentor() -> Any:
    from opentelemetry.instrumentation.logging import LoggingInstrumentor

    return LoggingInstrumentor


def configure_log_correlation(*, enabled: bool) -> bool:
    """Enable SDK context injection when available, remaining fail-open."""
    correlation_filter = TraceContextFilter()
    for handler in logging.getLogger().handlers:
        handler.addFilter(correlation_filter)
    if not enabled:
        return False
    try:
        _load_logging_instrumentor()().instrument(set_logging_format=False)
    except Exception:
        return False
    return True
