# H6 evidence — AI, privacy, logs and policy

Task / spec sections / ACs: H6, §2, §4, §8 H6, §10, §11, §12, §14. Owner decisions Q7 applied.

Baseline SHA → head SHA: `4fa2979f9991e58a3cd49329094f8b46c7a01e64` (origin/main after H5) → branch `refresh/h6-ai-privacy-logs`.

OpenCode version · model ID · effort · switches: OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; harness-managed effort; no model switch.

No protected spec, plan, `AGENTS.md`, `CLAUDE.md`, `opencode.json`, `.claude/`, visual-evidence or protected RED test was edited. Tests use synthetic values only and make no network call.

## Files changed

- `backend/app/routers/settings.py` — fixed `/ollama-models` failure body and log; fixed model-save error detail and log.
- `backend/app/services/assisted_apply.py` — ATS detection from the parsed host.
- `backend/app/services/safe_urls.py` — `redact_url` log helper.
- `backend/app/agents/tools/llm_factory.py` — redacted the Ollama address in auto-detection logs.
- `backend/app/scrapers/*.py`, `backend/app/scrapers/scheduler.py`, `backend/app/services/job_service.py`, `backend/app/services/company_researcher.py` — log exception classes, and redact job-search URLs.
- `backend/tests/security/test_model_list_privacy.py` (new) — fixed model-list failure body.
- `backend/tests/security/test_ats_host_detection.py` (new) — parsed-host ATS contract.
- `backend/tests/security/test_trace_capture_policy.py` (new) — default trace previews are empty.
- `backend/tests/security/test_prompt_injection_output.py` (new) — score bounds, grounding rejection and dropped control fields.
- `backend/tests/security/test_log_redaction.py` (new) — URL and exception redaction.
- `SECURITY.md` — single policy aligned with the product.
- `docs/implementation-reports/security-refresh/H6-evidence.md` — this report.

Repair cycle 1 changed:

- `backend/app/services/email_sender.py`, `digest_service.py`, `coach_service.py`, `company_researcher.py`, `assisted_apply.py`, `resume_store.py` — exception logs keep the class only.
- `backend/app/agents/tools/scoring_contract.py` — non-finite scores clamp to `0.0`.
- `backend/app/services/assisted_apply.py` — Workday `myworkdaysite.com`.
- `frontend/src/lib/api.ts` — optional `base_url` on the model-list result.
- `backend/tests/security/test_log_redaction.py`, `test_prompt_injection_output.py`, `test_ats_host_detection.py` — repair tests.

## RED

Against the baseline source, with the new tests present:

```text
$ pytest -q --no-cov tests/security/test_model_list_privacy.py
AssertionError: assert {'base_url': ..., 'models': []} == {'error': 'ollama_unreachable', 'models': []}

$ pytest -q --no-cov tests/security/test_ats_host_detection.py
AssertionError: assert 'greenhouse' is None
6 failed, 4 passed

$ pytest -q --no-cov tests/security/test_log_redaction.py
ImportError: cannot import name 'redact_url' from 'app.services.safe_urls'
1 error
```

`test_trace_capture_policy.py` (5 passed) and `test_prompt_injection_output.py` (3 passed) are characterisation tests: the controls already existed, and the tests now fail if a later change removes them.

## GREEN

```text
$ pytest -q --no-cov tests/security/test_model_list_privacy.py \
    tests/security/test_ats_host_detection.py \
    tests/security/test_trace_capture_policy.py \
    tests/security/test_prompt_injection_output.py \
    tests/security/test_log_redaction.py
22 passed in 0.40s
```

## Repair cycle 1 (M1, L1–L3)

RED against the pre-repair branch:

```text
$ pytest -q --no-cov tests/security/test_log_redaction.py \
    tests/security/test_prompt_injection_output.py \
    tests/security/test_ats_host_detection.py
FAILED test_smtp_error_log_omits_address_and_exception_text
FAILED test_httpx_error_log_omits_query_token
FAILED test_scoring_contract_clamps_hostile_model_values
    assert 1.0 == 0.0  # NaN/inf component
FAILED test_ats_detection_accepts_exact_hosts[myworkdaysite]
    assert None == 'workday'
4 failed, 15 passed
```

