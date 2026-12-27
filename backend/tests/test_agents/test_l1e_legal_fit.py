"""L1-E RED contract: legal fit from rules (tests only, no implementation).

These tests define the proposed contract. They fail at the missing
`local_scorer.legal_fit` import until L1-E is implemented.

Contract assumed by these tests:

- `legal_fit(job, profile) -> float | None` returns a cap for `location_match`
  (0.0 <= cap <= 1.0), or None when no legal rule applies.
- `rule_rate_location` applies `min(location_match, legal_fit(...))` when the
  cap is not None.
- Local, semantic and LLM paths all call `rule_rate_location`, so they return
  the same legal-adjusted location value.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import select

from app.agents.tools import semantic_scorer
from app.agents.tools.local_scorer import (
    _normalise,
    location_match,
    rule_rate_location,
    score_locally,
)
from app.agents.tools.scoring_contract import _ScoreResult
from app.models.job import JobPosting
from app.models.job_score import JobScore
from app.schemas.profile import Profile

# Proposed caps for the "penalise" rows. Zero rows are hard legal mismatches.
LOCATION_CAP_IR35 = 0.5
LOCATION_CAP_CLEARANCE = 0.25
LOCATION_CAP_SOFT = 0.5


def _profile(locale: str = "uk", **legal_preferences: str) -> Profile:
    return Profile.model_validate(
        {
            "locale": locale,
            "candidate": {"title": "Senior Cloud Architect", "years_experience": 12},
            "skills": {
                "primary": ["AWS", "Python"],
                "secondary": ["Terraform", "Kubernetes"],
            },
            "search": {
                "target_roles": ["Cloud Architect"],
                "locations": [
                    {"city": "London", "country": "UK", "remote_preference": "remote"}
                ],
            },
            "compensation": {
                "min_rate": 500,
                "max_rate": 750,
                "currency": "GBP",
                "rate_type": "daily",
                "legal_preferences": legal_preferences,
            },
            "scoring": {"method": "local", "shortlist_threshold": 0.75},
        }
    )


def _job(**overrides) -> JobPosting:
    values = dict(
        id=str(uuid.uuid4()),
        title="Senior Cloud Architect",
        company="Synthetic Corp",
        location="London remote",
        rate_text="GBP 600/day",
        rate_min=600.0,
        rate_max=600.0,
        currency="GBP",
        description="Synthetic remote UK contract requiring AWS and Python.",
        url=f"https://example.invalid/{uuid.uuid4()}",
        source="synthetic",
        scraped_at=datetime.utcnow(),
    )
    values.update(overrides)
    return JobPosting(**values)


def _legal_fit(job, profile):
    from app.agents.tools.local_scorer import legal_fit

    return legal_fit(job, profile)


def _base_location(job, profile) -> float:
    jd_lower = _normalise((job.description or "") + " " + (job.location or ""))
    return location_match(jd_lower, profile)


def _assert_penalty(job, profile, cap: float) -> None:
    base = _base_location(job, profile)
    assert _legal_fit(job, profile) == pytest.approx(cap)
    _, location = rule_rate_location(job, profile)
    assert location == pytest.approx(min(base, cap))
    assert score_locally(job, profile).location_match == pytest.approx(
        min(base, cap)
    )


def _assert_neutral(job, profile) -> None:
    base = _base_location(job, profile)
    assert _legal_fit(job, profile) is None
    _, location = rule_rate_location(job, profile)
    assert location == pytest.approx(base)
    assert score_locally(job, profile).location_match == pytest.approx(base)


def test_uk_ir35_conflict_penalises_location() -> None:
    profile = _profile("uk", ir35_preference="outside")
    _assert_penalty(
        _job(
            ir35_status="inside",
            description="Inside IR35 remote UK contract.",
        ),
        profile,
        LOCATION_CAP_IR35,
    )
    _assert_penalty(
        _job(ir35_status="outside"),
        _profile("uk", ir35_preference="inside"),
        LOCATION_CAP_IR35,
    )
    # No penalty for an explicit "any", an absent stored signal, or a low base.
    _assert_neutral(_job(ir35_status="inside"), _profile("uk", ir35_preference="any"))
    _assert_neutral(_job(ir35_status=None), profile)
    low_base = _job(
        location="Santiago, Chile",
        description="Onsite contract.",
        ir35_status="inside",
    )
    base = _base_location(low_base, profile)
    assert base < LOCATION_CAP_IR35
    assert _legal_fit(low_base, profile) == pytest.approx(LOCATION_CAP_IR35)
    _, low_location = rule_rate_location(low_base, profile)
    assert low_location == pytest.approx(base)


def test_uk_sponsorship_unavailable_zeroes_location() -> None:
    profile = _profile("uk", right_to_work="requires_sponsorship")
    _assert_penalty(
        _job(description="Remote UK contract. No sponsorship available."),
        profile,
        0.0,
    )
    _assert_neutral(
        _job(description="Remote UK contract. Visa sponsorship available."),
        profile,
    )


def test_us_sponsorship_unavailable_zeroes_location() -> None:
    profile = _profile("us", work_auth="requires_sponsorship")
    _assert_penalty(
        _job(
            description=(
                "Remote US contract. Must be authorized to work in the US "
                "without sponsorship."
            )
        ),
        profile,
        0.0,
    )
    _assert_neutral(
        _job(description="Remote US contract. H-1B sponsorship available."),
        profile,
    )


def test_us_clearance_gap_penalises_location() -> None:
    profile = _profile("us", clearance="none")
    _assert_penalty(
        _job(description="Remote US contract. Active Secret clearance required."),
        profile,
        LOCATION_CAP_CLEARANCE,
    )
    _assert_neutral(
        _job(description="Remote US contract. Secret clearance required."),
        _profile("us", clearance="secret"),
    )
    _assert_neutral(
        _job(description="Remote US contract. No clearance required."),
        profile,
    )


def test_de_work_permit_required_zeroes_location() -> None:
    profile = _profile("de", work_permit="requires_sponsorship")
    _assert_penalty(
        _job(
            description=(
                "Remote DE contract. EU citizenship or a German work permit "
                "required."
            )
        ),
        profile,
        0.0,
    )
    _assert_neutral(
        _job(description="Remote DE contract. Visa sponsorship available."),
        profile,
    )


def test_de_language_b2_penalises_location() -> None:
    profile = _profile("de", language="basic")
    _assert_penalty(
        _job(description="Remote DE contract. German B2 required."),
        profile,
        LOCATION_CAP_SOFT,
    )
    for level in ("professional", "native"):
        _assert_neutral(
            _job(description="Remote DE contract. German B2 required."),
            _profile("de", language=level),
        )


def test_in_immediate_joiner_penalises_location() -> None:
    profile = _profile("in", notice_period="90_days")
    _assert_penalty(
        _job(description="Remote IN contract. Immediate joiner required."),
        profile,
        LOCATION_CAP_SOFT,
    )
    for period in ("immediate", "15_days", "30_days"):
        _assert_neutral(
            _job(description="Remote IN contract. Immediate joiner required."),
            _profile("in", notice_period=period),
        )


def test_in_work_pattern_mismatch_penalises_location() -> None:
    profile = _profile("in", work_preference="remote")
    _assert_penalty(
        _job(working_pattern="onsite", description="Onsite contract."),
        profile,
        LOCATION_CAP_SOFT,
    )
    _assert_neutral(_job(working_pattern="remote"), profile)
    _assert_neutral(_job(working_pattern=None), profile)


@pytest.mark.asyncio
async def test_legal_fit_identical_across_paths(db_session) -> None:
    from app.agents.scorer_agent import ScorerAgent

    profile = _profile("uk", ir35_preference="outside")
    job = _job(
        ir35_status="inside",
        description="Inside IR35 remote UK contract requiring AWS and Python.",
    )
    expected = LOCATION_CAP_IR35

    assert _legal_fit(job, profile) == pytest.approx(expected)
    _, rule_location = rule_rate_location(job, profile)
    assert rule_location == pytest.approx(expected)
    assert score_locally(job, profile).location_match == pytest.approx(expected)

    with (
        patch.object(semantic_scorer, "embed", return_value=[1.0, 0.0]),
        patch("app.agents.tools.embedder.cosine", return_value=0.82),
    ):
        semantic = semantic_scorer.score_semantic(
            job, profile, "Synthetic candidate"
        )
    assert semantic.location_match == pytest.approx(expected)

    db_session.add(job)
    await db_session.commit()

    triage_llm = MagicMock()
    triage_llm.ainvoke = AsyncMock(
        return_value=MagicMock(relevant=True, reason="ok")
    )
    primary_llm = MagicMock()
    primary_llm.ainvoke = AsyncMock(
        return_value=_ScoreResult(
            skill_match=0.8,
            experience_match=0.8,
            rate_match=1.0,
            location_match=1.0,
            overall_score=1.0,
            reasoning="synthetic model output",
        )
    )
    limiter = MagicMock()
    limiter.acquire = AsyncMock()
    limiter.record_429 = MagicMock()

    scorer = ScorerAgent()
    scorer._bus = AsyncMock()
    scorer._bus.emit = AsyncMock(return_value="event-id")
    await scorer._score_with_llm_judge(
        {"id": str(uuid.uuid4()), "payload": {"job_id": job.id}},
        job,
        db_session,
        profile,
        triage_llm,
        primary_llm,
        limiter,
        resume_text="Synthetic candidate with AWS and Python.",
    )

    stored = (
        await db_session.execute(select(JobScore).where(JobScore.job_id == job.id))
    ).scalar_one()
    assert stored.location_match == pytest.approx(expected)


def test_legal_fit_neutral_without_preferences() -> None:
    cases = [
        # Empty preference.
        (_job(ir35_status="inside"), _profile("uk")),
        # Absent job signal for a preference that is set.
        (
            _job(description="Remote UK contract requiring AWS.", ir35_status=None),
            _profile("uk", right_to_work="requires_sponsorship"),
        ),
        # Locales without legal scoring guidance.
        (_job(ir35_status="inside"), _profile("ae", ir35_preference="outside")),
        (_job(ir35_status="inside"), _profile("ie", ir35_preference="outside")),
    ]
    for job, profile in cases:
        _assert_neutral(job, profile)
