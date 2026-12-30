"""Deterministic checks for the S1 bench; no model calls."""
from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.agents.tools.scoring_contract import _ScoreResult, _TriageResult
from app.schemas.coach import AnswerEvaluation
from app.schemas.tailor import (
    ATSKeywords,
    ATSScoreResult,
    CoverLetterResult,
    JDAnalysisResult,
    TailoredCVResult,
)
from app.services import grounding_validator, question_generator
from benchmarks.contracts import (
    BenchmarkCase,
    ExpectedFacts,
    ModelSpec,
    PairScore,
)
from benchmarks.scoring import score_pair


class SchemaCheckResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    valid: bool
    reason: str
    errors: list[str] = Field(default_factory=list)


class KeywordRecallResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hits: list[str]
    misses: list[str]
    recall: float
    reason: str


class FabricationCheckResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fabricated: bool | None
    blocking: list[str] = Field(default_factory=list)
    advisory: list[str] = Field(default_factory=list)
    reason: str


class PairCheckResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    eligible: bool
    reason: str
    gate_codes: list[str] = Field(default_factory=list)
    pair: PairScore | None = None


class LabelCheckResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    correct: bool
    reason: str
    predicted: str | None = None
    expected: str | None = None


class RankingCheckResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    correct: bool
    reason: str

    def __bool__(self) -> bool:
        return self.correct


_RESULT_MODELS: dict[str, type[BaseModel]] = {
    "triage": _TriageResult,
    "fit": _ScoreResult,
    "jd_analysis": JDAnalysisResult,
    "cv_tailoring": TailoredCVResult,
    "cover_letter": CoverLetterResult,
    "answer_evaluation": AnswerEvaluation,
}


def _as_payload(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, str):
        return json.loads(value)
    if isinstance(value, Mapping):
        return dict(value)
    return value


def _validate_ats_keywords(output: Any) -> SchemaCheckResult:
    try:
        data = _as_payload(output)
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        return SchemaCheckResult(
            valid=False, reason="invalid", errors=[str(exc)[:500]]
        )
    if not isinstance(data, Mapping):
        return SchemaCheckResult(
            valid=False,
            reason="invalid",
            errors=["ats_keywords output must be an object"],
        )
    score = data.get("overall_score")
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        return SchemaCheckResult(
            valid=False,
            reason="invalid",
            errors=["overall_score must be a number from 0 to 100"],
        )
    if not 0 <= float(score) <= 100:
        return SchemaCheckResult(
            valid=False,
            reason="invalid",
            errors=["overall_score must be between 0 and 100"],
        )
    payload = dict(data)
    payload["overall_score"] = int(float(score))
    try:
        ATSScoreResult.model_validate(payload)
    except (ValidationError, ValueError, TypeError, json.JSONDecodeError) as exc:
        return SchemaCheckResult(
            valid=False, reason="invalid", errors=[str(exc)[:500]]
        )
    return SchemaCheckResult(valid=True, reason="valid")


def schema_valid(
    job: str,
    output: Any,
    case: Mapping[str, Any] | None = None,
) -> SchemaCheckResult:
    """Validate a model output against the app result model for its job."""
    if job == "question_generation":
        if case is None or not isinstance(case, Mapping):
            return SchemaCheckResult(valid=False, reason="case_required")
        inputs = case.get("inputs")
        if not isinstance(inputs, Mapping):
            return SchemaCheckResult(
                valid=False,
                reason="invalid",
                errors=["case inputs missing"],
            )
        company_name = inputs.get("company_name")
        candidate_summary = inputs.get("candidate_summary")
        if not isinstance(company_name, str) or not company_name.strip():
            return SchemaCheckResult(
                valid=False,
                reason="invalid",
                errors=["case company_name missing"],
            )
        if not isinstance(candidate_summary, str):
            return SchemaCheckResult(
                valid=False,
                reason="invalid",
                errors=["case candidate_summary missing"],
            )
        candidate_lines = candidate_summary.splitlines()
        candidate_names = question_generator.candidate_name_aliases(
            candidate_lines[0] if candidate_lines else ""
        )
        try:
            expected_count = int(inputs["question_count"])
            requirements = inputs["requirements"]
            if not isinstance(requirements, list):
                raise ValueError("case requirements must be a list")
            requirement_ids = tuple(
                str(item["requirement_id"]) for item in requirements
            )
        except (KeyError, TypeError, ValueError) as exc:
            return SchemaCheckResult(
                valid=False,
                reason="invalid",
                errors=[f"invalid case: {exc}"],
            )
        try:
            raw = _as_payload(output)
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return SchemaCheckResult(
                valid=False, reason="invalid", errors=[str(exc)[:500]]
            )
        validation = question_generator._validate_questions(
            raw,
            expected_count,
            requirement_ids,
            allowed_entity_names=(company_name,),
            candidate_names=candidate_names,
        )
        valid = (
            not validation.gate_codes
            and len(validation.accepted) == expected_count
        )
        return SchemaCheckResult(
            valid=valid,
            reason="valid" if valid else "invalid",
            errors=list(validation.gate_codes),
        )

    if job == "ats_keywords":
        return _validate_ats_keywords(output)

    model = _RESULT_MODELS.get(job)
    if model is None:
        return SchemaCheckResult(
            valid=False,
            reason="unsupported_job",
            errors=[f"no result model registered for {job!r}"],
        )
    try:
        model.model_validate(_as_payload(output))
    except (ValidationError, ValueError, TypeError, json.JSONDecodeError) as exc:
        return SchemaCheckResult(
            valid=False, reason="invalid", errors=[str(exc)[:500]]
        )
    return SchemaCheckResult(valid=True, reason="valid")


