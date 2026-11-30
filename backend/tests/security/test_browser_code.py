"""H5 browser-code backend boundary tests."""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.models.job import JobPosting
from app.repositories.job_repository import JobRepository
from app.schemas.job import JobPostingCreate
from app.services.safe_urls import safe_http_url

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize(
    "value",
    [
        "https://example.test/job",
        "http://example.test/job",
    ],
)
def test_safe_http_url_accepts_http_and_https(value: str) -> None:
    assert safe_http_url(value) == value


@pytest.mark.parametrize(
    "value",
    [
        "javascript:alert(1)",
        "JAVASCRIPT:alert(1)",
        " javascript:alert(1)",
        "\tjavascript:alert(1)",
        "\njavascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "vbscript:msgbox(1)",
        "//evil.example/job",
        "file:///etc/passwd",
        "manual://internal",
        "",
        None,
    ],
)
def test_safe_http_url_rejects_everything_else(value: object) -> None:
    assert safe_http_url(value) is None


@pytest.mark.asyncio
async def test_job_repository_rejects_non_http_urls(db_session) -> None:
    repo = JobRepository(db_session)

    with pytest.raises(ValueError):
        await repo.create(
            JobPostingCreate(
                title="Unsafe role",
                url="javascript:alert(1)",
                source="synthetic",
            )
        )

    assert await db_session.scalar(select(func.count(JobPosting.id))) == 0


@pytest.mark.asyncio
async def test_manual_application_route_rejects_non_http_job_url(
    client, db_session
) -> None:
    response = await client.post(
        "/api/applications/manual",
        json={
            "job_title": "Unsafe role",
            "company_name": "Example",
            "job_url": "javascript:alert(1)",
        },
    )

    assert response.status_code == 422
    assert await db_session.scalar(select(func.count(JobPosting.id))) == 0


@pytest.mark.asyncio
async def test_job_import_save_rejects_non_http_final_url(
    client, db_session
) -> None:
    response = await client.post(
        "/api/jobs/import-url/save",
        json={
            "draft": {
                "source_url": "https://example.test/job",
                "final_url": "javascript:alert(1)",
                "title": "Unsafe role",
            },
            "next_action": "save_as_job_only",
        },
    )

    assert response.status_code == 422
    assert await db_session.scalar(select(func.count(JobPosting.id))) == 0


@pytest.mark.asyncio
async def test_tailor_manual_application_rejects_non_http_job_url(db_session) -> None:
    from app.services.tailor_service import TailorService

    with pytest.raises(ValueError):
        await TailorService()._create_manual_application(
            "Unsafe role",
            "Example",
            "javascript:alert(1)",
            "Synthetic description",
            db_session,
        )

    assert await db_session.scalar(select(func.count(JobPosting.id))) == 0


@pytest.mark.asyncio
async def test_backend_serves_enforced_csp_header(client) -> None:
    from app.main import _CSP_BASE

    response = await client.get("/api/health")

    assert response.headers["content-security-policy"] == _CSP_BASE
    assert "content-security-policy-report-only" not in response.headers


def test_frontend_and_backend_csp_base_do_not_drift() -> None:
    from app.main import _CSP_BASE

    frontend = (ROOT / "frontend/src/lib/csp.ts").read_text(encoding="utf-8")
    match = re.search(r'CSP_BASE\s*=\s*"([^"]+)"', frontend)
    assert match is not None
    assert match.group(1) == _CSP_BASE
