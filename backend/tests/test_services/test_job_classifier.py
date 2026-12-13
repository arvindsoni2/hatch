"""Tests for JobClassifier — batch classification and LLM response formats."""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.job_classifier import JobClassifier


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_job(
    title: str = "Cloud Architect",
    description: str = "Contract AWS role, outside IR35, hybrid in London",
) -> MagicMock:
    job = MagicMock()
    job.id = str(uuid.uuid4())
    job.title = title
    job.description = description
    job.rate_text = "£700/day"
    job.location = "London"
    job.match_score = None
    job.is_active = True
    return job


SAMPLE_CLASSIFICATION = {
    "employment_type": "contract",
    "ir35_status": "outside",
    "working_pattern": "hybrid",
    "seniority": "senior",
    "match_score": 82,
    "match_reasons": ["AWS expertise matches", "Outside IR35"],
    "red_flags": [],
}


def make_mock_model(response_text: str) -> MagicMock:
    model = MagicMock()
    msg = MagicMock()
    msg.content = response_text
    model.ainvoke = AsyncMock(return_value=msg)
    return model


# ---------------------------------------------------------------------------
# classify_batch — response format variants
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_classify_batch_handles_dict_response():
    """LLM returns {"jobs": [...]} — standard dict format is parsed correctly."""
    job = make_job()
    response = json.dumps({"jobs": [{**SAMPLE_CLASSIFICATION, "id": job.id}]})

    with patch("app.services.job_classifier.get_triage_model", return_value=make_mock_model(response)):
        classifier = JobClassifier()
        results = await classifier.classify_batch([job])

    assert len(results) == 1
    assert results[0]["id"] == job.id
    assert results[0]["employment_type"] == "contract"


@pytest.mark.asyncio
async def test_classify_batch_handles_bare_list_response():
    """LLM returns a bare list [...] instead of {"jobs": [...]} — must not raise AttributeError.

    This is the exact format phi3:mini returns; the isinstance guard added in
    commit 01e5999 protects against the silent crash this caused in production.
    """
    job = make_job()
    response = json.dumps([{**SAMPLE_CLASSIFICATION, "id": job.id}])

    with patch("app.services.job_classifier.get_triage_model", return_value=make_mock_model(response)):
        classifier = JobClassifier()
        results = await classifier.classify_batch([job])

    assert len(results) == 1
    assert results[0]["id"] == job.id
    assert results[0]["ir35_status"] == "outside"


@pytest.mark.asyncio
async def test_classify_batch_handles_markdown_fenced_json():
    """LLM wraps JSON in a ```json … ``` fence — stripped correctly."""
    job = make_job()
    inner = json.dumps([{**SAMPLE_CLASSIFICATION, "id": job.id}])
    response = f"```json\n{inner}\n```"

    with patch("app.services.job_classifier.get_triage_model", return_value=make_mock_model(response)):
        classifier = JobClassifier()
        results = await classifier.classify_batch([job])

    assert len(results) == 1


@pytest.mark.asyncio
async def test_classify_batch_returns_empty_list_on_invalid_json():
    """Malformed JSON from LLM logs an error and returns [] without crashing."""
    job = make_job()

    with patch("app.services.job_classifier.get_triage_model", return_value=make_mock_model("not valid json")):
        classifier = JobClassifier()
        results = await classifier.classify_batch([job])

    assert results == []


@pytest.mark.asyncio
async def test_classify_batch_returns_empty_list_for_empty_input():
    """Empty jobs list short-circuits immediately without calling the LLM."""
    with patch("app.services.job_classifier.get_triage_model") as mock_factory:
        classifier = JobClassifier()
        results = await classifier.classify_batch([])

    assert results == []
    mock_factory.assert_not_called()


@pytest.mark.asyncio
async def test_classify_batch_handles_llm_exception():
    """LLM raising an exception returns [] without propagating the error."""
    job = make_job()
    broken_model = MagicMock()
    broken_model.ainvoke = AsyncMock(side_effect=RuntimeError("Ollama died"))

    with patch("app.services.job_classifier.get_triage_model", return_value=broken_model):
        classifier = JobClassifier()
        results = await classifier.classify_batch([job])

    assert results == []


