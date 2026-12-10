# D4 evidence — backend minor-and-patch dependency group, httpx held at 0.28

- Branch: `release-030/d4-backend-deps`
- Base: `35604a48ed93db9caa46efe4359e7695c94d8eaa` (`origin/main` at start)
- Date: 10 December 2026
- PR inspected: #160, head `dd9d21ff041ae59ee026670646a060694c05be22` (`chore(deps): bump the minor-and-patch group across 1 directory with 27 updates`)
- Python 3.12.16. Fresh venv at `/tmp/opencode/d4-venv`.
- Replaces #160, which cannot install with httpx 0.29 and also carries three other impossible pins (below).
- Files changed: `backend/requirements.txt`, `backend/requirements-core.txt`,
  `backend/requirements-dev.txt`, `backend/requirements-browser.txt`,
  `backend/requirements-local-ai.txt`, `backend/requirements-observability.txt`,
  `backend/requirements-perception.txt`, `backend/constraints.txt`,
  `.github/dependabot.yml`, `scripts/tests/test_dependabot_config.py`,
  `backend/tests/test_tools/test_requirement_groups.py`, this evidence file.
  `requirements-test.txt` deliberately unchanged (httpx floor held). No
  application code changed.

## What was done

Every #160 update except the held pins was copied at exactly #160's version. The
constraints file was taken from #160 and then adjusted for the held pins and for
one stale pin that #160's Transformers update makes impossible.

The first install attempt with #160's constraints failed on three independent
conflicts:

1. `httpx==0.29.0` — `pytest-httpx 0.36.2` requires `httpx==0.28.*`. This is the
   owner decision: keep `httpx==0.28.1` and the `httpx>=0.27` test range until
   pytest-httpx supports 0.29.
2. `tenacity==9.2.1` — every current `google-genai` release, including the
   latest 3.9.0, requires `tenacity<9.2.0`. `google-genai 3.7.0` is the current
   constraint. Hold `tenacity==9.1.4`.
3. `mpmath==1.4.1` — `sympy 1.14.0` (the latest release) requires `mpmath<1.4`.
   Hold `mpmath==1.3.0`.

A fourth conflict appeared only after those three were held: `huggingface-hub==1.33.0`
conflicts with `transformers 5.26.0`, which requires `huggingface-hub>=2.4.0,<3.0`.
#160 did not update `huggingface-hub`, so its constraints were stale for its own
Transformers bump. The constraint is raised to the newest 2.x, `huggingface-hub==2.7.0`.
This is a required constraint repair, not a new direct dependency update.

With those changes the full install succeeds and `pip check` reports no broken
requirements. SQLAlchemy stays on 2.0.59 (2.1 held) and sentence-transformers stays
on 5.7.0 (`<6` held).

## Requirements files

| File | Change |
|---|---|
| requirements-browser.txt | playwright 1.65.2 → 1.65.3 |
| requirements-core.txt | uvicorn 0.54.0 → 0.56.0; sqlalchemy 2.0.58 → 2.0.59; pydantic-settings 2.16.3 → 2.16.4; rapidfuzz 3.14.6 → 3.14.7 |
| requirements-dev.txt | pytest-httpx 0.36.0 → 0.36.2 |
| requirements-local-ai.txt | transformers >=5.10.1,<6.0 → >=5.26.0,<6.0 |
| requirements-observability.txt | opentelemetry-api/sdk/exporter-otlp-proto-grpc 1.45.2 → 1.46.1; instrumentation-fastapi/logging 0.66b2 → 0.67b1 |
| requirements-perception.txt | tokenizers >=0.22.0,<=0.23.0 → <=0.23.3,>=0.23.3; transformers >=5.10.1,<6.0 → >=5.26.0,<6.0 |
| requirements-test.txt | unchanged: httpx>=0.27 (held) |
| requirements.txt | uvicorn, sqlalchemy, pydantic-settings, playwright, rapidfuzz and transformers as above; httpx stays 0.28.1 |

## Changed constraint pins

25 pins changed. None added or removed.

| Package | Old | New |
|---|---|---|
| httpcore2 | 2.18.0 | 2.18.1 |
| httpx2 | 2.18.0 | 2.18.1 |
| huggingface-hub | 1.33.0 | 2.7.0 |
| opentelemetry-api | 1.45.2 | 1.46.1 |
| opentelemetry-exporter-otlp-common | 0.66b2 | 0.67b1 |
| opentelemetry-exporter-otlp-proto-common | 1.45.2 | 1.46.1 |
| opentelemetry-exporter-otlp-proto-grpc | 1.45.2 | 1.46.1 |
| opentelemetry-instrumentation | 0.66b2 | 0.67b1 |
| opentelemetry-instrumentation-asgi | 0.66b2 | 0.67b1 |
| opentelemetry-instrumentation-fastapi | 0.66b2 | 0.67b1 |
| opentelemetry-instrumentation-logging | 0.66b2 | 0.67b1 |
| opentelemetry-proto | 1.45.2 | 1.46.1 |
| opentelemetry-sdk | 1.45.2 | 1.46.1 |
| opentelemetry-semantic-conventions | 0.66b2 | 0.67b1 |
| opentelemetry-util-http | 0.66b2 | 0.67b1 |
| playwright | 1.65.2 | 1.65.3 |
| pydantic-settings | 2.16.3 | 2.16.4 |
| pytest-httpx | 0.36.0 | 0.36.2 |
| rapidfuzz | 3.14.6 | 3.14.7 |
| sqlalchemy | 2.0.58 | 2.0.59 |
| tokenizers | 0.22.2 | 0.23.3 |
| transformers | 5.15.1 | 5.26.0 |
| uuid-utils | 0.19.0 | 0.20.0 |
| uvicorn | 0.54.0 | 0.56.0 |
| zstandard | 0.25.0 | 0.26.0 |

