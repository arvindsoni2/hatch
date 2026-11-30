# H4 evidence — untrusted documents and content

Task / spec sections / ACs: H4, spec §8 H4, §12, §14.

Baseline SHA → head SHA: `c563a79c51ccbd62ad582329a91aa8c851f9211d` (origin/main) → this branch, `refresh/h4-untrusted-documents`.

OpenCode version · model ID · effort · switches: harness-reported `opencode/deepseek-v4.1-flash-free`; plan id `opencode-go/deepseek-v4.1-flash`; no model switch.

No protected spec, plan, `AGENTS.md`, `CLAUDE.md`, `opencode.json`, `.claude/`, visual-evidence or protected RED test was edited.

## Files changed

- `backend/app/services/document_limits.py` (new) — DOCX archive/member validation and bounded PDF extraction.
- `backend/app/routers/resume.py` — both extractors use the shared limits; temp files are removed in `finally`; rejection is a 422.
- `backend/app/services/docx_quality_parser.py` — archive/member checks before `ElementTree`.
- `backend/app/services/tailor_service.py` — staged verification uses the shared archive/member checks and keeps `cv_tailor_rendered_artifact_invalid`.
- `backend/app/runtime_bindings/migration/cv_tailor.py` — `read_artifact_cv` validates the archive, XML and JSON members.
- `backend/app/services/coach_session_plan.py` — imports the shared DOCX constants/helpers; same `coach_grounding_source_unavailable` error.
- `backend/app/routers/coach.py` — legacy audio bounded read and early oversized `Content-Length` rejection.
- `backend/app/services/email_generator.py`, `backend/app/templates/emails/follow_up_email_wrapper.html` — autoescape, newline-preserving escaping, http(s)-only links.
- `backend/app/services/email_sender.py` — header/recipient validation for SMTP and mailto.
- `backend/tests/security/test_untrusted_documents.py` (new) — H4 contract.
- `docs/implementation-reports/security-refresh/H4-evidence.md` — this report.

No existing test assertion was changed; the new contract is additive.

## RED

The contract was written first. Initial run:

```text
$ python -m pytest -q --no-cov tests/security/test_untrusted_documents.py
ERROR collecting tests/security/test_untrusted_documents.py
ImportError: cannot import name 'document_limits' from 'app.services'
1 error in 0.60s
```

The guard table below records the individual failures after the shared module existed: each control was removed, the matching tests failed, and the source was restored. The pre-fix behaviour was:

- DOCX archives were opened and parsed without entry-count, total-size, ratio, encrypted-entry or member-name checks.
- XML members were read without a byte bound or DOCTYPE/ENTITY declaration check.
- PDF extraction had no page, character, encryption or wall-clock bound.
- Legacy audio read the whole upload before checking the 50 MB limit.
- Email HTML had autoescape disabled, rendered arbitrary values, and passed profile links through unchanged.
- Email header values and recipient addresses were not checked for line breaks or multiple addresses.
- Resume temp-file cleanup existed on the normal path; the tests now assert it on success, rejection and extraction timeout.

## Limits and justification

DOCX (`document_limits.py`):

| Limit | Value | Reason |
|---|---|---|
| Entry count | 512 | A generated CV uses about 20 entries; 512 leaves room for complex templates while bounding central-directory expansion. |
| Total uncompressed | 50 MB | Same value the Coach plan already used; a CV is a small text artifact. |
| Per-entry compression ratio | 100:1 | Locally generated DOCX entries measured at 1.1:1 to 5.8:1; 100:1 gives more than 16× headroom while rejecting decompression bombs. |
| XML member read | 10 MB | Matches the existing staged-artifact XML ceiling. |
| `hatch/cv.json` read | 5 MB | The runtime CV projection is a small JSON document. |

All failures raise one content-free `DocumentLimitError("document_rejected")`. Callers map it to their existing domain error.

PDF (`document_limits.py`):

| Limit | Value | Reason |
|---|---|---|
| Pages | 50 | A CV or cover letter is far below this; bounds page-tree and extraction work. |
| Extracted characters | 2,000,000 | Approximately 2 MB of text, far above a 50-page CV and bounded below memory pressure. |
| Wall clock | 10 seconds | Leaves headroom below the documented 30-second Next proxy timeout. |
| Encryption | rejected | An encrypted upload is not a supported CV format; reject before page access. |

