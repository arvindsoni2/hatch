"""Laya decision-model benchmark: H2 job fit (fit + calibrate) and H3 grounding."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import gc
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import statistics
import sys
import threading
import time
import re
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

FIT_TRAIN_FILENAME = "laya_fit_train.jsonl"
GROUNDING_FILENAME = "grounding_pairs.jsonl"
GROUNDING_FABRICATED_TYPES = (
    "invented_employer",
    "invented_number",
    "invented_skill",
    "inflated_scope",
)

REQUIRED_LAYA_VERSION = "0.5.5"
VEGA_MODEL_ID = "nandakishorm/vega-U"
VEGA_REVISION = "0086015d15fcb924d8d734deaecefa85dec5457e"
BACKBONE_ID = "Qwen/Qwen3.5-0.8B"
BACKBONE_REVISION = "2fc06364715b967f1860aea9cf38778875588b17"
CLASSIC_MODEL_ID = "convaiinnovations/laya"
CLASSIC_REVISION = "55cf4c4ebb4ebe31b2550e8bdf3bd21b99753851"

CASES_DIR = _REPO_ROOT / "bench" / "cases"
RESULTS_DIR = _REPO_ROOT / "bench" / "results"
FIT_TRAIN_PATH = CASES_DIR / FIT_TRAIN_FILENAME
FIT_TEST_PATH = CASES_DIR / "fit.jsonl"
GROUNDING_PATH = CASES_DIR / GROUNDING_FILENAME

FIT_QUESTIONS: dict[str, dict[str, Any]] = {
    "fit": {
        "type": "choice",
        "instructions": (
            "Is this job a good fit for the candidate? Choose good only when the role, "
            "required skills, pay and location match the candidate's preferences; "
            "otherwise choose poor."
        ),
        "criteria": {
            "good": (
                "the job matches the candidate's target role, core skills, compensation "
                "and location preferences"
            ),
            "poor": (
                "the job does not match the candidate's target role, skills, "
                "compensation or location preferences"
            ),
        },
    }
}

GROUNDING_QUESTIONS: dict[str, dict[str, Any]] = {
    "grounded": {
        "type": "noul",
        "instructions": (
            "Is the CV bullet fully supported by the master-CV evidence? Answer yes "
            "only if every claim, number, employer, skill and level of scope in the "
            "bullet is supported by the evidence."
        ),
        "criteria": {
            "true": "the bullet is fully supported by the master-CV evidence",
            "false": "the bullet adds, changes or exaggerates a fact not in the evidence",
        },
    }
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def cpu_model_name() -> str:
    """Return the CPU model string from /proc/cpuinfo, with a stable fallback."""
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor().strip() or platform.machine() or "unknown"


def _package_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def package_versions() -> dict[str, str | None]:
    return {
        name: _package_version(name)
        for name in (
            "laya",
            "vegaml",
            "torch",
            "transformers",
            "huggingface-hub",
            "safetensors",
        )
    }


def runtime_threads() -> int | None:
    try:
        import torch  # noqa: PLC0415

        return int(torch.get_num_threads())
    except Exception:  # noqa: BLE001
        return None


def _read_rss_mb() -> float | None:
    try:
        for line in Path("/proc/self/status").read_text(encoding="utf-8").splitlines():
            if line.startswith("VmRSS:"):
                parts = line.split()
                if len(parts) >= 2:
                    return round(int(parts[1]) / 1024.0, 1)
    except (OSError, ValueError):
        return None
    return None


class PeakRSSSampler:
    """Sample this process's RSS every 250 ms and keep the peak."""

    def __init__(self, interval_seconds: float = 0.25) -> None:
        self.interval_seconds = interval_seconds
        self.peak_mb: float | None = None
        self.samples = 0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def _sample(self) -> None:
        value = _read_rss_mb()
        if value is None:
            return
        with self._lock:
            self.samples += 1
            if self.peak_mb is None or value > self.peak_mb:
                self.peak_mb = value

    def _run(self) -> None:
        while not self._stop.wait(self.interval_seconds):
            self._sample()

    def start(self) -> "PeakRSSSampler":
        self._sample()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> float | None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self._sample()
        return self.peak_mb

    def __enter__(self) -> "PeakRSSSampler":
        return self.start()

    def __exit__(self, *exc_info: object) -> None:
        self.stop()


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_number}: {exc}") from exc
    return rows


def _normalise_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def fit_overlap_reasons(row: dict[str, Any], test_row: dict[str, Any]) -> list[str]:
    """Reasons a fit training advert overlaps a held-out fit test case."""
    reasons: list[str] = []
    if row.get("case_id") == test_row.get("case_id"):
        reasons.append("case_id")
    row_job = (row.get("inputs") or {}).get("job", {})
    test_job = (test_row.get("inputs") or {}).get("job", {})
    if not isinstance(row_job, dict) or not isinstance(test_job, dict):
        return reasons
    if _normalise_text(str(row_job.get("description", ""))) == _normalise_text(
        str(test_job.get("description", ""))
    ):
        reasons.append("description")
    if (
        _normalise_text(str(row_job.get("title", ""))),
        _normalise_text(str(row_job.get("company", ""))),
    ) == (
        _normalise_text(str(test_job.get("title", ""))),
        _normalise_text(str(test_job.get("company", ""))),
    ):
        reasons.append("title_company")
    return reasons


