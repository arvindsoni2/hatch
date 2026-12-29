"""Endpoint guard for student-model benchmark calls."""
from __future__ import annotations

from urllib.parse import urlsplit

BLOCKED_PORTS = frozenset({3000, 8000, 8080, 8081, 8082, 8090, 11434})
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def validate_endpoint(url: str) -> str:
    """Reject blocked ports, missing ports, and non-loopback student endpoints."""
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("endpoint must use http or https")
    if parsed.hostname not in LOOPBACK_HOSTS:
        raise ValueError("student-model endpoint must be loopback")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("endpoint has an invalid port") from exc
    if port is None:
        raise ValueError("endpoint must include an explicit port")
    if port in BLOCKED_PORTS:
        raise ValueError(f"port {port} is reserved for the live stack")
    return url
