"""Print shortlist counts for the L1-B synthetic calibration set.

Works on the pre-change and post-change trees: when the normaliser accepts
rule rate/location overrides it is run the new way, otherwise the model's
values are used, matching the code being measured.

Run from backend/: python tests/l1b_calibration_report.py
"""

from __future__ import annotations

import inspect
import json
from pathlib import Path

from app.agents.tools.local_scorer import score_locally
from app.agents.tools.scoring_contract import _ScoreResult, _normalise_score_result
from app.models.job import JobPosting
from app.schemas.profile import Profile

CASES = json.loads(
    (Path(__file__).parent / "fixtures" / "l1b_rate_location_cases.json").read_text()
)


def _job(data: dict) -> JobPosting:
    return JobPosting(
        id=f"synthetic-{data['title']}-{data['location']}",
        title=data["title"],
        company="Synthetic Industries",
        description=data["description"],
        location=data["location"],
        rate_text=data["rate_text"],
        rate_min=data["rate_min"],
        rate_max=data["rate_max"],
        currency="GBP",
        url=f"https://example.invalid/{abs(hash((data['title'], data['location'])))}",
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


def _rule_values(job: JobPosting, profile: Profile) -> tuple[float, float]:
    from app.agents.tools.local_scorer import _location_match, _normalise, _rate_match

    jd_lower = _normalise((job.description or "") + " " + (job.location or ""))
    stored = [
        float(value)
        for value in (job.rate_min, job.rate_max)
        if isinstance(value, (int, float)) and not isinstance(value, bool)
    ]
    rate = (
        _rate_match(jd_lower, profile, rates=stored)
        if stored and "rates" in inspect.signature(_rate_match).parameters
        else _rate_match(jd_lower, profile)
    )
    return rate, _location_match(jd_lower, profile)


def main() -> None:
    supports_rules = "rate_match" in inspect.signature(_normalise_score_result).parameters
    local_count = llm_count = 0
    rows = []
    for case in CASES:
        profile = Profile.model_validate(case["profile"])
        job = _job(case["job"])
        local = score_locally(job, profile)
        local_short = local.overall_score >= profile.scoring.shortlist_threshold
        local_count += local_short
        score = _model_score(case["model"])
        kwargs = {}
        if supports_rules:
            rate, location = _rule_values(job, profile)
            kwargs = {"rate_match": rate, "location_match": location}
        llm = _normalise_score_result(
            score,
            profile.scoring.weights,
            candidate_text="Synthetic candidate",
            job_text="Synthetic advert",
            **kwargs,
        )
        llm_short = llm.overall_score >= profile.scoring.shortlist_threshold
        llm_count += llm_short
        rows.append(
            {
                "id": case["id"],
                "expected": case["expected_shortlist"],
                "local": round(local.overall_score, 3),
                "local_shortlist": local_short,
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
                "llm_shortlisted": llm_count,
                "rows": rows,
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
