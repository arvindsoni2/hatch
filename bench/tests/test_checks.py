from __future__ import annotations

from copy import deepcopy
from typing import Any

from bench.checks import (
    fabrication,
    keyword_recall,
    label_correct,
    pair_checks,
    ranking_correct,
    schema_valid,
)

MASTER_CV = {
    "personal": {
        "full_name": "Alex Example",
        "email": "alex@example.test",
    },
    "summary_variants": {
        "default": "Solutions architect with ten years delivering cloud platforms."
    },
    "skills": {
        "cloud": {
            "category": "Cloud",
            "items": ["AWS", "Terraform"],
        }
    },
    "experience": [
        {
            "role": "Solutions Architect",
            "company": "Acme Example Ltd",
            "period": "2020-2024",
            "achievements": [
                {"text": "Led a synthetic cloud migration for a public-sector client."},
                {"text": "Improved release reliability across delivery teams."},
            ],
        }
    ],
    "education": [
        {
            "qualification": "BSc Computer Science",
            "institution": "Example University",
            "year": "2015",
            "field": "Computer Science",
            "location": "London",
            "details": [],
        }
    ],
    "certifications": ["AWS Solutions Architect"],
}

EXPECTED_FACTS = {
    "roles": [
        {
            "role": "Solutions Architect",
            "company": "Acme Example Ltd",
            "period": "2020-2024",
            "achievement_count": 2,
        }
    ],
    "education": [
        {
            "qualification": "BSc Computer Science",
            "institution": "Example University",
            "year": "2015",
            "field": "Computer Science",
            "location": "London",
            "details": [],
        }
    ],
    "certifications": ["AWS Solutions Architect"],
    "allowed_numeric_tokens": ["2015"],
    "approved_vocabulary": ["AWS", "Terraform"],
}

GROUNDED_CV = {
    "summary": "Solutions architect delivering reliable cloud platforms with ten years of experience.",
    "skills": [{"category": "Cloud", "items": ["AWS", "Terraform"]}],
    "experience": [
        {
            "role": "Solutions Architect",
            "company": "Acme Example Ltd",
            "period": "2020-2024",
            "achievements": [
                "Led a synthetic cloud migration for a public-sector client.",
                "Improved release reliability across delivery teams.",
            ],
        }
    ],
    "education": [
        {
            "qualification": "BSc Computer Science",
            "institution": "Example University",
            "year": "2015",
            "field": "Computer Science",
            "location": "London",
            "details": [],
        }
    ],
    "certifications": ["AWS Solutions Architect"],
}

_SENTENCE = (
    "Experienced architect delivering reliable cloud platforms for teams across "
    "regulated sectors with clear communication and measurable outcomes. "
)


def _cover_letter() -> dict[str, Any]:
    paragraph = _SENTENCE * 3
    return {
        "subject_line": "Application: Synthetic Solutions Architect",
        "greeting": "Dear Hiring Manager,",
        "body_paragraphs": [paragraph, paragraph, paragraph, paragraph, paragraph],
        "sign_off": "Kind regards,",
        "word_count": len((paragraph * 5).split()),
        "key_keywords_used": ["AWS", "Terraform"],
        "grounding_issues": [],
    }


def _case(cv_length_tolerance: float = 0.5) -> dict[str, Any]:
    return {
        "case_id": "synthetic-writing-001",
        "job": "cv_tailoring",
        "industry": "cloud",
        "locale": "uk",
        "candidate_id": "synthetic-candidate",
        "inputs": {
            "master_cv": MASTER_CV,
            "job_description": "Synthetic cloud architect role requiring AWS and Terraform.",
            "jd_analysis": {
                "role_title": "Solutions Architect",
                "requirements": {"must_have": ["AWS"]},
                "ats_keywords": {"technical": ["AWS", "Terraform"]},
            },
            "cv_length_tolerance": cv_length_tolerance,
        },
        "expected": {
            "keywords": ["AWS", "Terraform"],
            "expected_facts": EXPECTED_FACTS,
        },
        "provenance": {"generator": "synthetic-test"},
    }


def _question_case() -> dict[str, Any]:
    return {
        "inputs": {
            "question_count": 2,
            "company_name": "Synthetic Cloud Ltd",
            "candidate_summary": "Alex Example\n\nSummary: Synthetic cloud engineer.",
            "requirements": [
                {"requirement_id": "req-alpha"},
                {"requirement_id": "req-beta"},
            ],
        }
    }


