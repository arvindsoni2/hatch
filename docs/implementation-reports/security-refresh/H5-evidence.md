# H5 evidence — browser code

Task / spec sections / ACs: H5, §2, §8 H5, §11, §12. Owner decisions of 30 Nov 2026 applied.

Baseline SHA → head SHA: `4310a3033e68778b5712c92b36ee840e5b7f0729` (origin/main) → this branch, `refresh/h5-browser-code`.

OpenCode version · model ID · effort · switches: harness-reported `opencode/deepseek-v4.1-flash-free`; plan id `opencode-go/deepseek-v4.1-flash`; no model switch.

No protected spec, plan, `AGENTS.md`, `CLAUDE.md`, `opencode.json`, `.claude/`, visual-evidence or protected RED test was edited.

## Files changed

- `frontend/src/lib/safeUrl.ts` (new) — http(s)-only external URL helper.
- `frontend/src/lib/csp.ts` (new) — CSP base and nonce builder.
- `frontend/src/middleware.ts` — nonce request header, enforced CSP, readme-preview gate.
- `frontend/src/app/layout.tsx` — nonce on the theme bootstrap script.
- `frontend/next.config.js` — removed the static report-only CSP and CDN.
- `frontend/package.json`, `frontend/package-lock.json` — exact `@mediapipe/tasks-vision@1.2.3`; WASM copy prebuild/postinstall.
- `frontend/.gitignore` (new) — ignores the generated `public/mediapipe/wasm/`.
- `frontend/public/mediapipe/face_landmarker.task` — committed model.
- `frontend/src/components/coach/FaceCapture.tsx` — local package, WASM and model paths.
- The named URL-rendering components and pages — `safeUrl` render guard and window.open/rel fixes.
- `frontend/src/app/readme-preview/[screen]/page.tsx`, `frontend/e2e/readme-screenshots.spec.ts` — production gate and screenshot env flag.
- `frontend/e2e/h5-csp.spec.ts`, `frontend/e2e/h5-camera.spec.ts` (new) — acceptance.
- `frontend/src/__tests__/security/h5-browser-code.test.tsx` (new) — frontend security contract.
- `backend/app/services/safe_urls.py` (new) — shared backend URL helper.
- `backend/app/main.py` — enforced backend CSP.
- `backend/app/services/email_generator.py` — imports the shared URL helper.
- `backend/app/repositories/job_repository.py`, `backend/app/routers/applications.py`, `backend/app/services/tailor_service.py`, `backend/app/services/company_watchlist.py` — URL store checks.
- `backend/tests/security/test_browser_code.py` (new) — backend contract.
- `docs/implementation-reports/security-refresh/H5-evidence.md` — this report.

## RED

Initial frontend contract collection failed because the helpers did not exist:

```text
$ npx vitest run src/__tests__/security/h5-browser-code.test.tsx
Error: Failed to resolve import "@/lib/safeUrl"
1 failed
```

Initial backend contract collection failed:

```text
$ python -m pytest -q --no-cov tests/security/test_browser_code.py
ImportError: No module named 'app.services.safe_urls'
```

After the URL helper and render fixes, the first combined frontend run still failed:

```text
3 failed | 17 passed
- MediaPipe source still contained a CDN URL
- middleware had no nonce/CSP
- readme-preview had no environment gate
```

The guard table below records the individual failures for each control.

## MediaPipe

Owner-approved dependency: `@mediapipe/tasks-vision` pinned exactly `"1.2.3"` (no caret). The installed `FaceLandmarker`, `FilesetResolver`, `createFromOptions`, `detectForVideo`, `faceBlendshapes` and `facialTransformationMatrixes` APIs match the call sites; no API redesign was needed.

Model source and provenance:

```text
URL:     https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task
SHA-256: 64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff
Size:    3758596 bytes
Licence: Apache-2.0
File:    frontend/public/mediapipe/face_landmarker.task
```

Third-party notice: MediaPipe Tasks Vision 1.2.3 and `face_landmarker.task`, Copyright Google LLC, Apache-2.0; model downloaded from the Google mediapipe-models storage URL above.

