# L1-C evidence — dismissal versus archive; email edit metadata

Task / spec sections / ACs: L1-C in `docs/implementation-specs/active/2026-11-30-local-only-hatch.md` §10 (with §12 boundaries and §13 stop conditions). User delete and auto-archive are distinguishable; `unarchive_job` does not restore a dismissed row; `follow_up_emails.user_edits` records text-free edit metadata on changing PATCHes and is left alone otherwise. No schema change.

Baseline SHA → head SHA: `e2b8ea25d284ac35dcafef93fba1aae527b121e4` (`origin/main`, fetched) → the single commit on `decision/l1-c-dismissal-archive` with message `feat(jobs): tell dismissal from archive and record email edits as metadata` (its own hash is reported in the hand-off because a commit cannot embed its own SHA).

OpenCode version · model ID · effort · switches (with reasons): `opencode v2.6.7`; model ID `opencode-go/deepseek-v4.1-flash`; effort not exposed to the agent; no model switch.

Claude Code RED commit (HA only) and untouched-tests check output: not applicable (L1-C is not HA). No protected test or protected document was edited; L1-A and L1-B had already merged on `origin/main` at the baseline.

Files changed (one line each: responsibility):

- `backend/app/repositories/job_repository.py` — `soft_delete` sets `sync_status="dismissed"` alongside `is_active=False`.
- `backend/app/services/archive_service.py` — `unarchive_job` refuses a dismissed row with 409; auto-archive still sets `sync_status="archived"` (unchanged).
- `backend/app/routers/emails.py` — `update_email` records metadata-only `user_edits` when a field actually changes, including `body_change_ratio`, `edits` count and UTC ISO timestamp; no raw subject/body text is written or logged.
- `backend/tests/test_services/test_l1c_dismissal_archive.py` (new) — three named dismissal/archive tests.
- `backend/tests/test_routers/test_l1c_email_edit_metadata.py` (new) — two named email PATCH metadata tests, including text-free assertions over `user_edits`, captured logs and `AgentEvent` payloads.
- `docs/implementation-reports/decision-layer/L1-C-evidence.md` — this report.

Unarchive choice (spec L1-C):

- Chose **refuse with 409** rather than ignore. `unarchive_job` reads the row's `sync_status`; a dismissed row raises `HTTPException(status_code=409, detail="Dismissed jobs cannot be unarchived.")`, which the existing `POST /api/jobs/{id}/unarchive` route propagates as its conflict error without editing `routers/jobs.py` (outside the listed files). A missing row still returns `False` → 404; an archived row still restores with `sync_status="pending"`.
- The existing route's success path returns `None` against `response_model=dict[str, str]` at baseline (pre-existing, outside the listed files); the dismissed path now refuses before that serialization point. Recorded under known limits.

RED: test names and failure output (short):

Command: `cd backend && /home/asoni/.venvs/hatch-p312/bin/python -m pytest -q --no-cov --tb=line tests/test_services/test_l1c_dismissal_archive.py tests/test_routers/test_l1c_email_edit_metadata.py`

Result: `4 failed, 1 passed` (exit 1).

```text
tests/test_services/test_l1c_dismissal_archive.py::test_user_delete_marks_job_dismissed FAILED
  AssertionError: assert 'pending' == 'dismissed'
tests/test_services/test_l1c_dismissal_archive.py::test_auto_archive_marks_job_archived PASSED
tests/test_services/test_l1c_dismissal_archive.py::test_unarchive_does_not_restore_dismissed_job FAILED
  baseline restored the row instead of refusing; route then raised ResponseValidationError (no 409)
tests/test_routers/test_l1c_email_edit_metadata.py::test_email_patch_records_edit_metadata_without_text FAILED
  assert None is not None   (user_edits never written)
tests/test_routers/test_l1c_email_edit_metadata.py::test_email_patch_without_change_leaves_user_edits FAILED
  assert None is not None   (changing PATCH wrote no user_edits)
```

`test_auto_archive_marks_job_archived` passed before implementation because `archive_old_jobs` already wrote `sync_status="archived"` at baseline; it is retained as the guard for the unchanged half of the rule. Tests use synthetic data only and reload rows from the database (`expire_all()` + `SELECT`) before assertions.

