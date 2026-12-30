"""S1 bench runner: one model x one job x N cases with latency and RAM capture."""
from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import time
from types import SimpleNamespace
from typing import Any, Callable, Mapping
import urllib.request

import httpx
import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from app.agents.tools.context_budgets import (  # noqa: E402
    ANSWER_EVAL,
    ATS,
    CL_BODY,
    CV_GENERATE,
    JD_ANALYSIS,
    QUESTION_GEN,
    SCORING,
    TRIAGE,
)
from app.agents.tools.scoring_contract import (  # noqa: E402
    ScoringPrompts,
    _ScoreResult,
    _TriageResult,
)
from app.prompts import render_prompt  # noqa: E402
from app.schemas.profile import Profile  # noqa: E402
from app.services.jd_analyser import _split_jinja_output  # noqa: E402
from benchmarks.adapters import (  # noqa: E402
    BenchmarkHTTPError,
    BenchmarkInferenceError,
    BenchmarkLLMClient,
    BenchmarkMalformedJSONError,
    BenchmarkTimeoutError,
)
from benchmarks.contracts import ModelSpec  # noqa: E402
from bench.case_schema import JOBS, Case, load_cases  # noqa: E402
from bench.checks import (  # noqa: E402
    SchemaCheckResult,
    fabrication,
    keyword_recall,
    label_correct,
    pair_checks,
    ranking_correct,
    schema_valid,
)
from bench.judge import RUBRICS_DIR, judge, load_rubric, rubric_sha256  # noqa: E402
from bench.llama_server import (  # noqa: E402
    IMAGE_DIGEST,
    PINNED_IMAGE,
    ROLE_SETTINGS,
    LlamaServer,
    LlamaServerError,
    MemorySampler,
    CgroupUnavailableError,
    endpoint_for_port,
)
from bench.metrics import write_markdown  # noqa: E402
from bench.ports import validate_endpoint  # noqa: E402
from bench.remote_client import OpenAICompatibleClient, RemoteClientError  # noqa: E402
from bench.result_schema import (  # noqa: E402
    CaseResult,
    JudgeRecord,
    RunHeader,
    VariantOutput,
    write_results,
)

DEFAULT_MODEL_DIR = Path("~/hatch-review/models")
DEFAULT_MODELS_PATH = _REPO_ROOT / "bench" / "models.yaml"
DEFAULT_CASES_DIR = _REPO_ROOT / "bench" / "cases"
DEFAULT_RESULTS_DIR = _REPO_ROOT / "bench" / "results"
DEFAULT_TEMPERATURE = 0.3
DEFAULT_SEED = 0
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_TEMPLATE_BY_JOB = {
    "jd_analysis": "jd_analysis.j2",
    "ats_keywords": "ats_keywords.j2",
    "cv_tailoring": "cv_tailoring.j2",
    "cover_letter": "cl_generation.j2",
    "question_generation": "question_generation.j2",
    "answer_evaluation": "answer_evaluation.j2",
}
_JOB_BUDGETS = {
    "triage": TRIAGE,
    "fit": SCORING,
    "jd_analysis": JD_ANALYSIS,
    "ats_keywords": ATS,
    "cv_tailoring": CV_GENERATE,
    "cover_letter": CL_BODY,
    "question_generation": QUESTION_GEN,
    "answer_evaluation": ANSWER_EVAL,
}


class ModelConfigError(ValueError):
    """Raised for an invalid models.yaml or model selection."""


class ModelHashError(RuntimeError):
    """Raised when a model file does not match its pinned sha256."""


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ModelEntry(StrictModel):
    repo: str = Field(min_length=1)
    revision: str = Field(min_length=1)
    filename: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    license: str = Field(min_length=1)


