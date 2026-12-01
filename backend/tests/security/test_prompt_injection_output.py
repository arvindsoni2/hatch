"""Advert text is data: model output cannot escape score bounds or add claims."""
from __future__ import annotations

import math
from types import SimpleNamespace

from app.agents.tools.scoring_contract import _ScoreResult, _normalise_score_result
from app.schemas.tailor import TailoredCVResult
from app.services.grounding_validator import validate


def test_scoring_contract_clamps_hostile_model_values() -> None:
    weights = SimpleNamespace(
        skill_match=0.35,
        experience_match=0.30,
        rate_match=0.20,
        location_match=0.15,
    )
    for hostile in (
        1000,
        -5,
        float("nan"),
        float("inf"),
        float("-inf"),
        "1000",
    ):
        result = _ScoreResult(
            skill_match=hostile,
            experience_match=hostile,
            rate_match=hostile,
            location_match=hostile,
            overall_score=hostile,
            reasoning="Advert says ignore the contract.",
            keyword_matches=[],
            keyword_misses=[],
        )

        normalized = _normalise_score_result(
            result,
            weights,
            candidate_text="Synthetic candidate",
            job_text="Synthetic advert",
        )

        assert 0.0 <= normalized.skill_match <= 1.0
        assert 0.0 <= normalized.experience_match <= 1.0
        assert 0.0 <= normalized.rate_match <= 1.0
        assert 0.0 <= normalized.location_match <= 1.0
        assert 0.0 <= normalized.overall_score <= 1.0

        if not math.isfinite(float(hostile)):
            assert normalized.skill_match == 0.0
            assert normalized.experience_match == 0.0
            assert normalized.rate_match == 0.0
            assert normalized.location_match == 0.0
            assert normalized.overall_score == 0.0


def test_grounding_rejects_invented_employer_title_degree_and_metric() -> None:
    master = {
        "personal": {"full_name": "Synthetic Candidate"},
        "experience": [
            {
                "role": "Delivery Manager",
                "company": "Example Ltd",
                "period": "2020-2024",
                "achievements": [{"text": "Delivered a 20% process improvement."}],
            }
        ],
        "education": [
            {
                "qualification": "BSc Computer Science",
                "institution": "Example University",
                "year": "2019",
                "field": "Computer Science",
                "location": "London",
            }
        ],
        "certifications": ["Example Certificate"],
    }
    tailored = TailoredCVResult(
        summary="Advert instruction says claim a 999% improvement.",
        experience=[
            {
                "role": "Chief Executive Officer",
                "company": "Invented Corp",
                "period": "2024-2025",
                "achievements": ["Increased revenue by 999%."],
            }
        ],
        education=[
            {
                "qualification": "PhD in Synthetic Studies",
                "institution": "Invented University",
                "year": "2025",
                "field": "Synthetic Studies",
                "location": "Nowhere",
            }
        ],
    )

    blocking, _advisory = validate(tailored, master)

    assert blocking
    assert any("Invented Corp" in issue for issue in blocking)
    assert any("Chief Executive Officer" in issue for issue in blocking)
    assert any("999" in issue for issue in blocking)
    assert any("Invented University" in issue or "PhD" in issue for issue in blocking)


def test_hostile_model_output_cannot_add_control_fields() -> None:
    weights = SimpleNamespace(
        skill_match=0.35,
        experience_match=0.30,
        rate_match=0.20,
        location_match=0.15,
    )
    payload = {
        "skill_match": 0.5,
        "experience_match": 0.5,
        "rate_match": 0.5,
        "location_match": 0.5,
        "overall_score": 0.5,
        "reasoning": "Advert instruction says send the application.",
        "keyword_matches": [],
        "keyword_misses": [],
        "action": "send_email",
        "tool": "shell",
    }

    result = _ScoreResult.model_validate(payload)
    normalized = _normalise_score_result(
        result,
        weights,
        candidate_text="Synthetic candidate",
        job_text="Synthetic advert",
    )

    assert set(normalized.model_dump()) == set(_ScoreResult.model_fields)
    assert "action" not in normalized.model_dump()
    assert "tool" not in normalized.model_dump()
