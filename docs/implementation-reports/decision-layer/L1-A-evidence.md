# L1-A evidence — label provenance and one owner per label

Task / spec sections / ACs: L1-A (§10), with §2.2 DL5 and DL6, §12 boundaries and §13 stop conditions. One owner per label: user > rules (non-`unknown`) > classifier; the classifier selects on `classified_at`, records `label_sources` and keeps `match_reasons` / `red_flags`; only the scorer writes `match_score`.

Baseline SHA → head SHA: `8ef88fc19ecc369d829a11474ac6b75ffe48858a` (`origin/main`) → `4d12e418d60161c0bfe4747c4293a8536232e49f` (implementation commit on `decision/l1-a-label-provenance`; the wording of this report is in the follow-up docs commit).

OpenCode version · model ID · effort · switches (with reasons): opencode `2.5.1`; model ID `opencode-go/deepseek-v4.1-flash`; effort not exposed to the agent; no model switch.

Claude Code RED commit (HA only) and untouched-tests check output: not applicable (L1-A is not HA). No `PN-red.md` exists for L1-A.

Files changed (one line each: responsibility):

- `backend/app/models/job.py` — adds nullable `label_sources` (JSON) and `classified_at` (DateTime); pure helpers for label precedence, rule sources and precedence-aware writes.
- `backend/app/schemas/job.py` — `JobPostingRead` exposes `label_sources` and `classified_at`.
- `backend/app/repositories/job_repository.py` — create records rule-derived label sources; PATCH marks edited labels `user`; selection methods renamed to `get_jobs_awaiting_classification` (`classified_at IS NULL`) and `get_jobs_awaiting_scoring` (no `job_scores` row or `match_score IS NULL`).
- `backend/app/services/job_classifier.py` — selects on `classified_at IS NULL`, applies labels only when their stored precedence is lower, sets `classified_at`, keeps writing `match_reasons` and `red_flags`, never writes `match_score`.
- `backend/app/routers/jobs.py` — `POST /api/jobs/rescore-unscored` uses `get_jobs_awaiting_scoring`; selection is independent of classification.
- `backend/alembic/versions/20261212_1501_e90adf0b2043_add_label_provenance_to_job_postings.py` — one migration adding both columns with the §10 backfill; downgrade drops both.
- `backend/tests/test_services/test_job_classifier.py` — five named classifier tests plus the updated existing classifier integration test.
- `backend/tests/test_routers/test_jobs_router.py` — PATCH provenance/read-model test and rescore-selection test.
- `backend/tests/test_services/test_job_service.py` — create path records `rules` sources and stores no provenance for `unknown`.
- `backend/tests/test_migrations/test_label_provenance_migration.py` — disposable-SQLite round trip (upgrade → downgrade → upgrade) and synthetic backfill.

RED: test names and failure output (short):

Command: `cd backend && python -m pytest -q --no-cov --tb=line tests/test_services/test_job_classifier.py tests/test_routers/test_jobs_router.py tests/test_services/test_job_service.py tests/test_migrations/test_label_provenance_migration.py`

Result: `10 failed, 36 passed`. Failures were the eight named tests plus the updated existing classifier test and the new create-provenance test, failing for the expected reason: `TypeError: 'classified_at' is an invalid keyword argument for JobPosting`, `AttributeError: 'JobPostingRead' object has no attribute 'label_sources'`, `KeyError: 'label_sources'`, and `expected one revision named 'add label provenance to job postings'` (0 matches).

GREEN: commands, exit codes, counts:

- Focused L1-A files: `python -m pytest -q --no-cov tests/test_services/test_job_classifier.py tests/test_routers/test_jobs_router.py tests/test_services/test_job_service.py tests/test_migrations/test_label_provenance_migration.py` → exit 0, `46 passed`.
- New/touched files plus runtime and scorer regressions: same four paths plus `tests/runtime tests/test_agents/test_scorer_agent.py tests/test_services/test_async_job_service.py` → exit 0, `546 passed`.

Regressions run:

