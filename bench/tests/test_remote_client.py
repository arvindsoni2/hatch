"""Remote OpenAI-compatible client tests (no real network)."""
from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from bench.remote_client import OpenAICompatibleClient, RemoteClientError


def test_client_sends_request_and_returns_content(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "sk-test-secret-value-123"
    monkeypatch.setenv("TEST_TEACHER_KEY", secret)
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["user_agent"] = request.headers.get("user-agent")
        seen["session"] = request.headers.get("x-opencode-session")
        seen["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"ok": true}'}}]},
        )

    client = OpenAICompatibleClient(
        base_url="https://teacher.example.test/v1/",
        model="kimi-k3.1-pro",
        api_key_env="TEST_TEACHER_KEY",
        session_id="session-1",
        transport=httpx.MockTransport(handler),
    )
    assert secret not in repr(client)
    assert "TEST_TEACHER_KEY" in repr(client)

    content = asyncio.run(
        client.chat_completion([{"role": "user", "content": "hello"}], max_tokens=128)
    )
    assert content == '{"ok": true}'
    assert seen["url"] == "https://teacher.example.test/v1/chat/completions"
    assert seen["auth"] == f"Bearer {secret}"
    assert seen["user_agent"] == "hatch-bench/1.0"
    assert seen["session"] == "session-1"
    assert seen["payload"] == {
        "model": "kimi-k3.1-pro",
        "messages": [{"role": "user", "content": "hello"}],
        "max_tokens": 128,
    }


def test_missing_env_var_raises_without_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MISSING_TEACHER_KEY", raising=False)
    client = OpenAICompatibleClient(
        base_url="https://teacher.example.test/v1",
        model="kimi-k3.1-pro",
        api_key_env="MISSING_TEACHER_KEY",
        transport=httpx.MockTransport(
            lambda request: pytest.fail("network must not be called")
        ),
    )
    with pytest.raises(RemoteClientError, match="MISSING_TEACHER_KEY"):
        asyncio.run(client.chat_completion([{"role": "user", "content": "hi"}]))


def test_http_error_redacts_key_from_body(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "sk-test-secret-value-456"
    monkeypatch.setenv("TEST_TEACHER_KEY", secret)
    body = json.dumps({"error": f"bad key {secret}"})

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text=body)

    client = OpenAICompatibleClient(
        base_url="https://teacher.example.test/v1",
        model="kimi-k3.1-pro",
        api_key_env="TEST_TEACHER_KEY",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(RemoteClientError) as excinfo:
        asyncio.run(client.chat_completion([{"role": "user", "content": "hi"}]))
    message = str(excinfo.value)
    assert "HTTP 401" in message
    assert secret not in message
    assert secret not in repr(client)
    assert "***" in message


def test_transport_error_has_no_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "sk-test-secret-value-789"
    monkeypatch.setenv("TEST_TEACHER_KEY", secret)

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"boom {secret}", request=request)

    client = OpenAICompatibleClient(
        base_url="https://teacher.example.test/v1",
        model="kimi-k3.1-pro",
        api_key_env="TEST_TEACHER_KEY",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(RemoteClientError) as excinfo:
        asyncio.run(client.chat_completion([{"role": "user", "content": "hi"}]))
    assert secret not in str(excinfo.value)
    assert "request failed" in str(excinfo.value)


def test_bad_response_shapes_raise(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TEST_TEACHER_KEY", "sk-test-secret")
    for response in (
        httpx.Response(200, text="not json"),
        httpx.Response(200, json={"choices": []}),
        httpx.Response(200, json={"choices": [{"message": {"content": ""}}]}),
    ):
        client = OpenAICompatibleClient(
            base_url="https://teacher.example.test/v1",
            model="kimi-k3.1-pro",
            api_key_env="TEST_TEACHER_KEY",
            transport=httpx.MockTransport(lambda request, response=response: response),
        )
        with pytest.raises(RemoteClientError):
            asyncio.run(client.chat_completion([{"role": "user", "content": "hi"}]))
