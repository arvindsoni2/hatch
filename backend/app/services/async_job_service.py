"""AsyncJobService — create, run, and poll background LLM jobs."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping
from contextvars import ContextVar
from datetime import datetime
from typing import Any, Coroutine

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.async_job import AsyncJob
from ..observability import TraceContextToken, get_telemetry
from ..observability.attributes import COACH_OPERATION

logger = logging.getLogger(__name__)
_telemetry_operation: ContextVar[str | None] = ContextVar(
    "hatch_async_job_telemetry_operation",
    default=None,
)


def _error_message(exc: BaseException) -> str:
    """Return a useful persisted error, including for empty CancelledError strings."""
    message = str(exc).strip()
    if message:
        return message
    if isinstance(exc, asyncio.CancelledError):
        return "Server stopped while the job was in progress"
    return exc.__class__.__name__


class AsyncJobService:
    """Manages background LLM jobs persisted in the async_jobs table."""

    @staticmethod
    async def create(db: AsyncSession, job_type: str) -> AsyncJob:
        """Persist a new pending job and return it.

        Calls flush() (not commit()) so the caller can commit as part of their
        own transaction after getting the job ID.
        """
        job = AsyncJob(type=job_type)
        db.add(job)
        await db.flush()
        return job

    @staticmethod
    def run(
        job_id: str,
        coro: Coroutine[Any, Any, None],
        *,
        trace_context: TraceContextToken | None = None,
        trace_attributes: Mapping[str, Any] | None = None,
        telemetry_operation: str | None = None,
    ) -> None:
        """Fire-and-forget: set status=running then await the coroutine."""

        async def _run_and_track() -> None:
            telemetry = get_telemetry()
            operation_token = _telemetry_operation.set(telemetry_operation)
            try:
                with telemetry.use_background_trace_context(
                    trace_context or TraceContextToken(),
                    trace_attributes,
                ):
                    try:
                        from ..database import AsyncSessionLocal  # noqa: PLC0415

                        async with AsyncSessionLocal() as db:
                            await db.execute(
                                update(AsyncJob)
                                .where(
                                    AsyncJob.id == job_id,
                                    AsyncJob.status == "pending",
                                )
                                .values(
                                    status="running",
                                    updated_at=datetime.utcnow(),
                                )
                            )
                            await db.commit()
                        await coro
                    except BaseException as exc:
                        # Catch BaseException so asyncio.CancelledError and other
                        # non-Exception classes don't leave jobs stuck in running.
                        logger.error(
                            "Unhandled error in async job %s: %s",
                            job_id,
                            type(exc).__name__,
                        )
                        await AsyncJobService._finish(
                            job_id,
                            None,
                            _error_message(exc),
                        )
                        if not isinstance(exc, Exception):
                            raise
            finally:
                _telemetry_operation.reset(operation_token)

        asyncio.create_task(_run_and_track())

    @staticmethod
    async def _finish(
        job_id: str,
        result_json: str | None,
        error: str | None,
        db: AsyncSession | None = None,
    ) -> bool:
        """Persist the final status of a background job.

        When *db* is provided the update runs inside the caller's session
        (useful in tests and in coroutines that already hold a session).
        When *db* is None a fresh :data:`AsyncSessionLocal` session is opened —
        the normal path for background coroutines where the request session is
        already closed.
        """
        status = "done" if result_json is not None else "failed"

        async def _apply(session: AsyncSession) -> bool:
            result = await session.execute(
                update(AsyncJob)
                .where(
                    AsyncJob.id == job_id,
                    AsyncJob.status.in_(("pending", "running")),
                )
                .values(
                    status=status,
                    result_json=result_json,
                    error=error,
                    updated_at=datetime.utcnow(),
                )
            )
            return result.rowcount == 1

        if db is not None:
            changed = await _apply(db)
            await db.commit()
        else:
            from ..database import AsyncSessionLocal  # noqa: PLC0415

            async with AsyncSessionLocal() as session:
                changed = await _apply(session)
                await session.commit()

        logger.info("AsyncJob %s → %s", job_id, status)
        operation = _telemetry_operation.get()
        if changed and operation:
            get_telemetry().record_coach_outcome(
                "async_job",
                status,
                {COACH_OPERATION: operation},
            )
        return changed

    @staticmethod
    async def get(db: AsyncSession, job_id: str) -> AsyncJob | None:
        """Return a job by ID, or None if not found."""
        result = await db.execute(select(AsyncJob).where(AsyncJob.id == job_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def list_by_status(
        db: AsyncSession, status: str, since: datetime, limit: int = 20
    ) -> list[AsyncJob]:
        """Return jobs with the given status created after `since`, newest first."""
        result = await db.execute(
            select(AsyncJob)
            .where(AsyncJob.status == status, AsyncJob.created_at >= since)
            .order_by(AsyncJob.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    @staticmethod
    async def list_completed_since(
        db: AsyncSession, since: datetime, limit: int = 20
    ) -> list[AsyncJob]:
        """Return done jobs created after `since`, newest first."""
        result = await db.execute(
            select(AsyncJob)
            .where(AsyncJob.status == "done", AsyncJob.created_at >= since)
            .order_by(AsyncJob.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
