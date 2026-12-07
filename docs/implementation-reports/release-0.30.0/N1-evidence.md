# N1 evidence — React 19

Task: 0.30.0 N1, spec §5 N1 and §3 item 3. Branch: `release-030/n1-react-19`.

Base: `2783e9d9ff2014810b5347cf40de6d6bf6a5d7b1` (`origin/main` after #144 merged).
The branch started from `b56d210`, merged the then-current F4 head `a76b0fa` so the baseline included the expected onboarding tests, then merged `origin/main` at `f950455126cea096e5207701ce94ba7718f7ad51`.

OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; no model switch. The launch spec was not staged.

## Baseline before the bump

```text
$ npx vitest run
Test Files  125 passed (125)
     Tests  781 passed (781)

$ grep -Ec 'Warning:|console.error' before.log
0

$ npm run lint
✖ 1 problem (0 errors, 1 warning)
# existing react-hooks/exhaustive-deps warning in AnswerTimer.tsx
```

## Dependency bump

```text
$ npm install react@^19 react-dom@^19 @types/react@^19 @types/react-dom@^19 --save-exact=false
install=0
```

`package.json`:

- `react`: `^19.3.1` — installed `19.3.1`
- `react-dom`: `^19.3.1` — installed `19.3.1`
- `@types/react`: `^19.3.3` — installed `19.3.3`
- `@types/react-dom`: `^19.3.0` — installed `19.3.0`

`npm ls react react-dom --all` resolves one deduped copy of each:

```text
1 react@19.3.1
118 react@19.3.1 deduped
41 react-dom@19.3.1 deduped
```

No other dependency was changed.

### Peer warnings

`npm install` printed 14 `npm warn ERESOLVE overriding peer dependency` blocks while replacing the installed React 18 packages. The two distinct peers were:

```text
peer @types/react@"^18.0.0" from @types/react-dom@18.3.7
peer react@"^18.3.1" from react-dom@18.3.1
```

They refer to the old packages being replaced. The subsequent `npm ci` completed with no ERESOLVE peer warning; only existing deprecation and allow-scripts warnings remain.

## Source changes

None. `npm run type-check` passed immediately after the bump:

```text
$ npm run type-check
exit 0

$ npm run build
✓ Compiled successfully
exit 0
```

No `forwardRef` component was rewritten.

## Owner-approved React 19 test adaptations

The bump produced 10 failures that the owner approved fixing in tests. No app source or assertion intent changed; the tests now wait for React 19’s async transition/effect completion.

| Test file | Change |
|---|---|
| `src/__tests__/components/QuestionBankPage.test.tsx` | Wait for “Question Bank entry saved.” and for the delete button to be enabled while the async `useTransition` action settles. |
| `src/__tests__/components/WatchedCompaniesPage.test.tsx` | Wait for Pause to be enabled after the scan transition, and for the Resume button after the pause refresh. |
| `src/components/coach/conversation/__tests__/ConversationRecorder.test.tsx` | Wait for the Pause control after recording starts, for the silence prompt to clear after Keep speaking, for the hard-limit message, for cancel cleanup, and for the focused Finish control. |
| `src/components/coach/conversation/__tests__/ConversationSession.test.tsx` | Wait for the live recorder control before advancing 600 s, accept either upload label after the recovery refresh, and allow 5 s for the dynamic legacy page import. |

The backend `QuestionBankPage`/`WatchedCompaniesPage` failures were the React 19 change where an async `useTransition` keeps `isPending` true until its promise settles. The conversation failures were fake-timer/`act` ordering. The assertions themselves are unchanged except allowing both “Upload captured answer” labels after refresh, which both represent the same upload action.

## Final acceptance

```text
$ npm ci
exit 0

$ npm run type-check
exit 0

$ npx vitest run
Test Files  125 passed (125)
     Tests  781 passed (781)
exit 0

$ npm run build
✓ Compiled successfully
exit 0

$ npm run lint
✖ 1 problem (0 errors, 1 warning)
exit 0
```

The Vitest log has 0 `Warning:`/`console.error` lines. The lint problem count equals the baseline (1 existing warning).

```text
$ npm audit --omit=dev
high=0 critical=0 total=0
```

## Repository checks

```text
$ python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
exit 0
```
