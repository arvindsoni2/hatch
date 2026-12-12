"""Integration tests for /api/jobs and /api/health router endpoints."""
from __future__ import annotations

import uuid
from datetime import datetime

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import JobPosting
from app.models.job_score import JobScore


@pytest.mark.asyncio
async def test_health_endpoint_returns_200(client: AsyncClient) -> None:
    """GET /api/health returns 200 with status ok."""
    resp = await client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_list_jobs_returns_200(client: AsyncClient) -> None:
    """GET /api/jobs returns 200 with paginated response."""
    resp = await client.get("/api/jobs")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total" in data
    assert isinstance(data["items"], list)


@pytest.mark.asyncio
async def test_get_job_not_found_returns_404(client: AsyncClient) -> None:
    """GET /api/jobs/{id} returns 404 for unknown ID."""
    resp = await client.get(f"/api/jobs/{uuid.uuid4()}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_job_returns_200_for_existing_job(
    client: AsyncClient, sample_job: JobPosting
) -> None:
    """GET /api/jobs/{id} returns 200 for a job that exists in the DB."""
    resp = await client.get(f"/api/jobs/{sample_job.id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == sample_job.id
    assert data["title"] == sample_job.title


@pytest.mark.asyncio
async def test_patch_job_returns_200(
    client: AsyncClient, sample_job: JobPosting
) -> None:
    """PATCH /api/jobs/{id} updates sync_status and returns 200."""
    resp = await client.patch(
        f"/api/jobs/{sample_job.id}",
        json={"sync_status": "approved"},
    )
    assert resp.status_code == 200
    assert resp.json()["sync_status"] == "approved"


@pytest.mark.asyncio
async def test_patch_job_marks_label_source_user(
    client: AsyncClient, sample_job: JobPosting
) -> None:
    """PATCH marks an edited label as user-owned and the read model exposes provenance."""
    resp = await client.patch(
        f"/api/jobs/{sample_job.id}",
        json={"ir35_status": "inside"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["ir35_status"] == "inside"
    assert data["label_sources"]["ir35_status"] == "user"
    assert "classified_at" in data


@pytest.mark.asyncio
async def test_rescore_unscored_includes_classified_unscored_jobs(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Rescore selects on scoring state, not on classification."""
    classified_unscored = JobPosting(
        id=str(uuid.uuid4()),
        title="Classified but unscored",
        url=f"https://example.com/jobs/{uuid.uuid4()}",
        source="test",
        scraped_at=datetime.utcnow(),
        is_active=True,
        match_score=None,
        classified_at=datetime.utcnow(),
    )
    scored_without_row = JobPosting(
        id=str(uuid.uuid4()),
        title="Legacy score without row",
        url=f"https://example.com/jobs/{uuid.uuid4()}",
        source="test",
        scraped_at=datetime.utcnow(),
        is_active=True,
        match_score=0.5,
    )
    fully_scored = JobPosting(
        id=str(uuid.uuid4()),
        title="Scored with row",
        url=f"https://example.com/jobs/{uuid.uuid4()}",
        source="test",
        scraped_at=datetime.utcnow(),
        is_active=True,
        match_score=0.9,
    )
    db_session.add_all([classified_unscored, scored_without_row, fully_scored])
    await db_session.flush()
    db_session.add(
        JobScore(
            id=str(uuid.uuid4()),
            job_id=fully_scored.id,
            overall_score=0.9,
        )
    )
    await db_session.commit()

    resp = await client.post("/api/jobs/rescore-unscored")

    assert resp.status_code == 200
    assert resp.json()["queued"] == 2


@pytest.mark.asyncio
async def test_delete_job_returns_200(
    client: AsyncClient, sample_job: JobPosting
) -> None:
    """DELETE /api/jobs/{id} soft-deletes a job and returns 200."""
    resp = await client.delete(f"/api/jobs/{sample_job.id}")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_list_jobs_with_status_filter(client: AsyncClient) -> None:
    """GET /api/jobs?sync_status=pending returns 200."""
    resp = await client.get("/api/jobs", params={"sync_status": "pending"})
    assert resp.status_code == 200
    assert "items" in resp.json()


@pytest.mark.asyncio
async def test_stats_endpoint_returns_200(client: AsyncClient) -> None:
    """GET /api/jobs/stats returns 200 with count fields."""
    resp = await client.get("/api/jobs/stats")
    assert resp.status_code == 200