@pytest.mark.asyncio
async def test_classify_batch_drops_unknown_ids_and_normalizes_assumptions():
    job = make_job(description="Contract role with flexible arrangements")
    response = json.dumps(
        {
            "jobs": [
                {
                    **SAMPLE_CLASSIFICATION,
                    "id": "not-in-the-input-batch",
                },
                {
                    **SAMPLE_CLASSIFICATION,
                    "id": job.id,
                    "ir35_status": "outside",
                    "working_pattern": "remote",
                    "match_score": 140,
                },
            ]
        }
    )

    with patch(
        "app.services.job_classifier.get_triage_model",
        return_value=make_mock_model(response),
    ):
        results = await JobClassifier().classify_batch([job])

    assert results == [
        {
            **SAMPLE_CLASSIFICATION,
            "id": job.id,
            "ir35_status": "unknown",
            "working_pattern": "unknown",
            "match_score": 100,
        }
    ]


@pytest.mark.asyncio
async def test_classification_prompt_uses_runtime_profile_not_hardcoded_person():
    job = make_job()
    response = json.dumps(
        {"jobs": [{**SAMPLE_CLASSIFICATION, "id": job.id}]}
    )
    model = make_mock_model(response)
    profile = MagicMock()
    profile.candidate.title = "Platform Reliability Engineer"
    profile.candidate.years_experience = 9
    profile.search.target_roles = ["Site Reliability Engineer"]
    profile.skills.primary = ["Kubernetes", "SRE"]
    profile.skills.secondary = ["Python"]
    profile.compensation.currency = "GBP"
    profile.compensation.min_rate = 450
    profile.compensation.max_rate = 650
    profile.compensation.rate_type = "daily"
    profile.search.locations = []

    with (
        patch(
            "app.services.job_classifier.get_triage_model",
            return_value=model,
        ),
        patch(
            "app.services.job_classifier.load_profile",
            return_value=profile,
        ),
    ):
        await JobClassifier().classify_batch([job])

    prompt = "\n".join(
        message.content
        for message in model.ainvoke.await_args.args[0]
    )
    assert "Platform Reliability Engineer" in prompt
    assert "Site Reliability Engineer" in prompt
    assert "Arvind Soni" not in prompt
    assert '"prompt_id": "job_classification"' in prompt


# ---------------------------------------------------------------------------
# run_pending — DB integration
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_pending_returns_zero_when_no_jobs(db_session):
    """run_pending on an empty DB returns 0 without error."""
    with patch("app.services.job_classifier.get_triage_model", return_value=make_mock_model("[]")):
        classifier = JobClassifier()
        count = await classifier.run_pending(db_session)

    assert count == 0


async def _add_orm_job(db_session, **overrides):
    """Insert a real JobPosting row for classification tests."""
    from app.models.job import JobPosting

    job_id = overrides.pop("id", str(uuid.uuid4()))
    values = {
        "id": job_id,
        "title": "AWS Architect",
        "company": "Test Co",
        "location": "London",
        "rate_text": "£700/day",
        "rate_min": 700.0,
        "rate_max": 700.0,
        "currency": "GBP",
        "description": "Contract AWS architect role.",
        "url": f"https://example.com/jobs/{job_id}",
        "source": "contractoruk",
        "scraped_at": datetime.utcnow(),
        "is_active": True,
        **overrides,
    }
    job = JobPosting(**values)
    db_session.add(job)
    await db_session.commit()
    await db_session.refresh(job)
    return job


@pytest.mark.asyncio
async def test_classifier_does_not_overwrite_user_label(db_session):
    """A user-edited label keeps its value and stays sourced to the user."""
    job = await _add_orm_job(
        db_session,
        employment_type="permanent",
        label_sources={"employment_type": "user"},
    )
    response = json.dumps(
        [{**SAMPLE_CLASSIFICATION, "id": job.id, "employment_type": "contract"}]
    )

    with patch(
        "app.services.job_classifier.get_triage_model",
        return_value=make_mock_model(response),
    ):
        count = await JobClassifier().run_pending(db_session)

    assert count == 1
    await db_session.refresh(job)
    assert job.employment_type == "permanent"
    assert job.label_sources["employment_type"] == "user"
    assert job.classified_at is not None
    assert job.match_reasons == SAMPLE_CLASSIFICATION["match_reasons"]


