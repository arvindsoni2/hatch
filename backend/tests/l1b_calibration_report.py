"""Print shortlist counts for the L1-B synthetic calibration set.

Works on every measured tree: when the normaliser accepts rule rate/location
overrides the LLM assembly is run the new way, otherwise the model's values are
used. Local and semantic scoring come from the tree's own code, so this script
shows the stored-first fix as well as the prompt fix.

Run from backend/: python tests/l1b_calibration_report.py
"""

from __future__ import annotations

import inspect
import json
from pathlib import Path
from unittest.mock import patch

from app.agents.tools import semantic_scorer
from app.agents.tools.local_scorer import score_locally
from app.agents.tools.scoring_contract import _ScoreResult, _normalise_score_result
from app.models.job import JobPosting
from app.schemas.profile import Profile

CASES = json.loads(
    (Path(__file__).parent / "fixtures" / "l1b_rate_location_cases.json").read_text()
)

# Deterministic stand-in for the sentence-transformer in the semantic path.
SEMANTIC_COSINE = 0.7


def _job(data: dict, case_id: str) -> JobPosting:
    return JobPosting(
        id=f"synthetic-{case_id}",
        title=data["title"],
        company="Synthetic Industries",
        description=data["description"],
        location=data["location"],
        rate_text=data["rate_text"],
        rate_min=data["rate_min"],
        rate_max=data["rate_max"],
        currency="GBP",
        url=f"https://example.invalid/{case_id}",
        source="synthetic",
    )


def _model_score(model: dict) -> _ScoreResult:
    return _ScoreResult(
        skill_match=model["skill_match"],
        experience_match=model["experience_match"],
        rate_match=1.0,
        location_match=1.0,
        overall_score=1.0,
        reasoning="synthetic model output",
    )


def _semantic(job: JobPosting, profile: Profile):
    with (
        patch.object(semantic_scorer, "embed", return_value=[1.0, 0.0]),
        patch("app.agents.tools.embedder.cosine", return_value=SEMANTIC_COSINE),
    ):
        return semantic_scorer.score_semantic(job, profile, "Synthetic candidate")


def main() -> None:
    supports_rules = "rate_match" in inspect.signature(_normalise_score_result).parameters
    local_count = semantic_count = llm_count = 0
    rows = []
    for case in CASES:
        profile = Profile.model_validate(case["profile"])
        job = _job(case["job"], case["id"])
        threshold = profile.scoring.shortlist_threshold

        local = score_locally(job, profile)
        local_short = local.overall_score >= threshold
        local_count += local_short

        semantic = _semantic(job, profile)
        semantic_short = semantic.overall_score >= threshold
        semantic_count += semantic_short

        score = _model_score(case["model"])
        kwargs = {}
        if supports_rules:
            from app.agents.tools.local_scorer import rule_rate_location

            rate, location = rule_rate_location(job, profile)
            kwargs = {"rate_match": rate, "location_match": location}
        llm = _normalise_score_result(
            score,
            profile.scoring.weights,
            candidate_text="Synthetic candidate",
            job_text="Synthetic advert",
            **kwargs,
        )
        llm_short = llm.overall_score >= threshold
        llm_count += llm_short

        rows.append(
            {
                "id": case["id"],
                "expected": case["expected_shortlist"],
                "local": round(local.overall_score, 3),
                "local_shortlist": local_short,
                "semantic": round(semantic.overall_score, 3),
                "semantic_shortlist": semantic_short,
                "llm": round(llm.overall_score, 3),
                "llm_shortlist": llm_short,
            }
        )
    print(
        json.dumps(
            {
                "supports_rule_overrides": supports_rules,
                "cases": len(CASES),
                "expected_shortlisted": sum(c["expected_shortlist"] for c in CASES),
                "local_shortlisted": local_count,
                "semantic_shortlisted": semantic_count,
                "llm_shortlisted": llm_count,
                "rows": rows,
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
