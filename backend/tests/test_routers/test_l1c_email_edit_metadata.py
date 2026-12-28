"""L1-C: email PATCH records text-free edit metadata in user_edits."""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent_event import AgentEvent
from app.models.application import Application
from app.models.follow_up_email import FollowUpEmail
from app.models.job import JobPosting

OLD_SUBJECT = "Synthetic original subject OLD-SUBJ-11aa"
OLD_BODY = "Synthetic original body OLD-BODY-22bb"
NEW_SUBJECT = "Synthetic edited subject NEW-SUBJ-7f3a"
NEW_BODY = "Synthetic edited body NEW-BODY-9c2d"


async def _seed_email(
    db: AsyncSession, *, user_edits: str | None = None
) -> FollowUpEmail:
    job = JobPosting(
        id=str(uuid.uuid4()),
        title="Synthetic email role",
        company="Synthetic Co",
        url=f"https://example.invalid/jobs/{uuid.uuid4()}",
        source="synthetic",
        scraped_at=datetime.utcnow(),
    )
    application = Application(
        id=str(uuid.uuid4()),
        job_id=job.id,
        status="applied",
        is_active=True,
    )
    email = FollowUpEmail(
        id=str(uuid.uuid4()),
        application_id=application.id,
        email_type="post_application",
        recipient_email="synthetic.recruiter@example.invalid",
        recipient_name="Synthetic Recruiter",
        subject=OLD_SUBJECT,
        body_html=f"<p>{OLD_BODY}</p>",
        body_plain=OLD_BODY,
        status="draft",
        user_edits=user_edits,
    )
    db.add_all([job, application, email])
    await db.commit()
    return email


@pytest.mark.asyncio
async def test_email_patch_records_edit_metadata_without_text(
    client: AsyncClient,
    db_session: AsyncSession,
    caplog: pytest.LogCaptureFixture,
) -> None:
    email = await _seed_email(db_session)
    email_id = email.id

    with caplog.at_level(logging.DEBUG, logger="app"):
        resp = await client.patch(
            f"/api/emails/{email_id}",
            json={"subject": NEW_SUBJECT, "body": NEW_BODY},
        )
    assert resp.status_code == 200

    db_session.expire_all()
    row = (
        await db_session.execute(
            select(FollowUpEmail).where(FollowUpEmail.id == email_id)
        )
    ).scalar_one()
    assert row.subject == NEW_SUBJECT
    assert row.body_plain == NEW_BODY
    assert row.user_edits is not None

    meta = json.loads(row.user_edits)
    assert set(meta) == {
        "fields",
        "body_change_ratio",
        "edits",
        "last_edited_at",
    }
    assert meta["fields"] == ["subject", "body"]
    assert isinstance(meta["body_change_ratio"], float)
    assert 0.0 < meta["body_change_ratio"] <= 1.0
    assert meta["edits"] == 1
    edited_at = datetime.fromisoformat(meta["last_edited_at"])
    assert edited_at.tzinfo is not None
    assert edited_at.utcoffset() == timedelta(0)

    event_payloads = (
        await db_session.execute(select(AgentEvent.payload))
    ).scalars().all()
    events_text = "\n".join(payload or "" for payload in event_payloads)
    for text in (OLD_SUBJECT, OLD_BODY, NEW_SUBJECT, NEW_BODY):
        assert text not in row.user_edits
        assert text not in caplog.text
        assert text not in events_text


@pytest.mark.asyncio
async def test_email_patch_without_change_leaves_user_edits(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    email = await _seed_email(db_session)
    email_id = email.id

    first = await client.patch(
        f"/api/emails/{email_id}",
        json={"subject": NEW_SUBJECT},
    )
    assert first.status_code == 200
    db_session.expire_all()
    row = (
        await db_session.execute(
            select(FollowUpEmail).where(FollowUpEmail.id == email_id)
        )
    ).scalar_one()
    assert row.user_edits is not None
    recorded = row.user_edits

    no_change = await client.patch(
        f"/api/emails/{email_id}",
        json={
            "subject": NEW_SUBJECT,
            "body": OLD_BODY,
            "recipient_email": "synthetic.recruiter@example.invalid",
            "recipient_name": "Synthetic Recruiter",
        },
    )
    assert no_change.status_code == 200
    empty = await client.patch(f"/api/emails/{email_id}", json={})
    assert empty.status_code == 200

    db_session.expire_all()
    row = (
        await db_session.execute(
            select(FollowUpEmail).where(FollowUpEmail.id == email_id)
        )
    ).scalar_one()
    assert row.user_edits == recorded