Extraction runs in a stdlib `multiprocessing` child with a pipe and a hard parent timeout. The child sends only `("ok", text)` or `("error", "")`; the parent terminates and joins the child on timeout. No new dependency was added.

Pinned PDF library limits (pypdf 7.1.1, `pypdf/_configuration.py`): `maximum_declared_stream_length=75_000_000` (line 36), `zlib_maximum_output_length=75_000_000` (line 60), `stream_filters_maximum_length=16` (line 84), `stream_decoding_work_maximum_length=300_000_000` (line 86), `page_tree_maximum_entries=100_000` (line 104) and `page_tree_maximum_page_entries=2_000_000` (line 108). These are defense in depth; the H4 page/character/time limits run first.

## python-docx entity setting

The pinned `python-docx==1.2.0` parser is configured with:

```text
docx/oxml/parser.py:19
oxml_parser = etree.XMLParser(remove_blank_text=True, resolve_entities=False)
```

The pinned version therefore does not resolve XML entities. The shared `read_docx_member` additionally rejects DOCTYPE and ENTITY declarations before any parser is called.

## Entry-point coverage

| Site | DOCX/PDF path | Coverage |
|---|---|---|
| `resume.py::_extract_text_from_docx` | persistent upload temp file | `check_docx_archive` + `read_docx_member` before `python-docx` |
| `resume.py::_extract_text_from_pdf` | persistent upload temp file | `extract_pdf_text` child with page/character/time bounds |
| `docx_quality_parser.py::parse_docx_quality` | DOCX path | archive/member checks before `ElementTree` |
| `tailor_service.py::_validate_rendered_cv_artifact` | staged DOCX | archive/member checks; existing `cv_tailor_rendered_artifact_invalid` |
| `runtime_bindings/migration/cv_tailor.py::read_artifact_cv` | generated DOCX | archive, `word/document.xml` and `hatch/cv.json` checks before JSON parse |
| `coach_session_plan.py::_read_supported_cv` | managed DOCX | shared checks before `python-docx`; PDF remains rejected by the existing extension allow-list |
| `document_limits.py::_pdf_extract_child` | PDF | only `pypdf.PdfReader` call in `backend/app` |

`zipfile.ZipFile(..., "a")` at `tailor_service.py` (shadow append) and `runtime_bindings/migration/cv_tailor.py` (staged artifact append) writes generated content; it does not parse an uploaded archive. The first is also path-confined by the H3 `resolve_within` check.

## Audio uploads

- `coach.py` now calls `_read_audio_bounded`, which performs `audio.read(_MAX_AUDIO_BYTES + 1)` and returns 413 with the existing detail if the result exceeds 50 MB.
- `_reject_oversized_content_length` runs before `request.form()` and rejects a `Content-Length` above the audio limit plus 64 KB of multipart overhead. A file just over the file limit still hits the bounded read.
- No recording, async job or audio file is created for an oversized legacy upload.
- `coach_conversation.py` already streams through `stream_audio_upload` in 1 MB chunks and stops at `HATCH_COACH_MAX_AUDIO_BYTES`; no code change was needed.
- Starlette spools multipart file parts to a `SpooledTemporaryFile` after 1 MB (`starlette/formparsers.py:135`, `spool_max_size = 1024 * 1024`). File parts are not covered by `max_part_size`, so the route-level bound remains necessary.
- No application-level request-body limit was found in front of the backend. The documented Next rewrite timeout is 30 seconds; it is a timeout, not a size cap.

## Email and iCal