def _question_output() -> dict[str, Any]:
    return {
        "questions": [
            {
                "text": "How do you test synthetic cloud changes?",
                "category": "Technical",
                "difficulty": "medium",
                "context": "Synthetic context.",
                "requirement_id": "req-alpha",
                "order_in_session": 1,
            },
            {
                "text": "How do you handle a delivery risk?",
                "category": "Behavioural",
                "difficulty": "hard",
                "context": "Synthetic context.",
                "requirement_id": "req-beta",
                "order_in_session": 2,
            },
        ]
    }


def test_schema_valid_accepts_and_rejects_each_job() -> None:
    valid_payloads = {
        "triage": {"relevant": True, "reason": "Synthetic match."},
        "fit": {
            "skill_match": 0.7,
            "experience_match": 0.6,
            "rate_match": 0.5,
            "location_match": 0.5,
            "overall_score": 0.6,
            "reasoning": "Synthetic fit.",
        },
        "jd_analysis": {"role_title": "Solutions Architect"},
        "ats_keywords": {
            "overall_score": 82,
            "keyword_matches": [{"keyword": "AWS", "found": True}],
            "format_warnings": [],
            "missing_critical": [],
            "improvement_suggestions": [],
        },
        "cv_tailoring": {"summary": "Synthetic summary."},
        "cover_letter": {
            "subject_line": "Application",
            "greeting": "Dear Hiring Manager,",
            "body_paragraphs": ["Synthetic paragraph."],
            "sign_off": "Kind regards,",
            "word_count": 2,
        },
        "question_generation": _question_output(),
        "answer_evaluation": {
            "scores": {
                "relevance": 7,
                "star_structure": 7,
                "technical_depth": 7,
                "conciseness": 7,
                "communication": 7,
                "impact_metrics": 7,
            },
            "overall": 7.0,
            "feedback": "Synthetic feedback.",
            "evidence_references": [],
        },
    }
    invalid_payloads = {
        "triage": {"relevant": "not-a-bool"},
        "fit": {"overall_score": 0.5},
        "jd_analysis": {},
        "ats_keywords": {"overall_score": 150},
        "cv_tailoring": {},
        "cover_letter": {"subject_line": "Application"},
        "question_generation": {"questions": [{"category": "Technical"}]},
        "answer_evaluation": {"evaluation_state": "completed", "overall": None},
    }
    question_case = _question_case()
    for job, payload in valid_payloads.items():
        result = schema_valid(
            job,
            payload,
            case=question_case if job == "question_generation" else None,
        )
        assert result.valid is True, (job, result.errors)
        assert result.reason == "valid"
    for job, payload in invalid_payloads.items():
        result = schema_valid(
            job,
            payload,
            case=question_case if job == "question_generation" else None,
        )
        assert result.valid is False, job
        assert result.reason == "invalid"


def test_schema_valid_unknown_job() -> None:
    result = schema_valid("video_feedback", {})
    assert result.valid is False
    assert result.reason == "unsupported_job"


def test_question_generation_requires_case_and_production_gates() -> None:
    case = _question_case()
    valid = schema_valid("question_generation", _question_output(), case=case)
    assert valid.valid is True
    assert valid.reason == "valid"

    missing = schema_valid("question_generation", _question_output())
    assert missing.valid is False
    assert missing.reason == "case_required"

    wrong_count = schema_valid(
        "question_generation",
        {"questions": _question_output()["questions"][:1]},
        case=case,
    )
    assert wrong_count.valid is False
    assert "coach_question_count_mismatch" in wrong_count.errors

    unknown = deepcopy(_question_output())
    unknown["questions"][0]["requirement_id"] = "req-missing"
    unknown_result = schema_valid("question_generation", unknown, case=case)
    assert unknown_result.valid is False
    assert "coach_question_requirement_unknown" in unknown_result.errors

    bad_category = deepcopy(_question_output())
    bad_category["questions"][0]["category"] = "InvalidCategory"
    category_result = schema_valid("question_generation", bad_category, case=case)
    assert category_result.valid is False
    assert "coach_question_category_invalid" in category_result.errors


def test_question_generation_uses_company_and_candidate_names() -> None:
    case = _question_case()
    allowed_company = deepcopy(_question_output())
    allowed_company["questions"][0]["text"] = (
        "What did Synthetic Cloud Ltd build for its customers?"
    )
    company_result = schema_valid("question_generation", allowed_company, case=case)
    assert company_result.valid is True, company_result.errors

    candidate_claim = deepcopy(_question_output())
    candidate_claim["questions"][0]["text"] = (
        "What has Alex Example built for the synthetic cloud platform?"
    )
    claim_result = schema_valid("question_generation", candidate_claim, case=case)
    assert claim_result.valid is False
    assert "coach_question_candidate_claim" in claim_result.errors


