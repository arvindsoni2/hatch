"""Shared URL validation for values stored or rendered as external links."""
from __future__ import annotations

from urllib.parse import urlsplit


def safe_http_url(value: object) -> str | None:
    """Return an absolute http(s) URL, or None for every other value."""
    if not isinstance(value, str) or not value or value != value.strip():
        return None
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        return None
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    if parts.scheme.casefold() not in {"http", "https"} or not parts.netloc:
        return None
    return value


def redact_url(value: object) -> str:
    """Return scheme://host for logging, or a fixed invalid marker."""
    if not isinstance(value, str) or not value:
        return "<invalid>"
    try:
        parts = urlsplit(value)
    except ValueError:
        return "<invalid>"
    if parts.scheme.casefold() not in {"http", "https"} or not parts.hostname:
        return "<invalid>"
    return f"{parts.scheme.casefold()}://{parts.hostname.casefold()}"