GREEN: commands, exit codes, counts:

- Focused L1-C tests: `cd backend && /home/asoni/.venvs/hatch-p312/bin/python -m pytest -q --no-cov tests/test_services/test_l1c_dismissal_archive.py tests/test_routers/test_l1c_email_edit_metadata.py` → exit 0, `5 passed in 2.20s` (rerun after narrowing the test's log capture to the `app` logger at DEBUG; code unchanged).
- Repositories/services/routers: `cd backend && /home/asoni/.venvs/hatch-p312/bin/python -m pytest -q --no-cov tests/test_repositories tests/test_services tests/test_routers` → exit 0, `2131 passed, 15 warnings in 336.24s` (5m36s).
- Runtime: `cd backend && /home/asoni/.venvs/hatch-p312/bin/python -m pytest -q --no-cov tests/runtime` → exit 0, `483 passed in 191.04s` (3m11s).

Checks:

- `cd backend && /home/asoni/.venvs/hatch-p312/bin/ruff check app/repositories/job_repository.py app/services/archive_service.py app/routers/emails.py tests/test_services/test_l1c_dismissal_archive.py tests/test_routers/test_l1c_email_edit_metadata.py` → `All checks passed!` (exit 0).
- `cd backend && /home/asoni/.venvs/hatch-p312/bin/alembic heads` → `e90adf0b2043 (head)` (exit 0).
- `cd /tmp/opencode/l1-c && git diff --check` → no output (exit 0).
- `cd /tmp/opencode/l1-c && /home/asoni/.venvs/hatch-p312/bin/python scripts/check_docs.py` → `Documentation validation passed.` (exit 0).

Regressions run:

- `tests/test_repositories`, `tests/test_services`, `tests/test_routers`: `2131 passed`.
- `tests/runtime`: `483 passed`.
- No pre-existing failures in these directories in this worktree; `backend/app/templates/node_modules` was linked from the checkout for the runtime suite (untracked symlink, removed before commit).

Model calls in tests: none / fake — email PATCH re-renders HTML through the existing Jinja template; no LLM call or network request is made. No port 3000/8000/8080/8081/8082/8090 was contacted.

Privacy / deletion / fencing evidence:

- Synthetic fixtures only (`example.invalid` URLs, synthetic sentinel strings). No `data/`, `.env*`, `${HATCH_HOME}`, real CV, transcript or recording was read or written.
- `test_email_patch_records_edit_metadata_without_text` asserts the serialized `user_edits` contains only `{"fields", "body_change_ratio", "edits", "last_edited_at"}`, and that old/new subject and body sentinels appear in neither `user_edits`, captured `app` logger output at DEBUG, nor `AgentEvent.payload` rows.
- No event is emitted by `update_email`; metadata stores field names, a float ratio, an integer count and a UTC ISO timestamp only.

Migration: heads before/after, downgrade/upgrade result:

- No schema change and no migration. `alembic heads`: before `e90adf0b2043 (head)`; after `e90adf0b2043 (head)` — one head.

Not run / known limits:

- `POST /api/jobs/{id}/unarchive` success path returns `None` while declared `response_model=dict[str, str]` (pre-existing; `routers/jobs.py` is outside the allowed files). Dismissed rows now return 409 before serialization; archived-row restore still hits the pre-existing response-validation issue in that route, while `unarchive_job` itself restores archived rows as before.
- `archive_old_jobs` uses a timezone-aware cutoff against naive `scraped_at`; when an old `JobPosting` is tracked in the same SQLAlchemy session, SQLAlchemy's synchronize evaluation raises `TypeError: can't compare offset-naive and offset-aware datetimes`. This is pre-existing and untouched; the test expunges tracked rows first, matching the production route's fresh session, and the test passes.
- L1-D documentation (`DECISION_LAYER.md`, `AI_ARCHITECTURE.md`, `DATA_AND_STORAGE.md`) was not started; it comes later per the spec.
- No label provenance (L1-A) or scoring code was touched. No schema change, no new dependency, no push.

Ready for review: yes — five named tests pass, the five focused plus repositories/services/routers and runtime suites pass, ruff/alembic/diff-check/docs checks pass, and the unarchive choice is documented and tested. Do not push; owner reviews and pushes.
