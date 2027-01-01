from __future__ import annotations

from bench.metrics import mean, percentile, render_markdown, summarize_cases
from bench.result_schema import CaseResult, RunHeader


def _header() -> RunHeader:
    return RunHeader(
        run_id="metrics-run",
        created_at="2026-12-30T00:00:00Z",
        model_id="synthetic-model",
        model_file="synthetic.gguf",
        model_repo="synthetic/repo",
        model_revision="a" * 40,
        model_sha256="b" * 64,
        image="synthetic-image@sha256:" + "c" * 64,
        image_digest="sha256:" + "c" * 64,
        llama_cpp_build="b12124-synthetic",
        role="primary",
        ctx_size=16384,
        parallel=1,
        threads=4,
        temperature=0.3,
        cpu_model="Synthetic CPU",
        git_sha="d" * 40,
        job="mixed",
        mode="llm",
        max_tokens=256,
        judge_model=None,
        judge_version=None,
        run_peak_ram_bytes=1_000_000_000,
    )


def _row(case_id: str, job: str, **kwargs) -> CaseResult:
    payload = {
        "case_id": case_id,
        "job": job,
        "output_text": "{}",
        "checks": {},
        "total_latency_ms": 100.0,
    }
    payload.update(kwargs)
    return CaseResult(**payload)


def test_mean_and_percentile_known_numbers() -> None:
    assert mean([]) is None
    assert mean([1, 2, 3, 4]) == 2.5
    assert percentile([], 50) is None
    values = [100, 200, 300, 400, 500]
    assert percentile(values, 50) == 300
    assert percentile(values, 95) == 480
    assert percentile([250], 95) == 250
    assert percentile([1, 2, 3, 4], 0) == 1
    assert percentile([1, 2, 3, 4], 100) == 4


def test_summarize_cases_rates_means_and_fabrication_invalid() -> None:
    rows = [
        _row(
            "jd-01",
            "jd_analysis",
            checks={
                "schema_valid": {"valid": True},
                "keyword_recall": {"recall": 1.0},
            },
            total_latency_ms=100.0,
            time_to_first_token_ms=10.0,
            tokens_per_second=50.0,
            peak_ram_bytes=1000,
        ),
        _row(
            "jd-02",
            "jd_analysis",
            checks={
                "schema_valid": {"valid": False},
                "keyword_recall": {"recall": 0.5},
            },
            total_latency_ms=200.0,
            time_to_first_token_ms=20.0,
            tokens_per_second=60.0,
            peak_ram_bytes=2000,
        ),
        _row(
            "cv-01",
            "cv_tailoring",
            checks={
                "schema_valid": {"valid": True},
                "fabrication": {"fabricated": False},
            },
            total_latency_ms=300.0,
            time_to_first_token_ms=30.0,
            tokens_per_second=70.0,
            peak_ram_bytes=3000,
        ),
        _row(
            "cv-02",
            "cv_tailoring",
            checks={
                "schema_valid": {"valid": True},
                "fabrication": {"fabricated": True},
            },
            total_latency_ms=400.0,
            time_to_first_token_ms=40.0,
            tokens_per_second=80.0,
            peak_ram_bytes=4000,
        ),
        _row(
            "cv-03",
            "cv_tailoring",
            checks={
                "schema_valid": {"valid": False},
                "fabrication": {"fabricated": None},
            },
            total_latency_ms=500.0,
            time_to_first_token_ms=50.0,
            tokens_per_second=90.0,
            peak_ram_bytes=5000,
            error_code="malformed_json",
        ),
        _row(
            "triage-01",
            "triage",
            checks={
                "schema_valid": {"valid": True},
                "label_correct": {"correct": True},
            },
            total_latency_ms=600.0,
        ),
        _row(
            "cover-01",
            "cover_letter",
            checks={"pair_checks": {"eligible": True}},
        ),
        _row(
            "answer-01",
            "answer_evaluation",
            checks={"ranking_correct": {"correct": False}},
        ),
    ]
    summary = summarize_cases(rows)
    assert summary["cases"] == 8
    assert summary["errors"] == 1
    assert summary["error_rate"] == 1 / 8
    assert summary["schema_valid_count"] == 4
    assert summary["schema_valid_evaluated"] == 6
    assert summary["schema_valid_rate"] == 4 / 6
    assert summary["label_correct_count"] == 1
    assert summary["label_accuracy"] == 1.0
    assert summary["mean_keyword_recall"] == 0.75
    assert summary["grounded_count"] == 1
    assert summary["fabricated_count"] == 1
    assert summary["fabrication_invalid_count"] == 1
    assert summary["grounded_rate"] == 1 / 3
    assert summary["fabrication_rate"] == 1 / 3
    assert summary["fabrication_invalid_rate"] == 1 / 3
    assert summary["pair_eligible_rate"] == 1.0
    assert summary["ranking_accuracy"] == 0.0
    assert set(summary["per_job"]) == {
        "answer_evaluation",
        "cover_letter",
        "cv_tailoring",
        "jd_analysis",
        "triage",
    }
    assert summary["per_job"]["jd_analysis"]["cases"] == 2
    assert summary["per_job"]["jd_analysis"]["mean_total_latency_ms"] == 150.0
    assert summary["per_job"]["jd_analysis"]["p50_total_latency_ms"] == 150.0
    assert summary["per_job"]["jd_analysis"]["p95_total_latency_ms"] == 195.0
    assert summary["mean_total_latency_ms"] == 287.5
    assert summary["p50_total_latency_ms"] == 250.0
    assert summary["p95_total_latency_ms"] == 565.0
    assert summary["mean_time_to_first_token_ms"] == 30.0
    assert summary["mean_tokens_per_second"] == 70.0
    assert summary["max_peak_ram_bytes"] == 5000


def test_render_markdown_includes_totals_and_invalid_fabrication() -> None:
    rows = [
        _row(
            "cv-01",
            "cv_tailoring",
            checks={"fabrication": {"fabricated": None}},
            total_latency_ms=100.0,
            peak_ram_bytes=2048,
        )
    ]
    markdown = render_markdown(_header(), rows)
    assert "# Bench run `metrics-run`" in markdown
    assert "Run peak RAM (cgroup memory.peak): 953.7 MiB" in markdown
    assert "grounded 0, fabricated 0, invalid 1" in markdown
    assert "invalid is never counted as grounded" in markdown
    assert "Judge model/version: null / null" in markdown
    assert "| cv_tailoring |" in markdown