def load_models_yaml(path: str | Path = DEFAULT_MODELS_PATH) -> dict[str, ModelEntry]:
    model_path = Path(path)
    try:
        raw = yaml.safe_load(model_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ModelConfigError(f"cannot read models file {model_path}: {exc}") from exc
    if not isinstance(raw, Mapping) or not isinstance(raw.get("models"), Mapping):
        raise ModelConfigError("models YAML must contain a 'models' mapping")
    entries: dict[str, ModelEntry] = {}
    for model_id, value in raw["models"].items():
        if not isinstance(model_id, str) or not model_id.strip():
            raise ModelConfigError("model id must be a non-empty string")
        if not isinstance(value, Mapping):
            raise ModelConfigError(f"model {model_id!r} must be a mapping")
        try:
            entry = ModelEntry.model_validate(dict(value))
        except ValidationError as exc:
            raise ModelConfigError(f"model {model_id!r}: {exc}") from exc
        if "/" in entry.filename or "\\" in entry.filename or entry.filename in {".", ".."}:
            raise ModelConfigError(f"model {model_id!r} filename must be a plain file name")
        if not _SHA256_RE.fullmatch(entry.sha256):
            raise ModelConfigError(f"model {model_id!r} has an invalid sha256")
        entries[model_id] = entry
    if not entries:
        raise ModelConfigError("models YAML has no models")
    return entries


def resolve_model_entry(
    models: Mapping[str, ModelEntry],
    query: str,
) -> tuple[str, ModelEntry]:
    if query in models:
        return query, models[query]
    matches = [
        (model_id, entry)
        for model_id, entry in models.items()
        if entry.filename == query or model_id.casefold() == query.casefold()
    ]
    if len(matches) == 1:
        return matches[0]
    raise ModelConfigError(f"unknown model {query!r}; not found in models.yaml")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_model_dir_outside_repo(model_dir: Path, repo_root: Path = _REPO_ROOT) -> Path:
    resolved = model_dir.expanduser().resolve()
    repo_resolved = repo_root.resolve()
    if resolved == repo_resolved or repo_resolved in resolved.parents:
        raise ModelConfigError(
            "model-dir must be outside the repository (never use data/models)"
        )
    return resolved


def model_download_url(entry: ModelEntry) -> str:
    return (
        f"https://huggingface.co/{entry.repo}/resolve/{entry.revision}/"
        f"{entry.filename}"
    )


def ensure_model_file(
    entry: ModelEntry,
    model_dir: Path,
    *,
    repo_root: Path = _REPO_ROOT,
    downloader: Callable[[str, Path], None] | None = None,
) -> Path:
    resolved_dir = ensure_model_dir_outside_repo(model_dir, repo_root)
    resolved_dir.mkdir(parents=True, exist_ok=True)
    model_path = resolved_dir / entry.filename
    if not model_path.is_file():
        part_path = model_path.with_suffix(model_path.suffix + ".part")
        try:
            if downloader is None:
                _download_file(model_download_url(entry), part_path)
            else:
                downloader(model_download_url(entry), part_path)
        except Exception:
            part_path.unlink(missing_ok=True)
            raise
        actual = file_sha256(part_path)
        if actual != entry.sha256:
            part_path.unlink(missing_ok=True)
            raise ModelHashError(
                f"downloaded {entry.filename} sha256 {actual} != pinned {entry.sha256}"
            )
        part_path.replace(model_path)
    actual = file_sha256(model_path)
    if actual != entry.sha256:
        raise ModelHashError(
            f"model {entry.filename} sha256 {actual} != pinned {entry.sha256}"
        )
    return model_path


def _download_file(url: str, destination: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "hatch-bench/1.0"})
    with urllib.request.urlopen(request, timeout=120) as response, destination.open("wb") as handle:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            handle.write(chunk)


def read_cpu_model(cpuinfo_path: Path = Path("/proc/cpuinfo")) -> str:
    try:
        for line in cpuinfo_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("model name"):
                _, _, value = line.partition(":")
                if value.strip():
                    return value.strip()
    except OSError:
        pass
    return platform.processor().strip() or "unknown"


def read_git_sha(repo_root: Path = _REPO_ROOT) -> str:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_root,
            check=True,
            capture_output=True,
            text=True,
        )
        value = completed.stdout.strip()
        return value or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