- `EmailGenerator` now uses `select_autoescape(enabled_extensions=("html",))`, matching `digest_service`. The wrapper applies a `nl2br` filter that escapes first and then converts newlines to `<br>`; no `|safe` is used on untrusted values.
- `linkedin_url` and `portfolio_url` pass `_safe_http_url`; only `http`/`https` with a host are rendered. Other schemes are dropped in both HTML and plain rendering.
- `EmailSender` validates subject, recipient, candidate name, SMTP user and notification address for CR, LF or NUL before SMTP or mailto. The recipient parser requires exactly one address. Invalid input raises a `400` `EmailValidationError`; `aiosmtplib.send` is not called.
- The iCal test uses an interview whose summary, location and description contain CR/LF. `icalendar` keeps each value inside one escaped property; the response has exactly one `VEVENT`. No code change was needed.

## Temporary files

- `resume.py` removes its named temporary file in `finally`; tests assert the temp directory is empty after success, DOCX rejection and PDF extraction failure.
- PDF extraction creates no temporary file; the child process is always terminated/joined by the parent.
- `coach_conversation` staging cleanup is already covered by its existing tests; no new temp path was introduced.
- Email and iCal paths create no temporary files.

## Guard checks (spec §12)

Each control was disabled in turn, the matching tests were run, and the source was restored.

| Control disabled | Matching tests | Result |
|---|---|---|
| DOCX entry count | all five DOCX entry points, entry-count bomb | 5 failed |
| DOCX total uncompressed | all five DOCX entry points, total-size bomb | 5 failed |
| DOCX compression ratio | all five DOCX entry points, ratio bomb | 5 failed |
| DOCX encrypted entry | all five DOCX entry points, encrypted-entry bomb | 5 failed |
| DOCX member names | all five DOCX entry points, traversal-member bomb | 5 failed |
| DOCX XML declarations | five entry points and entity test | 6 failed |
| DOCX member byte bound | bounded member-read test | 1 failed |
| PDF page limit | page-limit test | 1 failed |
| PDF character limit | character-limit test | 1 failed |
| PDF encryption | encrypted-PDF test | 1 failed |
| PDF wall clock | child-process timeout test | 1 failed |
| Legacy audio byte bound | wrapped audio stream test | 1 failed |
| Legacy audio `Content-Length` | oversized-header test | 1 failed |
| Email autoescape | escaped-body test | 1 failed |
| Email link scheme | non-http link test | 1 failed |
| Email header values | direct header, SMTP and mailto tests | 3 failed |
| Email single recipient | comma and parsed-address checks disabled together | 1 failed |
| Resume temp cleanup | success, rejection and PDF-failure tests | 3 failed |

Restored:

```text
$ python -m pytest -q --no-cov tests/security/test_untrusted_documents.py
63 passed
```

## GREEN

H4 contract:

```text
$ python -m pytest -q --no-cov tests/security/test_untrusted_documents.py
63 passed
```

Security suite:

```text
$ python -m pytest -q --no-cov tests/security
237 passed
```

Focused existing suites (resume, Coach plan/audio/media, tailor/runtime, quality gate, email):

```text
$ python -m pytest -q --no-cov \
    tests/test_routers/test_resume_router.py \
    tests/test_services/test_coach_session_plan.py \
    tests/test_routers/test_coach_async.py \
    tests/test_routers/test_coach_router.py \
    tests/runtime/test_cv_tailor_lifecycle.py \
    tests/runtime/test_cv_tailor_artifacts.py \
    tests/test_services/test_email_prompt_contracts.py \
    tests/test_cv_quality_gate_pr9.py \
    tests/test_routers/test_emails_ghost_async.py \
    tests/test_services/test_coach_media_storage.py \
    tests/test_routers/test_tailor_router.py
270 passed
```

Full backend suite:

```text
$ python -m pytest -q --no-cov \
    --ignore=tests/test_tools/test_embedder.py \
    --ignore=tests/test_tools/test_semantic_scorer.py
4369 passed, 2 skipped in 767.87s
```

The two ignored files are the known local CUDA-only suites.

Repository checks:

```text
$ ruff check app/ tests/
All checks passed!

$ python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
exit 0
```


## Repair cycle 1

