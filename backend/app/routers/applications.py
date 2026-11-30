"""FastAPI router for /api/applications endpoints."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..repositories.application_repository import ApplicationRepository
from ..repositories.interview_repository import InterviewRepository
from ..schemas.application import (
    ApplicationCreate,
    ApplicationKanbanResponse,
    ApplicationListItem,
    ApplicationRead,
    ApplicationStatusUpdate,
    ApplicationUpdate,
    ManualApplicationCreate,
)
from ..schemas.job import PaginatedResponse
from ..services.safe_urls import safe_http_url
from ..services.application_service import ApplicationService
from ..services.coach_session_queue import queue_coach_session

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/applications", tags=["applications"])


async def _queue_application_coach_session(
    app_id: str,
    db: AsyncSession,
) -> None:
    """Queue one Coach session for an applied application."""
    from ..models.application import Application
    from ..models.job import JobPosting
    from ..schemas.coach import CreateSessionRequest

    app_result = await db.execute(
        select(Application).where(Application.id == app_id, Application.is_active.is_(True))
    )
    app_obj = app_result.scalar_one_or_none()
    if app_obj is None:
        raise HTTPException(status_code=404, detail=f"Application '{app_id}' not found.")

    job = None
    if app_obj.job_id:
        job_result = await db.execute(
            select(JobPosting).where(JobPosting.id == app_obj.job_id)
        )
        job = job_result.scalar_one_or_none()

    await queue_coach_session(
        CreateSessionRequest(
            application_id=app_id,
            company_name=job.company if job else "Unknown Company",
            role_title=job.title if job else "Application Interview",
            jd_text=job.description if job else None,
        ),
        db,
        deduplicate_application=True,
    )


def get_app_service(db: AsyncSession = Depends(get_db)) -> ApplicationService:
    """Dependency: returns ApplicationService with injected session."""
    app_repo = ApplicationRepository(db)
    interview_repo = InterviewRepository(db)
    return ApplicationService(app_repo, interview_repo)


@router.get("", response_model=PaginatedResponse[ApplicationListItem])
@router.get("/", response_model=PaginatedResponse[ApplicationListItem], include_in_schema=False)
async def list_applications(
    status: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    service: ApplicationService = Depends(get_app_service),
) -> PaginatedResponse[ApplicationListItem]:
    """List all active applications with optional filters.

    Args:
        status: Filter by status string.
        priority: Filter by priority string.
        search: Search title, company, agency, and notes.
        skip: Pagination offset.
        limit: Maximum results to return.

    Returns:
        Paginated list of ApplicationListItem.
    """
    items, total = await service._repo.list_all(status, priority, search, skip, limit)
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.get("/kanban", response_model=ApplicationKanbanResponse)
async def get_kanban(
    service: ApplicationService = Depends(get_app_service),
) -> ApplicationKanbanResponse:
    """Return all active applications grouped by status for the Kanban board.

    Returns:
        ApplicationKanbanResponse with columns dict and summary stats.
    """
    grouped = await service._repo.get_kanban()
    stats = await service._repo.get_kanban_stats()
    return ApplicationKanbanResponse(columns=grouped, stats=stats)


@router.get("/next-actions")
async def get_all_next_actions(
    service: ApplicationService = Depends(get_app_service),
) -> list[dict]:
    """Return prioritised action items across all active applications.

    Returns:
        List of action dicts with application_id, action, reason, and urgency.
    """
    overdue = await service._repo.get_overdue_follow_ups()
    all_actions: list[dict] = []
    for fu in overdue:
        all_actions.append(
            {
                "application_id": fu.application_id,
                "action": f"Complete overdue follow-up: {fu.type}",
                "reason": "Overdue",
                "urgency": "high",
            }
        )
    return all_actions


@router.get("/export")
async def export_applications(
    format: str = Query("csv", pattern="^(csv|json)$"),
    service: ApplicationService = Depends(get_app_service),
) -> Response:
    """Export all active applications as CSV or JSON.

    Args:
        format: Output format — 'csv' or 'json'.

    Returns:
        Response with file content and appropriate content-type header.
    """
    from ..repositories.analytics_repository import AnalyticsRepository
    from ..services.analytics_service import AnalyticsService

    items, _ = await service._repo.list_all(skip=0, limit=10000)
    full_apps: list[ApplicationRead] = []
    for item in items:
        app = await service._repo.get_by_id(item.id)
        if app:
            full_apps.append(app)

    analytics_svc = AnalyticsService(AnalyticsRepository(service._repo._session))
    if format == "csv":
        content = analytics_svc.export_csv(full_apps)
        return Response(
            content=content,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=applications.csv"},
        )
    else:
        import json

        data = analytics_svc.export_json(full_apps)
        return Response(
            content=json.dumps(data, indent=2, default=str),
            media_type="application/json",
            headers={
                "Content-Disposition": "attachment; filename=applications.json"
            },
        )


@router.post("/from-job/{job_id}", response_model=ApplicationRead, status_code=201)
async def track_from_job(
    job_id: str,
    service: ApplicationService = Depends(get_app_service),
) -> ApplicationRead:
    """Create a 'discovered' application linked to an existing job posting.

    Args:
        job_id: UUID of the job posting to track.

    Returns:
        New ApplicationRead with status 'discovered'.

    Raises:
        HTTPException 400: If already tracking this job.
    """
    return await service.track_from_job(job_id)


@router.post("", response_model=ApplicationRead, status_code=201)
@router.post("/", response_model=ApplicationRead, status_code=201, include_in_schema=False)
async def create_application(
    data: ApplicationCreate,
    service: ApplicationService = Depends(get_app_service),
) -> ApplicationRead:
    """Create a new application manually (without a linked job posting).

    Args:
        data: ApplicationCreate payload.

    Returns:
        New ApplicationRead.
    """
    return await service.create_application(data)


@router.post("/manual", response_model=ApplicationRead, status_code=201)
async def create_manual_application(
    data: ManualApplicationCreate,
    db: AsyncSession = Depends(get_db),
    service: ApplicationService = Depends(get_app_service),
) -> ApplicationRead:
    """Track an externally found or already-submitted role and optionally prepare with Coach."""
    import uuid
    from ..models.job import JobPosting

    if data.job_url and safe_http_url(data.job_url) is None:
        raise HTTPException(status_code=422, detail="Invalid job URL")
    effective_url = data.job_url or f"manual://{uuid.uuid4()}"
    result = await db.execute(select(JobPosting).where(JobPosting.url == effective_url))
    job = result.scalar_one_or_none()

    if job is None:
        job = JobPosting(
            id=str(uuid.uuid4()),
            title=data.job_title.strip() or "Manual Job",
            company=data.company_name,
            location=data.location,
            url=effective_url,
            source="manual",
            description=data.job_description,
        )
        db.add(job)
        await db.flush()

    app = await service.create_application(
        ApplicationCreate(
            job_id=job.id,
            status=data.status,
            notes=data.notes,
            recruiter_name=data.recruiter_name,
            recruiter_email=data.recruiter_email,
            agency_name=data.agency_name,
        )
    )

    if data.status == "applied":
        applied_at = data.applied_date or datetime.utcnow()
        app = await service._repo.update(app.id, ApplicationUpdate(applied_date=applied_at)) or app
        await service._create_status_follow_ups(app.id, "applied")

    if data.prepare_with_coach:
        await _queue_application_coach_session(app.id, db)

    await db.commit()
    refreshed = await service._repo.get_by_id(app.id, load_relations=True)
    if refreshed is None:
        raise HTTPException(status_code=404, detail=f"Application '{app.id}' not found.")
    return refreshed


@router.get("/follow-up-reminders")
async def get_follow_up_reminders(
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    """Return applications that are due or overdue for a follow-up.

    Uses profile.yaml follow_up_days config (default [5, 10, 15]) to determine
    when follow-ups should be sent after the applied_date.
    """
    from ..models.application import Application
    from ..models.job import JobPosting
    from ..agents.tools.profile_loader import load_profile

    profile = load_profile()
    follow_up_days: list[int] = profile.preferences.follow_up_days

    result = await db.execute(
        select(Application).where(
            Application.status == "applied",
            Application.applied_date.isnot(None),
            Application.is_active,
        )
    )
    apps = result.scalars().all()

    now = datetime.utcnow()
    reminders: list[dict[str, Any]] = []

    for app in apps:
        if app.applied_date is None:
            continue

        days_since = (now - app.applied_date).days

        job_title: str | None = None
        company: str | None = None
        if app.job_id:
            job_r = await db.execute(select(JobPosting).where(JobPosting.id == app.job_id))
            job = job_r.scalar_one_or_none()
            if job:
                job_title = job.title
                company = job.company

        for i, threshold in enumerate(sorted(follow_up_days)):
            if days_since >= threshold:
                if i == len(follow_up_days) - 1 or days_since < sorted(follow_up_days)[i + 1]:
                    due_date = app.applied_date + timedelta(days=threshold)
                    reminders.append({
                        "application_id": app.id,
                        "job_title": job_title,
                        "company": company,
                        "applied_date": app.applied_date.isoformat(),
                        "days_since_applied": days_since,
                        "follow_up_number": i + 1,
                        "due_date": due_date.isoformat(),
                        "overdue": days_since > threshold,
                    })
                    break

    reminders.sort(key=lambda r: r["days_since_applied"], reverse=True)
    return reminders


@router.get("/{app_id}", response_model=ApplicationRead)
async def get_application(
    app_id: str,
    service: ApplicationService = Depends(get_app_service),
) -> ApplicationRead:
    """Get a single application with all nested data (interviews, follow-ups, activity).

    Args:
        app_id: UUID of the application.

    Returns:
        Full ApplicationRead.

    Raises:
        HTTPException 404: If not found or inactive.
    """
    app = await service._repo.get_by_id(app_id, load_relations=True)
    if app is None:
        raise HTTPException(
            status_code=404, detail=f"Application '{app_id}' not found."
        )
    return app


@router.patch("/{app_id}", response_model=ApplicationRead)
async def update_application(
    app_id: str,
    data: ApplicationUpdate,
    service: ApplicationService = Depends(get_app_service),
) -> ApplicationRead:
    """Partially update application fields (no state machine enforcement).

    Args:
        app_id: UUID of the application.
        data: ApplicationUpdate with fields to change.

    Returns:
        Updated ApplicationRead.

    Raises:
        HTTPException 404: If not found.
    """
    before = await service._repo.get_by_id(app_id)
    updated = await service._repo.update(app_id, data)
    if updated is None:
        raise HTTPException(
            status_code=404, detail=f"Application '{app_id}' not found."
        )
    recompute_needed = False
    if data.response_received is True and before:
        from ..services.outcome_event_service import record_outcome
        recompute_needed = await record_outcome(service._repo._session, app_id, "recruiter_response", data.response_date, source="application_update") or recompute_needed
    if data.status == "applied":
        from ..services.application_snapshot_service import create_snapshot
        _, created = await create_snapshot(service._repo._session, app_id)
        recompute_needed = created or recompute_needed
    elif data.status:
        from ..services.outcome_event_service import record_status_outcome
        recompute_needed = await record_status_outcome(service._repo._session, app_id, data.status) or recompute_needed
    if recompute_needed:
        from ..services.outcome_learning_service import recompute_active_jobs
        await recompute_active_jobs(service._repo._session)
    return updated


@router.patch("/{app_id}/status", response_model=ApplicationRead)
async def update_application_status(
    app_id: str,
    data: ApplicationStatusUpdate,
    db: AsyncSession = Depends(get_db),
    service: ApplicationService = Depends(get_app_service),
) -> ApplicationRead:
    """Move application to a new status with state machine enforcement.

    Args:
        app_id: UUID of the application.
        data: ApplicationStatusUpdate with new status and optional note.

    Returns:
        Updated ApplicationRead.

    Raises:
        HTTPException 404: If not found.
        HTTPException 422: If the transition is not permitted.
    """
    updated = await service.update_status(app_id, data)
    if data.status == "applied":
        await _queue_application_coach_session(app_id, db)
    return updated


@router.post("/{app_id}/notes", response_model=ApplicationRead)
async def add_note(
    app_id: str,
    body: dict,
    service: ApplicationService = Depends(get_app_service),
) -> ApplicationRead:
    """Append a timestamped note to the application.

    Args:
        app_id: UUID of the application.
        body: JSON body containing a 'note' key with the note text.

    Returns:
        Updated ApplicationRead.

    Raises:
        HTTPException 422: If 'note' field is missing or empty.
    """
    note_text = body.get("note", "")
    if not note_text:
        raise HTTPException(status_code=422, detail="'note' field is required.")
    return await service.add_note(app_id, note_text)


@router.post("/{app_id}/prepare")
async def prepare_application(
    app_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Prepare a tailored CV and cover letter for an approved application.

    This endpoint ONLY prepares documents for human review.
    It does NOT submit anything or automate form filling.
    Status transitions: approved → preparing → ready_to_apply.

    Args:
        app_id: UUID of the application to prepare.

    Returns:
        ApplicationPackage JSON with cv_path, cover_letter_path, job_url, prefill_map.

    Raises:
        HTTPException 404: If the application is not found.
    """
    from ..models.application import Application
    from ..services.assisted_apply import AssistedApplyService

    app_result = await db.execute(
        select(Application).where(Application.id == app_id, Application.is_active.is_(True))
    )
    app_obj = app_result.scalar_one_or_none()
    if app_obj is None:
        raise HTTPException(status_code=404, detail=f"Application '{app_id}' not found.")

    job_id = app_obj.job_id or app_id  # fallback to app_id if no linked job
    service = AssistedApplyService()
    package = await service.prepare_application(job_id=job_id, db=db)

    return {
        "job_id": package.job_id,
        "job_url": package.job_url,
        "cv_path": package.cv_path,
        "cover_letter_path": package.cover_letter_path,
        "cv_document_id": package.cv_document_id,
        "cl_document_id": package.cl_document_id,
        "prefill_map": package.prefill_map,
    }


