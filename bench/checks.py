"""Deterministic checks for the S1 bench; no model calls."""
from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.agents.tools.scoring_contract import _ScoreResult, _TriageResult
from app.schemas.coach import AnswerEvaluation, QuestionPresentation
from app.schemas.tailor import (
    ATSKeywords,
    ATSScoreResult,
    CoverLetterResult,
    JDAnalysisResult,
    TailoredCVResult,
)
from app.services import grounding_validator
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

    fabricated: bool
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
    "ats_keywords": ATSScoreResult,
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


def _validate_question_generation(output: Any) -> BaseModel:
    data = _as_payload(output)
    if isinstance(data, Mapping):
        items = None
        for key in ("questions", "items", "data", "interview_questions"):
            if key in data:
                candidate = data[key]
                items = candidate if isinstance(candidate, list) else None
                break
        if items is None:
            list_values = [value for value in data.values() if isinstance(value, list)]
            items = list_values[0] if len(list_values) == 1 else None
    elif isinstance(data, list):
        items = data
    else:
        items = None
    if not isinstance(items, list) or not items:
        raise ValueError("question_generation output must contain a non-empty questions list")
    total = len(items)
    validated: list[QuestionPresentation] = []
    for index, item in enumerate(items, start=1):
        if not isinstance(item, Mapping):
            raise ValueError("question items must be objects")
        payload = {
            **item,
            "id": f"q_{index}",
            "num": index,
            "total": total,
        }
        validated.append(QuestionPresentation.model_validate(payload))
    return validated[-1]


def schema_valid(job: str, output: Any) -> SchemaCheckResult:
    """Validate a model output against the app result model for its job."""
    if job == "question_generation":
        try:
            _validate_question_generation(output)
        except (ValidationError, ValueError, TypeError, json.JSONDecodeError) as exc:
            return SchemaCheckResult(
                valid=False, reason="invalid", errors=[str(exc)[:500]]
            )
        return SchemaCheckResult(valid=True, reason="valid")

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
        return FabricationCheckResult(fabricated=False, reason="invalid_cv")
    if not isinstance(master_cv, Mapping):
        return FabricationCheckResult(fabricated=False, reason="invalid_master_cv")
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
