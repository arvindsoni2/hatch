# L1c evidence — remaining set-state-in-effect findings

Task: 0.30.0 L1c. Owner decision of 9 December 2026 (option A): the three react-hooks v7 rules stay `warn` while L1a/L1b/L1c fix the code, then the temporary block is removed.
Branch: `release-030/l1c-set-state-components`.
Base: `e5e2ad02542362edaf10cd4a526d9b8d30a2b4d7` (`origin/main` after L1a and L1b merged).

OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; no model switch. The launch spec was not staged.

## Baseline

```text
$ npm run lint
✖ 23 problems (0 errors, 23 warnings)

react-hooks/set-state-in-effect   21
react-hooks/exhaustive-deps        1  (existing AnswerTimer)
@next/next/no-location-assign-relative-destination 1  (existing)
```

All 21 measured sites matched the task list.

## Fixes by pattern

| File | Pattern |
|---|---|
| `AppLockGate.tsx` | Reset slow-check state during render when loading changes; the timer only sets it asynchronously. |
| `ApplicationDetail.tsx` | Initial load starts in an effect with no synchronous state; reload handlers set loading themselves. |
| `InstallPrompt.tsx` | Storage-backed dismissed state via `useSyncExternalStore`. |
| `NotificationBell.tsx` | Initial fetch deferred to a timer; interval unchanged. |
| `OfflineIndicator.tsx` | Online/offline store via `useSyncExternalStore`. |
| `TemplateDefaultSetting.tsx` | Settings derived from query data with a local override. |
| `ThemeToggle.tsx`, `UserMenu.tsx` | Shared theme store via the new `useClientValue` hook; both controls update each other. |
| `TimeGreeting.tsx`, `HatchTopBar.tsx` | Shared greeting store via `useClientValue`. |
| `TodayScreen.tsx` | Date label store via `useClientValue`. |
| `AnswerTimer.tsx` | Reset elapsed during render when `isRunning` changes; interval unchanged. |
| `FocusAreaEditor.tsx` | Reset form during render when open/initial/area key changes. |
| `InterviewBrief.tsx` | Clear error only after a successful fetch. |
| `PracticePlan.tsx` | Initial loading state starts true; no synchronous reset in the loader. |
| `AiSetupReminder.tsx` | Snooze store plus a cached current-time store; visibility derived in render. |
| `RemembersList.tsx` | Initial load in an effect with no synchronous state; retry sets loading/error in its handler. |
| `AiCapabilitiesForm.tsx` | Hydration and default-provider selection adjusted during render; discovery reset moved to the mode handler. |
| `useMediaQuery.ts` | `useSyncExternalStore` with server snapshot `false`. |
| `lib/setup.ts` | Loading is derived from visibility; no synchronous setLoading in the effect. |

One shared hook was added: `src/hooks/useClientValue.ts` (generic `useSyncExternalStore` wrapper with theme, greeting and current-time stores). Its test verifies two subscribers update together when the theme changes. No eslint-disable comments.

The temporary warn block and its comment were removed from `frontend/eslint.config.mjs`; the config is back to N3's native flat config.

## Checks

```text
$ npm run lint
✖ 2 problems (0 errors, 2 warnings)
# existing exhaustive-deps and no-location-assign-relative-destination only

$ npm run type-check
exit 0

$ npx vitest run
Test Files  128 passed (128)
     Tests  787 passed (787)

$ npm run build
✓ Compiled successfully
ƒ Proxy (Middleware)
exit 0

$ PLAYWRIGHT_BASE_URL=http://127.0.0.1:3413 npx playwright test e2e/l1c-theme-temp.spec.ts e2e/route-contract.spec.ts e2e/h5-csp.spec.ts --project=chromium
50 passed (1.4m)

$ git diff --check
exit 0
```

The browser run used production mode on spare port 3413 with mocked APIs. `h5-csp` asserts no console errors on every route/theme, so `/today`, `/tracker` and `/settings/general` had no hydration errors. A temporary spec (removed after the run) toggled the theme from both the mobile ThemeToggle and the UserMenu theme row and verified the document theme changed each time, proving both controls agree.

## Mutation

Temporarily added `useEffect(() => { setSlowCheck(true); }, [])` to `AppLockGate.tsx`:

```text
$ npm run lint
1 error, 2 warnings
react-hooks/set-state-in-effect
```

The line was removed and lint returned to 2 warnings / 0 errors.

## Review repair

Medium finding: sharing `greetingStore` changed HatchTopBar from “Good evening” to “Good night” after 21:00, but the dashboard spec and existing copy only allow morning/afternoon/evening.

- `HatchTopBar.tsx` keeps its existing `getGreeting()` and uses `topBarGreetingStore = { ...greetingStore, getSnapshot: getGreeting }`. `TimeGreeting` stays on the shared `greetingStore`.
- Added `navigation.test.tsx` case at 22:00 local time expecting “Good evening”. It failed on `71c3652` (received “Good night”) and passes after the fix.
- Removed the stray blank line before the second effect in `AppLockGate.tsx`.

### Checks

```text
$ npm run lint
2 problems (0 errors, 2 warnings)  # the existing baseline warnings

$ npm run type-check
exit 0

$ npx vitest run
Test Files  128 passed (128)
     Tests  788 passed (788)

$ npm run build
✓ Compiled successfully

$ git diff --check
exit 0
```

Playwright on test backend 8416 / frontend 3422 with `API_URL` set at build and runtime:

```text
$ PLAYWRIGHT_BASE_URL=http://127.0.0.1:3422 npx playwright test e2e/dashboard.spec.ts e2e/h5-csp.spec.ts --project=chromium
74 passed, 2 failed (1.5m)
```

The greeting test passes. The two failures are pre-existing dashboard drift, not the greeting: the spec looks for sidebar links “Stream/Tracker/Prep” while the current UI labels them “Pipeline/Applications/CV Studio/Interview Prep”, and “Agents active” is not rendered with the empty test database. All 35 h5-csp route/theme checks pass with zero console errors. Both test servers were stopped; ports 8416 and 3422 are free.

### NotificationBell CI fix

The first repair deferred the initial notification fetch with `setTimeout`, which broke the existing immediate badge test. The effect now starts an inline async load immediately and keeps the 15 s interval; the test is green and lint still has only the two baseline warnings. Full checks after this fix: type-check, 788 Vitest tests, build and `git diff --check` pass.