def load_fit_train_rows(path: Path = FIT_TRAIN_PATH) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"fit training rows not found: {path}")
    rows = _load_jsonl(path)
    if not rows:
        raise ValueError(f"fit training rows are empty: {path}")
    for row in rows:
        inputs = row.get("inputs")
        expected = row.get("expected")
        if (
            not isinstance(row.get("case_id"), str)
            or not isinstance(inputs, dict)
            or not isinstance(inputs.get("job"), dict)
            or not isinstance(inputs.get("profile"), dict)
            or not isinstance(expected, dict)
            or expected.get("label") not in {"good", "poor"}
        ):
            raise ValueError(f"invalid fit training row: {row.get('case_id')!r}")
    return rows


def load_fit_test_rows(path: Path = FIT_TEST_PATH) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"fit test rows not found: {path}")
    rows = _load_jsonl(path)
    if not rows:
        raise ValueError(f"fit test rows are empty: {path}")
    for row in rows:
        inputs = row.get("inputs")
        expected = row.get("expected")
        if (
            not isinstance(row.get("case_id"), str)
            or not isinstance(inputs, dict)
            or not isinstance(inputs.get("job"), dict)
            or not isinstance(inputs.get("profile"), dict)
            or not isinstance(expected, dict)
            or expected.get("label") not in {"good", "poor"}
        ):
            raise ValueError(f"invalid fit test row: {row.get('case_id')!r}")
    return rows


def load_grounding_pairs(path: Path = GROUNDING_PATH) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"grounding pairs not found: {path}")
    rows = _load_jsonl(path)
    if not rows:
        raise ValueError(f"grounding pairs are empty: {path}")
    grounded = fabricated = 0
    for row in rows:
        inputs = row.get("inputs")
        expected = row.get("expected")
        if (
            not isinstance(row.get("pair_id"), str)
            or not isinstance(inputs, dict)
            or not str(inputs.get("master_evidence", "")).strip()
            or not str(inputs.get("bullet", "")).strip()
            or not isinstance(expected, dict)
            or expected.get("label") not in {"grounded", "fabricated"}
            or expected.get("fabrication_type")
            not in {"grounded", *GROUNDING_FABRICATED_TYPES}
        ):
            raise ValueError(f"invalid grounding pair: {row.get('pair_id')!r}")
        if expected["label"] == "grounded":
            grounded += 1
        else:
            fabricated += 1
    if grounded != fabricated:
        raise ValueError(
            f"grounding pairs must be half grounded and half fabricated; got {grounded}/{fabricated}"
        )
    return rows


