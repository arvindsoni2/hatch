# L1-F evidence — watchlist imports leave match_score to the scorer

Task / spec sections / ACs: L1-F follow-up to L1-A in `docs/implementation-specs/active/2026-11-30-local-only-hatch.md` §10 and the "L1 done when" list: only the scorer writes `match_score`. Fixed so watched-company imports no longer write the watchlist threshold into `match_score`.

Baseline SHA → head SHA: `6546f94fc47e0fd246a0521b89adf01889e98766` (`origin/main`, fetched) → this implementation commit on `decision/l1-f-watchlist-score`.

OpenCode version · model ID · effort · switches (with reasons): harness-reported `opencode-go/deepseek-v4.1-flash`; no model switch.

Claude Code RED commit (HA only) and untouched-tests check output: not applicable (L1-F is not HA).

Files changed:

- `backend/app/services/company_watchlist.py` — removed `match_score=item.min_match_score` from the imported `JobPosting(...)` constructor; `min_match_score` column, schema and API are unchanged.
- `backend/tests/test_routers/test_company_watchlist.py` — added `test_watchlist_import_does_not_write_match_score` with a synthetic watchlist item (`min_match_score=65`) and a stubbed `discover_roles_for_item`.
- `docs/implementation-reports/decision-layer/L1-F-evidence.md` — this report.

No `docs/architecture/DECISION_LAYER.md` change was needed: the L1-A line already states only the scorer writes `match_score`.

RED: test names and failure output (short):

Command: `cd backend && python -m pytest -q --no-cov tests/test_routers/test_company_watchlist.py::test_watchlist_import_does_not_write_match_score`

Result: `1 failed in 0.55s` (exit 1).

```text
>       assert job.match_score is None
E       assert 65.0 is None
E        +  where 65.0 = <app.models.job.JobPosting object at ...>.match_score
```

The imported job carried the watchlist threshold (`65.0`) as its fit score.

GREEN: commands, exit codes, counts:

```text
$ cd backend && python -m pytest -q --no-cov tests/test_routers/test_company_watchlist.py
4 passed in 1.29s
exit 0
```

L1 named tests (`pytest -k` with the names listed in spec §10 across `tests/test_services tests/test_routers tests/test_agents tests/test_migrations`):

```text
35 passed, 2908 deselected in 27.04s
exit 0
```

Checks:

- `ruff check backend/app/services/company_watchlist.py backend/tests/test_routers/test_company_watchlist.py` → `All checks passed!` (exit 0).
- `python scripts/check_docs.py` → `Documentation validation passed.` (exit 0).
- `git diff --check` → no output (exit 0).

Regressions run:

- `tests/test_routers/test_company_watchlist.py`: 4 passed.
- L1 named tests from §10 (L1-A, L1-B, L1-C, L1-E, migration round-trip): 35 passed, 2908 deselected.

Model calls in tests: none / fake — `discover_roles_for_item` is stubbed; no model call or network request was made.

Privacy / deletion / fencing evidence: synthetic fixture only (`example.invalid` URL, synthetic watchlist item and role). No `data/`, `.env*`, `${HATCH_HOME}`, real CV, transcript or recording was read. No port 3000/8000/8080/8081/8082/8090 was used.

Migration: none — no schema change; `min_match_score` column, schema and API unchanged.

Not run / known limits:

- No full backend suite was run; the focused watchlist file and all named §10 L1 tests passed.
- `match_score` remains writable only by the scorer path; `get_jobs_awaiting_scoring` now includes the imported unscored job.

Ready for review: yes — RED then GREEN, all requested checks pass.
