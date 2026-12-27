"""L1-E edge checks: sponsor verb, sentence negation guard, clearance rank."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.agents.tools.local_scorer import legal_fit


def _fit(locale: str, prefs: dict[str, str], **job: str) -> float | None:
    profile = SimpleNamespace(
        locale=locale, compensation=SimpleNamespace(legal_preferences=prefs)
    )
    return legal_fit(SimpleNamespace(**job), profile)


@pytest.mark.parametrize(
    "description",
    [
        "We cannot sponsor visas.",
        "We can't sponsor visas.",
        "We are unable to sponsor visas.",
        "We will not sponsor visas.",
        "We won't sponsor visas.",
        "We do not sponsor visas.",
        "We don't sponsor visas.",
    ],
)
def test_sponsor_verb_pattern_matches(description: str) -> None:
    assert _fit(
        "uk", {"right_to_work": "requires_sponsorship"}, description=description
    ) == 0.0


def test_negation_guard_is_sentence_scoped() -> None:
    prefs = {"language": "basic"}
    assert _fit("de", prefs, description="German B2 required, nice to have.") is None
    assert _fit("de", prefs, description="German B2 required (a plus).") is None
    assert _fit("de", prefs, description="German B2 required, not necessary.") is None
    assert _fit(
        "de", prefs, description="German B2 required.\nNice to have."
    ) == 0.5


def test_highest_matched_clearance_wins() -> None:
    text = "Secret clearance or Top Secret clearance required."
    assert _fit("us", {"clearance": "public_trust"}, description=text) == 0.25
    assert _fit("us", {"clearance": "secret"}, description=text) == 0.25
    assert _fit("us", {"clearance": "top_secret"}, description=text) is None
