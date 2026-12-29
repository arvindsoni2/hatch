"""Small async OpenAI-compatible client for OpenCode Go teacher/judge calls."""
from __future__ import annotations

import os
from typing import Any

import httpx


class RemoteClientError(RuntimeError):
    """Raised when a remote completion cannot be obtained."""


class OpenAICompatibleClient:
    """Chat-completions client whose API key is read from an env-var name."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key_env: str,
        timeout_seconds: float = 600.0,
        session_id: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not base_url.startswith(("http://", "https://")):
            raise ValueError("base_url must be an http(s) URL")
        if not model:
            raise ValueError("model is required")
        if not api_key_env:
            raise ValueError("api_key_env is required")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key_env = api_key_env
        self._timeout_seconds = timeout_seconds
        self._session_id = session_id
        self._transport = transport

    def __repr__(self) -> str:
        return (
            f"OpenAICompatibleClient(base_url={self.base_url!r}, model={self.model!r}, "
            f"api_key_env={self.api_key_env!r})"
        )

    def _api_key(self) -> str:
        key = os.environ.get(self.api_key_env, "")
        if not key:
            raise RemoteClientError(
                f"environment variable {self.api_key_env} is not set"
            )
        return key

    @staticmethod
    def _redact(text: str, secret: str) -> str:
        if secret:
            return text.replace(secret, "***")
        return text

    async def chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> str:
        key = self._api_key()
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "hatch-bench/1.0",
        }
        if self._session_id:
            headers["x-opencode-session"] = self._session_id
        payload: dict[str, Any] = {"model": self.model, "messages": messages}
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if temperature is not None:
            payload["temperature"] = temperature

        url = f"{self.base_url}/chat/completions"
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout_seconds,
                transport=self._transport,
                follow_redirects=False,
            ) as client:
                response = await client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            detail = self._redact(f"{type(exc).__name__}: {exc}", key)
            raise RemoteClientError(f"request failed: {detail}") from None

        if response.status_code >= 400:
            body = self._redact(response.text[:500], key)
            raise RemoteClientError(f"HTTP {response.status_code}: {body}")

        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise RemoteClientError(
                f"unexpected completion response ({type(exc).__name__})"
            ) from None
        if not isinstance(content, str) or not content.strip():
            raise RemoteClientError("completion response has no text content")
        return content