WASM is copied at build time from `node_modules/@mediapipe/tasks-vision/wasm` to `public/mediapipe/wasm` by the `prebuild`/`postinstall` package scripts; the generated WASM directory is gitignored. `FaceCapture` loads `/mediapipe/wasm` and `/mediapipe/face_landmarker.task`; it contains no http(s) URL and no CDN import. A source test enforces that.

Frontend Docker build:

```text
$ docker build --load -t hatch-frontend:h5-test .
build=0

$ docker run --rm --entrypoint sh hatch-frontend:h5-test -c \
    'ls -l public/mediapipe/wasm/vision_wasm_internal.wasm public/mediapipe/face_landmarker.task'
... 3758596 public/mediapipe/face_landmarker.task
... 14665716 public/mediapipe/wasm/vision_wasm_internal.wasm
```

## URL safety

Frontend `safeUrl` accepts only absolute `http:`/`https:` URLs with a hostname, and rejects control characters and leading/trailing whitespace. It is applied to the named external hrefs and window.open calls: jobs detail, JobCard, ApplicationDetail (both anchors and the tailor query), TrackerScreen, StreamScreen (both), CompanyBrief, ApplicationReadyCard, TodayScreen and AssistedApplyCard. Unsafe values render no link, or a disabled button where the control is a button.

The render test uses a stored synthetic job with `url: "javascript:alert(1)"` and asserts that no `a[href^="javascript:"]` exists while the card still renders. Existing rows are therefore covered without a migration.

Backend shared helper `app/services/safe_urls.py` replaces the local email helper. Store checks are:

| Store path | Coverage |
|---|---|
| `JobRepository.create` (scrapers and `JobService.save_jobs`) | rejects non-http(s) before insert |
| `POST /api/jobs/import-url/save` | existing `validate_public_url` rejects non-http(s) |
| `POST /api/applications/manual` | rejects a supplied non-http(s) `job_url` with 422 |
| `TailorService._create_manual_application` | rejects a supplied non-http(s) `job_url` |
| `company_watchlist` direct job insert | skips a non-http(s) discovered URL |

Server-generated `manual://` placeholders remain only when no URL is supplied. `app/seed.py` is static synthetic demo data and is not a user-supplied write path.

## noopener

Every `target="_blank"` now has `rel="noopener noreferrer"`, including TrackerScreen and StreamScreen. Every `window.open` passes `"noopener,noreferrer"`, including ApplicationReadyCard, TodayScreen, EmailPreviewModal, DigestPreview and AssistedApplyCard. A Vitest source scan fails on any new `target="_blank"` without the full rel or any `window.open` without both features.

## CSP

Choice: two byte-identical CSP base definitions plus a parity test, because the Next and FastAPI build contexts do not share a source file. `frontend/src/lib/csp.ts` holds the frontend base; `backend/app/main.py::_CSP_BASE` holds the backend base. `backend/tests/security/test_browser_code.py` reads the frontend source and fails if the strings drift.

The middleware generates a per-request nonce, sets it as the `x-nonce` request header, applies it to the theme script and Next's generated scripts, and returns an enforced `Content-Security-Policy` header. `script-src` has no `'unsafe-inline'`; it has `'nonce-...'` and `'wasm-unsafe-eval'`. `'unsafe-eval'` is added only when `NODE_ENV !== "production"`. `style-src` keeps `'unsafe-inline'` because Tailwind/Next emit inline style attributes; no script trust is granted by that. The CDN is absent from both copies.

Backend responses now send `Content-Security-Policy` (not report-only) with the shared base. A backend test checks the header and the parity test checks the definitions.

Enforcement was gated on zero violations. Playwright collected `securitypolicyviolation` events and console errors over every main route, dark/light, at 1440 and 390 px:

```text
$ PLAYWRIGHT_BASE_URL=http://127.0.0.1:3410 \
    npx playwright test e2e/h5-csp.spec.ts e2e/h5-camera.spec.ts --project=chromium
70 passed
```

The 70 includes 68 route/theme/width CSP cases, the readme-preview 404 case, and the camera flow. Zero CSP violations and zero console errors were recorded.

## readme-preview

The middleware returns 404 for `/readme-preview/*` unless `NODE_ENV=development` or `HATCH_README_PREVIEW=1`; the page repeats the guard as defence in depth. Production build check on spare ports:

