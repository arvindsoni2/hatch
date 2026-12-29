"""Rubric loader and injected-completion judge for the S1 bench."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Awaitable, Callable, Mapping
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

RUBRICS_DIR = Path(__file__).resolve().parent / "rubrics"
JUDGE_SYSTEM_PROMPT = Path(__file__).resolve().parent / "prompts" / "judge_system.md"
REQUIRED_ANCHORS = frozenset({"1", "3", "5"})
_MAX_REASON_CHARS = 200


class RubricError(ValueError):
    """Raised when a rubric YAML file does not match the bench schema."""


class RubricCriterion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    description: str = Field(min_length=1)
    anchors: dict[str, str]

    @field_validator("anchors", mode="before")
    @classmethod
    def validate_anchor_keys(cls, value: Any) -> dict[str, str]:
        if not isinstance(value, Mapping):
            raise ValueError("anchors must be a mapping")
        normalized: dict[str, str] = {}
        for raw_key, raw_text in value.items():
            key = str(raw_key)
            if key in normalized:
                raise ValueError(f"duplicate anchor score {key!r}")
            if key not in REQUIRED_ANCHORS:
                raise ValueError(f"unknown anchor score {key!r}")
            if not isinstance(raw_text, str) or not raw_text.strip():
                raise ValueError(f"anchor {key!r} must be a non-empty string")
            normalized[key] = raw_text.strip()
        missing = REQUIRED_ANCHORS - set(normalized)
        if missing:
            raise ValueError(
                "anchors missing for scores: " + ", ".join(sorted(missing))
            )
        return normalized


class Rubric(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job: str = Field(min_length=1)
    criteria: list[RubricCriterion]

    @field_validator("criteria")
    @classmethod
    def validate_criteria(cls, value: list[RubricCriterion]) -> list[RubricCriterion]:
        if not 3 <= len(value) <= 5:
            raise ValueError("rubric must define 3 to 5 criteria")
        ids = [criterion.id for criterion in value]
        if len(ids) != len(set(ids)):
            raise ValueError("rubric criteria ids must be unique")
        return value


def load_rubric_file(
    path: str | Path, *, expected_job: str | None = None
) -> Rubric:
    rubric_path = Path(path)
    if not rubric_path.is_file():
        raise RubricError(f"rubric file not found: {rubric_path}")
    try:
        raw = yaml.safe_load(rubric_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise RubricError(f"invalid rubric YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise RubricError("rubric YAML must contain a mapping")
    try:
        rubric = Rubric.model_validate(raw)
    except ValidationError as exc:
        raise RubricError(str(exc)) from exc
    if expected_job is not None and rubric.job != expected_job:
        raise RubricError(
            f"rubric job {rubric.job!r} does not match expected job {expected_job!r}"
        )
    return rubric


def load_rubric(job: str, directory: str | Path | None = None) -> Rubric:
    root = Path(directory) if directory is not None else RUBRICS_DIR
    return load_rubric_file(root / f"{job}.yaml", expected_job=job)


def rubric_sha256(rubric: Rubric) -> str:
    payload = json.dumps(
        rubric.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class JudgeResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    score: int | None = Field(default=None, ge=1, le=5)
    reason: str = Field(default="", max_length=_MAX_REASON_CHARS)
    judge_model: str
    rubric_sha256: str
    error: str | None = None


def _coerce_rubric(rubric: Rubric | Mapping[str, Any]) -> Rubric:
    if isinstance(rubric, Rubric):
        return rubric
    if isinstance(rubric, Mapping):
        return Rubric.model_validate(rubric)
    raise TypeError("rubric must be a Rubric or mapping")


def _resolve_judge_model(complete: Any, explicit: str | None) -> str:
    candidates = (explicit, getattr(complete, "model", None))
    model_name = next(
        (
            candidate.strip()
            for candidate in candidates
            if isinstance(candidate, str) and candidate.strip()
        ),
        "",
    )
    if not model_name:
        raise ValueError("judge model is required")
    if "qwen" in model_name.casefold():
        raise ValueError("Qwen-family judges are not allowed")
    return model_name


def _render_value(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    return value


def _build_user_prompt(
    job: str, case: Any, output: Any, rubric: Rubric
) -> str:
    case_payload = _render_value(case)
    if isinstance(case_payload, dict) and "job" not in case_payload:
        case_payload = {**case_payload, "job": job}
    payload = {
        "case": case_payload,
        "rubric": rubric.model_dump(mode="json"),
        "output": _render_value(output),
    }
    return "Judge this synthetic benchmark output.\n\n" + json.dumps(
        payload, ensure_ascii=False, indent=2, default=str
    )


def _parse_response(text: Any) -> tuple[int, str] | None:
    if not isinstance(text, str):
        return None
    try:
        data = json.loads(text.strip())
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or set(data) != {"score", "reason"}:
        return None
    score = data["score"]
    reason = data["reason"]
    if isinstance(score, bool) or not isinstance(score, int) or not 1 <= score <= 5:
        return None
    if not isinstance(reason, str) or not reason.strip():
        return None
    compact = " ".join(reason.split())
    return score, compact[:_MAX_REASON_CHARS]


async def judge(
    job: str,
    case: Any,
    output: Any,
    rubric: Rubric | Mapping[str, Any],
    complete: Callable[[str, str], Awaitable[str]],
    *,
    judge_model: str | None = None,
) -> JudgeResult:
    """Grade one output with an injected async completion callable."""
    resolved_rubric = _coerce_rubric(rubric)
    model_name = _resolve_judge_model(complete, judge_model)
    digest = rubric_sha256(resolved_rubric)
    system_prompt = JUDGE_SYSTEM_PROMPT.read_text(encoding="utf-8")
    user_prompt = _build_user_prompt(job, case, output, resolved_rubric)

    for _attempt in range(2):
        raw = await complete(system_prompt, user_prompt)
        parsed = _parse_response(raw)
        if parsed is not None:
            score, reason = parsed
            return JudgeResult(
                score=score,
                reason=reason,
                judge_model=model_name,
                rubric_sha256=digest,
            )
    return JudgeResult(
        score=None,
        reason="",
        judge_model=model_name,
        rubric_sha256=digest,
        error="malformed",
    )