- `tests/test_integration/test_scoring_calibration.py tests/test_tools/test_local_scorer.py tests/test_tools/test_semantic_scorer.py tests/test_routers/test_scoring_router.py tests/test_job_url_importer_pr10.py tests/test_models/test_async_job.py` → exit 0, `37 passed`.
- `tests/runtime` alone → exit 0, `483 passed` (after linking the worktree to the checkout's ignored `backend/app/templates/node_modules`; without it the CV render tests fail on a missing Node module, unrelated to L1-A).

Model calls in tests: fake / live (live only in P3 bench): fake — `get_triage_model` is mocked; no model server is contacted.

Privacy / deletion / fencing evidence: synthetic fixtures only. No `data/`, `.env*`, `${HATCH_HOME}`, real CV, transcript or recording was read. The migration only nulls `match_score` values with no `job_scores` row (classifier-written under the old behaviour); it does not change user-entered values. `match_score` is not editable through `JobPostingUpdate`.

Migration: heads before/after, downgrade/upgrade result:

- Before: `6e209652647a (head)`. After: `e90adf0b2043 (head)` — one head.
- On a disposable SQLite database seeded with synthetic rows: upgrade added both nullable columns, `classified_at` was backfilled from `updated_at`, and the two classifier-written `match_score` values (no `job_scores` row) were cleared. **Backfill count on the synthetic seed: 2.** A score with a `job_scores` row and a row with no score were left unchanged.
- Downgrade to `6e209652647a` dropped both columns; a second upgrade re-added them and cleared nothing (count 0).

Review fix — 12 December 2026:

Finding (High): a pre-L1-A row (`label_sources` NULL, `classified_at` NULL after the migration) with `ir35_status="outside"` ended as `ir35_status="unknown"` after one `JobClassifier.run_pending`. `label_precedence` returned 0 for a known value with no recorded source, so the classifier replaced it even with `unknown`. Before L1-A these scored jobs were never re-classified.

RED: the three new classifier tests, with the precedence fix absent:

```text
$ cd backend && python -m pytest -q --no-cov \
    tests/test_services/test_job_classifier.py::test_classifier_keeps_known_label_with_unknown_source \
    tests/test_services/test_job_classifier.py::test_classifier_never_replaces_known_label_with_unknown \
    tests/test_services/test_job_classifier.py::test_classifier_fills_unknown_label_on_legacy_row
1 failed, 2 passed
FAILED tests/test_services/test_job_classifier.py::test_classifier_keeps_known_label_with_unknown_source
  assert 'inside' == 'outside'
```

GREEN after the fix:

```text
$ cd backend && python -m pytest -q --no-cov <the same three tests>
3 passed
$ cd backend && python -m pytest -q --no-cov <the four focused L1-A files>
49 passed
$ cd backend && python -m pytest -q --no-cov tests/runtime
482 passed, 1 skipped
```

Fix: `models/job.py` only. A known value with no recorded source ranks as `rules`; a non-user writer skips a field when its new value is unknown/empty and the current value is known. No other behaviour change.

After upgrade, the classifier makes one pass over existing active jobs and only fills unknown labels; known labels with no recorded source are kept.

Checks:

- `ruff check` on the changed Python files → `All checks passed!`
- `alembic heads` → `e90adf0b2043 (head)`
- `python scripts/check_docs.py` → `Documentation validation passed.` (exit 0).
- `git diff --check` → no output (exit 0).

Not run / known limits:

- `JobPostingUpdate` still exposes only `ir35_status` among the four labels (pre-existing API surface); the repository marks any of the four `user` if a future update field is added.
- Rows created before this change have no `label_sources`; a known value now ranks as `rules`, so the first classifier pass keeps it and only fills unknown or empty labels. The migration intentionally does not guess sources because a legacy PATCH edit cannot be told apart from a rule value.
- `JobClassifier.run_pending` keeps its name because `scrapers/scheduler.py` (outside §10's file list) calls it; selection was moved into the explicitly named repository method, and the docstring states the selection.
- No scraper file was changed: `JobRepository.create` is the only create path and records the rules source for known labels.

Ready for review: yes — focused, runtime and scorer regressions pass, the migration round trip is proven on a disposable database, and the only touched test change updates an assertion that contradicted §10 (classifier wrote `match_score`).
