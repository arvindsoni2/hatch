"""Trace previews must stay empty unless a developer injects debug content."""
from __future__ import annotations

import logging

import pytest

from app.agents.tools import llm_factory


@pytest.mark.parametrize(
    "policy",
    [None, "redacted", "debug_content", "invalid"],
)
def test_trace_capture_defaults_hide_response_content(
    monkeypatch, policy: str | None, caplog
) -> None:
    if policy is None:
        monkeypatch.delenv("HATCH_RUNTIME_CAPTURE_POLICY", raising=False)
    else:
        monkeypatch.setenv("HATCH_RUNTIME_CAPTURE_POLICY", policy)
    llm_factory.clear_llm_traces()
    caplog.set_level(logging.DEBUG)

    llm_factory.record_trace("synthetic-model", 1, "TRACE-SENTINEL-991")
    traces = llm_factory.get_llm_traces()

    assert len(traces) == 1
    assert traces[0]["response_preview"] == ""
    assert "TRACE-SENTINEL-991" not in str(traces)
    assert "TRACE-SENTINEL-991" not in caplog.text


@pytest.mark.asyncio
async def test_debug_trace_endpoint_hides_default_response_content(client) -> None:
    llm_factory.clear_llm_traces()
    llm_factory.record_trace("synthetic-model", 1, "TRACE-SENTINEL-992")

    response = await client.get("/api/debug/llm-traces")

    assert response.status_code == 200
    assert "TRACE-SENTINEL-992" not in response.text
    assert response.json()[0]["response_preview"] == ""
