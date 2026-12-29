"""Synthetic case generator tests (fake teacher only, no network)."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from bench import gen_cases
from bench.case_schema import JOBS, load_cases


def _fake_output(slot: dict) -> str:
    job = slot["job"]
    if job in {"triage", "fit"}:
        data = {
            "title": slot["role_title"],
            "company": "Invented Test Company",
            "location": "London, UK" if slot["locale"] == "uk" else "Austin, USA",
            "rate_text": "£600/day" if slot["locale"] == "uk" else "$120,000/year",
            "description": "Synthetic job advert description for generator tests.",
        }
    elif job in {"jd_analysis", "ats_keywords", "cv_tailoring", "cover_letter"}:
        data = {
            "job_description": (
                f"Synthetic advert for {slot['role_title']}. "
                + " ".join(slot["required_keywords"])
                + "."
            )
        }
    elif job == "question_generation":
        data = {
            "jd_text": (
                "Synthetic role description. " + " ".join(slot["required_topics"]) + "."
            )
        }
    elif job == "answer_evaluation":
        data = {
            "question": "Describe a difficult problem you solved at work.",
            "answers": {
                "strong": "Situation: a service failed. Task: restore it. Action: I led the fix. Result: 40% faster recovery.",
                "medium": "I worked with my team to fix a service problem and improved the process.",
                "weak": "I cannot think of an example, but I would ask my manager what to do.",
            },
        }
    else:
        raise AssertionError(job)
    return json.dumps(data)


def _slot_from_prompt(prompt: str) -> dict:
    marker = "SLOT SPECIFICATION:\n"
    return json.loads(prompt.split(marker, 1)[1])


class FakeTeacher:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> str:
        slot = _slot_from_prompt(messages[0]["content"])
        self.calls.append(slot)
        return _fake_output(slot)


async def _generate_all(tmp_path: Path, client: FakeTeacher) -> None:
    for job in JOBS:
        stats = await gen_cases.generate_job(
            job,
            client=client,
            model="kimi-k3.1-pro",
            cases_dir=tmp_path,
            retry_delay=0,
            concurrency=4,
        )
        assert stats.errors == []
        assert stats.generated == 20


def test_all_jobs_generate_valid_cases_and_span_industries(tmp_path: Path) -> None:
    client = FakeTeacher()
    import asyncio

    asyncio.run(_generate_all(tmp_path, client))
    assert len(client.calls) == 20 * len(JOBS)
    for job in JOBS:
        cases = load_cases(tmp_path / f"{job}.jsonl")
        assert len(cases) == 20
        assert len({case.industry for case in cases}) >= 6
        assert {case.case_id for case in cases} == {f"{job}-{i:02d}" for i in range(1, 21)}
        if job == "triage":
            labels = [case.expected["label"] for case in cases]
            assert labels.count("relevant") == 10
            assert labels.count("not_relevant") == 10
        if job == "fit":
            labels = [case.expected["label"] for case in cases]
            assert labels.count("good") == 10
            assert labels.count("poor") == 10
        if job in {"cv_tailoring", "cover_letter"}:
            case = cases[0]
            candidate = gen_cases.load_candidate(case.candidate_id)
            if job == "cv_tailoring":
                prompt_roles = [
                    item["role"] for item in case.inputs["master_cv"]["experience"]
                ]
            else:
                prompt_roles = [
                    item["role"] for item in case.inputs["tailored_cv"]["experience"]
                ]
            assert [
                item["role"] for item in case.expected["expected_facts"]["roles"]
            ] == prompt_roles
            assert case.expected["expected_facts"]["certifications"] == (
                candidate["certifications"]
            )


def test_cache_skips_same_prompt_and_force_regenerates(tmp_path: Path) -> None:
    import asyncio

    client = FakeTeacher()
    first = asyncio.run(
        gen_cases.generate_job(
            "triage",
            client=client,
            model="kimi-k3.1-pro",
            cases_dir=tmp_path,
            retry_delay=0,
        )
    )
    assert (first.generated, first.skipped) == (20, 0)
    assert len(client.calls) == 20
    path = tmp_path / "triage.jsonl"
    before = path.read_text(encoding="utf-8")

    second = asyncio.run(
        gen_cases.generate_job(
            "triage",
            client=client,
            model="kimi-k3.1-pro",
            cases_dir=tmp_path,
            retry_delay=0,
        )
    )
    assert (second.generated, second.skipped) == (0, 20)
    assert second.attempts == 0
    assert len(client.calls) == 20
    assert path.read_text(encoding="utf-8") == before

    forced = asyncio.run(
        gen_cases.generate_job(
            "triage",
            client=client,
            model="kimi-k3.1-pro",
            cases_dir=tmp_path,
            force=True,
            retry_delay=0,
        )
    )
    assert (forced.generated, forced.skipped) == (20, 0)
    assert len(client.calls) == 40


def test_changed_prompt_hash_invalidates_cache(tmp_path: Path) -> None:
    import asyncio

    client = FakeTeacher()
    asyncio.run(
        gen_cases.generate_job(
            "jd_analysis",
            client=client,
            model="kimi-k3.1-pro",
            cases_dir=tmp_path,
            retry_delay=0,
        )
    )
    assert len(client.calls) == 20
    prompts = tmp_path / "prompts"
    prompts.mkdir()
    (prompts / "teacher_jd_analysis.md").write_text(
        "Changed teacher prompt.\n", encoding="utf-8"
    )
    stats = asyncio.run(
        gen_cases.generate_job(
            "jd_analysis",
            client=client,
            model="kimi-k3.1-pro",
            cases_dir=tmp_path,
            prompts_dir=prompts,
            retry_delay=0,
        )
    )
    assert (stats.generated, stats.skipped) == (20, 0)


def test_verbatim_keyword_and_topic_checks() -> None:
    jd_slot = gen_cases.build_slots("jd_analysis")[0]
    good = {"job_description": "Advert with " + " ".join(jd_slot["required_keywords"])}
    case = gen_cases.build_case(
        jd_slot,
        good,
        teacher_model="kimi-k3.1-pro",
        teacher_prompt="bench/prompts/teacher_jd_analysis.md",
        teacher_prompt_sha256="a" * 64,
        generated_at="2026-12-29T12:00:00Z",
    )
    assert case.expected["keywords"] == jd_slot["required_keywords"]

    missing = dict(good)
    missing["job_description"] = "Advert with only one keyword " + jd_slot["required_keywords"][0]
    with pytest.raises(ValueError, match="verbatim"):
        gen_cases.build_case(
            jd_slot,
            missing,
            teacher_model="kimi-k3.1-pro",
            teacher_prompt="bench/prompts/teacher_jd_analysis.md",
            teacher_prompt_sha256="a" * 64,
            generated_at="2026-12-29T12:00:00Z",
        )

    q_slot = gen_cases.build_slots("question_generation")[0]
    q_good = {"jd_text": "Description covering " + " ".join(q_slot["required_topics"])}
    gen_cases.build_case(
        q_slot,
        q_good,
        teacher_model="kimi-k3.1-pro",
        teacher_prompt="bench/prompts/teacher_question_generation.md",
        teacher_prompt_sha256="a" * 64,
        generated_at="2026-12-29T12:00:00Z",
    )
    with pytest.raises(ValueError, match="verbatim"):
        gen_cases.build_case(
            q_slot,
            {"jd_text": "Description with no topics."},
            teacher_model="kimi-k3.1-pro",
            teacher_prompt="bench/prompts/teacher_question_generation.md",
            teacher_prompt_sha256="a" * 64,
            generated_at="2026-12-29T12:00:00Z",
        )


def test_label_balance_check_rejects_unbalanced_cases(tmp_path: Path) -> None:
    import asyncio

    client = FakeTeacher()

    def make(directory: Path, job: str) -> list:
        async def run() -> None:
            stats = await gen_cases.generate_job(
                job,
                client=client,
                model="kimi-k3.1-pro",
                cases_dir=directory,
                retry_delay=0,
            )
            assert stats.errors == []

        asyncio.run(run())
        return load_cases(directory / f"{job}.jsonl")

    for job, old, new in (
        ("triage", "not_relevant", "relevant"),
        ("fit", "poor", "good"),
    ):
        cases = make(tmp_path, job)
        gen_cases._check_job_invariants(job, cases)
        mutated = copy.deepcopy(cases[1])
        mutated.expected["label"] = new
        unbalanced = [mutated if item.case_id == mutated.case_id else item for item in cases]
        with pytest.raises(ValueError, match="balanced 10/10"):
            gen_cases._check_job_invariants(job, unbalanced)
        assert old in {case.expected["label"] for case in cases}


def test_answer_evaluation_requires_three_distinct_answers() -> None:
    slot = gen_cases.build_slots("answer_evaluation")[0]
    answers = {
        "question": "What is a hard problem you solved?",
        "answers": {
            "strong": "Strong answer with a result of 40% improvement.",
            "medium": "Medium answer with some detail.",
            "weak": "Weak answer with no example.",
        },
    }
    gen_cases.build_case(
        slot,
        answers,
        teacher_model="kimi-k3.1-pro",
        teacher_prompt="bench/prompts/teacher_answer_evaluation.md",
        teacher_prompt_sha256="a" * 64,
        generated_at="2026-12-29T12:00:00Z",
    )
    duplicate = copy.deepcopy(answers)
    duplicate["answers"]["weak"] = duplicate["answers"]["strong"]
    with pytest.raises(ValueError, match="distinct"):
        gen_cases.build_case(
            slot,
            duplicate,
            teacher_model="kimi-k3.1-pro",
            teacher_prompt="bench/prompts/teacher_answer_evaluation.md",
            teacher_prompt_sha256="a" * 64,
            generated_at="2026-12-29T12:00:00Z",
        )


def test_failed_case_is_retried_at_most_three_times_and_reported(tmp_path: Path) -> None:
    import asyncio

    class FlakyTeacher(FakeTeacher):
        def __init__(self, fail_case: str, fail_times: int) -> None:
            super().__init__()
            self.fail_case = fail_case
            self.fail_times = fail_times
            self.failures = 0

        async def chat_completion(
            self,
            messages: list[dict[str, str]],
            *,
            max_tokens: int | None = None,
            temperature: float | None = None,
        ) -> str:
            slot = _slot_from_prompt(messages[0]["content"])
            if slot["case_id"] == self.fail_case and self.failures < self.fail_times:
                self.failures += 1
                self.calls.append(slot)
                raise RuntimeError("transient teacher failure")
            return await super().chat_completion(messages, max_tokens=max_tokens, temperature=temperature)

    recovering = FlakyTeacher("triage-01", 1)
    stats = asyncio.run(
        gen_cases.generate_job(
            "triage",
            client=recovering,
            model="kimi-k3.1-pro",
            cases_dir=tmp_path / "recover",
            retry_delay=0,
        )
    )
    assert stats.errors == []
    assert stats.generated == 20
    assert stats.retried_cases == 1
    assert stats.attempts == 21
    assert sum(1 for call in recovering.calls if call["case_id"] == "triage-01") == 2

    always_fail = FlakyTeacher("triage-02", 99)
    stats = asyncio.run(
        gen_cases.generate_job(
            "triage",
            client=always_fail,
            model="kimi-k3.1-pro",
            cases_dir=tmp_path / "fail",
            retry_delay=0,
        )
    )
    assert stats.generated == 19
    assert len(stats.errors) == 1
    assert "triage-02" in stats.errors[0]
    assert sum(1 for call in always_fail.calls if call["case_id"] == "triage-02") == 3


def test_dry_run_prints_prompts_without_network(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail_construct(*args, **kwargs):
        raise AssertionError("network client must not be constructed in dry-run")

    monkeypatch.setattr(gen_cases, "OpenAICompatibleClient", fail_construct)
    code = gen_cases.main(
        ["--dry-run", "--model", "kimi-k3.1-pro", "--jobs", "jd_analysis"]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "Synthetic job-description generator: JD analysis" in out
    assert "SLOT SPECIFICATION:" in out
    assert "jd_analysis-01" in out
    assert "jd_analysis-20" in out


def test_candidate_files_cover_all_industries() -> None:
    ids = {
        slot["candidate_id"]
        for job in ("triage", "fit", "cv_tailoring", "cover_letter")
        for slot in gen_cases.build_slots(job)
    }
    assert len(ids) >= 10
    for candidate_id in ids:
        assert (gen_cases.CANDIDATES_DIR / f"{candidate_id}.json").exists()
    profiles = gen_cases.derive_expected_facts(
        gen_cases.load_candidate("cand-technology")
    )
    assert profiles.roles[0].achievement_count == 3
    assert "Kubernetes" in profiles.approved_vocabulary
