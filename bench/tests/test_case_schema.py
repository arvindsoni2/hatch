"""Case schema validation tests."""
from __future__ import annotations

import copy
from pathlib import Path

import pytest
from pydantic import ValidationError

from bench.case_schema import JOBS, Case, dump_case, load_cases, parse_case, write_cases
from bench.gen_cases import build_case, build_slots


def _fake_teacher_output(job: str, slot: dict) -> dict:
    if job in {"triage", "fit"}:
        return {
            "title": slot["role_title"],
            "company": "Invented Test Company",
            "location": "London, UK" if slot["locale"] == "uk" else "Austin, USA",
            "rate_text": "£600/day" if slot["locale"] == "uk" else "$120,000/year",
            "description": "Synthetic job advert description for schema testing.",
        }
    if job in {"jd_analysis", "ats_keywords", "cv_tailoring", "cover_letter"}:
        keywords = " ".join(slot["required_keywords"])
        return {
            "job_description": f"Synthetic advert for {slot['role_title']}. {keywords}."
        }
    if job == "question_generation":
        topics = " ".join(slot["required_topics"])
        return {"jd_text": f"Synthetic role description. {topics}."}
    if job == "answer_evaluation":
        return {
            "question": "Tell me about a difficult delivery problem you solved.",
            "answers": {
                "strong": "Situation: a release failed. Task: restore service. Action: I led a fix. Result: 40% faster recovery.",
                "medium": "I fixed a release problem with my team and we improved the process.",
                "weak": "I have not really dealt with that, but I would try my best.",
            },
        }
    raise AssertionError(job)


def _good_case(job: str) -> Case:
    slot = build_slots(job)[0]
    return build_case(
        slot,
        _fake_teacher_output(job, slot),
        teacher_model="kimi-k3.1-pro",
        teacher_prompt=f"bench/prompts/teacher_{job}.md",
        teacher_prompt_sha256="a" * 64,
        generated_at="2026-12-29T12:00:00Z",
    )


@pytest.mark.parametrize("job", JOBS)
def test_good_case_round_trips(job: str) -> None:
    case = _good_case(job)
    again = parse_case(dump_case(case))
    assert again == case
    assert again.job == job
    assert again.case_id == f"{job}-01"


def test_load_and_write_cases(tmp_path: Path) -> None:
    cases = [_good_case("jd_analysis")]
    path = tmp_path / "jd_analysis.jsonl"
    write_cases(path, cases)
    loaded = load_cases(path)
    assert loaded == cases


def test_bad_case_ids_and_fields() -> None:
    base = _good_case("jd_analysis").model_dump(mode="json")
    for mutation in (
        {"case_id": "triage-01"},
        {"case_id": "jd_analysis-21"},
        {"case_id": "jd_analysis-1"},
        {"job": "unknown"},
        {"locale": "de"},
        {"candidate_id": "../escape"},
        {"industry": ""},
    ):
        row = copy.deepcopy(base)
        row.update(mutation)
        with pytest.raises(ValidationError):
            Case.model_validate(row)


def test_bad_provenance() -> None:
    base = _good_case("jd_analysis").model_dump(mode="json")
    for mutation in (
        {"teacher_prompt": "data/real_prompt.md"},
        {"teacher_prompt_sha256": "not-a-sha"},
        {"generated_at": "2026-12-29T12:00:00"},
        {"generated_at": "not-a-time"},
    ):
        row = copy.deepcopy(base)
        row["provenance"].update(mutation)
        with pytest.raises(ValidationError):
            Case.model_validate(row)


def test_inputs_must_match_exact_prompt_variables() -> None:
    base = _good_case("jd_analysis").model_dump(mode="json")
    missing = copy.deepcopy(base)
    del missing["inputs"]["prompt_contract"]
    with pytest.raises(ValidationError):
        Case.model_validate(missing)
    extra = copy.deepcopy(base)
    extra["inputs"]["unexpected"] = "x"
    with pytest.raises(ValidationError):
        Case.model_validate(extra)


def test_triage_label_validated() -> None:
    base = _good_case("triage").model_dump(mode="json")
    base["expected"]["label"] = "maybe"
    with pytest.raises(ValidationError):
        Case.model_validate(base)


def test_jd_analysis_keywords_must_be_verbatim_in_job_description() -> None:
    base = _good_case("jd_analysis").model_dump(mode="json")
    base["expected"]["keywords"] = ["KeywordThatIsAbsent"]
    with pytest.raises(ValidationError, match="verbatim"):
        Case.model_validate(base)


def test_ats_keywords_must_be_in_target_keywords() -> None:
    base = _good_case("ats_keywords").model_dump(mode="json")
    base["expected"]["keywords"] = ["KeywordThatIsAbsent"]
    with pytest.raises(ValidationError, match="target_keywords"):
        Case.model_validate(base)


def test_writing_keywords_must_be_in_jd_must_have() -> None:
    cv = _good_case("cv_tailoring").model_dump(mode="json")
    cv["expected"]["keywords"] = ["MissingKeyword"]
    with pytest.raises(ValidationError, match="must_have"):
        Case.model_validate(cv)
    letter = _good_case("cover_letter").model_dump(mode="json")
    letter["expected"]["keywords"] = ["MissingKeyword"]
    with pytest.raises(ValidationError, match="must_have"):
        Case.model_validate(letter)


def test_writing_expected_facts_shape() -> None:
    base = _good_case("cover_letter").model_dump(mode="json")
    facts = base["expected"]["expected_facts"]
    assert facts["roles"]
    assert "achievement_count" in facts["roles"][0]
    bad = copy.deepcopy(base)
    del bad["expected"]["expected_facts"]["roles"]
    with pytest.raises(ValidationError):
        Case.model_validate(bad)


def test_question_topics_must_be_verbatim_in_jd_text() -> None:
    base = _good_case("question_generation").model_dump(mode="json")
    base["expected"]["topics"] = ["missing topic"]
    with pytest.raises(ValidationError, match="verbatim"):
        Case.model_validate(base)


def test_answer_evaluation_checks_distinctness_order_and_question() -> None:
    base = _good_case("answer_evaluation").model_dump(mode="json")
    duplicate = copy.deepcopy(base)
    duplicate["expected"]["answers"]["medium"] = duplicate["expected"]["answers"]["strong"]
    with pytest.raises(ValidationError, match="distinct"):
        Case.model_validate(duplicate)
    wrong_order = copy.deepcopy(base)
    wrong_order["expected"]["order"] = ["weak", "medium", "strong"]
    with pytest.raises(ValidationError, match="order"):
        Case.model_validate(wrong_order)
    mismatch = copy.deepcopy(base)
    mismatch["inputs"]["question"] = "A different question"
    with pytest.raises(ValidationError, match="inputs.question"):
        Case.model_validate(mismatch)


def test_fit_reason_and_label_validated() -> None:
    base = _good_case("fit").model_dump(mode="json")
    base["expected"]["label"] = "relevant"
    with pytest.raises(ValidationError):
        Case.model_validate(base)