1. `read_docx_member` now rejects XML members containing a NUL byte or starting with a UTF-16/UTF-32 BOM before the DOCTYPE/ENTITY check. Word writes UTF-8; the UTF-16/UTF-32 forms are not accepted.
2. `extract_pdf_text` now requests the `forkserver` context and falls back to `spawn`; it never uses `fork`.
3. A route-level test posts legacy submit-audio with an oversized `Content-Length` and a multipart parser sentinel, proving the route rejects with 413 before `request.form()` runs.
4. `upload_resume` runs DOCX/PDF extraction through `asyncio.to_thread` so the event loop is not blocked. Chunked uploads without `Content-Length` still spool to Starlette's 1 MB `SpooledTemporaryFile`; the route-level read remains the byte bound.

UTF RED with the member encoding guard disabled:

```text
$ python -m pytest -q --no-cov tests/security/test_untrusted_documents.py     -k "utf16 or utf32"
10 failed
FAILED ... test_docx_attack_is_rejected_at_each_entry[resume-utf16]
FAILED ... test_docx_attack_is_rejected_at_each_entry[resume-utf32]
FAILED ... test_docx_attack_is_rejected_at_each_entry[quality-utf16]
FAILED ... test_docx_attack_is_rejected_at_each_entry[quality-utf32]
FAILED ... test_docx_attack_is_rejected_at_each_entry[staged-utf16]
FAILED ... test_docx_attack_is_rejected_at_each_entry[staged-utf32]
FAILED ... test_docx_attack_is_rejected_at_each_entry[runtime-utf16]
FAILED ... test_docx_attack_is_rejected_at_each_entry[runtime-utf32]
FAILED ... test_docx_attack_is_rejected_at_each_entry[coach_plan-utf16]
FAILED ... test_docx_attack_is_rejected_at_each_entry[coach_plan-utf32]
```

Restored:

```text
$ python -m pytest -q --no-cov tests/security/test_untrusted_documents.py     -k "utf16 or utf32"
10 passed
```

Route-level Content-Length guard, with the `_reject_oversized_content_length` call removed:

```text
$ python -m pytest -q --no-cov tests/security/test_untrusted_documents.py     -k "content_length_before_form"
1 failed
AssertionError: multipart form parsing must not run
```

Restored:

```text
1 passed
```

PDF context used on this host:

```text
$ python -c "import multiprocessing; print(multiprocessing.get_context('forkserver').get_start_method())"
forkserver
```

PDF tests after the context change:

```text
$ python -m pytest -q --no-cov tests/security/test_untrusted_documents.py -k "pdf"
6 passed
```

Repair-cycle checks:

```text
$ python -m pytest -q --no-cov tests/security/test_untrusted_documents.py
63 passed

$ python -m pytest -q --no-cov tests/security
237 passed

$ python -m pytest -q --no-cov     tests/test_routers/test_resume_router.py     tests/test_services/test_coach_session_plan.py     tests/test_routers/test_coach_async.py     tests/test_routers/test_coach_router.py     tests/runtime/test_cv_tailor_lifecycle.py     tests/runtime/test_cv_tailor_artifacts.py     tests/test_services/test_email_prompt_contracts.py     tests/test_cv_quality_gate_pr9.py     tests/test_routers/test_emails_ghost_async.py     tests/test_services/test_coach_media_storage.py     tests/test_routers/test_tailor_router.py
270 passed

$ ruff check app/ tests/
All checks passed!

$ git diff --check
exit 0
```

The full backend suite was not rerun for repair cycle 1; the H4 cycle result remains `4369 passed, 2 skipped in 767.87s`.

## Privacy and model calls

- No `data/`, real CV, real document, recording or key was read or printed. All test documents are generated in the tests with synthetic content.
- No model calls were made.
- Error messages are content-free and do not echo rejected values.

## Migration

Not applicable: no schema or stored-data change.

## Not run / known limits

- The full suite excludes the two known CUDA-only test files.
- PDF extraction uses the stdlib `multiprocessing` fork context on Linux; the child is always terminated and joined on timeout. A spawn-only platform would take the `spawn` fallback.
- Pinned pypdf internal limits are listed above and are not relied on as the primary bound.
- No application-level request-body size limit was found; Starlette's file spool threshold and the route bounds are recorded above.
- The email route file was not changed; `EmailValidationError` is an HTTP 400, so FastAPI returns the clear error without a route change.

Ready for review: yes.