Held from #160, unchanged in `constraints.txt`:

| Package | Kept | Reason |
|---|---|---|
| httpx | 0.28.1 | pytest-httpx 0.36.2 requires `httpx==0.28.*` (owner decision) |
| tenacity | 9.1.4 | google-genai requires `tenacity<9.2.0` |
| mpmath | 1.3.0 | sympy 1.14.0 requires `mpmath<1.4` |

## Dependabot ignore

`.github/dependabot.yml` pip ecosystem now has:

```yaml
- dependency-name: httpx
  versions: [">=0.29"]
```

`scripts/tests/test_dependabot_config.py` asserts `">=0.29"` in the `httpx`
ignore set. Its existing `ignores()` helper already merged `versions` into the
per-package set, so no helper change was needed; every existing assertion is
kept.

`backend/tests/test_tools/test_requirement_groups.py` was updated for the new
canonical floor: Transformers 5.26.0 and tokenizers 0.23.3 (0.23.4 now rejected).
No application code changed.

## Checks

### Install

```text
$ python3.12 -m venv /tmp/opencode/d4-venv
$ /tmp/opencode/d4-venv/bin/pip install \
    -r backend/requirements.txt \
    -r backend/requirements-dev.txt \
    -r backend/requirements-observability.txt \
    -c backend/constraints.txt \
    --extra-index-url https://download.pytorch.org/whl/cpu
Successfully installed ... httpx-0.28.1 ... opentelemetry-api-1.46.1 ...
opentelemetry-sdk-1.46.1 ... playwright-1.65.3 ... pytest-httpx-0.36.2 ...
sqlalchemy-2.0.59 ... tokenizers-0.23.3 ... transformers-5.26.0 ...
uuid-utils-0.20.0 ... uvicorn-0.56.0 ... zstandard-0.26.0 ...
exit 0

$ pip check
No broken requirements found.
exit 0

$ /tmp/opencode/d4-venv/bin/python - <<'PY'  # selected installed versions
...
PY
opentelemetry-api==1.46.1
opentelemetry-sdk==1.46.1
opentelemetry-instrumentation-fastapi==0.67b1
opentelemetry-instrumentation-logging==0.67b1
httpx==0.28.1
pytest-httpx==0.36.2
transformers==5.26.0
tokenizers==0.23.3
sqlalchemy==2.0.59
pydantic-settings==2.16.4
uvicorn==0.56.0
playwright==1.65.3
rapidfuzz==3.14.7
tenacity==9.1.4
mpmath==1.3.0
huggingface-hub==2.7.0
uuid-utils==0.20.0
httpcore2==2.18.1
httpx2==2.18.1
zstandard==0.26.0

$ python -m pytest -q scripts/tests/test_dependabot_config.py
1 passed in 0.20s
exit 0
```

### `npm ci` in `backend/app/templates`

```text
$ npm ci
added 22 packages, and audited 23 packages in 580ms
found 0 vulnerabilities
exit 0
```

### `ruff check app/ tests/`

```text
$ ruff check app/ tests/
All checks passed!
exit 0
```

### Full suite

```text
$ python -m pytest -q --no-cov
4457 passed, 19 warnings in 792.07s (0:13:12)
exit 0
```

The first full run had one failure, `tests/test_tools/test_requirement_groups.py::test_canonical_requirements_align_with_secure_transformers_5_runtime`,
because the test still asserted the old Transformers 5.10.1 floor. The test
expectation was updated to 5.26.0 / tokenizers 0.23.3 and the full suite was
rerun; the run above is the rerun. The other 4456 tests passed on the first run.

The known flaky benchmark
`tests/benchmarks/coach/test_runner.py::test_whole_run_deadline_flushes_partial_progress`
passed in both full runs; no rerun was needed.

### F8 observability

```text
$ python -m pytest -q --no-cov tests/test_observability
60 passed in 1.37s
exit 0
```

Live request to a throwaway backend on `127.0.0.1:8417`, with
`DATABASE_URL=sqlite+aiosqlite:////tmp/opencode/d4-live/jobpilot.db` and
`HATCH_HOME=/tmp/opencode/d4-live`:

```text
$ curl -s -o /dev/null -w "%{http_code}\n" 'http://127.0.0.1:8417/api/health?probe=x'
200

$ grep "GET /api/health" /tmp/opencode/d4-live.log
INFO:     127.0.0.1:55426 - "GET /api/health HTTP/1.1" 200 OK
```

The access-log line has no `?probe`. The backend was stopped; `ss` shows 8417 free.

### Repository checks

```text
$ python -m alembic heads
6e209652647a (head)

$ python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
exit 0
```