GREEN:

```text
$ pytest -q --no-cov tests/security/test_log_redaction.py \
    tests/security/test_prompt_injection_output.py \
    tests/security/test_ats_host_detection.py
19 passed in 0.24s
```

### M1 — service exception logs

Changed in the six named services:

- `email_sender.py:137` — SMTP send error now logs `RuntimeError`, not the exception text. The test uses a sentinel recipient address and proves it is absent from `caplog`.
- `digest_service.py:230` — digest SMTP error now logs the class only.
- `coach_service.py:194,364,518,856` — company research, drills, rubric synthesis and stored-rubric errors now log classes only.
- `company_researcher.py:108` — synthesis error logs the class only; the httpx test uses a sentinel query token and proves it is absent.
- `assisted_apply.py:140,275,450,471` — screening, paste-map, document preparation and skill-assembly errors log classes; `logger.exception` was replaced so the traceback cannot print the exception text.
- `resume_store.py:79,99` — file read and profile-load errors log classes; the local path is retained because it is the log's own diagnostic field, not the exception text.

### M1 audit — remaining `logger.*(..., exc)` sites

The remaining sites are outside this repair's file list. Each is listed so the owner can decide a follow-up; `sensitive` means the exception can carry model/advert/CV/transcript/email content or a URL/path.

| Site | Disposition |
|---|---|
| `agents/scout_agent.py:36` | kept: outside file list; profile/config path possible — follow-up |
| `agents/supervisor.py:89` | kept: outside file list; event payload possible — follow-up |
| `agents/tools/event_bus.py:175` | kept: outside file list; handler payload possible — follow-up |
| `agents/tools/semantic_scorer.py:94` | kept: local dependency error, no request content |
| `main.py:139` | kept: startup diagnostic, no request content |
| `main.py:764` | kept: startup diagnostic, no request content |
| `routers/agents.py:118` | kept: outside file list; model error possible — follow-up |
| `routers/coach.py:221` | kept: outside file list; research/model error possible — follow-up |
| `routers/coach.py:530` | kept: outside file list; answer/transcript possible — follow-up |
| `routers/coach.py:766` | kept: outside file list; audio path/model possible — follow-up |
| `routers/coach.py:894` | kept: outside file list; session/transcript possible — follow-up |
| `routers/coach.py:918` | kept: outside file list; session/transcript possible — follow-up |
| `routers/coach.py:1111` | kept: outside file list; audio/text possible — follow-up |
| `routers/digest.py:50` | kept: outside file list; job data possible — follow-up |
| `routers/digest.py:67` | kept: outside file list; email content possible — follow-up |
| `routers/emails.py:353` | kept: outside file list; CV/job content possible — follow-up |
| `routers/ghost.py:87` | kept: outside file list; job content possible — follow-up |
| `routers/ghost.py:126` | kept: outside file list; job content possible — follow-up |
| `services/agent_orchestrator.py:151` | kept: outside file list; job/advert possible — follow-up |
| `services/agent_orchestrator.py:172` | kept: outside file list; job/advert possible — follow-up |
| `services/agent_orchestrator.py:179` | kept: outside file list; event payload possible — follow-up |
| `services/answer_evaluator.py:170` | kept: outside file list; answer text possible — follow-up |
| `services/async_job_service.py:90` | kept: outside file list; arbitrary job error — follow-up |
| `services/ats_optimiser.py:141` | kept: outside file list; CV/model text possible — follow-up |
| `services/coach_reconciliation.py:2766` | kept: outside file list; stored Coach state possible — follow-up |
| `services/coach_session_queue.py:154` | kept: outside file list; session content possible — follow-up |
| `services/coach_session_queue.py:164` | kept: outside file list; session state possible — follow-up |
| `services/cv_parser.py:67` | kept: outside file list; CV text possible — follow-up |
| `services/feedback_generator.py:135` | kept: outside file list; transcript/report possible — follow-up |
| `services/ghost_detector.py:190` | kept: outside file list; job content possible — follow-up |
| `services/job_classifier.py:127` | kept: outside file list; job content possible — follow-up |
| `services/job_classifier.py:192` | kept: outside file list; job batch content possible — follow-up |
| `services/llm_client.py:174` | kept: outside file list; debug-only path can carry model/provider text — follow-up |
| `services/locale_service.py:50` | kept: outside file list; locale path possible — follow-up |
| `services/locale_service.py:94` | kept: missing key and locale id only |
| `services/model_answer_gen.py:144` | kept: outside file list; role/model text possible — follow-up |
| `services/question_generator.py:73` | kept: outside file list; CV path/content possible — follow-up |
| `services/reminder_service.py:157` | kept: outside file list; job/email content possible — follow-up |
| `services/reminder_service.py:241` | kept: outside file list; interview/email content possible — follow-up |
| `services/rubric_synthesiser.py:139` | kept: outside file list; rubric/model text possible — follow-up |
| `services/rubric_synthesiser.py:262` | kept: outside file list; model error possible — follow-up |
| `services/rubric_synthesiser.py:310` | kept: outside file list; model response possible — follow-up |
| `services/technical_drills.py:159` | kept: outside file list; question/model text possible — follow-up |
| `services/voice_emotion_analyser.py:98` | kept: outside file list; audio path/model error possible — follow-up |

