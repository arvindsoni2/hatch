from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from bench.judge import RubricError, load_rubric, load_rubric_file

RUBRIC_JOBS = [
    "jd_analysis",
    "cv_tailoring",
    "cover_letter",
    "question_generation",
    "answer_evaluation",
]


def _valid_payload(job: str = "cv_tailoring") -> dict:
    return {
        "job": job,
        "criteria": [
            {
                "id": "relevance",
                "description": "Output matches the role and case.",
                "anchors": {
                    "1": "Mostly unrelated synthetic content.",
                    "3": "Partly relevant synthetic content.",
                    "5": "Focused and relevant synthetic content.",
                },
            },
            {
                "id": "clarity",
                "description": "Output is clear and specific.",
                "anchors": {
                    "1": "Vague synthetic prose.",
                    "3": "Understandable synthetic prose.",
                    "5": "Precise synthetic prose.",
                },
            },
            {
                "id": "evidence",
                "description": "Claims stay inside the supplied synthetic facts.",
                "anchors": {
                    "1": "Invents facts.",
                    "3": "Mostly supported facts.",
                    "5": "All claims supported.",
                },
            },
        ],
    }


def _write(tmp_path: Path, payload: dict, name: str = "cv_tailoring.yaml") -> Path:
    path = tmp_path / name
    path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
    return path


def test_committed_rubrics_load_and_cover_scores() -> None:
    for job in RUBRIC_JOBS:
        rubric = load_rubric(job)
        assert rubric.job == job
        assert 3 <= len(rubric.criteria) <= 5
        assert len({criterion.id for criterion in rubric.criteria}) == len(rubric.criteria)
        for criterion in rubric.criteria:
            assert set(criterion.anchors) == {"1", "3", "5"}
            assert all(value.strip() for value in criterion.anchors.values())


def test_loader_accepts_a_valid_file_with_integer_anchor_keys(tmp_path: Path) -> None:
    payload = _valid_payload()
    payload["criteria"][0]["anchors"] = {
        1: "Weak.",
        3: "Adequate.",
        5: "Strong.",
    }
    rubric = load_rubric_file(_write(tmp_path, payload), expected_job="cv_tailoring")
    assert rubric.criteria[0].anchors["1"] == "Weak."


def test_loader_rejects_unknown_top_level_key(tmp_path: Path) -> None:
    payload = _valid_payload()
    payload["version"] = 1
    with pytest.raises(RubricError):
        load_rubric_file(_write(tmp_path, payload))


def test_loader_rejects_unknown_criterion_key(tmp_path: Path) -> None:
    payload = _valid_payload()
    payload["criteria"][0]["weight"] = 0.5
    with pytest.raises(RubricError):
        load_rubric_file(_write(tmp_path, payload))


def test_loader_rejects_missing_anchor(tmp_path: Path) -> None:
    payload = _valid_payload()
    del payload["criteria"][0]["anchors"]["5"]
    with pytest.raises(RubricError):
        load_rubric_file(_write(tmp_path, payload))


def test_loader_rejects_unknown_anchor_score(tmp_path: Path) -> None:
    payload = _valid_payload()
    payload["criteria"][0]["anchors"]["2"] = "Not allowed."
    with pytest.raises(RubricError):
        load_rubric_file(_write(tmp_path, payload))


def test_loader_rejects_duplicate_criteria(tmp_path: Path) -> None:
    payload = _valid_payload()
    payload["criteria"][1]["id"] = payload["criteria"][0]["id"]
    with pytest.raises(RubricError):
        load_rubric_file(_write(tmp_path, payload))


def test_loader_rejects_too_few_or_too_many_criteria(tmp_path: Path) -> None:
    too_few = _valid_payload()
    too_few["criteria"] = too_few["criteria"][:2]
    with pytest.raises(RubricError):
        load_rubric_file(_write(tmp_path, too_few))

    too_many = _valid_payload()
    base = too_many["criteria"][0]
    too_many["criteria"] = [
        {**base, "id": f"criterion_{index}"} for index in range(6)
    ]
    with pytest.raises(RubricError):
        load_rubric_file(_write(tmp_path, too_many))


def test_loader_rejects_job_mismatch(tmp_path: Path) -> None:
    payload = _valid_payload("cover_letter")
    with pytest.raises(RubricError):
        load_rubric_file(
            _write(tmp_path, payload, "wrong.yaml"), expected_job="cv_tailoring"
        )
