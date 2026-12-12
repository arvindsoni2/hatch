"""L1-B: rate and location come from rules on every scoring path (DL4)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import select

from app.agents.tools import semantic_scorer
from app.agents.tools.local_scorer import score_locally
from app.agents.tools.scoring_contract import (
    ScoringPrompts,
    _ScoreResult,
    _normalise_score_result,
)
from app.models.job import JobPosting
from app.models.job_score import JobScore
from app.schemas.profile import Profile

CASES = json.loads(
    (Path(__file__).parent.parent / "fixtures" / "l1b_rate_location_cases.json").read_text()
)


def _profile(**overrides) -> MagicMock:
    profile = MagicMock()
    profile.locale = "uk"
    profile.scoring.method = "llm"
    profile.scoring.shortlist_threshold = 0.75
    profile.scoring.weights.skill_match = 0.35
    profile.scoring.weights.experience_match = 0.30
    profile.scoring.weights.rate_match = 0.20
    profile.scoring.weights.location_match = 0.15
    profile.llm.provider = "anthropic"
    profile.llm.triage_model = "claude-haiku-4-5-20251001"
    profile.llm.primary_model = "claude-sonnet-4-6"
    profile.candidate.title = "Senior Cloud Architect"
    profile.candidate.years_experience = 12
    profile.skills.primary = ["AWS", "Python"]
    profile.skills.secondary = ["Terraform", "Kubernetes"]
    profile.search.target_roles = ["Cloud Architect"]
    profile.search.locations = [
        MagicMock(city="London", country="UK", remote_preference="remote")
    ]
    profile.compensation.min_rate = 500
    profile.compensation.max_rate = 750
    profile.compensation.rate_type = "daily"
    profile.compensation.currency = "GBP"
    profile.compensation.legal_preferences = {}
    profile.domains.preferred = ["Finance"]
    profile.proof_points = []
    for key, value in overrides.items():
        setattr(profile, key, value)
    return profile


def _job(**overrides) -> JobPosting:
    values = dict(
        id=str(uuid.uuid4()),
        title="Senior Cloud Architect",
        company="Synthetic Corp",
        location="London remote",
        rate_text="GBP 900/day",
        rate_min=900.0,
        rate_max=900.0,
        currency="GBP",
        description=(
            "Requires AWS, Python, Terraform, Kubernetes and 5+ years experience. "
            "Remote UK contract."
        ),
        url=f"https://example.invalid/{uuid.uuid4()}",
        source="synthetic",
        scraped_at=datetime.utcnow(),
    )
    values.update(overrides)
    return JobPosting(**values)


def _model_score(**overrides) -> _ScoreResult:
    values = dict(
        skill_match=0.8,
        experience_match=0.8,
        rate_match=1.0,
        location_match=1.0,
        overall_score=1.0,
        reasoning="synthetic model output",
    )
    values.update(overrides)
    return _ScoreResult(**values)


def test_rate_and_location_rules_identical_across_paths():
    profile = _profile()

    from app.agents.tools.local_scorer import rate_match, rule_rate_location

    cases = [
        # Stored rate equals the advertised rate.
        _job(
            location="London remote",
            description=(
                "Requires AWS, Python, Terraform, Kubernetes and 5+ years experience. "
                "Remote UK contract paying GBP 600 per day."
            ),
            rate_text="GBP 600/day",
            rate_min=600.0,
            rate_max=600.0,
        ),
        # Stored rate disagrees with the advertised text: stored wins everywhere.
        _job(
            location="Santiago, Chile",
            description=(
                "Requires AWS, Python, Terraform, Kubernetes and 5+ years experience. "
                "Onsite attendance only. Paying GBP 400 per day."
            ),
            rate_text="GBP 400/day",
            rate_min=900.0,
            rate_max=900.0,
        ),
    ]

    for job in cases:
        rule_rate, rule_location = rule_rate_location(job, profile)
        local = score_locally(job, profile)
        assert local.rate_match == rule_rate
        assert local.location_match == rule_location

        with (
            patch.object(semantic_scorer, "embed", return_value=[1.0, 0.0]),
            patch("app.agents.tools.embedder.cosine", return_value=0.82),
        ):
            semantic = semantic_scorer.score_semantic(
                job, profile, "Synthetic candidate"
            )
        assert semantic.rate_match == rule_rate
        assert semantic.location_match == rule_location

        normalized = _normalise_score_result(
            _model_score(),
            profile.scoring.weights,
            candidate_text="Synthetic candidate",
            job_text="Synthetic advert",
            rate_match=rule_rate,
            location_match=rule_location,
        )
        assert normalized.rate_match == rule_rate
        assert normalized.location_match == rule_location

    differing = cases[1]
    jd_lower = f"{differing.description} {differing.location}".lower()
    assert rate_match(jd_lower, profile) == 0.7
    assert rule_rate_location(differing, profile)[0] == 0.9


async def test_llm_path_ignores_model_rate_and_location(db_session):
    from app.agents.scorer_agent import ScorerAgent

    job = _job(
        location="Santiago, Chile",
        rate_text="GBP 2000/day",
        rate_min=2000.0,
        rate_max=2000.0,
        description=(
            "Requires AWS, Python, Terraform, Kubernetes and 5+ years experience. "
            "Onsite attendance only."
        ),
    )
    db_session.add(job)
    await db_session.commit()

    profile = _profile()
    triage_llm = MagicMock()
    triage_llm.ainvoke = AsyncMock(return_value=MagicMock(relevant=True, reason="ok"))
    primary_llm = MagicMock()
    primary_llm.ainvoke = AsyncMock(return_value=_model_score())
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
    assert stored.rate_match == 0.4
    assert stored.location_match == 0.3
    assert stored.skill_match == 0.8
    assert stored.experience_match == 0.8
    assert stored.overall_score == round(0.8 * 0.35 + 0.8 * 0.30 + 0.4 * 0.20 + 0.3 * 0.15, 4)


def test_prompts_do_not_request_rate_or_location():
    prompts = ScoringPrompts()
    job = _job()
    profile = _profile()

    detailed = prompts._build_scoring_prompt(job, profile)
    judge = prompts._build_llm_judge_prompt(job, profile, "Synthetic resume text")

    for prompt in (detailed, judge):
        assert "rate_match" not in prompt
        assert "location_match" not in prompt
        assert "Score on four dimensions" not in prompt
    assert "skill_match" in detailed
    assert "experience_match" in judge


GOLDEN_CASES = [
    case
    for case in CASES
    # Stored rate must be absent or identical to the advertised text.
    if case["id"] not in {"strong-02", "poor-02", "stored-overrides-text-01"}
]


@pytest.mark.parametrize("case", GOLDEN_CASES, ids=lambda case: case["id"])
def test_local_path_scores_unchanged(case):
    profile = Profile.model_validate(case["profile"])
    data = case["job"]
    job = JobPosting(
        id=f"synthetic-{case['id']}",
        title=data["title"],
        company="Synthetic Industries",
        description=data["description"],
        location=data["location"],
        rate_text=data["rate_text"],
        rate_min=data["rate_min"],
        rate_max=data["rate_max"],
        currency="GBP",
        url=f"https://example.invalid/{case['id']}",
        source="synthetic",
    )

    golden = {
        "strong-01": (1.0, 0.94, 0.9, 1.0, 0.962),
        "strong-03": (1.0, 0.94, 0.9, 1.0, 0.962),
        "borderline-01": (0.333, 0.9, 0.6, 1.0, 0.657),
        "poor-01": (0.0, 0.2, 0.6, 0.3, 0.225),
        "poor-02": (0.0, 0.9, 0.6, 1.0, 0.54),
        "annual-01": (1.0, 0.94, 0.9, 1.0, 0.962),
        "onsite-01": (1.0, 0.94, 0.9, 0.95, 0.955),
        "remote-mismatch-01": (0.667, 0.94, 0.9, 0.3, 0.74),
        "no-rate-01": (1.0, 0.94, 0.6, 1.0, 0.902),
    }[case["id"]]
    result = score_locally(job, profile)
    assert (
        result.skill_match,
        result.experience_match,
        result.rate_match,
        result.location_match,
        result.overall_score,
    ) == golden
    assert (result.overall_score >= profile.scoring.shortlist_threshold) is case[
        "expected_shortlist"
    ]


def test_semantic_path_scores_unchanged():
    job = _job(
        description=(
            "Requires AWS, Python, Terraform, Kubernetes and 5+ years experience. "
            "Remote UK contract paying GBP 600 per day."
        ),
        rate_text="GBP 600/day",
        rate_min=600.0,
        rate_max=600.0,
    )
    profile = _profile()

    with (
        patch.object(semantic_scorer, "embed", return_value=[1.0, 0.0]),
        patch("app.agents.tools.embedder.cosine", return_value=0.82),
    ):
        result = semantic_scorer.score_semantic(job, profile, "Synthetic candidate")

    assert result.skill_match == 0.82
    assert result.experience_match == 0.94
    assert result.rate_match == 0.9
    assert result.location_match == 1.0
    assert result.overall_score == 0.863
    assert result.scoring_method == "semantic"


def test_runtime_score_validation_passes_with_rule_values():
    from app.runtime_bindings.migration.scoring import score_output, validate_job_score

    from app.agents.tools.local_scorer import rule_rate_location

    job = _job()
    profile = _profile()
    rule_rate, rule_location = rule_rate_location(job, profile)
    normalized = _normalise_score_result(
        _model_score(skill_match=0.8, experience_match=0.7),
        profile.scoring.weights,
        candidate_text="Synthetic candidate",
        job_text="Synthetic advert",
        rate_match=rule_rate,
        location_match=rule_location,
    )
    output = score_output(normalized)

    finding = validate_job_score(output, profile.scoring.weights)

    assert finding.status == "passed"
    assert output.rate_match == rule_rate
    assert output.location_match == rule_location
    assert output.overall_score == round(
        0.8 * 0.35 + 0.7 * 0.30 + rule_rate * 0.20 + rule_location * 0.15, 4
    )


def test_rate_and_location_public_rules_are_stable():
    """The renamed rules keep their original thresholds for the same inputs."""
    from app.agents.tools.local_scorer import location_match, rate_match

    profile = _profile()
    assert rate_match("rate gbp 600 per day", profile) == 0.9
    assert rate_match("rate gbp 900 per day", profile) == 0.9
    assert rate_match("no pay stated", profile) == 0.6
    assert location_match("london remote", profile) == 1.0
    assert location_match("santiago onsite", profile) == 0.3
