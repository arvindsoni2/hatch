"""Release 0.30.0 F1: onboarding finalization when no password step is needed.

Onboarding must finish when the app lock is disabled or a password is already
configured from any source. It must still refuse when the lock is enabled and
no password exists. All data is synthetic.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.services import profile_service
from app.services.app_lock_service import AppLockService
from app.services.onboarding_service import (
    OnboardingFinalizationError,
    OnboardingService,
)

pytestmark = pytest.mark.app_lock

FINALIZATION_ID = "5b0e8a3c-6f61-4c55-9a52-0d7f3c1e9b21"
PASSWORD = "fictional-pass-1"


@pytest.fixture
def profile_payload() -> dict:
    return {
        "locale": "uk",
        "candidate": {"name": "Fictional Candidate", "title": "Platform Engineer"},
        "search": {
            "target_roles": ["Fictional Upgrade Test Role"],
            "locations": [{"city": "Fictional City", "country": "GB"}],
        },
    }


@pytest.fixture
def profile_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "profile.yaml"
    monkeypatch.setattr(profile_service, "_DEFAULT_PROFILE_PATH", path)
    return path


async def _finalize(client: AsyncClient, profile: dict):
    return await client.post(
        "/api/setup/onboarding/finalize",
        json={"finalization_id": FINALIZATION_ID, "profile": profile},
    )


async def _onboarding_status(client: AsyncClient) -> str:
    response = await client.get("/api/app-lock/status")
    assert response.status_code == 200
    return response.json()["onboarding"]["status"]


def _saved_name(path: Path) -> str:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["candidate"]["name"]


@pytest.mark.asyncio
async def test_finalize_completes_when_password_configured_before_onboarding(
    client: AsyncClient,
    profile_payload: dict,
    profile_path: Path,
) -> None:
    """A password that already exists while onboarding is in progress.

    This is the state of a 0.1.0 install that set a password but never
    finished onboarding, and of a user who steps back after setting one.
    """
    setup = await client.post("/api/app-lock/setup", json={"password": PASSWORD})
    assert setup.status_code == 200
    progress = await client.post(
        "/api/setup/onboarding/progress", json={"step_id": "skills"}
    )
    assert progress.json()["onboarding"]["status"] == "in_progress"

    response = await _finalize(client, profile_payload)

    assert response.status_code == 200, response.text
    assert response.json()["onboarding"]["status"] == "complete"
    assert await _onboarding_status(client) == "complete"
    assert _saved_name(profile_path) == "Fictional Candidate"


@pytest.mark.asyncio
async def test_finalize_completes_for_password_set_before_onboarding_state_existed(
    db_session: AsyncSession,
    profile_payload: dict,
    profile_path: Path,
) -> None:
    """The password row exists and the onboarding row was never moved forward."""
    await AppLockService(db_session).setup(PASSWORD)
    await db_session.commit()

    state = await OnboardingService(db_session).finalize(FINALIZATION_ID, profile_payload)

    assert state.status == "complete"
    reloaded = await OnboardingService(db_session).status()
    assert reloaded.status == "complete"
    assert _saved_name(profile_path) == "Fictional Candidate"


@pytest.mark.asyncio
async def test_finalize_completes_when_password_comes_from_env(
    client: AsyncClient,
    profile_payload: dict,
    profile_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "HATCH_APP_PASSWORD", PASSWORD)
    unlock = await client.post("/api/app-lock/unlock", json={"password": PASSWORD})
    assert unlock.status_code == 200, unlock.text

    response = await _finalize(client, profile_payload)

    assert response.status_code == 200, response.text
    assert response.json()["onboarding"]["status"] == "complete"
    assert await _onboarding_status(client) == "complete"
    assert _saved_name(profile_path) == "Fictional Candidate"


@pytest.mark.asyncio
async def test_finalize_completes_when_app_lock_disabled(
    client: AsyncClient,
    profile_payload: dict,
    profile_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "HATCH_APP_LOCK_ENABLED", False)

    response = await _finalize(client, profile_payload)

    assert response.status_code == 200, response.text
    assert response.json()["onboarding"]["status"] == "complete"
    assert await _onboarding_status(client) == "complete"
    assert _saved_name(profile_path) == "Fictional Candidate"


@pytest.mark.asyncio
async def test_finalize_rejects_when_lock_enabled_and_no_password(
    db_session: AsyncSession,
    profile_payload: dict,
    profile_path: Path,
) -> None:
    """Service-level guard, below the HTTP lock middleware.

    The fix must read the configured password from AppLockService. Removing
    the password check must make this test fail.
    """
    with pytest.raises(OnboardingFinalizationError) as caught:
        await OnboardingService(db_session).finalize(FINALIZATION_ID, profile_payload)

    assert caught.value.code == "password_not_configured"
    assert caught.value.status_code == 409
    assert not profile_path.exists()
    reloaded = await OnboardingService(db_session).status()
    assert reloaded.status != "complete"


@pytest.mark.asyncio
async def test_finalize_after_password_setup_still_completes(
    client: AsyncClient,
    profile_payload: dict,
    profile_path: Path,
) -> None:
    setup = await client.post("/api/app-lock/setup", json={"password": PASSWORD})
    assert setup.json()["onboarding"]["status"] == "finalization_pending"

    response = await _finalize(client, profile_payload)

    assert response.status_code == 200, response.text
    assert await _onboarding_status(client) == "complete"
    assert _saved_name(profile_path) == "Fictional Candidate"
