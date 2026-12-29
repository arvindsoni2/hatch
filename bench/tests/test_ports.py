"""Endpoint guard tests."""
from __future__ import annotations

import pytest

from bench.ports import BLOCKED_PORTS, validate_endpoint


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8123/v1",
        "http://localhost:9000/v1",
        "https://[::1]:9001/v1",
    ],
)
def test_accepts_loopback_with_explicit_safe_port(url: str) -> None:
    assert validate_endpoint(url) == url


@pytest.mark.parametrize("port", sorted(BLOCKED_PORTS))
def test_rejects_blocked_ports(port: int) -> None:
    with pytest.raises(ValueError, match="reserved"):
        validate_endpoint(f"http://127.0.0.1:{port}/v1")


@pytest.mark.parametrize(
    "url",
    [
        "http://192.168.1.20:8123/v1",
        "https://api.example.com:8123/v1",
        "http://0.0.0.0:8123/v1",
    ],
)
def test_rejects_non_loopback_hosts(url: str) -> None:
    with pytest.raises(ValueError, match="loopback"):
        validate_endpoint(url)


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/v1",
        "http://localhost/v1",
    ],
)
def test_rejects_missing_explicit_port(url: str) -> None:
    with pytest.raises(ValueError, match="explicit port"):
        validate_endpoint(url)


@pytest.mark.parametrize("url", ["ftp://127.0.0.1:8123/v1", "not-a-url"])
def test_rejects_non_http_schemes(url: str) -> None:
    with pytest.raises(ValueError):
        validate_endpoint(url)
