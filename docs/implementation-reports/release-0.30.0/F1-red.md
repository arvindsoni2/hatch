# F1 RED report — onboarding finalization lock states

Task: release 0.30.0, F1 (high-assurance). Branch `release-030/f1-onboarding-finalize`, base `e0e0d053e83cebf9e190407ac2001aa752b8b418`.
RED commit: `25735a87882ad6ead0e4da005e4efbaf9fb373d5`.

## Test files OpenCode must not edit

- `backend/tests/test_onboarding_finalize_lock_states.py`
- `frontend/src/__tests__/onboarding/finalize-errors.test.tsx`

## Observed results on the RED commit

Backend: `python -m pytest -q --no-cov tests/test_onboarding_finalize_lock_states.py` gives 4 failed, 2 passed.

| Test | Result | Failure |
|---|---|---|
| `test_finalize_completes_when_password_configured_before_onboarding` | FAIL | `409 {"detail":{"code":"password_not_configured",...}}` |
| `test_finalize_completes_for_password_set_before_onboarding_state_existed` | FAIL | `OnboardingFinalizationError: Protect the workspace with a password before finalizing onboarding.` |
| `test_finalize_completes_when_password_comes_from_env` | FAIL | `409 password_not_configured` |
| `test_finalize_completes_when_app_lock_disabled` | FAIL | `409 password_not_configured` |
| `test_finalize_rejects_when_lock_enabled_and_no_password` | PASS | Guard. It must stay green. It fails if the password check is removed. |
| `test_finalize_after_password_setup_still_completes` | PASS | Guard for the existing path. |

Frontend: `npx vitest run src/__tests__/onboarding/finalize-errors.test.tsx` gives 1 failed, 1 passed.

| Test | Result | Failure |
|---|---|---|
| `completes onboarding when the lock was configured before onboarding` | PASS | Guard for the page path once the backend accepts finalization. |
| `shows the error message and no retry button for a non-password finalization error` | FAIL | `expected document not to contain element, found <button` ("Retry finalization") |

`ruff check`, `eslint` and `tsc --noEmit` are clean on both files.

## Spec and code mismatches found

1. **Another trigger.** `OnboardingService.mark_in_progress` moves `finalization_pending` back to `in_progress`. A user who sets the password and then steps back in the wizard hits the same 409 loop. The first backend test covers this.
2. **HTTP status.** When the lock is enabled and no password exists, the HTTP request never reaches the service: the app-lock middleware returns 423 (existing test `test_finalize_requires_password_gate`). The 409 `password_not_configured` is the service-level guard, so the guard test calls the service directly.
3. **Copy.** The review button always reads "Continue to protect workspace", even when no password step follows. This is copy, not F1 behaviour; it is proposed for F4.

## Assumed interfaces

| Interface | File | Notes |
|---|---|---|
| `OnboardingService(db).finalize(finalization_id: str, profile_data: dict) -> OnboardingState` | `backend/app/services/onboarding_service.py` | Signature unchanged. Password presence is read inside the service: `settings.HATCH_APP_LOCK_ENABLED` is false, or `await AppLockService(db).configured_source() != "none"`. No client-supplied flag. |
| `OnboardingFinalizationError.code`, `.status_code` | same | Existing. Still `password_not_configured`, 409 when the lock is enabled and no password exists. |
| `OnboardingService(db).status()` returns a row with `.status` | same | Existing. |
| `ApiError.code` carries `detail.code` from a structured FastAPI error | `frontend/src/lib/api.ts` | Delivered by F2, which merges first. The page branches on `code === "password_not_configured"`. |
| The review step shows the error in `role="alert"` | `frontend/src/components/onboarding/StepReview.tsx` | Existing. |
| "Retry finalization" appears only when a retry can succeed | `frontend/src/app/onboarding/page.tsx` | It is never shown for any other error code. |