@pytest.mark.asyncio
async def test_classifier_does_not_overwrite_explicit_rule_label(db_session):
    """A label the scraping rules set explicitly outranks the classifier."""
    job = await _add_orm_job(
        db_session,
        ir35_status="outside",
        label_sources={"ir35_status": "rules"},
    )
    response = json.dumps(
        [{**SAMPLE_CLASSIFICATION, "id": job.id, "ir35_status": "inside"}]
    )

    with patch(
        "app.services.job_classifier.get_triage_model",
        return_value=make_mock_model(response),
    ):
        count = await JobClassifier().run_pending(db_session)

    assert count == 1
    await db_session.refresh(job)
    assert job.ir35_status == "outside"
    assert job.label_sources["ir35_status"] == "rules"


@pytest.mark.asyncio
async def test_classifier_keeps_known_label_with_unknown_source(db_session):
    """A legacy known label with no recorded source ranks as rules and is kept."""
    job = await _add_orm_job(
        db_session,
        ir35_status="outside",
        label_sources=None,
        description="Inside IR35 AWS architect role.",
    )
    response = json.dumps(
        [{**SAMPLE_CLASSIFICATION, "id": job.id, "ir35_status": "inside"}]
    )

    with patch(
        "app.services.job_classifier.get_triage_model",
        return_value=make_mock_model(response),
    ):
        count = await JobClassifier().run_pending(db_session)

    assert count == 1
    await db_session.refresh(job)
    assert job.ir35_status == "outside"
    assert job.classified_at is not None


@pytest.mark.asyncio
async def test_classifier_never_replaces_known_label_with_unknown(db_session):
    """A known classifier label is not replaced by an unknown classifier value."""
    job = await _add_orm_job(
        db_session,
        ir35_status="outside",
        label_sources={"ir35_status": "classifier"},
    )
    response = json.dumps(
        [{**SAMPLE_CLASSIFICATION, "id": job.id, "ir35_status": "unknown"}]
    )

    with patch(
        "app.services.job_classifier.get_triage_model",
        return_value=make_mock_model(response),
    ):
        count = await JobClassifier().run_pending(db_session)

    assert count == 1
    await db_session.refresh(job)
    assert job.ir35_status == "outside"
    assert job.label_sources["ir35_status"] == "classifier"


@pytest.mark.asyncio
async def test_classifier_fills_unknown_label_on_legacy_row(db_session):
    """A legacy row with an unknown label is filled and sourced to the classifier."""
    job = await _add_orm_job(
        db_session,
        working_pattern="unknown",
        label_sources=None,
        description="Remote AWS architect role.",
    )
    response = json.dumps(
        [{**SAMPLE_CLASSIFICATION, "id": job.id, "working_pattern": "remote"}]
    )

    with patch(
        "app.services.job_classifier.get_triage_model",
        return_value=make_mock_model(response),
    ):
        count = await JobClassifier().run_pending(db_session)

    assert count == 1
    await db_session.refresh(job)
    assert job.working_pattern == "remote"
    assert job.label_sources["working_pattern"] == "classifier"


@pytest.mark.asyncio
async def test_classifier_fills_unknown_label_and_records_source(db_session):
    """An unknown label is filled and marked as classifier-written."""
    job = await _add_orm_job(
        db_session,
        employment_type="unknown",
        working_pattern="unknown",
        ir35_status=None,
        description="Outside IR35 hybrid contract AWS architect role.",
    )
    response = json.dumps(
        [
            {
                **SAMPLE_CLASSIFICATION,
                "id": job.id,
                "employment_type": "contract",
                "ir35_status": "outside",
                "working_pattern": "hybrid",
            }
        ]
    )

    with patch(
        "app.services.job_classifier.get_triage_model",
        return_value=make_mock_model(response),
    ):
        await JobClassifier().run_pending(db_session)

    await db_session.refresh(job)
    assert job.employment_type == "contract"
    assert job.ir35_status == "outside"
    assert job.working_pattern == "hybrid"
    assert job.label_sources == {
        "employment_type": "classifier",
        "ir35_status": "classifier",
        "working_pattern": "classifier",
        "seniority": "classifier",
    }


