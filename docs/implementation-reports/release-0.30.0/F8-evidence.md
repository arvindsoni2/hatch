# F8 evidence — keep URL query strings out of traces and access logs

Task: owner-approved on 8 December 2026 as an addition to the 0.30.0 spec,
option A (in chat). The spec file is unchanged; this report cites that approval,
as `F7-evidence.md` does.
Branch: `release-030/f8-query-string-privacy`.
Base: `f469e3a09635366c5a376c35d5e0f25bd36b0ce8` (`origin/main`).

OpenCode `2.4.5`; model `opencode-go/deepseek-v4.1-flash`; no model switch. The
launch spec was not staged.

## Files changed

- `backend/app/observability/runtime.py` — `strip_query_from_server_span` and the
  `server_request_hook` argument in `instrument_fastapi_app`.
- `backend/app/observability/logging.py` — `AccessLogQueryFilter` and
  `install_access_log_query_filter`.
- `backend/app/main.py` — calls `install_access_log_query_filter()` in
  `create_app`, before telemetry initializes and regardless of its status.
- `backend/tests/test_observability/test_fastapi_integration.py` — expected hook
  in the instrumentation kwargs, the real-SDK request-span test, and the hook
  unit test.
- `backend/tests/test_observability/test_logging.py` — four access-log filter
  tests.
- `docs/operations/OBSERVABILITY.md` — privacy paragraph says request spans and
  the access log keep method, path, route and status but not the query string.
- `docs/implementation-reports/release-0.30.0/F8-evidence.md` — this report.

No other file changed. The access log stays on.

## Optional extras

The venv used `backend/requirements-dev.txt` and
`backend/requirements-observability.txt` with `backend/constraints.txt`
(`--extra-index-url https://download.pytorch.org/whl/cpu` for the CPU torch
constraint). `test_server_span_drops_query_string` ran and passed, not skipped.

The CI test job installs `requirements-dev.txt` only, not the observability
extras. There, the real-SDK test skips through `find_spec`; the other six new
tests (the kwargs assertion plus five filter/hook tests) run.

## RED run before the implementation

```text
$ python -m pytest -q --no-cov tests/test_observability/test_fastapi_integration.py tests/test_observability/test_logging.py
FAILED tests/test_observability/test_fastapi_integration.py::test_fastapi_instrumentation_uses_explicit_providers_and_no_headers
FAILED tests/test_observability/test_fastapi_integration.py::test_server_span_drops_query_string
FAILED tests/test_observability/test_fastapi_integration.py::test_query_hook_covers_stable_http_attributes
FAILED tests/test_observability/test_logging.py::test_access_log_filter_drops_query_string
FAILED tests/test_observability/test_logging.py::test_access_log_filter_installed_once
FAILED tests/test_observability/test_logging.py::test_access_log_filter_leaves_other_records
FAILED tests/test_observability/test_logging.py::test_create_app_installs_access_log_filter
7 failed, 8 passed in 0.77s
```

The request-span test failed on the raw query string in the completed span:

```text
E  AssertionError: assert 'synthetic-search-text' not in 'http://test...-search-text'
E    'synthetic-search-text' is contained here:
E      http://testserver/api/items/x?search=synthetic-search-text
```

The hook test and the three new filter tests raised `AttributeError` because the
names did not exist yet; `test_create_app_installs_access_log_filter` failed its
assertion. The kwargs test failed because `server_request_hook` was absent.

## GREEN run after the implementation

```text
$ python -m pytest -q --no-cov tests/test_observability/test_fastapi_integration.py tests/test_observability/test_logging.py -vv
tests/test_observability/test_fastapi_integration.py::test_create_app_initializes_and_instruments_telemetry_once PASSED
tests/test_observability/test_fastapi_integration.py::test_fastapi_instrumentation_uses_explicit_providers_and_no_headers PASSED
tests/test_observability/test_fastapi_integration.py::test_fastapi_instrumentation_failure_is_degraded_and_fail_open PASSED
tests/test_observability/test_fastapi_integration.py::test_server_span_drops_query_string PASSED
tests/test_observability/test_fastapi_integration.py::test_query_hook_covers_stable_http_attributes PASSED
tests/test_observability/test_fastapi_integration.py::test_health_exposes_only_telemetry_status[disabled] PASSED
tests/test_observability/test_fastapi_integration.py::test_health_exposes_only_telemetry_status[active] PASSED
tests/test_observability/test_fastapi_integration.py::test_health_exposes_only_telemetry_status[degraded] PASSED
tests/test_observability/test_logging.py::test_trace_context_filter_supplies_safe_defaults PASSED
tests/test_observability/test_logging.py::test_log_correlation_is_optional_and_fail_open PASSED
tests/test_observability/test_logging.py::test_trace_context_filter_preserves_injected_ids PASSED
tests/test_observability/test_logging.py::test_access_log_filter_drops_query_string PASSED
tests/test_observability/test_logging.py::test_access_log_filter_installed_once PASSED
tests/test_observability/test_logging.py::test_access_log_filter_leaves_other_records PASSED
tests/test_observability/test_logging.py::test_create_app_installs_access_log_filter PASSED
15 passed in 0.52s
```

`test_server_span_drops_query_string` exists only in this backend test tree; the
request goes through a `TestClient`, never a live container port.

## Mutations

Each mutation was applied, the named test run, and the code restored.

1. Dropped `server_request_hook` from `instrument_app`:
   `test_fastapi_instrumentation_uses_explicit_providers_and_no_headers` and
   `test_server_span_drops_query_string` failed; the latter reported the raw
   `http://testserver/api/items/x?search=synthetic-search-text` attribute.
2. Removed the `url.query` branch:
   `test_query_hook_covers_stable_http_attributes` failed with
   `'synthetic-search-text' is contained here: search=synthetic-search-text`.
3. Removed the `install_access_log_query_filter()` call from `create_app`:
   `test_create_app_installs_access_log_filter` failed its assertion.
4. Made `AccessLogQueryFilter.filter` return `False`:
   `test_access_log_filter_drops_query_string` and
   `test_access_log_filter_leaves_other_records` failed.

The reverted tree has no diff in those hunks; `git status --short` lists only
the files above.

## Checks

```text
$ ruff check app/ tests/
All checks passed!

$ python -m pytest -q --no-cov tests/test_observability tests/test_tools
166 passed, 4 warnings in 18.62s

$ python -m pytest -q --no-cov
4457 passed, 19 warnings in 837.97s (0:13:57)

$ python -m pytest -q --no-cov tests/runtime
483 passed in 118.17s (0:01:58)

$ python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
exit 0
```

`npm ci` ran in `backend/app/templates` before the full suite (0
vulnerabilities). `test_server_span_drops_query_string` also ran alone with
`-rs` and passed without a skip marker.
