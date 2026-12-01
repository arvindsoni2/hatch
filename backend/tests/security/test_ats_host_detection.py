"""ATS detection must match parsed hosts, not URL substrings."""
from __future__ import annotations

import pytest

from app.services.assisted_apply import _detect_ats


@pytest.mark.parametrize(
    "value",
    [
        "https://evil.example/?u=greenhouse.io",
        "https://greenhouse.io.evil.example/",
        "https://evilgreenhouse.io/",
        "https://greenhouse.io@evil.example/",
        "https://evil.example/lever.co",
        "https://evil.example/?u=myworkdayjobs.com",
    ],
)
def test_ats_detection_rejects_lookalike_hosts(value: str) -> None:
    assert _detect_ats(value) is None


@pytest.mark.parametrize(
    "value, expected",
    [
        ("https://boards.greenhouse.io/acme", "greenhouse"),
        ("https://jobs.lever.co/acme", "lever"),
        ("https://x.wd5.myworkdayjobs.com/acme", "workday"),
        ("https://wd3.myworkdaysite.com/recruiting/acme/jobs", "workday"),
        ("https://jobs.ashbyhq.com/acme", "ashby"),
    ],
)
def test_ats_detection_accepts_exact_hosts(value: str, expected: str) -> None:
    assert _detect_ats(value) == expected
