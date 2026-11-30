"""Logs keep the host and exception class, never credentials or raw text."""
from __future__ import annotations

import json
import logging
from types import SimpleNamespace

import pytest

from app.agents.tools import llm_factory
from app.scrapers import adzuna
from app.scrapers.adzuna import AdzunaScraper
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