```text
$ curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3410/readme-preview/onboarding
404

$ HATCH_README_PREVIEW=1 npx next start -H 127.0.0.1 -p 3412
$ curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3412/readme-preview/onboarding
200
```

`readme-screenshots.spec.ts` now refuses to run unless `HATCH_README_PREVIEW=1` is present in its environment, so the screenshot run cannot silently rely on a production preview route.

## Camera flow

The Playwright camera test uses a fake `getUserMedia` stream from a canvas, mocks the model request, selects Video, and asserts the preview and LIVE badge appear with no CSP violation. A Vitest component test also mocks `@mediapipe/tasks-vision`, asserts `FilesetResolver.forVisionTasks("/mediapipe/wasm")` and `modelAssetPath: "/mediapipe/face_landmarker.task"`, and uses the fake stream.

## Guard checks (spec §12)

Each control was disabled, the matching test was run, and the source was restored.

| Control disabled | Matching test | Result |
|---|---|---|
| `safeUrl` scheme check | frontend safeUrl/JobCard tests | 6 failed |
| noopener on window.open | frontend source scan | 1 failed |
| readme preview page gate | frontend source scan | 1 failed |
| nonce/CSP response header | frontend middleware test | 1 failed |
| CDN removal from CSP | frontend CSP test | 1 failed |
| MediaPipe local asset path | frontend MediaPipe source test | 1 failed |
| backend job URL store check | backend repository test | 1 failed |
| backend enforced CSP header | backend CSP header test | 1 failed |
| backend shared URL helper | backend scheme rejection set | 7 failed |

Restored:

```text
$ npx vitest run src/__tests__/security/h5-browser-code.test.tsx
21 passed

$ python -m pytest -q --no-cov tests/security/test_browser_code.py
20 passed
```

## Tests updated

- `frontend/src/__tests__/components/coach/FaceCapture.test.tsx` — the old test relied on a failing CDN dynamic import. It now mocks the locally installed `@mediapipe/tasks-vision` package and asserts the local WASM and model paths.
- `backend/tests/test_routers/test_coach_conversation_router.py` — the raw-path security-header test asserted the old report-only CSP header; it now asserts the enforced `content-security-policy` header and that no report-only header remains.
- `frontend/e2e/readme-screenshots.spec.ts` — refuses to run unless `HATCH_README_PREVIEW=1`, so the screenshot run cannot use the production preview route by accident.

## GREEN

Frontend:

```text
$ npm ci
$ TZ=UTC npx vitest run
122 files passed, 770 tests passed

$ npx vitest run  # local time
122 files passed, 770 tests passed

$ npm run type-check
exit 0

$ npm run lint
exit 0 (one pre-existing AnswerTimer hook warning)

$ npm run build
exit 0

$ npm audit
found 0 vulnerabilities

$ npm audit --omit=dev
found 0 vulnerabilities
```

Playwright:

```text
$ PLAYWRIGHT_BASE_URL=http://127.0.0.1:3410 \
    npx playwright test e2e/h5-csp.spec.ts e2e/h5-camera.spec.ts --project=chromium
70 passed
```

Backend:

```text
$ python -m pytest -q --no-cov \
    tests/security \
    tests/test_services/test_job_service.py \
    tests/test_routers/test_applications_router.py \
    tests/test_routers/test_jobs_router.py \
    tests/test_services/test_email_prompt_contracts.py
291 passed, 2 skipped

$ ruff check app/ tests/
All checks passed!
```

Full backend suite:

```text
$ python -m pytest -q --no-cov \
    --ignore=tests/test_tools/test_embedder.py \
    --ignore=tests/test_tools/test_semantic_scorer.py
4400 passed, 2 skipped in 840.77s
```

The two ignored files are the known local CUDA-only suites.

Repository checks:

```text
$ python scripts/check_docs.py
Documentation validation passed.

$ python scripts/check_readme_contract.py
README contract passed.

$ git diff --check
exit 0
```

## Lead dispositions

