"""The Ollama model list must not echo its address or exception text."""
from __future__ import annotations

import logging

import pytest

from app.routers import settings as settings_router


class _FailingOllamaClient:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    async def get(self, _url):
        raise RuntimeError(
            "synthetic failure at https://private-host.example/api?token=SENTINEL-TOKEN"
        )


@pytest.mark.asyncio
async def test_ollama_error_returns_fixed_code_without_exception_or_address(
    monkeypatch, caplog
) -> None:
    monkeypatch.setattr(
        settings_router.httpx,
        "AsyncClient",
        lambda **_kwargs: _FailingOllamaClient(),
    )
    caplog.set_level(logging.WARNING, logger=settings_router.logger.name)

    body = await settings_router.list_ollama_models()

    assert body == {"models": [], "error": "ollama_unreachable"}
    assert "SENTINEL-TOKEN" not in str(body)
    assert "private-host.example" not in str(body)
    assert "SENTINEL-TOKEN" not in caplog.text
    assert "private-host.example" not in caplog.text
    assert "RuntimeError" in caplog.text
