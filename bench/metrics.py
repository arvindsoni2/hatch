"""Metric maths and Markdown summaries for bench results."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from bench.result_schema import CaseResult, RunHeader, write_results


def mean(values: Iterable[float]) -> float | None:
    numbers = [float(value) for value in values]
    if not numbers:
        return None
    return sum(numbers) / len(numbers)


def percentile(values: Iterable[float], p: float) -> float | None:
    """Linear-interpolated percentile; p is between 0 and 100."""
    numbers = sorted(float(value) for value in values)
    if not numbers:
        return None
    if not 0.0 <= p <= 100.0:
        raise ValueError("percentile must be between 0 and 100")
    if len(numbers) == 1:
        return numbers[0]
    position = (p / 100.0) * (len(numbers) - 1)
    lower = int(position)
    upper = min(lower + 1, len(numbers) - 1)
    fraction = position - lower
    return numbers[lower] + (numbers[upper] - numbers[lower]) * fraction


def _rate(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return numerator / denominator


def _summarize_rows(rows: list[CaseResult]) -> dict[str, Any]:
    total = len(rows)
    errors = sum(1 for row in rows if row.error_code is not None)

    schema_results = [
        row.checks["schema_valid"]
        for row in rows
        if isinstance(row.checks.get("schema_valid"), dict)
    ]
    schema_valid_count = sum(1 for item in schema_results if item.get("valid") is True)

    label_results = [
        row.checks["label_correct"]
        for row in rows
        if isinstance(row.checks.get("label_correct"), dict)
    ]
    label_correct_count = sum(
        1 for item in label_results if item.get("correct") is True
    )

    keyword_recalls = [
        float(row.checks["keyword_recall"]["recall"])
        for row in rows
        if isinstance(row.checks.get("keyword_recall"), dict)
        and isinstance(row.checks["keyword_recall"].get("recall"), (int, float))
        and not isinstance(row.checks["keyword_recall"].get("recall"), bool)
    ]

    fabrication_results = [
        row.checks["fabrication"]
        for row in rows
        if isinstance(row.checks.get("fabrication"), dict)
    ]
    grounded_count = sum(
        1 for item in fabrication_results if item.get("fabricated") is False
    )
    fabricated_count = sum(
        1 for item in fabrication_results if item.get("fabricated") is True
    )
    fabrication_invalid_count = sum(
        1 for item in fabrication_results if item.get("fabricated") is None
    )

    pair_results = [
        row.checks["pair_checks"]
        for row in rows
        if isinstance(row.checks.get("pair_checks"), dict)
    ]
    pair_eligible_count = sum(
        1 for item in pair_results if item.get("eligible") is True
    )

    ranking_results = [
        row.checks["ranking_correct"]
        for row in rows
        if isinstance(row.checks.get("ranking_correct"), dict)
    ]
    ranking_correct_count = sum(
        1 for item in ranking_results if item.get("correct") is True
    )

    latencies = [
        row.total_latency_ms
        for row in rows
        if row.total_latency_ms is not None
    ]
    ttfts = [
        row.time_to_first_token_ms
        for row in rows
        if row.time_to_first_token_ms is not None
    ]
    throughput = [
        row.tokens_per_second
        for row in rows
        if row.tokens_per_second is not None
    ]
    ram = [row.peak_ram_bytes for row in rows if row.peak_ram_bytes is not None]
    judge_scores = [
        float(row.judge.score)
        for row in rows
        if row.judge is not None and row.judge.score is not None
    ]

    return {
        "cases": total,
        "errors": errors,
        "error_rate": _rate(errors, total),
        "schema_valid_evaluated": len(schema_results),
        "schema_valid_count": schema_valid_count,
        "schema_valid_rate": _rate(schema_valid_count, len(schema_results)),
        "label_evaluated": len(label_results),
        "label_correct_count": label_correct_count,
        "label_accuracy": _rate(label_correct_count, len(label_results)),
        "keyword_recall_evaluated": len(keyword_recalls),
        "mean_keyword_recall": mean(keyword_recalls),
        "fabrication_evaluated": len(fabrication_results),
        "grounded_count": grounded_count,
        "fabricated_count": fabricated_count,
        "fabrication_invalid_count": fabrication_invalid_count,
        "grounded_rate": _rate(grounded_count, len(fabrication_results)),
        "fabrication_rate": _rate(fabricated_count, len(fabrication_results)),
        "fabrication_invalid_rate": _rate(
            fabrication_invalid_count, len(fabrication_results)
        ),
        "pair_evaluated": len(pair_results),
        "pair_eligible_count": pair_eligible_count,
        "pair_eligible_rate": _rate(pair_eligible_count, len(pair_results)),
        "ranking_evaluated": len(ranking_results),
        "ranking_correct_count": ranking_correct_count,
        "ranking_accuracy": _rate(ranking_correct_count, len(ranking_results)),
        "mean_total_latency_ms": mean(latencies),
        "p50_total_latency_ms": percentile(latencies, 50.0),
        "p95_total_latency_ms": percentile(latencies, 95.0),
        "mean_time_to_first_token_ms": mean(ttfts),
        "p50_time_to_first_token_ms": percentile(ttfts, 50.0),
        "p95_time_to_first_token_ms": percentile(ttfts, 95.0),
        "mean_tokens_per_second": mean(throughput),
        "mean_peak_ram_bytes": mean(ram),
        "max_peak_ram_bytes": max(ram) if ram else None,
        "judge_evaluated": len(judge_scores),
        "mean_judge_score": mean(judge_scores),
    }


def summarize_cases(cases: list[CaseResult]) -> dict[str, Any]:
    grouped: dict[str, list[CaseResult]] = defaultdict(list)
    for case in cases:
        grouped[case.job].append(case)
    overall = _summarize_rows(cases)
    overall["per_job"] = {
        job: _summarize_rows(rows) for job, rows in sorted(grouped.items())
    }
    return overall


def _format_number(value: float | None, digits: int = 2) -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}f}"


def _format_percent(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{value * 100:.1f}%"


def _format_mib(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{value / (1024 * 1024):.1f} MiB"


def _summary_table(rows: dict[str, dict[str, Any]]) -> list[str]:
    lines = [
        "| Job | Cases | Errors | Schema valid | Label acc | Keyword recall | "
        "Grounded / Fabricated / Invalid | Pair eligible | Ranking | "
        "Mean ms | p50 ms | p95 ms | Mean TTFT ms | Mean tok/s | Max case RAM | Judge mean |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for job, summary in rows.items():
        lines.append(
            "| {job} | {cases} | {errors} | {schema} | {label} | {keyword} | "
            "{grounded} / {fabricated} / {invalid} | {pair} | {ranking} | "
            "{mean_ms} | {p50_ms} | {p95_ms} | {ttft} | {tok_s} | {ram} | {judge} |".format(
                job=job,
                cases=summary["cases"],
                errors=summary["errors"],
                schema=_format_percent(summary["schema_valid_rate"]),
                label=_format_percent(summary["label_accuracy"]),
                keyword=_format_number(summary["mean_keyword_recall"], 3),
                grounded=summary["grounded_count"],
                fabricated=summary["fabricated_count"],
                invalid=summary["fabrication_invalid_count"],
                pair=_format_percent(summary["pair_eligible_rate"]),
                ranking=_format_percent(summary["ranking_accuracy"]),
                mean_ms=_format_number(summary["mean_total_latency_ms"], 1),
                p50_ms=_format_number(summary["p50_total_latency_ms"], 1),
                p95_ms=_format_number(summary["p95_total_latency_ms"], 1),
                ttft=_format_number(summary["mean_time_to_first_token_ms"], 1),
                tok_s=_format_number(summary["mean_tokens_per_second"], 2),
                ram=_format_mib(summary["max_peak_ram_bytes"]),
                judge=_format_number(summary["mean_judge_score"], 2),
            )
        )
    return lines


def render_markdown(header: RunHeader, cases: list[CaseResult]) -> str:
    summary = summarize_cases(cases)
    lines = [
        f"# Bench run `{header.run_id}`",
        "",
        f"- Created: {header.created_at}",
        f"- Model: `{header.model_id}` (`{header.model_file}`)",
        f"- Model SHA-256: `{header.model_sha256}`",
        f"- Model repo / revision: `{header.model_repo}` @ `{header.model_revision}`",
        f"- Image: `{header.image}`",
        f"- Image digest: `{header.image_digest}`",
        f"- llama.cpp build: `{header.llama_cpp_build}`",
        f"- Role: `{header.role}`; ctx-size {header.ctx_size}; parallel {header.parallel}; "
        f"threads {header.threads if header.threads is not None else 'default'}",
        f"- Job: `{header.job}`; mode `{header.mode}`; max_tokens {header.max_tokens}; "
        f"temperature {header.temperature}",
        f"- CPU model: {header.cpu_model}",
        f"- Git SHA: `{header.git_sha}`",
        f"- Judge model/version: {header.judge_model or 'null'} / "
        f"{header.judge_version or 'null'}",
        f"- Run peak RAM (cgroup memory.peak): {_format_mib(header.run_peak_ram_bytes)} "
        f"({header.run_peak_ram_bytes if header.run_peak_ram_bytes is not None else 'null'} bytes)",
    ]
    if header.fit_shortlist_threshold is not None:
        lines.append(
            f"- Fit mode `{header.mode}` shortlist threshold: "
            f"{header.fit_shortlist_threshold} ({header.fit_shortlist_threshold_source})"
        )
    lines.extend(
        [
            "",
            "## Per-job summary",
            "",
            *_summary_table(summary["per_job"]),
            "",
            "## Totals",
            "",
            f"- Cases: {summary['cases']}; errors: {summary['errors']} "
            f"({_format_percent(summary['error_rate'])})",
            f"- Schema validity: {_format_percent(summary['schema_valid_rate'])} "
            f"({summary['schema_valid_count']}/{summary['schema_valid_evaluated']})",
            f"- Label accuracy: {_format_percent(summary['label_accuracy'])} "
            f"({summary['label_correct_count']}/{summary['label_evaluated']})",
            f"- Mean keyword recall: {_format_number(summary['mean_keyword_recall'], 3)}",
            f"- Fabrication: grounded {summary['grounded_count']}, fabricated "
            f"{summary['fabricated_count']}, invalid {summary['fabrication_invalid_count']} "
            "(invalid is never counted as grounded)",
            f"- Pair eligible: {_format_percent(summary['pair_eligible_rate'])} "
            f"({summary['pair_eligible_count']}/{summary['pair_evaluated']})",
            f"- Ranking correct: {_format_percent(summary['ranking_accuracy'])} "
            f"({summary['ranking_correct_count']}/{summary['ranking_evaluated']})",
            f"- Latency ms: mean {_format_number(summary['mean_total_latency_ms'], 1)}, "
            f"p50 {_format_number(summary['p50_total_latency_ms'], 1)}, "
            f"p95 {_format_number(summary['p95_total_latency_ms'], 1)}",
            f"- Time to first token ms: mean "
            f"{_format_number(summary['mean_time_to_first_token_ms'], 1)}, "
            f"p50 {_format_number(summary['p50_time_to_first_token_ms'], 1)}, "
            f"p95 {_format_number(summary['p95_time_to_first_token_ms'], 1)}",
            f"- Mean tokens/s: {_format_number(summary['mean_tokens_per_second'], 2)}",
            f"- Mean per-case peak RAM: {_format_mib(summary['mean_peak_ram_bytes'])}; "
            f"max {_format_mib(summary['max_peak_ram_bytes'])}",
            f"- Judge mean score: {_format_number(summary['mean_judge_score'], 2)} "
            f"({summary['judge_evaluated']} scored)",
            "",
        ]
    )
    return "\n".join(lines)


def write_markdown(
    path: str | Path,
    header: RunHeader,
    cases: list[CaseResult],
) -> Path:
    result_path = Path(path)
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(render_markdown(header, cases), encoding="utf-8")
    return result_path


# Re-exported to keep one import site for callers writing both result files.
__all__ = [
    "mean",
    "percentile",
    "summarize_cases",
    "render_markdown",
    "write_markdown",
    "write_results",
]
