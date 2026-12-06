# F4 evidence — onboarding copy when AI is set up later

Task: 0.30.0 F4, spec §4 F4. Branch: `release-030/f4-onboarding-ai-later`.
Base: `9db84d5d117f3f41c7bcee2f3c5154b51ac8a579` (`origin/main`).

OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; no model switch. The launch spec was not staged.

## Files changed

- `frontend/src/app/onboarding/page.tsx` — records whether `triggerAgent("scout")` resolved or rejected, passes `scoutAccepted` to the success screen, derives `aiDeferred` from `aiSetupLater` or `aiMode === "ai-later"`, and passes `passwordRequired` to review.
- `frontend/src/components/onboarding/ScreenSuccess.tsx` — shows the running indicator only when the trigger was accepted; otherwise shows “Scout starts after you set up AI” linking to `/settings/ai`.
- `frontend/src/components/onboarding/StepReview.tsx` — shows “Set up later (No AI)” for the AI row when deferred and uses “Finish setup” unless a password step follows.
- `frontend/src/__tests__/onboarding/ai-later-copy.test.tsx` (new) — four F4 tests plus the owner-approved F1-gap test.
- `docs/implementation-reports/release-0.30.0/F4-evidence.md` — this report.

`StepReview`'s new props are optional with backwards-compatible defaults so the existing direct component test compiles without editing it.

## RED run before the implementation

```text
$ npx vitest run src/__tests__/onboarding/ai-later-copy.test.tsx --reporter=verbose
× success screen says Scout starts after AI setup when the trigger is refused
× success screen says Scout agent running when the trigger is accepted
× review shows Set up later when AI is deferred
× review button says Finish setup when no password step follows
✓ keeps a non-password finalize error on review when a password step was required
Test Files  1 failed (1)
     Tests  4 failed | 1 passed (5)
```

The F1-gap test already passed on main; it guards existing finalize-error behaviour.

## GREEN runs after the implementation

```text
$ npx vitest run src/__tests__/onboarding/
Test Files  2 passed (2)
     Tests  7 passed (7)

$ npm run lint
✖ 1 problem (0 errors, 1 warning)
# existing react-hooks/exhaustive-deps warning in AnswerTimer.tsx

$ npm run type-check
exit 0

$ npm run build
✓ Compiled successfully
exit 0
```

## Mutation check for the F1-gap test

The `caught.code === "password_not_configured"` condition in `page.tsx` was removed temporarily, then restored:

```text
$ npx vitest run src/__tests__/onboarding/ai-later-copy.test.tsx -t "keeps a non-password"
× keeps a non-password finalize error on review when a password step was required
Test Files  1 failed (1)
     Tests  1 failed | 4 skipped (5)
```

The failure was `Unable to find role="alert"`: without the code check, the conflict error opened the password form instead of staying on review. The condition was restored and the test passed again.

## Screenshots

Production build served on spare port `3101` with the API mocked through Playwright routes. No live Hatch port was used. Twelve full-page screenshots were captured under `/tmp/opencode/f4-shots/`:

- `light-1440-review.png`, `light-1440-success-refused.png`, `light-1440-success-accepted.png`
- `light-390-review.png`, `light-390-success-refused.png`, `light-390-success-accepted.png`
- `dark-1440-review.png`, `dark-1440-success-refused.png`, `dark-1440-success-accepted.png`
- `dark-390-review.png`, `dark-390-success-refused.png`, `dark-390-success-accepted.png`

The capture script also asserted, at every theme and width:

- review shows “Set up later (No AI)” and “Finish setup”, and never “Continue to protect workspace”;
- refused success shows “Scout starts after you set up AI” with `href="/settings/ai"` and no running indicator;
- accepted success shows “Scout agent running” and no AI-later link.

Both themes render with the expected tokens, the 390 px layout has no horizontal clipping, and the success link is a normal keyboard-focusable link.

## Repository checks

```text
$ python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
exit 0
```
