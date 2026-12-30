"""Result row schema and JSONL helpers for the S1 bench runner."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RunHeader(StrictModel):
    record_type: Literal["run_header"] = "run_header"
    run_id: str = Field(min_length=1)
    created_at: str = Field(min_length=1)
    model_id: str = Field(min_length=1)
    model_file: str = Field(min_length=1)
    model_repo: str = Field(min_length=1)
    model_revision: str = Field(min_length=1)
    model_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    image: str = Field(min_length=1)
    image_digest: str = Field(min_length=1)
    llama_cpp_build: str = Field(min_length=1)
    role: str = Field(min_length=1)
    ctx_size: int = Field(gt=0)
    parallel: int = Field(gt=0)
    threads: int | None = Field(default=None, gt=0)
    temperature: float = Field(ge=0.0, le=2.0)
    cpu_model: str = Field(min_length=1)
    git_sha: str = Field(min_length=1)
    job: str = Field(min_length=1)
    mode: str = Field(min_length=1)
    max_tokens: int = Field(gt=0)
    fit_shortlist_threshold: float | None = None
    fit_shortlist_threshold_source: str | None = None
    judge_model: str | None = None
    judge_version: str | None = None
    run_peak_ram_bytes: int | None = Field(default=None, ge=0)


class JudgeRecord(StrictModel):
    score: int | None = Field(default=None, ge=1, le=5)
    reason: str = ""
    judge_model: str | None = None
    rubric_sha256: str | None = None
    error: str | None = None


class VariantOutput(StrictModel):
    output_text: str = ""
    time_to_first_token_ms: float | None = Field(default=None, ge=0.0)
    tokens_per_second: float | None = Field(default=None, ge=0.0)
    total_latency_ms: float | None = Field(default=None, ge=0.0)
    error_code: str | None = None


class CaseResult(StrictModel):
    record_type: Literal["case"] = "case"
    case_id: str = Field(min_length=1)
    job: str = Field(min_length=1)
    output_text: str = ""
    checks: dict[str, Any] = Field(default_factory=dict)
    details: dict[str, Any] = Field(default_factory=dict)
    time_to_first_token_ms: float | None = Field(default=None, ge=0.0)
    tokens_per_second: float | None = Field(default=None, ge=0.0)
    total_latency_ms: float | None = Field(default=None, ge=0.0)
    peak_ram_bytes: int | None = Field(default=None, ge=0)
    error_code: str | None = None
    judge: JudgeRecord | None = None
    variants: dict[str, VariantOutput] | None = None


def dump_json_line(value: BaseModel) -> str:
    return json.dumps(value.model_dump(mode="json"), ensure_ascii=False, separators=(",", ":"))


def format_jsonl(header: RunHeader, cases: list[CaseResult]) -> str:
    rows = [dump_json_line(header), *(dump_json_line(case) for case in cases)]
    return "\n".join(rows) + "\n"


def write_results(
    path: str | Path,
    header: RunHeader,
    cases: list[CaseResult],
) -> Path:
    result_path = Path(path)
    result_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = result_path.with_suffix(result_path.suffix + ".tmp")
    temporary.write_text(format_jsonl(header, cases), encoding="utf-8")
    temporary.replace(result_path)
    return result_path


def parse_results(text: str) -> tuple[RunHeader, list[CaseResult]]:
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        raise ValueError("results JSONL is empty")
    try:
        first = json.loads(lines[0])
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid results JSON: {exc}") from exc
    if not isinstance(first, dict) or first.get("record_type") != "run_header":
        raise ValueError("first JSONL row must be a run_header")
    header = RunHeader.model_validate(first)
    cases: list[CaseResult] = []
    for line_number, line in enumerate(lines[1:], start=2):
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {line_number}: invalid JSON: {exc}") from exc
        if not isinstance(raw, dict) or raw.get("record_type") != "case":
            raise ValueError(f"line {line_number}: expected a case row")
        cases.append(CaseResult.model_validate(raw))
    return header, cases


def load_results(path: str | Path) -> tuple[RunHeader, list[CaseResult]]:
    return parse_results(Path(path).read_text(encoding="utf-8"))
