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
832 passed, 2 skipped in 80.68s

$ pytest -q --no-cov tests/test_routers/test_settings_router.py \
    tests/test_services/test_assisted_apply.py \
    tests/test_services/test_assisted_apply_phase2.py \
    tests/test_services/test_assisted_apply_phase3.py \
    tests/test_services/test_grounding_validator.py \
    tests/test_agents/test_scorer_agent.py tests/test_scrapers
92 passed in 2.96s
```

The two CUDA-dependent files were included in the full run with `CUDA_VISIBLE_DEVICES=""` and `HF_HUB_OFFLINE=1`; without the CPU override they fail on this host with `CUDA error: no kernel image is available`. This is a host-driver limit, not a product regression.

Full backend suite:

```text
$ CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 pytest -q --no-cov
4438 passed, 2 skipped in 748.60s (0:12:28)
```

A first full run without `backend/app/templates/node_modules` failed 13 DOCX lifecycle tests with `capability_exception_ambiguous`; the worktree was given the same renderer dependencies CI installs with `npm ci`, and the timing test `test_real_latency_renews_runtime_lease` passed alone three times before the clean run.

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