# ──────────────────────── Hatch v4: Two-step assisted apply ────────────────────────


@router.get("/{app_id}/package")
async def get_application_package(
    app_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Return the stored ApplicationPackage for the Application-ready card.

    Returns only previously generated documents — never triggers LLM calls.
    If no documents exist yet the document fields are null; the client should
    still render the card so the user can open the application link.

    Raises:
        HTTPException 404: If the application is not found.
    """
    from ..models.application import Application
    from ..models.document import GeneratedDocument
    from ..models.job import JobPosting
    from pathlib import Path
    from sqlalchemy import desc

    app_result = await db.execute(
        select(Application).where(Application.id == app_id, Application.is_active.is_(True))
    )
    app_obj = app_result.scalar_one_or_none()
    if app_obj is None:
        raise HTTPException(status_code=404, detail=f"Application '{app_id}' not found.")

    # Fetch the linked job for URL + metadata
    job_url: str | None = None
    if app_obj.job_id:
        job_r = await db.execute(select(JobPosting).where(JobPosting.id == app_obj.job_id))
        job = job_r.scalar_one_or_none()
        job_url = job.url if job else None

    # Look up any previously generated documents — no LLM calls
    docs_result = await db.execute(
        select(GeneratedDocument)
        .where(GeneratedDocument.application_id == app_id)
        .order_by(desc(GeneratedDocument.created_at))
    )
    docs = docs_result.scalars().all()
    cv_doc = next(
        (d for d in docs if d.document_type == "cv" and d.file_path and Path(d.file_path).is_file()),
        None,
    )
    cl_doc = next(
        (
            d for d in docs
            if d.document_type == "cover_letter" and d.file_path and Path(d.file_path).is_file()
        ),
        None,
    )

    return {
        "job_id": app_obj.job_id or app_id,
        "job_url": job_url,
        "cv_path": cv_doc.file_path if cv_doc else None,
        "cover_letter_path": cl_doc.file_path if cl_doc else None,
        "cv_document_id": str(cv_doc.id) if cv_doc else None,
        "cl_document_id": str(cl_doc.id) if cl_doc else None,
        "prefill_map": {},
        "screening_answers": {},
        "paste_map": {},
    }


@router.post("/{app_id}/mark-applied", response_model=ApplicationRead)
async def mark_applied(
    app_id: str,
    db: AsyncSession = Depends(get_db),
    service: ApplicationService = Depends(get_app_service),
) -> ApplicationRead:
    """Confirm that the user has submitted the application on the external site.

    Only allowed when Application.status == 'ready_to_apply'.
    Sets status → 'applied' and records applied_date.

    Args:
        app_id: UUID of the application.

    Returns:
        Updated ApplicationRead with status 'applied'.

    Raises:
        HTTPException 404: Application not found.
        HTTPException 422: Application is not in 'ready_to_apply' state.
    """
    from ..models.application import Application

    app_result = await db.execute(
        select(Application).where(Application.id == app_id, Application.is_active.is_(True))
    )
    app_obj = app_result.scalar_one_or_none()
    if app_obj is None:
        raise HTTPException(status_code=404, detail=f"Application '{app_id}' not found.")

    if app_obj.status != "ready_to_apply":
        raise HTTPException(
            status_code=422,
            detail=(
                f"Cannot mark as applied: application is '{app_obj.status}', "
                "must be 'ready_to_apply'."
            ),
        )

    updated = await service.update_status(
        app_id,
        ApplicationStatusUpdate(status="applied"),
    )
    await _queue_application_coach_session(app_id, db)
    return updated


@router.post("/{app_id}/reject", response_model=ApplicationRead)
async def reject_application(
    app_id: str,
    db: AsyncSession = Depends(get_db),
) -> ApplicationRead:
    """Reject a job application (human decided not to apply).

    Sets Application.status → 'rejected'.

    Args:
        app_id: UUID of the application.

    Returns:
        Updated ApplicationRead with status 'rejected'.

    Raises:
        HTTPException 404: Application not found.
    """
    from sqlalchemy import update
    from datetime import datetime

    from ..models.application import Application
    from ..repositories.application_repository import ApplicationRepository

    app_result = await db.execute(
        select(Application).where(Application.id == app_id, Application.is_active.is_(True))
    )
    app_obj = app_result.scalar_one_or_none()
    if app_obj is None:
        raise HTTPException(status_code=404, detail=f"Application '{app_id}' not found.")

    await db.execute(
        update(Application)
        .where(Application.id == app_id)
        .values(status="rejected", updated_at=datetime.utcnow())
    )
    await db.commit()

    repo = ApplicationRepository(db)
    result = await repo.get_by_id(app_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Application '{app_id}' not found.")
    return result


@router.post("/{app_id}/revert", response_model=ApplicationRead)
async def revert_application(
    app_id: str,
    db: AsyncSession = Depends(get_db),
) -> ApplicationRead:
    """Undo the approve step — move application back from 'ready_to_apply' to 'ready'.

    Only allowed when Application.status == 'ready_to_apply'.

    Args:
        app_id: UUID of the application.

    Returns:
        Updated ApplicationRead with status 'ready'.

    Raises:
        HTTPException 404: Application not found.
        HTTPException 422: Application is not in 'ready_to_apply' state.
    """
    from sqlalchemy import update
    from datetime import datetime

    from ..models.application import Application
    from ..repositories.application_repository import ApplicationRepository

    app_result = await db.execute(
        select(Application).where(Application.id == app_id, Application.is_active.is_(True))
    )
    app_obj = app_result.scalar_one_or_none()
    if app_obj is None:
        raise HTTPException(status_code=404, detail=f"Application '{app_id}' not found.")

    if app_obj.status != "ready_to_apply":
        raise HTTPException(
            status_code=422,
            detail=(
                f"Cannot revert: application is '{app_obj.status}', "
                "must be 'ready_to_apply'."
            ),
        )

    await db.execute(
        update(Application)
        .where(Application.id == app_id)
        .values(status="ready", updated_at=datetime.utcnow())
    )
    await db.commit()

    repo = ApplicationRepository(db)
    result = await repo.get_by_id(app_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Application '{app_id}' not found.")
    return result


@router.delete("/{app_id}", status_code=200)
async def delete_application(
    app_id: str,
    service: ApplicationService = Depends(get_app_service),
) -> dict[str, str]:
    """Soft-delete an application (sets is_active=False).

    Args:
        app_id: UUID of the application.

    Returns:
        Confirmation dict with status and id.

    Raises:
        HTTPException 404: If not found.
    """
    deleted = await service._repo.soft_delete(app_id)
    if not deleted:
        raise HTTPException(
            status_code=404, detail=f"Application '{app_id}' not found."
        )
    return {"status": "deleted", "id": app_id}
