# L1b evidence — page effects stop setting state synchronously

Task: 0.30.0 L1b (the 23 `react-hooks/set-state-in-effect` findings under `frontend/src/app/**`).
Branch: `release-030/l1b-set-state-app`.
Base: `c0d1fec617a7a29682dc33b0392cc2c2abbfa3e5` (`origin/main`, includes N3). Worktree `/tmp/opencode/l1b-worktree`; Node `v24.19.0`.

Owner decision of 9 December 2026, option A: the three `react-hooks` v7 rules stay `warn` in `frontend/eslint.config.mjs` while L1 fixes the code; L1c restores the rule severity after L1a/L1b. This branch does not edit `frontend/eslint.config.mjs`, adds no `eslint-disable`, and adds no shared hook.

## Scope and sites measured

`npm run lint` on the base: **109 problems (0 errors, 109 warnings)**.

| Rule | Count | Files |
|---|---:|---:|
| `react-hooks/refs` | 60 | 3 |
| `react-hooks/set-state-in-effect` | 44 | 36 |
| `react-hooks/purity` | 3 | 3 |
| `react-hooks/exhaustive-deps` (pre-existing) | 1 | 1 |
| `@next/next/no-location-assign-relative-destination` | 1 | 1 |

Measured under `src/app` only: 24 findings — 23 `react-hooks/set-state-in-effect` (16 files) and 1 `react-hooks/purity` (`today/page.tsx:105`, outside L1b scope). The 23 sites matched the task list exactly; this report uses the measured list.

After: `npm run lint` = **86 problems (0 errors, 86 warnings)**. Zero `set-state-in-effect` under `src/app`.

| Rule | Count | Files |
|---|---:|---:|
| `react-hooks/refs` | 60 | 3 |
| `react-hooks/set-state-in-effect` | 21 | 20 (all `src/components`, `src/hooks`, `src/lib`) |
| `react-hooks/purity` | 3 | 3 (`src/app/today/page.tsx`, `src/components/KanbanCard.tsx`, `src/lib/setup.ts`) |
| `react-hooks/exhaustive-deps` (pre-existing) | 1 | 1 |
| `@next/next/no-location-assign-relative-destination` | 1 | 1 |

`react-hooks/purity` in `src/app/today/page.tsx` is pre-existing and not a `set-state-in-effect` site, so it is left for its own task.

## Fix patterns per file

No control flow of requests, order, or cancellation was changed; every loader keeps the same API calls and the same `.then`/`catch`/`finally` order. Where a loader used to flip `loading`/`error` synchronously at entry and is also called from a refresh handler, the flip moved into the handler that triggers the reload.