@dataclass
class RunOptions:
    model: str
    job: str
    role: str
    port: int | None
    run_id: str | None = None
    model_dir: Path = field(default_factory=lambda: DEFAULT_MODEL_DIR)
    models_path: Path = field(default_factory=lambda: DEFAULT_MODELS_PATH)
    cases_dir: Path = field(default_factory=lambda: DEFAULT_CASES_DIR)
    results_dir: Path = field(default_factory=lambda: DEFAULT_RESULTS_DIR)
    threads: int | None = None
    mode: str = "llm"
    temperature: float = DEFAULT_TEMPERATURE
    judge_base_url: str | None = None
    judge_model: str | None = None
    judge_key_env: str | None = None
    judge_version: str | None = None


def _schema_system(model: type[BaseModel]) -> str:
    # Production uses with_schema (grammar-enforced JSON schema); the bench
    # adapter only sends json_object, so the schema is included as instructions.
    return (
        "Return only valid JSON matching this schema: "
        + json.dumps(model.model_json_schema(), separators=(",", ":"))
    )


def _profile_from_candidate_profile(raw: Mapping[str, Any]) -> SimpleNamespace:
    locations = []
    for item in raw.get("locations") or []:
        if isinstance(item, Mapping):
            locations.append(
                SimpleNamespace(
                    city=str(item.get("city", "")),
                    country=str(item.get("country", "")),
                )
            )
    return SimpleNamespace(
        candidate=SimpleNamespace(
            title=str(raw.get("title", "")),
            years_experience=raw.get("years_experience", 0),
        ),
        search=SimpleNamespace(
            target_roles=[str(item) for item in raw.get("target_roles") or []],
            locations=locations,
        ),
    )


def _job_namespace(raw: Mapping[str, Any]) -> SimpleNamespace:
    return SimpleNamespace(
        id=str(raw.get("id", "job")),
        title=str(raw.get("title", "")),
        company=raw.get("company"),
        location=raw.get("location"),
        rate_text=raw.get("rate_text"),
        description=raw.get("description"),
        ir35_status=raw.get("ir35_status"),
        legal_fields=raw.get("legal_fields"),
    )


def _build_prompt(job: str, case_payload: Mapping[str, Any]) -> tuple[str, str]:
    inputs = case_payload["inputs"]
    if not isinstance(inputs, Mapping):
        raise ValueError(f"case {case_payload.get('case_id')} inputs must be a mapping")
    if job in _TEMPLATE_BY_JOB:
        rendered = render_prompt(_TEMPLATE_BY_JOB[job], **inputs)
        return _split_jinja_output(rendered)
    if job == "triage":
        raw_jobs = json.loads(inputs["jobs_json"]) if isinstance(inputs["jobs_json"], str) else inputs["jobs_json"]
        if not isinstance(raw_jobs, list) or not raw_jobs:
            raise ValueError("triage inputs.jobs_json must contain at least one job")
        job_obj = _job_namespace(raw_jobs[0])
        profile_obj = _profile_from_candidate_profile(inputs["candidate_profile"])
        user = ScoringPrompts()._build_triage_prompt(job_obj, profile_obj)
        return _schema_system(_TriageResult), user
    if job == "fit":
        if not isinstance(inputs["profile"], Mapping):
            raise ValueError("fit inputs.profile must be a mapping")
        profile = Profile.model_validate(inputs["profile"])
        job_obj = _job_namespace(inputs["job"])
        user = ScoringPrompts()._build_scoring_prompt(job_obj, profile)
        return _schema_system(_ScoreResult), user
    raise ValueError(f"unsupported job {job!r}")


def _prompt_for_case(
    job: str,
    case_payload: Mapping[str, Any],
    *,
    transcript: str | None = None,
) -> tuple[str, str]:
    if transcript is None:
        return _build_prompt(job, case_payload)
    inputs = dict(case_payload["inputs"])
    inputs["transcript"] = transcript
    rendered = render_prompt(_TEMPLATE_BY_JOB[job], **inputs)
    return _split_jinja_output(rendered)


