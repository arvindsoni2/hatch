from __future__ import annotations

import logging
from types import SimpleNamespace

from app.observability import logging as observability_logging
from app.observability.logging import TraceContextFilter, configure_log_correlation


def test_trace_context_filter_supplies_safe_defaults() -> None:
    record = logging.LogRecord(
        "test",
        logging.INFO,
        __file__,
        1,
        "hello",
        (),
        None,
    )

    assert TraceContextFilter().filter(record) is True
    assert record.otelTraceID == "0"
    assert record.otelSpanID == "0"
    assert not hasattr(record, "otelTraceAttributes")


def test_log_correlation_is_optional_and_fail_open(monkeypatch) -> None:
    calls: list[dict[str, object]] = []

    class Instrumentor:
        def instrument(self, **kwargs) -> None:
            calls.append(kwargs)

    monkeypatch.setattr(
        "app.observability.logging._load_logging_instrumentor",
        lambda: Instrumentor,
    )

    assert configure_log_correlation(enabled=False) is False
    assert configure_log_correlation(enabled=True) is True
    assert calls == [{"set_logging_format": False}]

    monkeypatch.setattr(
        "app.observability.logging._load_logging_instrumentor",
        lambda: (_ for _ in ()).throw(ImportError("missing")),
    )
    assert configure_log_correlation(enabled=True) is False


def test_trace_context_filter_preserves_injected_ids() -> None:
    record = SimpleNamespace(otelTraceID="abc", otelSpanID="def")

    assert TraceContextFilter().filter(record) is True
    assert record.otelTraceID == "abc"
    assert record.otelSpanID == "def"


def _remove_access_log_query_filters() -> None:
    access_logger = logging.getLogger("uvicorn.access")
    access_logger.filters = [
        item
        for item in access_logger.filters
        if not isinstance(item, observability_logging.AccessLogQueryFilter)
    ]


def test_access_log_filter_drops_query_string(caplog) -> None:
    observability_logging.install_access_log_query_filter()
    try:
        with caplog.at_level(logging.INFO, logger="uvicorn.access"):
            logging.getLogger("uvicorn.access").info(
                '%s - "%s %s HTTP/%s" %d',
                "127.0.0.1:5000",
                "GET",
                "/api/jobs?search=synthetic-search-text",
                "1.1",
                200,
            )
    finally:
        _remove_access_log_query_filters()

    assert len(caplog.records) == 1
    message = caplog.records[0].getMessage()
    assert 'GET /api/jobs HTTP' in message
    assert "200" in message
    assert "synthetic-search-text" not in message


def test_access_log_filter_installed_once() -> None:
    try:
        observability_logging.install_access_log_query_filter()
        observability_logging.install_access_log_query_filter()

        access_logger = logging.getLogger("uvicorn.access")
        installed = [
            item
            for item in access_logger.filters
            if isinstance(item, observability_logging.AccessLogQueryFilter)
        ]
        assert len(installed) == 1
    finally:
        _remove_access_log_query_filters()


def test_access_log_filter_leaves_other_records() -> None:
    query_filter = observability_logging.AccessLogQueryFilter()
    without_query = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        __file__,
        1,
        '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1:5000", "GET", "/api/jobs", "1.1", 200),
        None,
    )
    args_not_tuple = logging.LogRecord(
        "test",
        logging.INFO,
        __file__,
        1,
        "value %s",
        ["not-a-tuple"],
        None,
    )

    assert query_filter.filter(without_query) is True
    assert without_query.args[2] == "/api/jobs"
    assert query_filter.filter(args_not_tuple) is True
    assert args_not_tuple.args == ["not-a-tuple"]


def test_create_app_installs_access_log_filter() -> None:
    from app import main

    _remove_access_log_query_filters()
    try:
        main.create_app()

        access_logger = logging.getLogger("uvicorn.access")
        assert any(
            isinstance(item, observability_logging.AccessLogQueryFilter)
            for item in access_logger.filters
        )
    finally:
        _remove_access_log_query_filters()
