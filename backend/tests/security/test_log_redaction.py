"""Logs keep the host and exception class, never credentials or raw text."""
from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from app.agents.tools import llm_factory
from app.scrapers import adzuna
from app.scrapers.adzuna import AdzunaScraper
from app.services.company_researcher import CompanyResearchService, ResearchBundle
from app.services.cv_parser import parse_cv_text
from app.services.email_sender import EmailSender
from app.services.safe_urls import redact_url


def test_redact_url_keeps_scheme_and_host_only() -> None:
    assert (
        redact_url("https://user:pass@example.com:8443/path?token=secret#fragment")
        == "https://example.com"
    )
    assert redact_url("http://example.com/path") == "http://example.com"
    assert redact_url("javascript:alert(1)") == "<invalid>"
    assert redact_url("not a url") == "<invalid>"


class _FailingHTTPClient:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    async def get(self, *_args, **_kwargs):
        raise RuntimeError(
            "synthetic failure at https://private-host.example/?token=SENTINEL-URL"
        )


@pytest.mark.asyncio
async def test_scraper_error_log_omits_raw_exception_text(
    monkeypatch, caplog
) -> None:
    monkeypatch.setattr(adzuna.settings, "ADZUNA_APP_ID", "synthetic-id")
    monkeypatch.setattr(adzuna.settings, "ADZUNA_APP_KEY", "synthetic-key")
    monkeypatch.setattr(
        adzuna.httpx, "AsyncClient", lambda **_kwargs: _FailingHTTPClient()
    )
    caplog.set_level(logging.ERROR, logger="jobpilot.scrapers.adzuna")

    assert await AdzunaScraper().scrape() == []

    assert "Adzuna scraper error: RuntimeError" in caplog.text
    assert "SENTINEL-URL" not in caplog.text
    assert "private-host.example" not in caplog.text


class _OllamaResponse:
    def read(self) -> bytes:
        return json.dumps({"models": [{"name": "synthetic:1"}]}).encode()


def test_ollama_autodetect_log_redacts_configured_address(
    monkeypatch, caplog
) -> None:
    def fake_urlopen(url: str, timeout: float = 0):
        del timeout
        if "SENTINEL-URL" in url:
            return _OllamaResponse()
        raise OSError("not this address")

    monkeypatch.setattr(llm_factory.urllib.request, "urlopen", fake_urlopen)
    caplog.set_level(logging.INFO, logger=llm_factory.logger.name)

    model = llm_factory._detect_ollama_model(
        SimpleNamespace(
            base_url="https://user:SENTINEL-PASS@private-host.example:11434"
            "/?token=SENTINEL-URL"
        )
    )

    assert model == "synthetic:1"
    assert "private-host.example" in caplog.text
    assert "SENTINEL" not in caplog.text


@pytest.mark.asyncio
async def test_smtp_error_log_omits_address_and_exception_text(
    monkeypatch, caplog
) -> None:
    monkeypatch.setattr(
        "app.services.email_sender.settings.SMTP_USER", "sender@example.test"
    )
    monkeypatch.setattr(
        "app.services.email_sender.settings.SMTP_PASS", "synthetic-secret"
    )
    sender = EmailSender()
    sender._check_rate_limits = AsyncMock()
    email = SimpleNamespace(
        id="email-1",
        recipient_email="sentinel-recipient@example.test",
        subject="Synthetic subject",
        body_plain="Synthetic body",
        body_html="<p>Synthetic body</p>",
    )
    caplog.set_level(logging.ERROR, logger="app.services.email_sender")

    with patch(
        "aiosmtplib.send",
        new=AsyncMock(side_effect=RuntimeError("rejected sentinel-recipient@example.test")),
    ):
        assert await sender.send_smtp(email, SimpleNamespace()) is False

    assert "RuntimeError" in caplog.text
    assert "sentinel-recipient@example.test" not in caplog.text


@pytest.mark.asyncio
async def test_httpx_error_log_omits_query_token(monkeypatch, caplog) -> None:
    request = httpx.Request(
        "GET", "https://private-host.example/jobs?token=SENTINEL-QUERY"
    )
    response = httpx.Response(503, request=request)
    failure = httpx.HTTPStatusError(
        "synthetic upstream failure", request=request, response=response
    )
    client = SimpleNamespace(model="synthetic-model")

    async def fail(*_args, **_kwargs):
        raise failure

    client.complete_json = fail
    researcher = CompanyResearchService(client)
    bundle = ResearchBundle(
        text="", sources=(), retrieved_at=datetime(2026, 1, 1, tzinfo=UTC)
    )
    monkeypatch.setattr(
        researcher, "_scrape_company_info", AsyncMock(return_value=bundle)
    )
    caplog.set_level(logging.WARNING, logger="app.services.company_researcher")

    result = await researcher.research("Synthetic Company")

    assert result.company_name == "Synthetic Company"
    assert "HTTPStatusError" in caplog.text
    assert "SENTINEL-QUERY" not in caplog.text
    assert "private-host.example" not in caplog.text


@pytest.mark.asyncio
async def test_coach_router_error_log_omits_exception_text(client, caplog) -> None:
    with patch("app.routers.coach.CoachService") as mock_service:
        mock_service.return_value.research_company = AsyncMock(
            side_effect=RuntimeError("COACH-SENTINEL-701")
        )
        caplog.set_level(logging.ERROR, logger="app.routers.coach")
        response = await client.post(
            "/api/coach/research", params={"company_name": "Synthetic Company"}
        )

    assert response.status_code == 503
    assert "research_company failed: RuntimeError" in caplog.text
    assert "COACH-SENTINEL-701" not in caplog.text


@pytest.mark.asyncio
async def test_cv_parser_error_log_omits_exception_text(caplog) -> None:
    client = SimpleNamespace(
        complete_json=AsyncMock(side_effect=RuntimeError("CV-SENTINEL-702"))
    )
    caplog.set_level(logging.ERROR, logger="app.services.cv_parser")

    result = await parse_cv_text("Synthetic CV text", client)

    assert isinstance(result.parsed, dict)
    assert "CV parsing LLM call failed: RuntimeError" in caplog.text
    assert "CV-SENTINEL-702" not in caplog.text