@pytest.mark.asyncio
async def test_classifier_never_writes_match_score(db_session):
    """The classifier records labels and reasons but leaves match_score to the scorer."""
    job = await _add_orm_job(db_session, match_score=None)
    response = json.dumps([{**SAMPLE_CLASSIFICATION, "id": job.id, "match_score": 82}])

    with patch(
        "app.services.job_classifier.get_triage_model",
        return_value=make_mock_model(response),
    ):
        await JobClassifier().run_pending(db_session)

    await db_session.refresh(job)
    assert job.match_score is None
    assert job.classified_at is not None
    assert job.red_flags == []
    assert job.match_reasons == SAMPLE_CLASSIFICATION["match_reasons"]


@pytest.mark.asyncio
async def test_classifier_selects_on_classified_at(db_session):
    """Only unclassified jobs are selected; a null match_score is not the filter."""
    already = await _add_orm_job(
        db_session,
        employment_type="unknown",
        match_score=None,
        classified_at=datetime(2026, 1, 1, 12, 0, 0),
    )
    pending = await _add_orm_job(
        db_session,
        employment_type="unknown",
        match_score=0.99,
    )
    response = json.dumps(
        [
            {**SAMPLE_CLASSIFICATION, "id": already.id, "employment_type": "contract"},
            {**SAMPLE_CLASSIFICATION, "id": pending.id, "employment_type": "contract"},
        ]
    )

    with patch(
        "app.services.job_classifier.get_triage_model",
        return_value=make_mock_model(response),
    ):
        count = await JobClassifier().run_pending(db_session)

    assert count == 1
    await db_session.refresh(already)
    await db_session.refresh(pending)
    assert already.employment_type == "unknown"
    assert already.classified_at == datetime(2026, 1, 1, 12, 0, 0)
    assert pending.employment_type == "contract"
    assert pending.classified_at is not None
    assert pending.match_score == pytest.approx(0.99)


@pytest.mark.asyncio
async def test_run_pending_classifies_jobs_in_db(db_session):
    """run_pending fetches unclassified jobs, calls LLM, and writes labels to DB."""
    from app.models.job import JobPosting

    job_id = str(uuid.uuid4())
    job = JobPosting(
        id=job_id,
        title="AWS Architect",
        company="Test Co",
        location="London",
        rate_text="£700/day",
        rate_min=700.0,
        rate_max=700.0,
        currency="GBP",
        ir35_status="outside",
        description="Contract AWS architect role.",
        url=f"https://example.com/jobs/{job_id}",
        source="contractoruk",
        scraped_at=datetime.utcnow(),
        is_active=True,
        match_score=None,
    )
    db_session.add(job)
    await db_session.commit()

    classification_response = json.dumps([{**SAMPLE_CLASSIFICATION, "id": job_id}])

    with patch("app.services.job_classifier.get_triage_model", return_value=make_mock_model(classification_response)):
        classifier = JobClassifier()
        count = await classifier.run_pending(db_session)

    assert count == 1

    await db_session.refresh(job)
    assert job.match_score is None
    assert job.classified_at is not None
    assert job.ir35_status == "outside"
    assert job.employment_type == "contract"


@pytest.mark.asyncio
async def test_run_pending_caps_batches_for_bundled_triage_context(db_session):
    """Large configured batches are split to fit the bundled 2048-token slot."""
    from app.models.job import JobPosting

    jobs = []
    for index in range(8):
        job = JobPosting(
            id=str(uuid.uuid4()),
            title=f"Cloud Architect {index}",
            company="Test Co",
            location="London",
            description="Cloud architecture role. " * 20,
            url=f"https://example.com/context-safe-{index}",
            source="test",
            scraped_at=datetime.utcnow(),
            is_active=True,
            match_score=None,
        )
        jobs.append(job)
        db_session.add(job)
    await db_session.commit()

    classifier = JobClassifier()
    seen_batch_sizes: list[int] = []

    async def classify(batch):
        seen_batch_sizes.append(len(batch))
        return [
            {**SAMPLE_CLASSIFICATION, "id": job.id}
            for job in batch
        ]

    classifier.classify_batch = AsyncMock(side_effect=classify)
    with patch("app.services.job_classifier.settings.CLASSIFIER_BATCH_SIZE", 30):
        count = await classifier.run_pending(db_session)

    assert count == 8
    assert seen_batch_sizes == [3, 3, 2]
