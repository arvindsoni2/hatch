from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from bench.result_schema import (
    CaseResult,
    JudgeRecord,
    RunHeader,
    VariantOutput,
    load_results,
    parse_results,
    write_results,
)


def _header() -> RunHeader:
    return RunHeader(
        run_id="synthetic-run",
        created_at="2026-12-30T00:00:00Z",
        model_id="qwen3.5-0.8b-q8-triage",
        model_file="Qwen_Qwen3.5-0.8B-Q8_0.gguf",
        model_repo="bartowski/Qwen_Qwen3.5-0.8B-GGUF",
        model_revision="f" * 40,
        model_sha256="a" * 64,
        image="ghcr.io/ggml-org/llama.cpp:server-b12124@sha256:" + "c" * 64,
        image_digest="sha256:" + "c" * 64,
        llama_cpp_build="b12124-synthetic",
        role="triage",
        ctx_size=4096,
        parallel=2,
        threads=None,
        temperature=0.3,
        cpu_model="Synthetic CPU",
        git_sha="d" * 40,
        job="triage",
        mode="llm",
        max_tokens=256,
        judge_model=None,
        judge_version=None,
        run_peak_ram_bytes=123_456_789,
    )


def _case() -> CaseResult:
    return CaseResult(
        case_id="triage-01",
        job="triage",
        output_text='{"relevant": true, "reason": "Synthetic match."}',
        checks={
            "schema_valid": {"valid": True, "reason": "valid", "errors": []},
            "label_correct": {
                "correct": True,
                "reason": "match",
                "predicted": "relevant",
                "expected": "relevant",
            },
        },
        details={"note": "synthetic"},
        time_to_first_token_ms=110.0,
        tokens_per_second=100.0,
        total_latency_ms=250.0,
        peak_ram_bytes=42_000_000,
        error_code=None,
        judge=None,
    )


def test_results_jsonl_round_trip(tmp_path: Path) -> None:
    header = _header()
    cases = [_case()]
    path = write_results(tmp_path / "run.jsonl", header, cases)
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["record_type"] == "run_header"
    assert json.loads(lines[1])["record_type"] == "case"

    loaded_header, loaded_cases = load_results(path)
    assert loaded_header == header
    assert loaded_cases == cases
    assert loaded_header.judge_model is None
    assert loaded_header.image_digest.startswith("sha256:")


def test_results_round_trip_judge_and_variants() -> None:
    header = _header()
    header.judge_model = "judge-model"
    header.judge_version = "1.0"
    case = _case()
    case.judge = JudgeRecord(
        score=4,
        reason="Synthetic reason",
        judge_model="judge-model",
        rubric_sha256="e" * 64,
        error=None,
    )
    case.variants = {
        "strong": VariantOutput(
            output_text='{"overall": 8}',
            time_to_first_token_ms=10.0,
            tokens_per_second=20.0,
            total_latency_ms=30.0,
            error_code=None,
        )
    }
    header_row, case_rows = parse_results(
        json.dumps(header.model_dump(mode="json")) + "\n" + json.dumps(case.model_dump(mode="json")) + "\n"
    )
    assert header_row.judge_model == "judge-model"
    assert case_rows[0].judge == case.judge
    assert case_rows[0].variants == case.variants


def test_result_schema_rejects_bad_rows_and_unknown_fields() -> None:
    header = _header()
    bad_jsonl = json.dumps(_case().model_dump(mode="json")) + "\n"
    with pytest.raises(ValueError, match="run_header"):
        parse_results(bad_jsonl)
    with pytest.raises(ValueError, match="empty"):
        parse_results("")
    with pytest.raises(ValidationError):
        RunHeader(**{**header.model_dump(mode="json"), "api_key": "must-not-exist"})
    with pytest.raises(ValidationError):
        CaseResult(
            case_id="triage-01",
            job="triage",
            peak_ram_bytes=-1,
        )


def test_no_api_key_field_in_schema() -> None:
    assert "api_key" not in RunHeader.model_fields
    assert "api_key" not in CaseResult.model_fields
    assert "api_key" not in JudgeRecord.model_fields
