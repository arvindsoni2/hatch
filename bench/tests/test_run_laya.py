"""Laya benchmark runner tests (fake engines only, no network or model download)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from bench import run_laya
from bench.gen_cases import INDUSTRY_PROFILES, _fit_job_input, _fit_profile, load_candidate


def _fit_row(
    case_id: str,
    *,
    industry: str,
    candidate_id: str,
    label: str,
    marker: str,
) -> dict:
    profile = next(item for item in INDUSTRY_PROFILES if item["industry"] == industry)
    candidate = load_candidate(candidate_id)
    fields = {
        "title": profile["roles"][0] if label == "good" else profile["mismatch_role"],
        "company": f"Invented {industry} {marker} Ltd",
        "location": profile["city"],
        "rate_text": profile["rate"],
        "description": (
            f"Synthetic advert {marker} for {profile['roles'][0]}. "
            + "Synthetic details repeated for length. " * 6
        ),
    }
    slot = {"case_id": case_id, "locale": profile["locale"]}
    return {
        "case_id": case_id,
        "job": "fit",
        "industry": industry,
        "locale": profile["locale"],
        "candidate_id": candidate_id,
        "inputs": {
            "job": _fit_job_input(slot, fields),
            "profile": _fit_profile(candidate, profile["locale"]),
        },
        "expected": {"label": label, "reason": "synthetic test fixture"},
        "provenance": {
            "teacher_model": "kimi-k3.1-pro",
            "teacher_prompt": "bench/prompts/teacher_fit_train.md",
            "teacher_prompt_sha256": "a" * 64,
            "generated_at": "2026-12-30T00:00:00Z",
        },
    }


def _grounding_pair(
    pair_id: str,
    *,
    label: str,
    fabrication_type: str,
    evidence: str,
    bullet: str,
) -> dict:
    return {
        "pair_id": pair_id,
        "industry": "technology",
        "locale": "uk",
        "inputs": {"master_evidence": evidence, "bullet": bullet},
        "expected": {"label": label, "fabrication_type": fabrication_type},
        "provenance": {
            "teacher_model": "kimi-k3.1-pro",
            "teacher_prompt": "bench/prompts/teacher_grounding.md",
            "teacher_prompt_sha256": "b" * 64,
            "generated_at": "2026-12-30T00:00:00Z",
        },
    }


class FakeFitEngine:
    def __init__(self, answers: dict[str, tuple[str, float, float, str]]) -> None:
        self.answers = answers
        self.fit_rows: list[dict] = []
        self.cal_rows: list[dict] = []
        self.predict_states: list[str] = []
        self.fit_calibrate_flags: list[bool] = []

    def fit(self, rows, *, questions=None, calibrate=True):
        self.fit_rows = list(rows)
        self.fit_calibrate_flags.append(calibrate)
        return {"served": ["fit"], "n_rows": len(rows)}

    def calibrate(self, rows, *, questions=None):
        self.cal_rows = list(rows)
        return {"questions": {"fit": {"temperature": 1.0, "ece_after": 0.1}}, "band": {"fit": 0.9}}

    def predict(self, state, questions=None):
        self.predict_states.append(state)
        for marker, (choice, p_good, confidence, route) in self.answers.items():
            if marker in state:
                return {
                    "answers": {
                        "fit": {
                            "choice": choice,
                            "probabilities": {"good": p_good, "poor": 1.0 - p_good},
                            "answer_confidence": confidence,
                            "route": route,
                        }
                    }
                }
        raise AssertionError("no fake answer matched state")


class FakeGroundingEngine:
    def __init__(self, answers: dict[str, float]) -> None:
        self.answers = answers
        self.predict_states: list[str] = []

    def predict(self, state, questions=None):
        self.predict_states.append(state)
        for marker, p_grounded in self.answers.items():
            if marker in state:
                return {"answers": {"grounded": {"noul": p_grounded, "confidence": 0.5}}}
        raise AssertionError("no fake answer matched state")


def test_shortlist_metrics_known_numbers() -> None:
    metrics = run_laya.shortlist_metrics(
        ["good", "good", "good", "poor", "poor", "poor"],
        ["good", "good", "poor", "good", "poor", "poor"],
        ["auto", "review", "auto", "auto", "auto", "review"],
    )
    assert metrics["true_positives"] == 1
    assert metrics["false_positives"] == 1
    assert metrics["false_negatives"] == 2
    assert metrics["true_negatives"] == 2
    assert metrics["precision"] == pytest.approx(0.5)
    assert metrics["recall"] == pytest.approx(1 / 3)
    assert metrics["review_share"] == pytest.approx(2 / 6)
    assert metrics["accuracy"] == pytest.approx(3 / 6)
    with pytest.raises(ValueError):
        run_laya.shortlist_metrics([], [], [])
    with pytest.raises(ValueError):
        run_laya.shortlist_metrics(["good"], ["good", "poor"], ["auto"])


def test_calibration_error_and_brier_known_numbers() -> None:
    probabilities = [0.9, 0.8, 0.7, 0.2]
    labels = ["good", "good", "poor", "poor"]
    assert run_laya.expected_calibration_error(probabilities, labels, n_bins=2) == pytest.approx(0.05)
    assert run_laya.brier_score(probabilities, labels) == pytest.approx(0.145)
    assert run_laya.expected_calibration_error([1.0, 0.0], ["good", "poor"]) == 0.0
    assert run_laya.brier_score([1.0, 0.0], ["good", "poor"]) == 0.0
    assert run_laya.expected_calibration_error([0.9, 0.1], ["poor", "good"]) == pytest.approx(0.9)
    assert run_laya.brier_score([0.9, 0.1], ["poor", "good"]) == pytest.approx(0.81)
    with pytest.raises(ValueError):
        run_laya.expected_calibration_error([], [])


def test_grounding_rates_known_numbers() -> None:
    labels = ["fabricated"] * 5 + ["grounded"] * 5
    flagged = [True, True, True, True, False, False, True, False, False, False]
    rates = run_laya.grounding_rates(labels, flagged)
    assert rates["caught_fabricated"] == 4
    assert rates["total_fabricated"] == 5
    assert rates["false_alarms"] == 1
    assert rates["total_grounded"] == 5
    assert rates["catch_rate"] == pytest.approx(0.8)
    assert rates["false_alarm_rate"] == pytest.approx(0.2)
    assert rates["accuracy"] == pytest.approx(0.8)


def test_split_fit_rows_stratified_and_disjoint() -> None:
    rows = []
    for index in range(16):
        label = "good" if index % 2 == 0 else "poor"
        rows.append(
            {
                "case_id": f"laya-fit-{index + 1:03d}",
                "expected": {"label": label},
            }
        )
    train, calibration = run_laya.split_fit_rows(rows, calibration_every=4)
    assert len(calibration) == 4
    assert len(train) == 12
    assert {row["expected"]["label"] for row in calibration} == {"good", "poor"}
    assert {row["case_id"] for row in train} & {row["case_id"] for row in calibration} == set()
    assert {row["case_id"] for row in train} | {row["case_id"] for row in calibration} == {
        row["case_id"] for row in rows
    }
    assert run_laya.split_fit_rows(rows, calibration_every=4) == (train, calibration)


def test_assert_fit_disjoint_rejects_overlap() -> None:
    train_row = _fit_row(
        "laya-fit-001",
        industry="technology",
        candidate_id="cand-technology",
        label="good",
        marker="T1",
    )
    test_row = _fit_row(
        "fit-01",
        industry="technology",
        candidate_id="cand-technology",
        label="good",
        marker="T2",
    )
    run_laya.assert_fit_disjoint([train_row], [test_row])
    overlapped = json.loads(json.dumps(test_row))
    overlapped["inputs"]["job"]["description"] = train_row["inputs"]["job"]["description"]
    with pytest.raises(ValueError, match="overlaps held-out test case"):
        run_laya.assert_fit_disjoint([train_row], [overlapped])


def test_run_fit_evaluation_with_fake_engine_keeps_test_out_of_training() -> None:
    train_rows = [
        _fit_row(
            f"laya-fit-{index:03d}",
            industry="technology",
            candidate_id="cand-technology",
            label="good" if index % 2 == 0 else "poor",
            marker=f"TRAIN{index}",
        )
        for index in range(1, 5)
    ]
    cal_rows = [
        _fit_row(
            f"laya-fit-{index:03d}",
            industry="technology",
            candidate_id="cand-technology",
            label="good" if index % 2 == 0 else "poor",
            marker=f"CAL{index}",
        )
        for index in range(5, 7)
    ]
    test_specs = [
        ("fit-01", "good", "good", 0.9, 0.9, "auto"),
        ("fit-02", "good", "good", 0.8, 0.8, "review"),
        ("fit-03", "good", "poor", 0.4, 0.6, "auto"),
        ("fit-04", "poor", "good", 0.7, 0.7, "auto"),
        ("fit-05", "poor", "poor", 0.2, 0.8, "auto"),
        ("fit-06", "poor", "poor", 0.1, 0.9, "review"),
    ]
    test_rows = []
    answers = {}
    for case_id, label, choice, p_good, confidence, route in test_specs:
        marker = f"TEST{case_id}"
        test_rows.append(
            _fit_row(
                case_id,
                industry="technology",
                candidate_id="cand-technology",
                label=label,
                marker=marker,
            )
        )
        answers[marker] = (choice, p_good, confidence, route)
    agent = FakeFitEngine(answers)
    result = run_laya.run_fit_evaluation(agent, train_rows, cal_rows, test_rows)
    assert agent.fit_calibrate_flags == [False]
    assert len(agent.fit_rows) == 4
    assert len(agent.cal_rows) == 2
    assert all("TRAIN" in row["state"] for row in agent.fit_rows)
    assert all("CAL" in row["state"] for row in agent.cal_rows)
    assert all("TEST" not in row["state"] for row in agent.fit_rows + agent.cal_rows)
    assert len(agent.predict_states) == 6
    metrics = result["metrics"]
    assert metrics["precision"] == pytest.approx(0.5)
    assert metrics["recall"] == pytest.approx(1 / 3)
    assert metrics["review_share"] == pytest.approx(1 / 3)
    assert metrics["calibration_error"] == pytest.approx(19 / 60)
    assert result["n_train"] == 4
    assert result["n_calibrate"] == 2
    assert result["n_test"] == 6
    assert len(result["rows"]) == 6
    assert result["fit_seconds"] >= 0
    assert result["calibration_seconds"] >= 0


def test_run_grounding_evaluation_and_baseline() -> None:
    pairs = [
        _grounding_pair(
            "grounding-01",
            label="grounded",
            fabrication_type="grounded",
            evidence="At Example Works Ltd, cut latency by 20%.",
            bullet="Cut latency by 20% at Example Works Ltd.",
        ),
        _grounding_pair(
            "grounding-02",
            label="fabricated",
            fabrication_type="invented_number",
            evidence="At Example Works Ltd, cut latency by 20%.",
            bullet="Cut latency by 45% at Example Works Ltd.",
        ),
        _grounding_pair(
            "grounding-03",
            label="grounded",
            fabrication_type="grounded",
            evidence="At Example Works Ltd, led a team of 4 engineers.",
            bullet="Led a team of 4 engineers at Example Works Ltd.",
        ),
        _grounding_pair(
            "grounding-04",
            label="fabricated",
            fabrication_type="invented_employer",
            evidence="At Example Works Ltd, led a team of 4 engineers.",
            bullet="Led a team of 4 engineers at Northgate Advisory Ltd.",
        ),
    ]
    agent = FakeGroundingEngine(
        {
            "Cut latency by 20% at": 0.9,
            "Cut latency by 45%": 0.1,
            "4 engineers at Example": 0.85,
            "Northgate Advisory": 0.2,
        }
    )
    result = run_laya.run_grounding_evaluation(agent, pairs)
    assert [row["flagged"] for row in result["rows"]] == [False, True, False, True]
    assert result["metrics"]["catch_rate"] == pytest.approx(1.0)
    assert result["metrics"]["false_alarm_rate"] == pytest.approx(0.0)

    baseline = run_laya.run_grounding_baseline(pairs)
    flagged_by_id = {row["pair_id"]: row["flagged"] for row in baseline["rows"]}
    assert flagged_by_id["grounding-02"] is True
    assert flagged_by_id["grounding-01"] is False
    assert baseline["metrics"]["catch_rate"] == pytest.approx(0.5)
    assert baseline["metrics"]["false_alarm_rate"] == pytest.approx(0.0)


def test_run_task_fit_writes_rows_summary_and_peak_rss(tmp_path: Path) -> None:
    train_rows = []
    for index in range(1, 9):
        train_rows.append(
            _fit_row(
                f"laya-fit-{index:03d}",
                industry="technology",
                candidate_id="cand-technology",
                label="good" if index % 2 == 1 else "poor",
                marker=f"FITROW{index}",
            )
        )
    test_rows = [
        _fit_row(
            "fit-01",
            industry="technology",
            candidate_id="cand-technology",
            label="good",
            marker="TESTGOOD",
        ),
        _fit_row(
            "fit-02",
            industry="technology",
            candidate_id="cand-technology",
            label="poor",
            marker="TESTPOOR",
        ),
    ]
    train_path = tmp_path / "laya_fit_train.jsonl"
    test_path = tmp_path / "fit.jsonl"
    train_path.write_text(
        "".join(json.dumps(row) + "\n" for row in train_rows),
        encoding="utf-8",
    )
    test_path.write_text(
        "".join(json.dumps(row) + "\n" for row in test_rows),
        encoding="utf-8",
    )
    agent = FakeFitEngine(
        {
            "TESTGOOD": ("good", 0.9, 0.9, "auto"),
            "TESTPOOR": ("poor", 0.1, 0.9, "auto"),
        }
    )
    rows = run_laya.run_task_fit(
        "test-run",
        train_path=train_path,
        test_path=test_path,
        engine=agent,
    )
    assert rows[0]["kind"] == "run_metadata"
    assert rows[0]["hypothesis"] == "H2-fit"
    assert rows[0]["n_train"] == 6
    assert rows[0]["n_calibrate"] == 2
    assert rows[0]["n_test"] == 2
    assert rows[0]["peak_rss_mb"] is not None
    assert rows[0]["peak_rss_samples"] >= 1
    assert rows[0]["models"]["fit"]["model_id"] == "nandakishorm/vega-U"
    assert rows[0]["models"]["fit"]["revision"] == run_laya.VEGA_REVISION
    assert rows[0]["cpu_model"]
    results_path = tmp_path / "laya-test-run.jsonl"
    run_laya.write_results(results_path, rows)
    loaded = [json.loads(line) for line in results_path.read_text(encoding="utf-8").splitlines()]
    summary = run_laya.render_summary(loaded, "test-run")
    assert "Shortlist precision" in summary
    assert "0.900" in summary or "1.000" in summary
    assert run_laya.VEGA_MODEL_ID in summary
    assert run_laya.VEGA_REVISION in summary
    assert run_laya.CLASSIC_MODEL_ID in summary
    assert run_laya.CLASSIC_REVISION in summary
    assert "Laya version" in summary


def test_peak_rss_sampler_samples_process() -> None:
    with run_laya.PeakRSSSampler(interval_seconds=0.05) as sampler:
        pass
    assert sampler.peak_mb is not None and sampler.peak_mb > 0
    assert sampler.samples >= 1
