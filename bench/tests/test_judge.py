from __future__ import annotations

import json

import pytest

from bench.judge import judge, load_rubric, rubric_sha256

CASE = {
    "case_id": "synthetic-cv-001",
    "job": "cv_tailoring",
    "industry": "cloud",
    "locale": "uk",
    "candidate_id": "synthetic-candidate",
    "inputs": {"job_description": "Synthetic cloud role.", "master_cv": {"summary_variants": {"a": "Synthetic summary."}}},
    "expected": {"keywords": ["AWS"], "expected_facts": {"roles": []}},
    "provenance": {"generator": "synthetic-test"},
}
OUTPUT = {"summary": "Synthetic tailored summary.", "skills": []}


class FakeComplete:
    def __init__(self, responses: list[str], model: str = "glm-5.3") -> None:
        self.responses = list(responses)
        self.model = model
        self.calls: list[tuple[str, str]] = []

    async def __call__(self, system: str, user: str) -> str:
        self.calls.append((system, user))
        if len(self.responses) > 1:
            return self.responses.pop(0)
        return self.responses[0]


@pytest.mark.asyncio
async def test_judge_valid_response_records_metadata_and_prompt() -> None:
    complete = FakeComplete(['{"score": 4, "reason": "Clear and relevant."}'])
    rubric = load_rubric("cv_tailoring")

    result = await judge("cv_tailoring", CASE, OUTPUT, rubric, complete)

    assert result.score == 4
    assert result.reason == "Clear and relevant."
    assert result.judge_model == "glm-5.3"
    assert result.rubric_sha256 == rubric_sha256(rubric)
    assert result.error is None
    assert len(complete.calls) == 1
    system, user = complete.calls[0]
    assert "temperature 0" in system.lower()
    assert "synthetic-cv-001" in user
    assert "Synthetic tailored summary." in user
    assert "relevance" in user
    assert "fabricated" not in user.lower()


@pytest.mark.asyncio
async def test_judge_retries_once_after_malformed_output() -> None:
    complete = FakeComplete(
        ["not json at all", '{"score": 5, "reason": "Strong synthetic output."}']
    )

    result = await judge("cv_tailoring", CASE, OUTPUT, load_rubric("cv_tailoring"), complete)

    assert result.score == 5
    assert result.error is None
    assert len(complete.calls) == 2


@pytest.mark.asyncio
async def test_judge_malformed_twice_returns_malformed_error() -> None:
    complete = FakeComplete(['```json\n{"score": 4, "reason": "fenced"}\n```'])

    result = await judge("cv_tailoring", CASE, OUTPUT, load_rubric("cv_tailoring"), complete)

    assert result.score is None
    assert result.reason == ""
    assert result.error == "malformed"
    assert len(complete.calls) == 2


@pytest.mark.asyncio
async def test_judge_rejects_out_of_range_score() -> None:
    complete = FakeComplete(['{"score": 6, "reason": "Too high."}'])

    result = await judge("cv_tailoring", CASE, OUTPUT, load_rubric("cv_tailoring"), complete)

    assert result.score is None
    assert result.error == "malformed"
    assert len(complete.calls) == 2


@pytest.mark.asyncio
async def test_judge_rejects_extra_keys_and_truncates_overlong_reason() -> None:
    extra = FakeComplete(['{"score": 4, "reason": "ok", "confidence": 0.9}'])
    result = await judge("cv_tailoring", CASE, OUTPUT, load_rubric("cv_tailoring"), extra)
    assert result.score is None
    assert result.error == "malformed"

    long_reason = json.dumps({"score": 5, "reason": "x" * 300})
    overlong = FakeComplete([long_reason])
    result = await judge("cv_tailoring", CASE, OUTPUT, load_rubric("cv_tailoring"), overlong)
    assert result.score == 5
    assert len(result.reason) == 200
    assert result.error is None
    assert len(overlong.calls) == 1


@pytest.mark.asyncio
async def test_judge_rejects_qwen_family_model() -> None:
    complete = FakeComplete(['{"score": 4, "reason": "ok"}'], model="qwen3-32b")

    with pytest.raises(ValueError, match="Qwen"):
        await judge("cv_tailoring", CASE, OUTPUT, load_rubric("cv_tailoring"), complete)


@pytest.mark.asyncio
async def test_judge_requires_model_name() -> None:
    async def no_model(system: str, user: str) -> str:
        return '{"score": 4, "reason": "ok"}'

    with pytest.raises(ValueError, match="judge model"):
        await judge("cv_tailoring", CASE, OUTPUT, load_rubric("cv_tailoring"), no_model)


@pytest.mark.asyncio
async def test_judge_accepts_explicit_model_name() -> None:
    complete = FakeComplete(['{"score": 3, "reason": "Adequate."}'], model="unknown")

    result = await judge(
        "cv_tailoring",
        CASE,
        OUTPUT,
        load_rubric("cv_tailoring"),
        complete,
        judge_model="deepseek-v4-pro",
    )

    assert result.judge_model == "deepseek-v4-pro"
    assert result.score == 3