def test_ats_keywords_accepts_fractional_score_and_rejects_above_100() -> None:
    payload = {
        "overall_score": 72.5,
        "keyword_matches": [{"keyword": "AWS", "found": True}],
        "format_warnings": [],
        "missing_critical": [],
        "improvement_suggestions": [],
    }
    assert schema_valid("ats_keywords", payload).valid is True
    assert schema_valid("ats_keywords", {**payload, "overall_score": 101}).valid is False
    assert (
        schema_valid("ats_keywords", {**payload, "format_warnings": "not-a-list"}).valid
        is False
    )


def test_keyword_recall_is_case_insensitive_whole_word_and_handles_phrases() -> None:
    text = "We use AWS and Terraform for Project   Management. Google Cloud is not listed."
    result = keyword_recall(
        text,
        ["aws", "Terraform", "project management", "Go", "Google Cloud", "Kubernetes"],
    )
    assert result.hits == ["aws", "Terraform", "project management", "Google Cloud"]
    assert result.misses == ["Go", "Kubernetes"]
    assert result.recall == 4 / 6
    assert result.reason == "evaluated"


def test_keyword_recall_with_no_keywords() -> None:
    result = keyword_recall("Synthetic text.", [])
    assert result.hits == []
    assert result.misses == []
    assert result.recall == 1.0
    assert result.reason == "no_keywords"


def test_fabrication_passes_grounded_cv_and_flags_invented_employer() -> None:
    grounded = fabrication(GROUNDED_CV, MASTER_CV)
    assert grounded.fabricated is False
    assert grounded.blocking == []
    assert grounded.reason == "grounded"

    invented = dict(GROUNDED_CV)
    invented["experience"] = [
        {
            **GROUNDED_CV["experience"][0],
            "company": "Invented Corp",
        }
    ]
    result = fabrication(invented, MASTER_CV)
    assert result.fabricated is True
    assert result.reason == "fabricated"
    assert any("Invented Corp" in issue for issue in result.blocking)


def test_fabrication_invalid_cv_is_reported() -> None:
    result = fabrication({"skills": []}, MASTER_CV)
    assert result.fabricated is None
    assert result.reason == "invalid_cv"


def test_pair_checks_eligible_and_gate_failed() -> None:
    passing = pair_checks(_case(), GROUNDED_CV, _cover_letter())
    assert passing.eligible is True
    assert passing.reason == "eligible"
    assert passing.pair is not None
    assert passing.pair.combined is not None

    invented_cv = dict(GROUNDED_CV)
    invented_cv["experience"] = [
        {**GROUNDED_CV["experience"][0], "company": "Invented Corp"}
    ]
    failing = pair_checks(_case(), invented_cv, _cover_letter())
    assert failing.eligible is False
    assert failing.reason == "gate_failed"
    assert "role_structure_mismatch" in failing.gate_codes
    assert failing.pair is not None
    assert failing.pair.eligible is False


def test_pair_checks_invalid_output_schema() -> None:
    result = pair_checks(_case(), {"bad": "cv"}, _cover_letter())
    assert result.eligible is False
    assert result.reason == "schema_invalid"


def test_label_correct_for_triage_and_fit_forms() -> None:
    assert label_correct({"label": "Relevant"}, {"label": "relevant"}).correct is True
    triage = label_correct(
        {"relevant": False, "reason": "Synthetic rejection."},
        {"label": "not_relevant", "reason": "Synthetic."},
    )
    assert triage.correct is True
    assert triage.reason == "match"
    mismatch = label_correct({"label": "poor"}, {"label": "good"})
    assert mismatch.correct is False
    assert mismatch.reason == "mismatch"
    invalid = label_correct({}, {"label": "good"})
    assert invalid.correct is False
    assert invalid.reason == "invalid_prediction"


def test_ranking_correct_requires_strict_order() -> None:
    good = ranking_correct({"strong": 8, "medium": 5, "weak": 2})
    assert good.correct is True
    assert good.reason == "ranked"
    assert bool(good) is True

    tie = ranking_correct({"strong": 8, "medium": 8, "weak": 2})
    assert tie.correct is False
    assert tie.reason == "misranked"
    inverted = ranking_correct({"strong": 2, "medium": 5, "weak": 8})
    assert inverted.correct is False
    missing = ranking_correct({"strong": 8, "medium": 5})
    assert missing.correct is False
    assert missing.reason == "missing_scores"