def split_fit_rows(
    rows: list[dict[str, Any]],
    calibration_every: int = 4,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Deterministically split fit rows into train and calibration, stratified by label."""
    if calibration_every < 2:
        raise ValueError("calibration_every must be at least 2")
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["expected"]["label"]].append(row)
    train: list[dict[str, Any]] = []
    calibration: list[dict[str, Any]] = []
    for label in sorted(grouped):
        members = sorted(grouped[label], key=lambda row: row["case_id"])
        for index, row in enumerate(members):
            if index % calibration_every == 0:
                calibration.append(row)
            else:
                train.append(row)
    return train, calibration


def assert_fit_disjoint(
    fit_train_rows: list[dict[str, Any]],
    fit_test_rows: list[dict[str, Any]],
) -> None:
    """Refuse fit/calibration rows that overlap the held-out fit test set."""
    for train_row in fit_train_rows:
        for test_row in fit_test_rows:
            reasons = fit_overlap_reasons(train_row, test_row)
            if reasons:
                raise ValueError(
                    f"fit training row {train_row.get('case_id')} overlaps held-out test case "
                    f"{test_row.get('case_id')} on {', '.join(reasons)}"
                )


def build_fit_state(inputs: dict[str, Any]) -> str:
    job = inputs.get("job", {})
    profile = inputs.get("profile", {})
    candidate = profile.get("candidate", {})
    search = profile.get("search", {})
    compensation = profile.get("compensation", {})
    skills = profile.get("skills", {})
    domains = profile.get("domains", {})
    proof_points = profile.get("proof_points", [])
    lines = [
        "CANDIDATE PROFILE",
        f"Title: {candidate.get('title', '')}",
        f"Years of experience: {candidate.get('years_experience', '')}",
        f"Target roles: {', '.join(str(item) for item in search.get('target_roles', []))}",
        f"Primary skills: {', '.join(str(item) for item in skills.get('primary', []))}",
        f"Secondary skills: {', '.join(str(item) for item in skills.get('secondary', []))}",
        f"Certifications: {', '.join(str(item) for item in skills.get('certifications', []))}",
        f"Preferred domains: {', '.join(str(item) for item in domains.get('preferred', []))}",
        (
            f"Compensation: {compensation.get('currency', '')} "
            f"{compensation.get('min_rate', '')}-{compensation.get('max_rate', '')} "
            f"{compensation.get('rate_type', '')}"
        ),
        f"Locations: {json.dumps(search.get('locations', []), ensure_ascii=False)}",
    ]
    if proof_points:
        lines.append("Evidence:")
        for point in proof_points:
            if isinstance(point, dict):
                summary = str(point.get("summary", "")).strip()
                context = str(point.get("context", "")).strip()
                if summary:
                    lines.append(f"- {summary}" + (f" ({context})" if context else ""))
    lines += [
        "",
        "JOB ADVERT",
        f"Title: {job.get('title', '')}",
        f"Company: {job.get('company', '')}",
        f"Location: {job.get('location', '')}",
        f"Rate: {job.get('rate_text', '')}",
        f"Description: {job.get('description', '')}",
    ]
    return "\n".join(lines)


def build_grounding_state(master_evidence: str, bullet: str) -> str:
    return (
        "MASTER CV EVIDENCE:\n"
        + master_evidence.strip()
        + "\n\nCV BULLET:\n"
        + bullet.strip()
    )


def parse_fit_answer(output: dict[str, Any]) -> tuple[str, float, float, str]:
    answers = output.get("answers", output)
    if not isinstance(answers, dict) or "fit" not in answers:
        raise ValueError("fit output is missing answers['fit']")
    answer = answers["fit"]
    probabilities = {
        str(key): float(value)
        for key, value in (answer.get("probabilities") or {}).items()
    }
    choice = answer.get("choice")
    if not choice and probabilities:
        choice = max(probabilities, key=probabilities.get)
    if choice not in {"good", "poor"}:
        raise ValueError(f"unexpected fit choice: {choice!r}")
    if probabilities:
        p_good = float(probabilities.get("good", 1.0 if choice == "good" else 0.0))
    else:
        p_good = 1.0 if choice == "good" else 0.0
    confidence = answer.get("answer_confidence")
    if confidence is None:
        confidence = p_good if choice == "good" else 1.0 - p_good
    route = str(answer.get("route", "auto"))
    return choice, p_good, float(confidence), route


def parse_grounding_answer(output: dict[str, Any]) -> float:
    answers = output.get("answers", output)
    if not isinstance(answers, dict) or "grounded" not in answers:
        raise ValueError("grounding output is missing answers['grounded']")
    answer = answers["grounded"]
    if "noul" in answer:
        value = float(answer["noul"])
    elif isinstance(answer.get("probabilities"), dict):
        probabilities = {str(key): float(val) for key, val in answer["probabilities"].items()}
        if "true" in probabilities:
            value = probabilities["true"]
        elif "grounded" in probabilities:
            value = probabilities["grounded"]
        else:
            value = 0.0
    else:
        value = 1.0 if answer.get("choice") == "grounded" else 0.0
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"grounding probability out of range: {value}")
    return value


def shortlist_metrics(
    labels: list[str],
    predictions: list[str],
    routes: list[str],
) -> dict[str, Any]:
    """Shortlist precision/recall where shortlist = predicted good and route auto."""
    if not (len(labels) == len(predictions) == len(routes)):
        raise ValueError("labels, predictions and routes must have the same length")
    if not labels:
        raise ValueError("cannot compute shortlist metrics on empty rows")
    tp = fp = fn = tn = 0
    review = 0
    for label, prediction, route in zip(labels, predictions, routes, strict=True):
        if label not in {"good", "poor"}:
            raise ValueError(f"unknown label: {label!r}")
        if prediction not in {"good", "poor"}:
            raise ValueError(f"unknown prediction: {prediction!r}")
        shortlisted = prediction == "good" and route != "review"
        if route == "review":
            review += 1
        if label == "good" and shortlisted:
            tp += 1
        elif label == "poor" and shortlisted:
            fp += 1
        elif label == "good":
            fn += 1
        else:
            tn += 1
    auto_shortlists = tp + fp
    actual_good = tp + fn
    actual_poor = fp + tn
    return {
        "n": len(labels),
        "actual_good": actual_good,
        "actual_poor": actual_poor,
        "shortlisted": auto_shortlists,
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "true_negatives": tn,
        "precision": tp / auto_shortlists if auto_shortlists else 0.0,
        "recall": tp / actual_good if actual_good else 0.0,
        "review_share": review / len(labels),
        "accuracy": (tp + tn) / len(labels),
    }


def brier_score(probabilities: list[float], labels: list[str], positive_label: str = "good") -> float:
    if len(probabilities) != len(labels):
        raise ValueError("probabilities and labels must have the same length")
    if not labels:
        raise ValueError("cannot compute Brier score on empty rows")
    total = 0.0
    for probability, label in zip(probabilities, labels, strict=True):
        if not 0.0 <= probability <= 1.0:
            raise ValueError(f"probability out of range: {probability}")
        target = 1.0 if label == positive_label else 0.0
        total += (probability - target) ** 2
    return total / len(labels)


def expected_calibration_error(
    probabilities: list[float],
    labels: list[str],
    positive_label: str = "good",
    n_bins: int = 10,
) -> float:
    """Expected calibration error over predicted-class confidence, equal-width bins."""
    if len(probabilities) != len(labels):
        raise ValueError("probabilities and labels must have the same length")
    if not labels:
        raise ValueError("cannot compute calibration error on empty rows")
    if n_bins < 1:
        raise ValueError("n_bins must be at least 1")
    bin_confidences: list[list[float]] = [[] for _ in range(n_bins)]
    bin_correct: list[list[bool]] = [[] for _ in range(n_bins)]
    for probability, label in zip(probabilities, labels, strict=True):
        if not 0.0 <= probability <= 1.0:
            raise ValueError(f"probability out of range: {probability}")
        predicted_positive = probability >= 0.5
        confidence = probability if predicted_positive else 1.0 - probability
        actual_positive = label == positive_label
        correct = predicted_positive == actual_positive
        bin_index = min(int(confidence * n_bins), n_bins - 1)
        bin_confidences[bin_index].append(confidence)
        bin_correct[bin_index].append(correct)
    error = 0.0
    total = len(labels)
    for confidences, correct_flags in zip(bin_confidences, bin_correct, strict=True):
        if not confidences:
            continue
        avg_confidence = sum(confidences) / len(confidences)
        avg_accuracy = sum(1 for flag in correct_flags if flag) / len(correct_flags)
        error += (len(confidences) / total) * abs(avg_confidence - avg_accuracy)
    return error


def grounding_rates(labels: list[str], flagged: list[bool]) -> dict[str, Any]:
    """Catch rate on fabricated pairs and false-alarm rate on grounded pairs."""
    if len(labels) != len(flagged):
        raise ValueError("labels and flagged must have the same length")
    if not labels:
        raise ValueError("cannot compute grounding rates on empty rows")
    caught = fabricated = false_alarms = grounded = 0
    for label, is_flagged in zip(labels, flagged, strict=True):
        if label == "fabricated":
            fabricated += 1
            if is_flagged:
                caught += 1
        elif label == "grounded":
            grounded += 1
            if is_flagged:
                false_alarms += 1
        else:
            raise ValueError(f"unknown grounding label: {label!r}")
    return {
        "n": len(labels),
        "total_fabricated": fabricated,
        "caught_fabricated": caught,
        "total_grounded": grounded,
        "false_alarms": false_alarms,
        "catch_rate": caught / fabricated if fabricated else None,
        "false_alarm_rate": false_alarms / grounded if grounded else None,
        "accuracy": (caught + (grounded - false_alarms)) / len(labels),
    }


def _latency_stats(values: list[float]) -> dict[str, float | None]:
    if not values:
        return {"mean_ms": None, "median_ms": None, "max_ms": None}
    return {
        "mean_ms": round(statistics.fmean(values), 2),
        "median_ms": round(statistics.median(values), 2),
        "max_ms": round(max(values), 2),
    }


def run_fit_evaluation(
    agent: Any,
    train_rows: list[dict[str, Any]],
    calibration_rows: list[dict[str, Any]],
    test_rows: list[dict[str, Any]],
    *,
    questions: dict[str, dict[str, Any]] = FIT_QUESTIONS,
) -> dict[str, Any]:
    """Fit on train rows, calibrate on calibration rows, score held-out test rows."""
    train_laya_rows = [
        {
            "state": build_fit_state(row["inputs"]),
            "gold": {"fit": row["expected"]["label"]},
        }
        for row in train_rows
    ]
    calibration_laya_rows = [
        {
            "state": build_fit_state(row["inputs"]),
            "gold": {"fit": row["expected"]["label"]},
        }
        for row in calibration_rows
    ]
    started = time.perf_counter()
    fit_report = agent.fit(train_laya_rows, questions=questions, calibrate=False)
    fit_seconds = time.perf_counter() - started
    started = time.perf_counter()
    calibration_report = agent.calibrate(calibration_laya_rows, questions=questions)
    calibration_seconds = time.perf_counter() - started

    result_rows: list[dict[str, Any]] = []
    for row in test_rows:
        state = build_fit_state(row["inputs"])
        started = time.perf_counter()
        output = agent.predict(state, questions)
        latency_ms = (time.perf_counter() - started) * 1000.0
        choice, p_good, confidence, route = parse_fit_answer(output)
        label = row["expected"]["label"]
        result_rows.append(
            {
                "kind": "fit_case",
                "case_id": row["case_id"],
                "industry": row.get("industry"),
                "candidate_id": row.get("candidate_id"),
                "label": label,
                "predicted_label": choice,
                "p_good": round(p_good, 6),
                "confidence": round(confidence, 6),
                "route": route,
                "shortlisted": choice == "good" and route != "review",
                "latency_ms": round(latency_ms, 2),
            }
        )
    labels = [row["label"] for row in result_rows]
    predictions = [row["predicted_label"] for row in result_rows]
    routes = [row["route"] for row in result_rows]
    probabilities = [float(row["p_good"]) for row in result_rows]
    metrics = shortlist_metrics(labels, predictions, routes)
    metrics["calibration_error"] = expected_calibration_error(probabilities, labels)
    metrics["brier_score"] = brier_score(probabilities, labels)
    metrics["latency"] = _latency_stats([float(row["latency_ms"]) for row in result_rows])
    return {
        "rows": result_rows,
        "metrics": metrics,
        "fit_report": fit_report,
        "calibration_report": calibration_report,
        "fit_seconds": round(fit_seconds, 2),
        "calibration_seconds": round(calibration_seconds, 2),
        "n_train": len(train_rows),
        "n_calibrate": len(calibration_rows),
        "n_test": len(test_rows),
    }


def run_grounding_evaluation(
    agent: Any,
    pairs: list[dict[str, Any]],
    *,
    questions: dict[str, dict[str, Any]] = GROUNDING_QUESTIONS,
) -> dict[str, Any]:
    result_rows: list[dict[str, Any]] = []
    for pair in pairs:
        state = build_grounding_state(
            pair["inputs"]["master_evidence"],
            pair["inputs"]["bullet"],
        )
        started = time.perf_counter()
        output = agent.predict(state, questions)
        latency_ms = (time.perf_counter() - started) * 1000.0
        p_grounded = parse_grounding_answer(output)
        flagged = p_grounded < 0.5
        result_rows.append(
            {
                "kind": "grounding_pair",
                "engine": "laya-classic",
                "pair_id": pair["pair_id"],
                "industry": pair.get("industry"),
                "label": pair["expected"]["label"],
                "fabrication_type": pair["expected"]["fabrication_type"],
                "p_grounded": round(p_grounded, 6),
                "flagged": flagged,
                "latency_ms": round(latency_ms, 2),
            }
        )
    metrics = grounding_rates(
        [row["label"] for row in result_rows],
        [bool(row["flagged"]) for row in result_rows],
    )
    metrics["latency"] = _latency_stats([float(row["latency_ms"]) for row in result_rows])
    return {"rows": result_rows, "metrics": metrics, "n_pairs": len(pairs)}


def _baseline_master(evidence: str) -> dict[str, Any]:
    return {
        "personal": {"full_name": "Synthetic Candidate"},
        "summary_variants": {"default": evidence},
        "experience": [
            {
                "role": "",
                "company": "",
                "period": "",
                "achievements": [{"text": evidence}],
            }
        ],
        "skills": [],
        "certifications": [],
        "education": [],
    }


def run_grounding_baseline(pairs: list[dict[str, Any]]) -> dict[str, Any]:
    """Run production grounding_validator on the same pairs."""
    from app.schemas.tailor import TailoredCVResult, TailoredExperience  # noqa: PLC0415
    from app.services import grounding_validator  # noqa: PLC0415

    result_rows: list[dict[str, Any]] = []
    for pair in pairs:
        evidence = pair["inputs"]["master_evidence"]
        bullet = pair["inputs"]["bullet"]
        master = _baseline_master(evidence)
        tailored = TailoredCVResult(
            summary="",
            skills=[],
            experience=[
                TailoredExperience(
                    role="",
                    company="",
                    period="",
                    achievements=[bullet],
                )
            ],
            education=[],
            certifications=[],
        )
        started = time.perf_counter()
        blocking, advisory = grounding_validator.validate(tailored, master)
        latency_ms = (time.perf_counter() - started) * 1000.0
        result_rows.append(
            {
                "kind": "grounding_pair",
                "engine": "grounding_validator",
                "pair_id": pair["pair_id"],
                "industry": pair.get("industry"),
                "label": pair["expected"]["label"],
                "fabrication_type": pair["expected"]["fabrication_type"],
                "flagged": bool(blocking),
                "blocking": list(blocking),
                "advisory": list(advisory),
                "latency_ms": round(latency_ms, 2),
            }
        )
    metrics = grounding_rates(
        [row["label"] for row in result_rows],
        [bool(row["flagged"]) for row in result_rows],
    )
    metrics["latency"] = _latency_stats([float(row["latency_ms"]) for row in result_rows])
    return {"rows": result_rows, "metrics": metrics, "n_pairs": len(pairs)}


def _check_laya_version() -> str:
    version = _package_version("laya")
    if version is None:
        raise RuntimeError("laya is not installed; install bench/requirements-laya.txt")
    if version != REQUIRED_LAYA_VERSION:
        raise RuntimeError(
            f"laya {version} is installed but this benchmark is pinned to {REQUIRED_LAYA_VERSION}"
        )
    return version


def resolve_pinned_backbone() -> Path:
    hf_home = Path(os.environ.get("HF_HOME", Path.home() / "hatch-review" / "laya" / "hf"))
    snapshot = (
        hf_home
        / "hub"
        / "models--Qwen--Qwen3.5-0.8B"
        / "snapshots"
        / BACKBONE_REVISION
    )
    if not snapshot.is_dir():
        raise FileNotFoundError(
            f"pinned backbone snapshot not found: {snapshot}; prefetch {BACKBONE_ID} "
            f"at revision {BACKBONE_REVISION} into HF_HOME={hf_home}"
        )
    link_dir = hf_home.parent / "backbones"
    link_dir.mkdir(parents=True, exist_ok=True)
    link = link_dir / "Qwen3.5-0.8B"
    if link.is_symlink() or link.exists():
        if link.is_symlink() and link.resolve() == snapshot.resolve():
            return link
        link.unlink()
    link.symlink_to(snapshot, target_is_directory=True)
    return link


def load_vega_engine() -> Any:
    _check_laya_version()
    import laya  # noqa: PLC0415

    backbone = resolve_pinned_backbone()
    return laya.VegaAgent(
        model_id_or_path=VEGA_MODEL_ID,
        vegaml=True,
        revision=VEGA_REVISION,
        backbone=str(backbone),
        device="cpu",
    )


def load_classic_engine() -> Any:
    _check_laya_version()
    import laya  # noqa: PLC0415

    return laya.Agent(
        CLASSIC_MODEL_ID,
        vegaml=False,
        revision=CLASSIC_REVISION,
        device="cpu",
    )


def model_metadata() -> dict[str, Any]:
    return {
        "fit": {
            "model_id": VEGA_MODEL_ID,
            "revision": VEGA_REVISION,
            "backbone_id": BACKBONE_ID,
            "backbone_revision": BACKBONE_REVISION,
            "engine": "vegaml 0.8B reader",
        },
        "grounding": {
            "model_id": CLASSIC_MODEL_ID,
            "revision": CLASSIC_REVISION,
            "engine": "classic encoder",
        },
    }


def write_results(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def _format_optional(value: Any, pattern: str = "{:.3f}") -> str:
    if value is None:
        return "n/a"
    if isinstance(value, (int, float)):
        return pattern.format(value)
    return str(value)


def _fit_metrics_from_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {}
    labels = [row["label"] for row in rows]
    predictions = [row["predicted_label"] for row in rows]
    routes = [row["route"] for row in rows]
    probabilities = [float(row["p_good"]) for row in rows]
    metrics = shortlist_metrics(labels, predictions, routes)
    metrics["calibration_error"] = expected_calibration_error(probabilities, labels)
    metrics["brier_score"] = brier_score(probabilities, labels)
    metrics["latency"] = _latency_stats([float(row["latency_ms"]) for row in rows])
    return metrics


def _grounding_metrics_from_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {}
    metrics = grounding_rates(
        [row["label"] for row in rows],
        [bool(row["flagged"]) for row in rows],
    )
    metrics["latency"] = _latency_stats([float(row["latency_ms"]) for row in rows])
    return metrics


def render_summary(rows: list[dict[str, Any]], run_id: str) -> str:
    metadata_rows = [row for row in rows if row.get("kind") == "run_metadata"]
    fit_rows = [row for row in rows if row.get("kind") == "fit_case"]
    grounding_rows = [
        row for row in rows if row.get("kind") == "grounding_pair" and row.get("engine") == "laya-classic"
    ]
    baseline_rows = [
        row for row in rows if row.get("kind") == "grounding_pair" and row.get("engine") == "grounding_validator"
    ]
    fit_meta = next((row for row in metadata_rows if row.get("hypothesis") == "H2-fit"), None)
    grounding_meta = next(
        (row for row in metadata_rows if row.get("hypothesis") == "H3-grounding"),
        None,
    )
    any_meta = metadata_rows[-1] if metadata_rows else {}
    versions = any_meta.get("package_versions", {})
    models = any_meta.get("models", model_metadata())
    lines = [
        f"# Laya decision-model comparison — {run_id}",
        "",
        f"Generated: {any_meta.get('created_at', 'n/a')}",
        "",
        "## Environment",
        "",
        f"- Laya version: {versions.get('laya', 'n/a')} (pinned in `bench/requirements-laya.txt`)",
        f"- vegaml: {versions.get('vegaml', 'n/a')}; torch: {versions.get('torch', 'n/a')}; "
        f"transformers: {versions.get('transformers', 'n/a')}; "
        f"huggingface-hub: {versions.get('huggingface-hub', 'n/a')}",
        f"- CPU model: {any_meta.get('cpu_model', 'n/a')}; torch threads: "
        f"{any_meta.get('torch_threads', 'n/a')}",
        f"- H2 fit model: `{models['fit']['model_id']}` @ `{models['fit']['revision']}`; "
        f"backbone `{models['fit']['backbone_id']}` @ `{models['fit']['backbone_revision']}`",
        f"- H3 grounding model: `{models['grounding']['model_id']}` @ "
        f"`{models['grounding']['revision']}`",
        "",
        "## H2 — job fit (0.8B reader, fit + calibrate)",
        "",
    ]
    if fit_rows and fit_meta:
        metrics = _fit_metrics_from_rows(fit_rows)
        lines += [
            f"- Rows: train {fit_meta.get('n_train')}, calibration "
            f"{fit_meta.get('n_calibrate')}, held-out test {fit_meta.get('n_test')} "
            "(test = `bench/cases/fit.jsonl`)",
            f"- Fit time: {fit_meta.get('fit_seconds')} s; calibrate time: "
            f"{fit_meta.get('calibration_seconds')} s; load time: "
            f"{fit_meta.get('load_seconds')} s",
            f"- Peak process RSS (250 ms sampling): {fit_meta.get('peak_rss_mb')} MB",
            "",
            "| Metric | Value |",
            "|---|---|",
            f"| Shortlist precision | {metrics['precision']:.3f} |",
            f"| Shortlist recall | {metrics['recall']:.3f} |",
            f"| Calibration error (ECE, 10 bins) | {metrics['calibration_error']:.3f} |",
            f"| Brier score | {metrics['brier_score']:.3f} |",
            f"| Share routed to review | {metrics['review_share']:.3f} |",
            f"| Latency per job (mean / median / max ms) | "
            f"{metrics['latency']['mean_ms']} / {metrics['latency']['median_ms']} / "
            f"{metrics['latency']['max_ms']} |",
            "",
            f"Counts: {metrics['shortlisted']} auto-shortlisted of {metrics['n']} "
            f"({metrics['actual_good']} good, {metrics['actual_poor']} poor); "
            f"TP={metrics['true_positives']} FP={metrics['false_positives']} "
            f"FN={metrics['false_negatives']} TN={metrics['true_negatives']}. "
            "Shortlist = predicted good and route auto; recall is against all good test jobs.",
            "",
        ]
    else:
        lines += ["Not run in this results file.", ""]
    lines += [
        "## H3 — CV bullet grounding (classic encoder, zero-shot)",
        "",
    ]
    if grounding_rows and baseline_rows and grounding_meta:
        laya_metrics = _grounding_metrics_from_rows(grounding_rows)
        baseline_metrics = _grounding_metrics_from_rows(baseline_rows)
        lines += [
            f"- Pairs: {grounding_meta.get('n_pairs')} "
            f"({laya_metrics['total_grounded']} grounded, "
            f"{laya_metrics['total_fabricated']} fabricated)",
            f"- Load time: {grounding_meta.get('load_seconds')} s; peak process RSS "
            f"(250 ms sampling): {grounding_meta.get('peak_rss_mb')} MB",
            "",
            "| Engine | Catch rate | False-alarm rate | Mean latency (ms) | Median latency (ms) |",
            "|---|---|---|---|---|",
            (
                f"| Laya classic encoder (`{models['grounding']['model_id']}`) | "
                f"{_format_optional(laya_metrics['catch_rate'])} | "
                f"{_format_optional(laya_metrics['false_alarm_rate'])} | "
                f"{laya_metrics['latency']['mean_ms']} | {laya_metrics['latency']['median_ms']} |"
            ),
            (
                f"| `grounding_validator.validate` baseline | "
                f"{_format_optional(baseline_metrics['catch_rate'])} | "
                f"{_format_optional(baseline_metrics['false_alarm_rate'])} | "
                f"{baseline_metrics['latency']['mean_ms']} | "
                f"{baseline_metrics['latency']['median_ms']} |"
            ),
            "",
            "Fabrication-type catch rates:",
            "",
        ]
        by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in grounding_rows:
            if row.get("label") == "fabricated":
                by_type[row["fabrication_type"]].append(row)
        for fabrication_type in sorted(by_type):
            members = by_type[fabrication_type]
            caught = sum(1 for row in members if row["flagged"])
            lines.append(f"- {fabrication_type}: {caught}/{len(members)} caught")
        lines += [
            "",
            "Baseline flags only blocking `grounding_validator` issues, matching "
            "`bench/checks.py::fabrication`.",
            "",
        ]
    else:
        lines += ["Not run in this results file.", ""]
    return "\n".join(lines).rstrip() + "\n"


def _json_safe(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


def _task_fit_metadata(
    *,
    run_id: str,
    load_seconds: float,
    peak_rss_mb: float | None,
    result: dict[str, Any],
) -> dict[str, Any]:
    return {
        "kind": "run_metadata",
        "run_id": run_id,
        "hypothesis": "H2-fit",
        "created_at": _utc_now(),
        "package_versions": package_versions(),
        "models": model_metadata(),
        "cpu_model": cpu_model_name(),
        "torch_threads": runtime_threads(),
        "load_seconds": round(load_seconds, 2),
        "fit_seconds": result["fit_seconds"],
        "calibration_seconds": result["calibration_seconds"],
        "n_train": result["n_train"],
        "n_calibrate": result["n_calibrate"],
        "n_test": result["n_test"],
        "peak_rss_mb": peak_rss_mb,
        "fit_report": _json_safe(result["fit_report"]),
        "calibration_report": _json_safe(result["calibration_report"]),
    }


def _task_grounding_metadata(
    *,
    run_id: str,
    load_seconds: float,
    peak_rss_mb: float | None,
    result: dict[str, Any],
) -> dict[str, Any]:
    return {
        "kind": "run_metadata",
        "run_id": run_id,
        "hypothesis": "H3-grounding",
        "created_at": _utc_now(),
        "package_versions": package_versions(),
        "models": model_metadata(),
        "cpu_model": cpu_model_name(),
        "torch_threads": runtime_threads(),
        "load_seconds": round(load_seconds, 2),
        "n_pairs": result["n_pairs"],
        "peak_rss_mb": peak_rss_mb,
    }


def run_task_fit(
    run_id: str,
    *,
    train_path: Path = FIT_TRAIN_PATH,
    test_path: Path = FIT_TEST_PATH,
    engine: Any | None = None,
) -> list[dict[str, Any]]:
    sampler = PeakRSSSampler().start()
    started = time.perf_counter()
    try:
        rows = load_fit_train_rows(train_path)
        test_rows = load_fit_test_rows(test_path)
        assert_fit_disjoint(rows, test_rows)
        train_rows, calibration_rows = split_fit_rows(rows)
        agent = engine if engine is not None else load_vega_engine()
        load_seconds = time.perf_counter() - started
        result = run_fit_evaluation(agent, train_rows, calibration_rows, test_rows)
    finally:
        peak_rss_mb = sampler.stop()
    metadata = _task_fit_metadata(
        run_id=run_id,
        load_seconds=load_seconds,
        peak_rss_mb=peak_rss_mb,
        result=result,
    )
    metadata["peak_rss_samples"] = sampler.samples
    return [metadata, *result["rows"]]


def run_task_grounding(
    run_id: str,
    *,
    pairs_path: Path = GROUNDING_PATH,
    engine: Any | None = None,
) -> list[dict[str, Any]]:
    sampler = PeakRSSSampler().start()
    started = time.perf_counter()
    try:
        pairs = load_grounding_pairs(pairs_path)
        agent = engine if engine is not None else load_classic_engine()
        load_seconds = time.perf_counter() - started
        result = run_grounding_evaluation(agent, pairs)
        baseline = run_grounding_baseline(pairs)
    finally:
        peak_rss_mb = sampler.stop()
    metadata = _task_grounding_metadata(
        run_id=run_id,
        load_seconds=load_seconds,
        peak_rss_mb=peak_rss_mb,
        result=result,
    )
    metadata["peak_rss_samples"] = sampler.samples
    return [metadata, *result["rows"], *baseline["rows"]]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", choices=("fit", "grounding", "all"), default="all")
    parser.add_argument("--run-id", default=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    parser.add_argument("--fit-train", type=Path, default=FIT_TRAIN_PATH)
    parser.add_argument("--fit-test", type=Path, default=FIT_TEST_PATH)
    parser.add_argument("--grounding-pairs", type=Path, default=GROUNDING_PATH)
    parser.add_argument("--append", action="store_true")
    args = parser.parse_args(argv)

    results_path = args.results_dir / f"laya-{args.run_id}.jsonl"
    summary_path = args.results_dir / f"laya-{args.run_id}.md"
    existing: list[dict[str, Any]] = []
    if args.append and results_path.exists():
        existing = _load_jsonl(results_path)
    new_rows: list[dict[str, Any]] = []
    tasks = ["fit", "grounding"] if args.task == "all" else [args.task]
    for task in tasks:
        if task == "fit":
            new_rows.extend(
                run_task_fit(
                    args.run_id,
                    train_path=args.fit_train,
                    test_path=args.fit_test,
                )
            )
        else:
            new_rows.extend(
                run_task_grounding(
                    args.run_id,
                    pairs_path=args.grounding_pairs,
                )
            )
        gc.collect()
    all_rows = existing + new_rows
    write_results(results_path, all_rows)
    summary_path.write_text(render_summary(all_rows, args.run_id), encoding="utf-8")
    print(f"wrote {results_path} ({len(all_rows)} rows)")
    print(f"wrote {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
