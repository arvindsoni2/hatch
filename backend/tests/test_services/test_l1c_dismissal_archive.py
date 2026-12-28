"""L1-C: user dismissal and auto-archive are distinguishable."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import JobPosting
from app.services.archive_service import archive_old_jobs


@pytest.mark.asyncio
async def test_user_delete_marks_job_dismissed(
    client: AsyncClient,
    db_session: AsyncSession,
    sample_job: JobPosting,
) -> None:
    """DELETE /api/jobs/{id} marks the job dismissed, not merely inactive."""
    job_id = sample_job.id
    resp = await client.delete(f"/api/jobs/{job_id}")
    assert resp.status_code == 200

    await db_session.commit()
    db_session.expire_all()
    row = (
        await db_session.execute(select(JobPosting).where(JobPosting.id == job_id))
    ).scalar_one()
    assert row.is_active is False
    assert row.sync_status == "dismissed"


@pytest.mark.asyncio
async def test_auto_archive_marks_job_archived(db_session: AsyncSession) -> None:
    """Auto-archive keeps sync_status='archived'."""
    old_job = JobPosting(
        id=str(uuid.uuid4()),
        title="Synthetic old role",
        company="Synthetic Co",
        url=f"https://example.invalid/jobs/{uuid.uuid4()}",
        source="synthetic",
        scraped_at=datetime.utcnow() - timedelta(days=90),
        is_active=True,
        sync_status="pending",
    )
    db_session.add(old_job)
    await db_session.commit()
    old_job_id = old_job.id
    db_session.expunge_all()

    count = await archive_old_jobs(db_session, archive_after_days=30)
    assert count == 1

    db_session.expire_all()
    row = (
        await db_session.execute(select(JobPosting).where(JobPosting.id == old_job_id))
    ).scalar_one()
    assert row.is_active is False
    assert row.sync_status == "archived"


@pytest.mark.asyncio
async def test_unarchive_does_not_restore_dismissed_job(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """POST /api/jobs/{id}/unarchive refuses a dismissed row with 409."""
    dismissed = JobPosting(
        id=str(uuid.uuid4()),
        title="Synthetic dismissed role",
        company="Synthetic Co",
        url=f"https://example.invalid/jobs/{uuid.uuid4()}",
        source="synthetic",
        scraped_at=datetime.utcnow(),
        is_active=False,
        sync_status="dismissed",
    )
    db_session.add(dismissed)
    await db_session.commit()
    dismissed_id = dismissed.id

    resp = await client.post(f"/api/jobs/{dismissed_id}/unarchive")
    assert resp.status_code == 409

    db_session.expire_all()
    row = (
        await db_session.execute(select(JobPosting).where(JobPosting.id == dismissed_id))
    ).scalar_one()
    assert row.is_active is False
    assert row.sync_status == "dismissed"