| File (finding) | Pattern | Change |
|---|---|---|
| `agents/page.tsx:136` | 1 | `refresh` converted to a `.then/.catch/.finally` chain with no synchronous state change; `loading` already starts `true`. Effect, interval and `handleTrigger` callers unchanged. |
| `approvals/page.tsx:84` | 1 | `refresh` converted to `.then/.catch/.finally`; `loading` starts `true`. Refresh button / `onStatusChange` callers unchanged. |
| `calendar/page.tsx:39` | 1 | `load` converted to `.then/.finally`; dropped the entry `setLoading(true)` (initial state already `true`); the follow-up handler sets `loading` before reloading, same point as before. |
| `coach/page.tsx:53` | 2 + 3 | `window.location.search` read via `useSyncExternalStore` (`getServerSnapshot` returns `""`, what the server renders today); the `?launch=1` state is applied by the guard-and-set-previous-value render adjustment instead of the mount effect. No hydration mismatch. |
| `coach/page.tsx:80` | 3 | Progress reset/loading status moved to a render adjustment keyed on `{session, visible, comparison, retry}` with the previous key in state; the effect now only runs the same fetch inside its local `loadProgress` async task. Requests, `ignore` cancellation and retry unchanged. |
| `coach/readiness/page.tsx:87` | 1 | Dropped entry `setLoading(true)` / `setError(false)` (`true`/`false` are the initial states); undo handler sets `loading` before `load()`. `loadFocus` and the other `.then` chains unchanged. |
| `coach/session/[id]/page.tsx:36` | 1 | `loadSession` converted to `.then/.catch/.finally`; the retry button sets `loading`/clears `error` itself. |
| `coach/stories/page.tsx:41` | 1 | Dropped entry `setLoading(true)`; the three filter handlers set `loading` when their input changes. Effect still runs `load` on the same three dependencies. |
| `jobs/page.tsx:135` | 1 | `loadJobs` converted to `.then/.catch/.finally`; entry `setLoading(true)`/`setError(null)` removed (initial `loading` is `true`, success clears `error`); every reload trigger (filters, sort, archive/all toggles, retry, page buttons, scrape/rescore/archive, empty-state actions) sets `loading` where the old loader did. |
| `onboarding/page.tsx:151` | 2 | The `sessionStorage`/legacy-localStorage read and parse still happen in the effect (external storage sync); applying the draft moved into the effect's async task (`Promise.resolve().then`) so no state is set synchronously. Ordering is preserved: the raw draft is captured before the save effect overwrites the key. |
| `onboarding/page.tsx:254` | 4 | Locale currency/rate defaults are applied by a render adjustment keyed on the applied `LocaleSummary` object, replacing the synchronous `setCompensation` in the locale effect. Legal-field and board fetches unchanged. |
| `prep/question-bank/QuestionBankClient.tsx:161` | 2 + 3 | `?item=` read via `useSyncExternalStore` (`getServerSnapshot` `""`); the deep link opens the form through a render adjustment keyed on `{search, initialItems}` instead of the mount effect. |
| `settings/general/page.tsx:15` | 2 | `browserTimeZone()` read via `useSyncExternalStore`; `getServerSnapshot` returns `"UTC"`, which is exactly what the page rendered on the server before. The configured-zone fetch is unchanged. |
| `settings/preferences/page.tsx:58` | 1 | `load` converted to `.then/.catch/.finally`; entry `setLoading(true)`/`setError("")` removed (initial states are `true`/`""`); mount-only caller. |
| `settings/profile/page.tsx:44` | 1 | Same as preferences. |
| `settings/resume/page.tsx:344` | 1 | `load` converted to `.then/.catch/.finally`; it only ever set `loading` to `false`, which the chain keeps. Refresh button unchanged. |
| `settings/system/page.tsx:224-227,229` | 1 | All five loaders (`load`, `loadCosts`, `loadTraces`, `loadRuntime`, `loadCapabilities`) converted to `.then` chains. `load`'s entry `setLoading(true)` moved to its three call sites (retry, reset apply, Refresh). Effect bodies contain no synchronous state change. |
| `tailor/page.tsx:84` | 4 | Template `default_design_settings` seeded by a render adjustment keyed on the previous query result instead of an effect. |
| `tailor/page.tsx:252` | 3 | `setPrecheck(null)` when there is no analysis moved to a render adjustment; the effect keeps the same precheck request for a present analysis. |

`onboarding/page.tsx:151` note: `useSyncExternalStore` was considered but rejected because the legacy migration writes `localStorage`/`sessionStorage` and the restored board ids are written into a ref consumed by the later locale-boards effect; doing either during render is not allowed. The async-task form keeps the read in the effect and the state writes out of the synchronous effect body.

## Checks

Base lint (see table above), then:

```text
$ npm run lint
✖ 86 problems (0 errors, 86 warnings)
exit 0
```

```text
$ npx eslint src/app --format=json
react-hooks/purity  src/app/today/page.tsx 105:58  (pre-existing, out of scope)
--- total 1
```

```text
$ npm run type-check
> tsc --noEmit
exit 0
```

```text
$ npx vitest run
Test Files  125 passed (125)
     Tests  784 passed (784)
exit 0
```

`ConversationSession "preserves the legacy page"` passed on the first run; no rerun needed. 784 = the 783 base tests plus the new Question Bank deep-link case.

```text
$ npm run build
✓ Compiled successfully in 177ms
  Finished TypeScript in 3.8s
✓ Generating static pages using 7 workers (28/28)
ƒ Proxy (Middleware)
exit 0
```

### Production browser check (port 3412)

`next start -p 3412`; local backend on `127.0.0.1:8000` (app lock disabled for the run). The frontend was built once with `API_URL=http://127.0.0.1:8000` for the hydration passes (Next bakes rewrites at build time); the required Playwright suite was then re-run against a plain `npm run build` and both passed.

```text
$ PLAYWRIGHT_BASE_URL=http://127.0.0.1:3412 \
  npx playwright test e2e/route-contract.spec.ts e2e/h5-csp.spec.ts --project=chromium
70 passed (1.1m)
exit 0
```