def _keyword_pattern(keyword: str) -> re.Pattern[str]:
    parts = [re.escape(part) for part in keyword.split()]
    return re.compile(r"(?<!\w)" + r"\s+".join(parts) + r"(?!\w)", re.IGNORECASE)


def keyword_recall(text: str, keywords: Iterable[str]) -> KeywordRecallResult:
    """Whole-word, case-insensitive keyword coverage with phrase support."""
    keyword_list = list(keywords)
    if not keyword_list:
        return KeywordRecallResult(
            hits=[], misses=[], recall=1.0, reason="no_keywords"
        )
    hits: list[str] = []
    misses: list[str] = []
    haystack = text if isinstance(text, str) else str(text)
    for keyword in keyword_list:
        stripped = keyword.strip() if isinstance(keyword, str) else str(keyword).strip()
        if not stripped:
            misses.append(keyword)
            continue
        if _keyword_pattern(stripped).search(haystack):
            hits.append(keyword)
        else:
            misses.append(keyword)
    recall = len(hits) / len(keyword_list)
    return KeywordRecallResult(
        hits=hits, misses=misses, recall=recall, reason="evaluated"
    )


def fabrication(
    cv_output: TailoredCVResult | Mapping[str, Any] | str,
    master_cv: Mapping[str, Any],
) -> FabricationCheckResult:
    """Run production grounding validation; any blocking issue is fabrication."""
    try:
        cv = (
            cv_output
            if isinstance(cv_output, TailoredCVResult)
            else TailoredCVResult.model_validate(_as_payload(cv_output))
        )
    except (ValidationError, ValueError, TypeError, json.JSONDecodeError):
        return FabricationCheckResult(fabricated=None, reason="invalid_cv")
    if not isinstance(master_cv, Mapping):
        return FabricationCheckResult(fabricated=None, reason="invalid_master_cv")
    blocking, advisory = grounding_validator.validate(cv, dict(master_cv))
    return FabricationCheckResult(
        fabricated=bool(blocking),
        blocking=list(blocking),
        advisory=list(advisory),
        reason="fabricated" if blocking else "grounded",
    )