| Lead | Disposition |
|---|---|
| Job URLs from scrapers used as href | Fixed: http(s)-only frontend helper, backend store checks, render test for a stored javascript URL |
| External links lack noopener | Fixed: full rel and window.open features, source scan |
| MediaPipe CDN at runtime | Fixed: local package, local WASM/model, source test, Docker image check |
| CSP report-only and inline scripts | Fixed: per-request nonce, enforced policy, zero Playwright violations, parity test |
| readme-preview served in production | Fixed: middleware/page gate, 404/200 production check, screenshot flag |

## Repair cycle 1

1. Added a source-scan test over every named external-link site. It requires each site to route through `safeUrl` and rejects raw `job.url`, `job_url`, `jobUrl`, application URL and company website href/window.open forms.
2. `JobRepository.update` now applies `safe_http_url` before the update; `PATCH /api/jobs/{id}` maps an invalid URL to 400 and leaves the stored row unchanged. A repository scan found no other job/application URL update path: `ApplicationUpdate` has no URL field, and the remaining `JobPosting` updates only write activity, archive, ghost or score fields.
3. `/docs` now follows `/redoc`'s visibility rule. The FastAPI routes stay mounted so the H0 security-surface contract still matches, but `SecurityHeadersMiddleware` returns 404 for `/docs` and `/docs/oauth2-redirect` unless `LOG_LEVEL=DEBUG`. `/redoc` remains unmounted unless debug. The default test environment gets 404 for both `/docs` and `/redoc`.
4. The optional WASM-copy script refactor was not taken; the one-line copy remains in the package `postinstall`/`prebuild` commands and is verified by the Docker image check above.

Render-site guard, removing `safeUrl` from one component at a time:

```text
TrackerScreen: 1 failed
TodayScreen:   1 failed
StreamScreen:  1 failed
```

Restored:

```text
$ npx vitest run src/__tests__/security/h5-browser-code.test.tsx -t "safeUrl coverage"
1 passed
```

Update-path guard, with the repository check removed:

```text
$ python -m pytest -q --no-cov tests/security/test_browser_code.py     -k "update_rejects or api_docs"
2 failed
FAILED test_job_repository_update_rejects_non_http_url
FAILED test_api_docs_are_disabled_by_default
```

Restored:

```text
2 passed
```

Repair-cycle checks:

```text
$ TZ=UTC npx vitest run
122 files passed, 770 tests passed

$ npm run type-check
exit 0

$ npm run lint
exit 0 (one pre-existing AnswerTimer hook warning)

$ npm run build
exit 0

$ PLAYWRIGHT_BASE_URL=http://127.0.0.1:3410     npx playwright test e2e/h5-csp.spec.ts e2e/h5-camera.spec.ts --project=chromium
70 passed

$ python -m pytest -q --no-cov     tests/security     tests/test_services/test_job_service.py     tests/test_routers/test_applications_router.py     tests/test_routers/test_jobs_router.py     tests/test_services/test_email_prompt_contracts.py     tests/test_routers/test_coach_conversation_router.py tests/test_tools/test_security_surface_contract.py
571 passed

$ ruff check app/ tests/
All checks passed!

$ python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
exit 0
```

The first CI run exposed an H0 surface-contract interaction: removing the docs mount left docs rows in `SECURITY_SURFACE.md` without a route. The final implementation keeps the routes mounted and gates them in middleware; the surface contract passes. The full backend suite was not rerun for repair cycle 1; the H5 cycle result remains `4400 passed, 2 skipped in 840.77s`.

## Privacy and model calls

- No `data/`, `.env*`, real CV, recording or key was read or printed. All browser fixtures are synthetic.
- No production model calls were made; the camera test intentionally mocks the MediaPipe model.
- No exploit detail is included in the commit messages or PR title.

## Migration

Not applicable: no schema or stored-data change. Existing URL rows are covered by the render guard.

## Not run / known limits

- The full backend suite excludes the two known CUDA-only test files.
- CSP has two copies plus a parity test because the Next and FastAPI build contexts do not share a source file; `style-src 'unsafe-inline'` remains for Tailwind/Next inline styles.
- Playwright uses mocked backend routes; it never contacts ports 3000, 8000, 8080, 8081, 8082 or 8090.
- The camera test mocks the model request deliberately; the real model file is present and the Docker image check confirms both local assets.
- `app/seed.py` is static synthetic demo data and was not treated as a user URL write path.

Ready for review: yes.