### L1–L3

- L1: `_normalise_score_result` now returns `0.0` for any non-finite component; the test covers `NaN`, `+inf` and `-inf` and asserts every component and the weighted total are `0.0`.
- L2: Workday detection now includes `myworkdaysite.com`; the positive case is `https://wd3.myworkdaysite.com/recruiting/acme/jobs`.
- L3: `OllamaModelsResult.base_url` is optional because the fixed failure body omits it. `npm run type-check` and `TZ=UTC npx vitest run` (770 passed) are clean.
- The frontend change is type-only, so the type-check is its failing-first check; no runtime test can observe it.

## Item dispositions

### 1. Ollama model list (CodeQL 7)

`list_ollama_models` returned `base_url` and `str(exc)`; it now returns only `{"models": [], "error": "ollama_unreachable"}` and logs the exception class. The adjacent save endpoint no longer returns the raw exception. The frontend `OllamaModelsResult` only reads `models`; `error` remains the optional failure marker.

### 2. ATS host matching (CodeQL 3, 4)

`_detect_ats` lowercases the parsed `urlsplit(...).hostname` and accepts an exact domain or a dot-suffixed subdomain. URL paths, queries, userinfo and lookalike hosts no longer match. Workday keeps its real hosts (`myworkdayjobs.com`, `myworkday.com`, `workday.com`); Ashby uses `ashbyhq.com`.

### 3. LinkedIn match in `resume.py` (CodeQL 14)

Disposition: false positive, no code change. `_parse_contact` takes the header line that contains `linkedin.com/` from the uploaded CV. That value is stored as `personal.linkedin` and rendered only as a DOCX `TextRun` in `generate_cv_docx.js:158` and `generate_cl_docx.js:90`. Neither template imports `ExternalHyperlink` or builds an href, and the value is never fetched or used for authorization. The `linkedin_url` used by `email_generator` is a different profile field and is already passed through `safe_http_url`.

### 4. Trace capture policy

`_normal_capture_policy` defaults to `metadata_only`; `redacted` and `disabled` stay non-debug; `debug_content` from the environment is folded to `metadata_only`; an invalid value is folded to `metadata_only`. `_response_preview` returns text only when a direct caller passes `DEBUG_CONTENT`, which the normal environment path cannot do. The new tests prove `response_preview` is empty and the sentinel is absent from the buffer, logs and `/api/debug/llm-traces` for the default, `redacted`, environment `debug_content` and invalid cases. No production `DEBUG_CONTENT` path was found.

