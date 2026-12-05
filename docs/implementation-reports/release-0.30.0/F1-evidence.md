# F1 evidence — onboarding finalization when no password step is needed

Task: 0.30.0 F1, spec §4 F1. Branch: `release-030/f1-onboarding-finalize`.
RED commit: `25735a87882ad6ead0e4da005e4efbaf9fb373d5`. Merge of `origin/main` (F2): `7590e8aab1633b2c2ae6f9251362d3ba5c662710`.

OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; no model switch. The launch spec was not staged.

## Files changed

- `backend/app/services/onboarding_service.py` — `finalize` accepts `not_started`, `in_progress` or `finalization_pending` when the lock is off or a password is configured; otherwise it keeps the 409 `password_not_configured` guard before any profile write.
- `frontend/src/app/onboarding/page.tsx` — the catch block branches on `ApiError.code`; only `password_not_configured` with `passwordRequired` opens the password step, every other error stays on review with the existing alert, and the catch no longer marks the password as configured.
- `docs/implementation-reports/release-0.30.0/F1-evidence.md` — this report.

No router, middleware, `mark_in_progress`, `mark_password_configured`, complete/idempotency, conflict or write-mismatch code changed.

## RED runs before the fix

Backend:

```text
$ python -m pytest -q --no-cov tests/test_onboarding_finalize_lock_states.py
FAILED tests/test_onboarding_finalize_lock_states.py::test_finalize_completes_when_password_configured_before_onboarding
FAILED tests/test_onboarding_finalize_lock_states.py::test_finalize_completes_for_password_set_before_onboarding_state_existed
FAILED tests/test_onboarding_finalize_lock_states.py::test_finalize_completes_when_password_comes_from_env
FAILED tests/test_onboarding_finalize_lock_states.py::test_finalize_completes_when_app_lock_disabled
4 failed, 2 passed in 1.91s
```

Frontend:

```text
$ npx vitest run src/__tests__/onboarding/finalize-errors.test.tsx
 FAIL  ... expect(screen.queryByRole("button", { name: /retry finalization/i })).not.toBeInTheDocument()
 Test Files  1 failed (1)
      Tests  1 failed | 1 passed (2)
```

The failing case found the old "Retry finalization" button for a non-password finalization error.

## GREEN runs after the fix

```text
$ python -m pytest -q --no-cov tests/test_onboarding_finalize_lock_states.py tests/test_routers/test_setup_onboarding.py
12 passed in 8.00s
```

```text
$ python -m pytest -q --no-cov tests/ -k "onboarding or app_lock"
73 passed, 4378 deselected in 34.81s

$ ruff check app/services/onboarding_service.py
All checks passed!
```

```text
$ npx vitest run src/__tests__/onboarding/finalize-errors.test.tsx
 Test Files  1 passed (1)
      Tests  2 passed (2)

$ npx vitest run
 Test Files  124 passed (124)
      Tests  776 passed (776)

$ npm run type-check
exit 0

$ npm run lint
0 errors, 1 warning (existing react-hooks/exhaustive-deps in AnswerTimer.tsx)
exit 0
```

```text
$ python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
exit 0
```

## Protected-file check

```text
$ git diff --name-only 25735a8..HEAD -- backend/tests/test_onboarding_finalize_lock_states.py frontend/src/__tests__/onboarding/finalize-errors.test.tsx
(no output)
```

The working tree also has no changes to either RED test file.

## Password state

`finalize` reads password presence inside the service: it allows finalization when `HATCH_APP_LOCK_ENABLED` is false, or when `await AppLockService(self._db).configured_source() != "none"`; otherwise it raises the existing 409 `password_not_configured` before writing `profile.yaml`. No client-supplied flag is read.
