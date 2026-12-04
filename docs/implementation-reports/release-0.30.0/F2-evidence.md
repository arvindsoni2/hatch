# F2 evidence — structured API error messages

Task: 0.30.0 F2, spec §4 F2. Base: `e0e0d053e83cebf9e190407ac2001aa752b8b418` (`origin/main`). Branch: `release-030/f2-api-error-detail`.

OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; no model switch. No protected spec or plan was staged.

## Files changed

- `frontend/src/lib/api.ts` — read `detail.message` and `detail.code` when `detail` is an object.
- `frontend/src/__tests__/lib/api-errors.test.ts` (new) — four named Vitest cases using mocked global `fetch`.
- `docs/implementation-reports/release-0.30.0/F2-evidence.md` — this report.

No caller changes were needed. `ApiError.data` still receives the full parsed body.

## Caller grep, before the fix

```bash
grep -RIn "JSON.parse" frontend/src
grep -RInE "\.message\s*===|message\.includes\(|includes\(['\"]\{|JSON\.parse\([^)]*(message|detail)|String\((error|err|caught|e)\)" frontend/src --include='*.ts' --include='*.tsx'
```

Output:

```text
frontend/src/lib/onboardingDraft.ts:152:      restored = restoreOnboardingDraft(JSON.parse(raw));
frontend/src/lib/coachReadinessApi.ts:73:      const parsed = JSON.parse(raw) as { detail?: unknown };
frontend/src/lib/api.ts:202:      const parsed = JSON.parse(raw) as {
frontend/src/lib/api.ts:1095:      const parsed = JSON.parse(event.data) as TailorProgressEvent & Record<string, unknown>;
frontend/src/components/hatch/AiSetupReminder.tsx:18:    const stored = JSON.parse(localStorage.getItem(AI_SETUP_REMINDER_SNOOZE_KEY) ?? "{}");
frontend/src/app/tailor/page.tsx:231:        const { jdText: savedJd, jobUrl: savedUrl } = JSON.parse(saved) as { jdText: string; jobUrl: string };
frontend/src/app/onboarding/page.tsx:146:        ? restoreOnboardingDraft(JSON.parse(raw))
frontend/src/__tests__/pwa/manifest.test.ts:13:  const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf-8"));
frontend/src/__tests__/pwa/manifest.test.ts:23:  const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf-8"));
frontend/src/__tests__/pwa/manifest.test.ts:30:  const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf-8"));
frontend/src/__tests__/pwa/manifest.test.ts:38:  const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf-8"));
frontend/src/__tests__/components/SettingsProfilePage.test.tsx:79:    const payload = JSON.parse(String(put?.[1]?.body));
frontend/src/__tests__/components/SettingsPreferencesPage.test.tsx:93:    const payload = JSON.parse(String(put?.[1]?.body));
frontend/src/__tests__/components/AiSetupReminder.test.tsx:25:    const stored = JSON.parse(localStorage.getItem(AI_SETUP_REMINDER_SNOOZE_KEY) ?? "{}");
frontend/src/lib/api.ts:208:      if (typeof parsed.error?.message === "string") detail = parsed.error.message;
frontend/src/components/coach/readiness/PracticePlan.tsx:93:      if (caught instanceof Error && caught.message === "invalid_input") {
frontend/src/components/coach/readiness/FocusAreaEditor.tsx:128:        && caught.message === "version_conflict"
frontend/src/components/coach/readiness/FocusAreaEditor.tsx:131:      } else if (caught instanceof CoachReadinessError && caught.message === "limit_reached") {
frontend/src/app/coach/readiness/page.tsx:132:      if (caught instanceof Error && caught.message === "version_conflict") {
```

Every `JSON.parse` hit parses draft data, SSE data, local storage, fixture files, or test request bodies. None parses an `ApiError` or `Error` message. The four exact-message comparisons use `CoachReadinessError`, which has its own response parser and is not `apiFetch`; they already compare contract codes, not raw JSON. No caller was moved.

## RED run, before the fix

```text
$ npx vitest run src/__tests__/lib/api-errors.test.ts
 Test Files  1 failed (1)
      Tests  1 failed | 3 passed (4)
```

The structured-detail test failed because `ApiError.message` was `null` and `code` was `null` instead of the detail values.

## Fix

`apiFetch` now checks an object `detail` for a string `message` and a string `code`. String `detail`, the top-level `error` shape, and plain-text bodies keep their existing paths. `data` remains the full parsed body, or the raw string for plain text.

## GREEN runs

```text
$ npx vitest run src/__tests__/lib/api-errors.test.ts
 Test Files  1 passed (1)
      Tests  4 passed (4)

$ npx vitest run
 Test Files  123 passed (123)
      Tests  774 passed (774)

$ npm run type-check
exit 0

$ npm run lint
✖ 1 problem (0 errors, 1 warning)
exit 0
```

The one lint warning is the existing `react-hooks/exhaustive-deps` warning in `src/components/coach/AnswerTimer.tsx`.

## Repository checks

```text
$ python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
exit 0
```

## Named tests

- `uses detail.message and detail.code from a structured detail`
- `keeps a string detail as the message`
- `keeps the top-level error shape`
- `keeps plain-text errors as-is`