### 5. Prompt injection in adverts

Output validation is the control; no prompt wording was changed.

- Scores: `_normalise_score_result` clamps every component to `0.0..1.0`, including oversized, negative, string and NaN values, then recomputes `overall_score` from weights. The test proves a hostile advert cannot move any score outside its bounds.
- CV claims: `grounding_validator.validate` blocks invented employers, titles, degrees and numeric claims. `cv_tailor` withholds the document on a blocking result. The test feeds a hostile summary and invented experience/education.
- Actions: the model output schema is `_ScoreResult`; unknown keys such as `action` and `tool` are dropped before normalisation. The model factory advertises `tool_calling: False`, and the codebase binds no LLM tools (`bind_tools` absent). Scoring therefore writes a score only. The protected canary test separately proves prompt content does not reach runtime events or traces.

### 6. URL and exception logs

`redact_url` returns `scheme://host` from a parsed URL, with a fixed `<invalid>` marker for non-http(s) or empty input; credentials, ports, paths, queries and fragments are dropped. It is used for the job-search URLs logged by the scrapers and for the Ollama auto-detection address. Job-source, scheduler, job-service, company-research and settings failures now log `type(exc).__name__`; exception text is no longer written. The tests prove the sentinel query token and private host are absent from the log while the exception class remains.

### 7. Security policy

Q7: keep the root `SECURITY.md`; `.github/SECURITY.md` was already deleted in `9dd1fdd`. The root policy now states the local single-user model, app lock (not a cloud account), trusted-host and origin checks, host-managed secrets, cloud-model disclosure, sensitive logs/documents/backups, no autonomous submission, and private reporting. No exploit detail is included.

## Regressions run

```text
$ ruff check app/ tests/
All checks passed!

$ pytest -q --no-cov tests/security tests/test_routers
835 passed, 2 skipped in 78.16s

$ pytest -q --no-cov tests/test_routers/test_settings_router.py \
    tests/test_services/test_assisted_apply.py \
    tests/test_services/test_assisted_apply_phase2.py \
    tests/test_services/test_assisted_apply_phase3.py \
    tests/test_services/test_grounding_validator.py \
    tests/test_agents/test_scorer_agent.py tests/test_scrapers \
    tests/test_services/test_company_researcher.py
100 passed in 3.32s

$ cd frontend && npm run type-check
clean

$ cd frontend && TZ=UTC npx vitest run
122 files passed, 770 tests passed in 62.26s
```

The two CUDA-dependent files were included in the full run with `CUDA_VISIBLE_DEVICES=""` and `HF_HUB_OFFLINE=1`; without the CPU override they fail on this host with `CUDA error: no kernel image is available`. This is a host-driver limit, not a product regression.

Full backend suite (repair cycle 1):

```text
$ CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 pytest -q --no-cov
4441 passed, 2 skipped in 747.80s (0:12:27)
```

A first full run of the original branch without `backend/app/templates/node_modules` failed 13 DOCX lifecycle tests with `capability_exception_ambiguous`; the worktree was given the same renderer dependencies CI installs with `npm ci`, and the timing test `test_real_latency_renews_runtime_lease` passed alone three times before the clean run.

## Model calls in tests

Fake only. `AdzunaScraper` receives a fake HTTP client, and Ollama auto-detection receives a fake `urlopen`; no model or network endpoint is contacted.

## Privacy / deletion / fencing evidence

Synthetic sentinels only. The tests assert sentinels are absent from response bodies, logs, trace buffers and the debug route. No real CV, transcript, advert, credential or `data/` path is used.

## Migration

None. No schema, stored-data or migration change.

## Not run / known limits

- Frontend checks are not run because no frontend file changed.
- Log redaction covers the job-source, scheduler, job-service, company-research, model-factory and settings log paths named by this task. Other service logs were not changed; they are outside the job-source and model paths reviewed here.
- The local host cannot execute the optional CUDA path; the CPU override is recorded above.

## Ready for review

Yes, after CI is green on the pushed branch.