def _ttft_ms(observation: Any) -> float | None:
    if observation is None or observation.prompt_eval_duration_ms is None:
        return None
    prompt_ms = float(observation.prompt_eval_duration_ms)
    if observation.eval_duration_ms is not None and observation.completion_tokens:
        return prompt_ms + float(observation.eval_duration_ms) / float(
            observation.completion_tokens
        )
    return prompt_ms


@dataclass
class ModelCallOutcome:
    parsed: dict[str, Any] | None
    output_text: str
    time_to_first_token_ms: float | None
    tokens_per_second: float | None
    total_latency_ms: float
    error_code: str | None


async def _call_student(
    client: BenchmarkLLMClient,
    system: str,
    user: str,
    *,
    max_tokens: int,
) -> ModelCallOutcome:
    observations_before = len(client.observations)
    raw_before = len(client.raw_responses)
    started = time.perf_counter()
    error_code: str | None = None
    parsed: dict[str, Any] | None = None
    try:
        parsed = await client.complete_json(system, user, max_tokens=max_tokens)
    except BenchmarkMalformedJSONError:
        error_code = "malformed_json"
    except BenchmarkTimeoutError:
        error_code = "timeout"
    except BenchmarkHTTPError:
        error_code = "http_error"
    except BenchmarkInferenceError:
        error_code = "inference_error"
    except httpx.HTTPError:
        error_code = "http_error"
    total_latency_ms = (time.perf_counter() - started) * 1000
    observations = client.observations[observations_before:]
    last_observation = observations[-1] if observations else None
    raw_responses = client.raw_responses[raw_before:]
    output_text = raw_responses[-1] if raw_responses else ""
    ttft = _ttft_ms(last_observation) if error_code is None else None
    tokens_per_second = (
        last_observation.tokens_per_second if last_observation is not None else None
    )
    if tokens_per_second is not None:
        tokens_per_second = float(tokens_per_second)
    return ModelCallOutcome(
        parsed=parsed,
        output_text=output_text,
        time_to_first_token_ms=ttft,
        tokens_per_second=tokens_per_second,
        total_latency_ms=max(0.0, total_latency_ms),
        error_code=error_code,
    )


def _check_payload(value: BaseModel) -> dict[str, Any]:
    return value.model_dump(mode="json")


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value]


def _jd_output_keywords(parsed: Mapping[str, Any] | None) -> str:
    if not isinstance(parsed, Mapping):
        return ""
    ats = parsed.get("ats_keywords")
    if not isinstance(ats, Mapping):
        return ""
    parts: list[str] = []
    for key in ("technical", "methodologies", "soft_skills", "domain", "certifications"):
        parts.extend(_string_list(ats.get(key)))
    return "\n".join(parts)