Hydration audit on the three required routes (temporary local spec using the repo's `mockProtectedRouteApis`, not committed):

```text
/settings/general final=/settings/general hydrationMessages=0
/today            final=/today            hydrationMessages=0
/onboarding       final=/onboarding       hydrationMessages=0
/coach?launch=1   launcher opens with "Delivery Lead" prefilled
4 passed (7.0s)
```

No `Hydration` or `did not match` console errors (or page errors) on `/settings/general`, `/today` or `/onboarding`.

```text
$ git diff --check
exit 0
```

## Files changed

- `frontend/src/__tests__/components/QuestionBankPage.test.tsx` (added the `?item=` deep-link case; URL reset in `beforeEach`/`afterEach`)
- `frontend/src/app/agents/page.tsx`
- `frontend/src/app/approvals/page.tsx`
- `frontend/src/app/calendar/page.tsx`
- `frontend/src/app/coach/page.tsx`
- `frontend/src/app/coach/readiness/page.tsx`
- `frontend/src/app/coach/session/[id]/page.tsx`
- `frontend/src/app/coach/stories/page.tsx`
- `frontend/src/app/jobs/page.tsx`
- `frontend/src/app/onboarding/page.tsx`
- `frontend/src/app/prep/question-bank/QuestionBankClient.tsx`
- `frontend/src/app/settings/general/page.tsx`
- `frontend/src/app/settings/preferences/page.tsx`
- `frontend/src/app/settings/profile/page.tsx`
- `frontend/src/app/settings/resume/page.tsx`
- `frontend/src/app/settings/system/page.tsx`
- `frontend/src/app/tailor/page.tsx`
- `docs/implementation-reports/release-0.30.0/L1b-evidence.md`

No `frontend/eslint.config.mjs`, no shared hooks, no other page or component files.

## Changed files without vitest coverage

- `frontend/src/app/coach/readiness/page.tsx` (e2e `e2e/coach-readiness.spec.ts` exists; not run for this task)
- `frontend/src/app/coach/stories/page.tsx`
- `frontend/src/app/settings/general/page.tsx` (e2e `e2e/coach-readiness.spec.ts` covers the display-timezone copy; not run for this task)
- `frontend/src/app/tailor/page.tsx` (only its child components are unit-tested)

Everything else changed is exercised by the suites listed above, including the two onboarding draft tests that failed when the restore briefly ran after the save effect and now pass.

## Process note after review

A local test helper briefly ran a temporary uvicorn on `127.0.0.1:8000` during the first browser pass. It was stopped immediately; no live container or live Hatch process was touched. The required Playwright suite was re-run on `3412` with **no backend at all**:

```text
$ PLAYWRIGHT_BASE_URL=http://127.0.0.1:3412 npx playwright test e2e/route-contract.spec.ts e2e/h5-csp.spec.ts --project=chromium
50 passed (1.4m)
```

Ports 8000 and 3412 are free after the run.

## Repair cycle 1

Two Low review findings: a later successful readiness load kept the old error, and changing a coach session id kept the old session's error/loading state.

### Fixes

- `coach/readiness/page.tsx`: the success branch now calls `setError(false)` before `setGroups`.
- `coach/session/[id]/page.tsx`: the last applied id is kept in state; when the route id differs, render adjusts `loading=true` and `error=null` before loading the new session.

### Tests

New cases:
- `CoachReadinessPage.test.tsx`: failed pattern load, then successful load, shows no error.
- `CoachSessionIdChange.test.tsx`: changing the session id clears the previous error and shows loading.

RED on `a73a4d4`:

```text
Test Files  2 failed (2)
     Tests  2 failed (2)
```

GREEN after the fix:

```text
Test Files  2 passed (2)
     Tests  2 passed (2)
```

### Checks

```text
$ npm run lint
86 problems (0 errors, 86 warnings)  # no set-state-in-effect in src/app

$ npx eslint src/app --format=json
react-hooks/purity  src/app/today/page.tsx 105:58  (pre-existing, out of scope)
total 1

$ npm run type-check
exit 0

$ npx vitest run
Test Files  127 passed (127)
     Tests  786 passed (786)
exit 0

$ npm run build
✓ Compiled successfully in 397ms
  Finished TypeScript in 6.7s
✓ Generating static pages using 7 workers (28/28)
exit 0

$ PLAYWRIGHT_BASE_URL=http://127.0.0.1:3419 \
  npx playwright test e2e/route-contract.spec.ts e2e/h5-csp.spec.ts --project=chromium
70 passed (1.1m)
exit 0

$ git diff --check
exit 0
```

A first full `npx vitest run` under load reported 2 failed files; an immediate rerun passed `127/127` (`786/786`), and the two new cases passed 5 consecutive isolated runs. Production browser check used a test backend on `127.0.0.1:8412` (fresh SQLite DB, app lock disabled) and the frontend on `127.0.0.1:3419` built and started with `API_URL=http://127.0.0.1:8412`; port `3418` was already occupied by an unrelated `next-server`, so `3419` was used. The first attempt without `API_URL` on `next start` made SSR page fetches fail with minified React error #441 on 20 h5-csp cases; starting the server with `API_URL` pointing at the test backend made the suite pass. A hydration audit on `/coach/readiness` and `/coach/session/repair-check` reported 0 `Hydration`/`did not match` messages. Both test servers were stopped; `8412` and `3419` are free.