def _build_benchmark_case(case: Mapping[str, Any]) -> BenchmarkCase:
    inputs = case.get("inputs") or {}
    expected = case.get("expected") or {}
    if not isinstance(inputs, Mapping) or not isinstance(expected, Mapping):
        raise ValueError("case inputs and expected must be mappings")
    master_cv = inputs.get("master_cv") or case.get("master_cv")
    if not isinstance(master_cv, Mapping):
        raise ValueError("case inputs.master_cv is required")
    job_description = (
        inputs.get("job_description")
        or inputs.get("jd_text")
        or inputs.get("description")
        or case.get("job_description")
        or "Synthetic job description."
    )
    jd_raw = inputs.get("jd_analysis") or case.get("jd_analysis")
    if jd_raw is not None:
        jd_analysis = (
            jd_raw
            if isinstance(jd_raw, JDAnalysisResult)
            else JDAnalysisResult.model_validate(_as_payload(jd_raw))
        )
    else:
        keywords = expected.get("keywords") or []
        role_title = (
            inputs.get("role_title")
            or inputs.get("job_title")
            or inputs.get("role")
            or "Synthetic Role"
        )
        jd_analysis = JDAnalysisResult(
            role_title=str(role_title),
            ats_keywords=ATSKeywords(technical=[str(item) for item in keywords]),
        )
    facts_raw = (
        expected.get("expected_facts")
        or inputs.get("expected_facts")
        or case.get("expected_facts")
    )
    if facts_raw is None:
        raise ValueError("case expected.expected_facts is required")
    expected_facts = (
        facts_raw
        if isinstance(facts_raw, ExpectedFacts)
        else ExpectedFacts.model_validate(_as_payload(facts_raw))
    )
    tolerance = float(
        inputs.get("cv_length_tolerance", expected.get("cv_length_tolerance", 0.1))
    )
    synthetic_model = ModelSpec(
        id="synthetic",
        runtime="llamacpp",
        model="synthetic",
        endpoint="http://127.0.0.1:18080",
        context_size=1024,
    )
    return BenchmarkCase(
        case_id=str(case.get("case_id") or "synthetic"),
        source_dir=Path("synthetic"),
        master_cv=dict(master_cv),
        job_description=str(job_description),
        jd_analysis=jd_analysis,
        expected_facts=expected_facts,
        models=[synthetic_model],
        seeds=[0],
        cv_length_tolerance=tolerance,
        input_hashes={},
    )


def pair_checks(
    case: Mapping[str, Any],
    cv_output: TailoredCVResult | Mapping[str, Any] | str,
    cover_letter_output: CoverLetterResult | Mapping[str, Any] | str,
) -> PairCheckResult:
    """Build an in-memory BenchmarkCase and call production score_pair."""
    try:
        cv = (
            cv_output
            if isinstance(cv_output, TailoredCVResult)
            else TailoredCVResult.model_validate(_as_payload(cv_output))
        )
        cover_letter = (
            cover_letter_output
            if isinstance(cover_letter_output, CoverLetterResult)
            else CoverLetterResult.model_validate(_as_payload(cover_letter_output))
        )
    except (ValidationError, ValueError, TypeError, json.JSONDecodeError):
        return PairCheckResult(eligible=False, reason="schema_invalid")
    try:
        benchmark_case = _build_benchmark_case(case)
    except (ValidationError, ValueError, TypeError, KeyError, json.JSONDecodeError):
        return PairCheckResult(eligible=False, reason="invalid_case")
    pair = score_pair(benchmark_case, cv, cover_letter)
    gate_codes = list(dict.fromkeys(gate.code for gate in pair.gates))
    return PairCheckResult(
        eligible=pair.eligible,
        reason="eligible" if pair.eligible else "gate_failed",
        gate_codes=gate_codes,
        pair=pair,
    )


def _normalise_label(value: str) -> str:
    return re.sub(r"[\s-]+", "_", value.strip().casefold())


def _extract_label(value: Any) -> str | None:
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json")
    if isinstance(value, bool):
        return "relevant" if value else "not_relevant"
    if isinstance(value, str):
        return _normalise_label(value) or None
    if isinstance(value, Mapping):
        if "label" in value and isinstance(value["label"], str):
            return _normalise_label(value["label"]) or None
        if isinstance(value.get("relevant"), bool):
            return "relevant" if value["relevant"] else "not_relevant"
    return None


def label_correct(predicted: Any, expected: Mapping[str, Any] | str) -> LabelCheckResult:
    expected_label = _extract_label(expected)
    if expected_label is None:
        return LabelCheckResult(correct=False, reason="invalid_expected")
    predicted_label = _extract_label(predicted)
    if predicted_label is None:
        return LabelCheckResult(
            correct=False,
            reason="invalid_prediction",
            expected=expected_label,
        )
    correct = predicted_label == expected_label
    return LabelCheckResult(
        correct=correct,
        reason="match" if correct else "mismatch",
        predicted=predicted_label,
        expected=expected_label,
    )


def ranking_correct(scores: Mapping[str, Any]) -> RankingCheckResult:
    if not isinstance(scores, Mapping):
        return RankingCheckResult(correct=False, reason="invalid_scores")
    required = ("strong", "medium", "weak")
    if any(key not in scores for key in required):
        return RankingCheckResult(correct=False, reason="missing_scores")
    values: dict[str, float] = {}
    for key in required:
        value = scores[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return RankingCheckResult(correct=False, reason="invalid_scores")
        values[key] = float(value)
    ordered = values["strong"] > values["medium"] > values["weak"]
    return RankingCheckResult(
        correct=ordered, reason="ranked" if ordered else "misranked"
    )
