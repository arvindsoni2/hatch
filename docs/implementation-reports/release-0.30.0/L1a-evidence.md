# L1a evidence — react-hooks refs and purity

Task: 0.30.0 L1a. Owner decision of 9 December 2026 (option A): N3 set the three react-hooks v7 rules to `warn` temporarily; L1a fixes `refs` and `purity`.
Branch: `release-030/l1a-hooks-refs-purity`.
Base: `c0d1fec617a7a29682dc33b0392cc2c2abbfa3e5` (`origin/main` after N3).

OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; no model switch. The launch spec was not staged.

## Baseline lint

```text
$ npm ci
$ npm run lint
✖ 109 problems (0 errors, 109 warnings)

react-hooks/refs                  60
react-hooks/purity                 3
react-hooks/set-state-in-effect   44
react-hooks/exhaustive-deps        1
@next/next/no-location-assign-relative-destination 1
```

## Source fixes (no behaviour change)

| File | Fix |
|---|---|
| `src/components/coach/conversation/ConversationRecorder.tsx` | Removed render-phase ref writes (`onHardStop`, authority tuple/epoch/availability, fresh ownership). They sync in effects. Render values now come from state: capture attempt id, live recorder, unsent blob, fresh ownership. Recording/start/stop/upload order and timers are unchanged. |
| `src/components/coach/conversation/ConversationSession.tsx` | `lastRecorderAuthority` moved from a render-read ref to state, set only after a successful live refresh. |
| `src/components/coach/FaceCapture.tsx` | `activeRef.current = active` moved into an effect. Camera lifecycle unchanged. |
| `src/app/today/page.tsx` | `Date.now()` moved into a module helper used by the server page; the displayed `daysUntil` is unchanged. |
| `src/components/KanbanCard.tsx` | The current time is captured once in lazy `useState`; `daysInStatus` is derived from it and `updated_at`. |
| `src/lib/setup.ts` | `startedAt` starts at `0` and is set on first use inside the polling effect instead of during render. |

No `eslint-disable` comments and no rule was changed except removing the two fixed rules from the temporary warn block.

## Lint after

```text
$ npm run lint
✖ 46 problems (0 errors, 46 warnings)

react-hooks/refs                  0
react-hooks/purity                 0
react-hooks/set-state-in-effect   44
react-hooks/exhaustive-deps        1
@next/next/no-location-assign-relative-destination 1
```

`react-hooks/set-state-in-effect` stays in the temporary `warn` block for L1b/L1c, as instructed.

## Mutation check

Temporarily added to `FaceCapture.tsx` after its refs:

```text
if (videoRef.current) { void 0; }
```

```text
$ npm run lint
94:7  error  Error: Cannot access refs during render  react-hooks/refs
✖ 47 problems (1 error, 46 warnings)
exit 1
```

The line was removed and lint returned to 46 warnings / 0 errors.

## Checks

```text
$ npm run type-check
exit 0

$ npx vitest run
Test Files  125 passed (125)
     Tests  783 passed (783)

$ npm run build
✓ Compiled successfully
ƒ Proxy (Middleware)
exit 0

$ PLAYWRIGHT_BASE_URL=http://127.0.0.1:3411 npx playwright test e2e/h5-camera.spec.ts e2e/h5-csp.spec.ts --project=chromium
50 passed (1.5m)
```

Production build served on spare port 3411; no live container port was used and the browser tests mocked their APIs. Targeted `ConversationRecorder`, `ConversationSession`, `FaceCapture` and `KanbanCard` tests were also run after each change (95 passed).

```text
$ git diff --check
exit 0
```

Remaining warnings are the 44 `set-state-in-effect` sites for L1b/L1c, the existing `AnswerTimer` exhaustive-deps warning, and the existing location-assign warning.

## Repair cycle 1

Medium review finding: passive effects can run after paint, so a resolved promise could read the previous authority refs. `useLayoutEffect` runs synchronously after commit, before any later task (including a resolved promise continuation) can observe the refs. The three authority/onHardStop effects in `ConversationRecorder` and the `activeRef` effect in `FaceCapture` now use `useLayoutEffect` with unchanged bodies, dependencies and order.

```text
$ npm run lint
46 problems (0 errors, 46 warnings)  # 0 refs, 0 purity

$ npm run type-check
exit 0

$ npx vitest run
Test Files  125 passed (125)
     Tests  783 passed (783)

$ npm run build
✓ Compiled successfully

$ PLAYWRIGHT_BASE_URL=http://127.0.0.1:3417 npx playwright test e2e/h5-camera.spec.ts e2e/h5-csp.spec.ts --project=chromium
50 passed (1.4m)

$ git diff --check
exit 0
```

Production build served on spare frontend port `3417`; no backend or forbidden port was used. The browser tests mock their APIs.