def _numeric_score(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _fit_threshold(
    raw_profile: Mapping[str, Any],
    profile: Profile,
) -> tuple[float, str]:
    scoring_raw = raw_profile.get("scoring")
    explicit = isinstance(scoring_raw, Mapping) and "shortlist_threshold" in scoring_raw
    threshold = float(profile.scoring.shortlist_threshold)
    if explicit:
        source = (
            "backend/app/schemas/profile.py:89 ScoringConfig.shortlist_threshold "
            "(set in case inputs.profile.scoring)"
        )
    else:
        source = (
            "backend/app/schemas/profile.py:89 ScoringConfig.shortlist_threshold "
            "default (omitted from case inputs.profile.scoring)"
        )
    return threshold, source


def _cover_letter_pair_case(case_payload: Mapping[str, Any]) -> dict[str, Any]:
    inputs = dict(case_payload["inputs"])
    if not inputs.get("master_cv"):
        inputs["master_cv"] = inputs["tailored_cv"]
    return {**case_payload, "inputs": inputs}


async def _evaluate_case(
    job: str,
    case: Case,
    client: BenchmarkLLMClient,
    *,
    options: RunOptions,
    judge_client: OpenAICompatibleClient | None,
    judge_rubric: Any | None,
) -> CaseResult:
    case_payload = case.model_dump(mode="json")
    max_tokens = _JOB_BUDGETS[job].max_output
    details: dict[str, Any] = {}
    checks: dict[str, Any] = {}
    variants: dict[str, VariantOutput] | None = None
    error_code: str | None = None
    output_text = ""
    ttft: float | None = None
    tok_s: float | None = None
    total_latency: float | None = None
    judge_output: Any = None

    if job == "answer_evaluation":
        answers = case_payload["expected"]["answers"]
        variant_outcomes: dict[str, ModelCallOutcome] = {}
        parses: dict[str, dict[str, Any] | None] = {}
        for variant in ("strong", "medium", "weak"):
            system, user = _prompt_for_case(
                job, case_payload, transcript=str(answers[variant])
            )
            outcome = await _call_student(
                client, system, user, max_tokens=max_tokens
            )
            variant_outcomes[variant] = outcome
            parses[variant] = outcome.parsed
        errors = [
            f"{variant}:{outcome.error_code}"
            for variant, outcome in variant_outcomes.items()
            if outcome.error_code is not None
        ]
        error_code = ";".join(errors) if errors else None
        variants = {
            variant: VariantOutput(
                output_text=outcome.output_text,
                time_to_first_token_ms=outcome.time_to_first_token_ms,
                tokens_per_second=outcome.tokens_per_second,
                total_latency_ms=outcome.total_latency_ms,
                error_code=outcome.error_code,
            )
            for variant, outcome in variant_outcomes.items()
        }
        output_text = json.dumps(
            {variant: outcome.output_text for variant, outcome in variant_outcomes.items()},
            ensure_ascii=False,
        )
        ttfts = [
            outcome.time_to_first_token_ms
            for outcome in variant_outcomes.values()
            if outcome.time_to_first_token_ms is not None
        ]
        ttft = sum(ttfts) / len(ttfts) if ttfts else None
        throughputs = [
            outcome.tokens_per_second
            for outcome in variant_outcomes.values()
            if outcome.tokens_per_second is not None
        ]
        tok_s = sum(throughputs) / len(throughputs) if throughputs else None
        total_latency = sum(
            outcome.total_latency_ms for outcome in variant_outcomes.values()
        )
        schema_checks = {
            variant: schema_valid("answer_evaluation", parsed or "")
            for variant, parsed in parses.items()
        }
        all_valid = all(item.valid for item in schema_checks.values())
        schema_errors = [
            f"{variant}:{error}"
            for variant, item in schema_checks.items()
            for error in item.errors
        ]
        checks["schema_valid"] = _check_payload(
            SchemaCheckResult(
                valid=all_valid,
                reason="valid" if all_valid else "invalid",
                errors=schema_errors,
            )
        )
        scores = {
            variant: _numeric_score(
                parsed.get("overall") if isinstance(parsed, Mapping) else None
            )
            for variant, parsed in parses.items()
        }
        resolved_scores = {
            variant: score for variant, score in scores.items() if score is not None
        }
        checks["ranking_correct"] = _check_payload(ranking_correct(resolved_scores))
        details["variant_schema_valid"] = {
            variant: _check_payload(item) for variant, item in schema_checks.items()
        }
        details["variant_overall"] = scores
        judge_output = {variant: parses[variant] for variant in parses}
    else:
        system, user = _build_prompt(job, case_payload)
        outcome = await _call_student(client, system, user, max_tokens=max_tokens)
        output_text = outcome.output_text
        ttft = outcome.time_to_first_token_ms
        tok_s = outcome.tokens_per_second
        total_latency = outcome.total_latency_ms
        error_code = outcome.error_code
        parsed = outcome.parsed
        check_output: Any = parsed if parsed is not None else output_text
        judge_output = parsed if parsed is not None else output_text

        if job == "triage":
            checks["schema_valid"] = _check_payload(schema_valid(job, check_output))
            checks["label_correct"] = _check_payload(
                label_correct(parsed if parsed is not None else None, case_payload["expected"])
            )
        elif job == "fit":
            schema_result = schema_valid("fit", check_output)
            checks["schema_valid"] = _check_payload(schema_result)
            profile = Profile.model_validate(case_payload["inputs"]["profile"])
            threshold, threshold_source = _fit_threshold(
                case_payload["inputs"]["profile"], profile
            )
            overall = (
                _numeric_score(parsed.get("overall_score"))
                if schema_result.valid and isinstance(parsed, Mapping)
                else None
            )
            predicted_label = None
            if overall is not None:
                predicted_label = "good" if overall >= threshold else "poor"
            checks["label_correct"] = _check_payload(
                label_correct(
                    {"label": predicted_label} if predicted_label else None,
                    case_payload["expected"],
                )
            )
            details.update(
                {
                    "overall_score": overall,
                    "shortlist_threshold": threshold,
                    "shortlist_threshold_source": threshold_source,
                    "predicted_label": predicted_label,
                    "mode": options.mode,
                }
            )
        elif job == "jd_analysis":
            checks["schema_valid"] = _check_payload(schema_valid(job, check_output))
            checks["keyword_recall"] = _check_payload(
                keyword_recall(
                    _jd_output_keywords(parsed),
                    case_payload["expected"].get("keywords", []),
                )
            )
        elif job == "ats_keywords":
            checks["schema_valid"] = _check_payload(schema_valid(job, check_output))
            overall_score = (
                parsed.get("overall_score") if isinstance(parsed, Mapping) else None
            )
            details["overall_score"] = overall_score
        elif job == "cv_tailoring":
            checks["schema_valid"] = _check_payload(schema_valid(job, check_output))
            checks["fabrication"] = _check_payload(
                fabrication(
                    parsed if parsed is not None else output_text,
                    case_payload["inputs"]["master_cv"],
                )
            )
        elif job == "cover_letter":
            checks["schema_valid"] = _check_payload(schema_valid(job, check_output))
            checks["pair_checks"] = _check_payload(
                pair_checks(
                    _cover_letter_pair_case(case_payload),
                    case_payload["inputs"]["tailored_cv"],
                    parsed if parsed is not None else output_text,
                )
            )
        elif job == "question_generation":
            checks["schema_valid"] = _check_payload(
                schema_valid(job, check_output, case=case_payload)
            )
        else:
            raise ValueError(f"unsupported job {job!r}")

    judge_record: JudgeRecord | None = None
    if judge_client is not None and judge_rubric is not None:
        async def complete(system_prompt: str, user_prompt: str) -> str:
            return await judge_client.chat_completion(
                [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0,
            )

        try:
            result = await judge(
                job,
                case_payload,
                judge_output,
                judge_rubric,
                complete,
                judge_model=options.judge_model,
            )
            judge_record = JudgeRecord(
                score=result.score,
                reason=result.reason,
                judge_model=result.judge_model,
                rubric_sha256=result.rubric_sha256,
                error=result.error,
            )
        except RemoteClientError as exc:
            judge_record = JudgeRecord(
                score=None,
                reason="",
                judge_model=options.judge_model,
                rubric_sha256=rubric_sha256(judge_rubric),
                error=f"judge_error:{type(exc).__name__}",
            )

    return CaseResult(
        case_id=case.case_id,
        job=job,
        output_text=output_text,
        checks=checks,
        details=details,
        time_to_first_token_ms=ttft,
        tokens_per_second=tok_s,
        total_latency_ms=total_latency,
        error_code=error_code,
        judge=judge_record,
        variants=variants,
    )


def _default_run_id(model_id: str, job: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}-{model_id}-{job}"


def _judge_config(options: RunOptions) -> tuple[bool, bool]:
    values = [options.judge_base_url, options.judge_model, options.judge_key_env]
    configured = any(bool(value) for value in values)
    complete = all(bool(value) for value in values)
    if configured and not complete:
        raise ValueError(
            "--judge-base-url, --judge-model and --judge-key-env must be supplied together"
        )
    return configured, complete


async def run_benchmark(
    options: RunOptions,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    judge_transport: httpx.AsyncBaseTransport | None = None,
    server: Any | None = None,
    server_factory: Callable[..., Any] = LlamaServer,
    sampler_factory: Callable[[Any], Any] | None = None,
    cpu_model: str | None = None,
    git_sha: str | None = None,
) -> tuple[RunHeader, list[CaseResult]]:
    if options.job not in JOBS:
        raise ValueError(f"unknown job {options.job!r}")
    if options.role not in ROLE_SETTINGS:
        raise ValueError(f"unknown role {options.role!r}")
    if options.job == "fit" and options.mode != "llm":
        raise ValueError("this runner supports only --mode llm for fit")
    if not 0.0 <= options.temperature <= 2.0:
        raise ValueError("temperature must be between 0 and 2")
    judge_configured, _ = _judge_config(options)
    models = load_models_yaml(options.models_path)
    model_id, entry = resolve_model_entry(models, options.model)
    model_path = ensure_model_file(entry, options.model_dir)
    model_sha256 = file_sha256(model_path)
    if model_sha256 != entry.sha256:
        raise ModelHashError(
            f"model {entry.filename} sha256 {model_sha256} != pinned {entry.sha256}"
        )
    run_id = options.run_id or _default_run_id(model_id, options.job)
    cases = load_cases(Path(options.cases_dir) / f"{options.job}.jsonl")
    if not cases:
        raise ValueError(f"no cases found for job {options.job!r}")

    endpoint = endpoint_for_port(options.port)
    validate_endpoint(endpoint)

    if server is None:
        server = server_factory(
            run_id=run_id,
            model_path=model_path,
            port=options.port,
            role=options.role,
            threads=options.threads,
        )

    if sampler_factory is None:
        def _default_sampler_factory(active_server: Any) -> Any:
            return MemorySampler(
                active_server.container_name,
                runner=active_server.runner,
            )

        sampler_factory = _default_sampler_factory

    role_settings = ROLE_SETTINGS[options.role]

    judge_client: OpenAICompatibleClient | None = None
    judge_rubric = None
    if judge_configured:
        assert options.judge_base_url and options.judge_model and options.judge_key_env
        judge_client = OpenAICompatibleClient(
            base_url=options.judge_base_url,
            model=options.judge_model,
            api_key_env=options.judge_key_env,
            transport=judge_transport,
        )
        rubric_path = RUBRICS_DIR / f"{options.job}.yaml"
        if rubric_path.is_file():
            judge_rubric = load_rubric(options.job)

    created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    results: list[CaseResult] = []
    build_info = "unknown"
    run_peak: int | None = None
    active_endpoint: str = endpoint

    with server as active_server:
        active_endpoint = validate_endpoint(
            getattr(active_server, "endpoint", None) or endpoint
        )
        if hasattr(active_server, "ensure_cgroup_v2"):
            active_server.ensure_cgroup_v2()
        build_info = active_server.build_info()
        spec = ModelSpec(
            id=model_id,
            runtime="llamacpp",
            model=entry.filename,
            endpoint=active_endpoint,
            context_size=role_settings.ctx_size,
            temperature=options.temperature,
            max_tokens_cv=CV_GENERATE.max_output,
            max_tokens_cl=CL_BODY.max_output,
        )
        student = BenchmarkLLMClient(spec, seed=DEFAULT_SEED, transport=transport)
        try:
            for case in cases:
                with sampler_factory(active_server) as sampler:
                    result = await _evaluate_case(
                        options.job,
                        case,
                        student,
                        options=options,
                        judge_client=judge_client,
                        judge_rubric=judge_rubric,
                    )
                result.peak_ram_bytes = int(sampler.peak_bytes)
                results.append(result)
        finally:
            await student.aclose()
        if hasattr(active_server, "read_memory_peak"):
            run_peak = int(active_server.read_memory_peak())

    fit_threshold = None
    fit_threshold_source = None
    if options.job == "fit" and cases:
        raw_profile = cases[0].model_dump(mode="json")["inputs"]["profile"]
        profile = Profile.model_validate(raw_profile)
        fit_threshold, fit_threshold_source = _fit_threshold(raw_profile, profile)

    header = RunHeader(
        run_id=run_id,
        created_at=created_at,
        model_id=model_id,
        model_file=entry.filename,
        model_repo=entry.repo,
        model_revision=entry.revision,
        model_sha256=model_sha256,
        image=PINNED_IMAGE,
        image_digest=IMAGE_DIGEST,
        llama_cpp_build=build_info,
        role=options.role,
        ctx_size=role_settings.ctx_size,
        parallel=role_settings.parallel,
        threads=options.threads,
        temperature=options.temperature,
        cpu_model=cpu_model or read_cpu_model(),
        git_sha=git_sha or read_git_sha(),
        job=options.job,
        mode=options.mode,
        max_tokens=_JOB_BUDGETS[options.job].max_output,
        fit_shortlist_threshold=fit_threshold,
        fit_shortlist_threshold_source=fit_threshold_source,
        judge_model=options.judge_model if judge_configured else None,
        judge_version=(
            (options.judge_version or options.judge_model) if judge_configured else None
        ),
        run_peak_ram_bytes=run_peak,
    )
    results_dir = Path(options.results_dir)
    jsonl_path = results_dir / f"{run_id}.jsonl"
    markdown_path = results_dir / f"{run_id}.md"
    write_results(jsonl_path, header, results)
    write_markdown(markdown_path, header, results)
    return header, results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run one model x one job x N cases against a pinned llama-server container."
    )
    parser.add_argument("--model", required=True, help="model id from bench/models.yaml")
    parser.add_argument("--job", required=True, choices=JOBS)
    parser.add_argument("--role", required=True, choices=("primary", "triage"))
    parser.add_argument("--port", required=True, type=int, help="explicit loopback port")
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--threads", type=int, default=None)
    parser.add_argument("--mode", default="llm", choices=("llm",))
    parser.add_argument("--temperature", type=float, default=DEFAULT_TEMPERATURE)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--models-path", type=Path, default=DEFAULT_MODELS_PATH)
    parser.add_argument("--cases-dir", type=Path, default=DEFAULT_CASES_DIR)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--judge-base-url", default=None)
    parser.add_argument("--judge-model", default=None)
    parser.add_argument("--judge-key-env", default=None)
    parser.add_argument("--judge-version", default=None)
    return parser


def options_from_args(args: argparse.Namespace) -> RunOptions:
    return RunOptions(
        model=args.model,
        job=args.job,
        role=args.role,
        port=args.port,
        run_id=args.run_id,
        model_dir=args.model_dir,
        models_path=args.models_path,
        cases_dir=args.cases_dir,
        results_dir=args.results_dir,
        threads=args.threads,
        mode=args.mode,
        temperature=args.temperature,
        judge_base_url=args.judge_base_url,
        judge_model=args.judge_model,
        judge_key_env=args.judge_key_env,
        judge_version=args.judge_version,
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        options = options_from_args(args)
        header, results = asyncio.run(run_benchmark(options))
    except CgroupUnavailableError as exc:
        print(f"STOP: cgroup v2 memory accounting unavailable: {exc}", file=sys.stderr)
        return 1
    except (ModelConfigError, ModelHashError, LlamaServerError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    jsonl_path = Path(options.results_dir) / f"{header.run_id}.jsonl"
    markdown_path = Path(options.results_dir) / f"{header.run_id}.md"
    print(f"wrote {jsonl_path}")
    print(f"wrote {markdown_path}")
    print(
        f"cases={len(results)} errors={sum(1 for item in results if item.error_code)} "
        f"run_peak_ram_bytes={header.run_peak_ram_bytes}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
