# D1 evidence — frontend minor-and-patch dependency group

- Branch: `release-030/d1-frontend-deps`
- Base: `e5e2ad02542362edaf10cd4a526d9b8d30a2b4d7` (`origin/main` at start)
- Date: 10 December 2026
- Files changed: `frontend/package.json`, `frontend/package-lock.json`, this evidence file.
- No source, test, config or ESLint file changed. No update needed a source change.
- Node 24.19.0. npm 10.9.8.

## What was done

Every direct dependency with a newer minor or patch inside its current major got its
range floor raised to the newest available version, then `npm install` regenerated the
lockfile. The Next.js 16 line (`next`, `react`, `react-dom`, `eslint-config-next`) was
already on the newest patch (`16.5.1` / `19.3.1`) and did not move.

Held as instructed: `typescript` 5.9.3, `eslint` 9.39.5, `tailwindcss` 3.4.19, `vitest`
4.1.12, `date-fns` 3.6.0, `lucide-react` 0.441.0, `@testing-library/jest-dom` 6.9.1,
`jsdom` 31.1.0 (kept on 30.1.3), `knip` 5.88.1, `@vitejs/plugin-react` 4.7.0,
`@types/node` 26 (kept on 24.19.5), `tailwind-merge` 3.7.3 (kept on 2.6.2).
`@mediapipe/tasks-vision` stays exactly `1.2.3`; 1.3.0 was not approved, so it was not
touched.

The lockfile also deduplicated the Radix internals after the Radix bumps and refreshed
transitive packages within their existing ranges. The package count fell from 678 to
597 because 82 nested duplicate entries were hoisted or removed; no direct dependency
was removed or downgraded.

## `npm outdated` before

```text
$ npm outdated
Package                       Current   Wanted   Latest  Location                                   Depended by
@fontsource/roboto-mono         5.2.9    5.3.1    5.3.1  node_modules/@fontsource/roboto-mono       frontend
@mediapipe/tasks-vision         1.2.3    1.2.3    1.3.0  node_modules/@mediapipe/tasks-vision       frontend
@playwright/test               1.60.0   1.65.2   1.65.2  node_modules/@playwright/test              frontend
@radix-ui/react-alert-dialog   1.1.18    1.2.4    1.2.4  node_modules/@radix-ui/react-alert-dialog  frontend
@radix-ui/react-dialog          1.3.3    1.3.4    1.3.4  node_modules/@radix-ui/react-dialog        frontend
@radix-ui/react-popover        1.1.18    1.3.4    1.3.4  node_modules/@radix-ui/react-popover       frontend
@radix-ui/react-select          2.2.6    2.4.4    2.4.4  node_modules/@radix-ui/react-select        frontend
@tanstack/react-query         5.101.0  5.108.7  5.108.7  node_modules/@tanstack/react-query         frontend
@testing-library/jest-dom       6.9.1    6.9.1    8.0.0  node_modules/@testing-library/jest-dom     frontend
@testing-library/react         16.3.2   16.3.3   16.3.3  node_modules/@testing-library/react        frontend
@testing-library/user-event    14.6.1  14.6.15  14.6.15  node_modules/@testing-library/user-event   frontend
@types/node                   24.19.4  24.19.5  26.6.12  node_modules/@types/node                   frontend
@vitejs/plugin-react            4.7.0    4.7.0    6.3.1  node_modules/@vitejs/plugin-react          frontend
autoprefixer                   10.5.0   10.7.1   10.7.1  node_modules/autoprefixer                  frontend
date-fns                        3.6.0    3.6.0    4.4.0  node_modules/date-fns                      frontend
eslint                         9.39.5   9.39.5  10.16.0  node_modules/eslint                        frontend
jsdom                          30.0.1   30.1.3   31.1.0  node_modules/jsdom                         frontend
knip                           5.88.1   5.88.1   6.55.0  node_modules/knip                          frontend
lucide-react                  0.441.0  0.441.0   1.89.0  node_modules/lucide-react                  frontend
playwright                     1.60.0   1.65.2   1.65.2  node_modules/playwright                    frontend
postcss                        8.5.23   8.5.34   8.5.34  node_modules/postcss                       frontend
recharts                        3.8.1   3.11.3   3.11.3  node_modules/recharts                      frontend
tailwind-merge                  2.6.1    2.6.2    3.7.3  node_modules/tailwind-merge                frontend
tailwindcss                    3.4.19   3.4.19    4.3.5  node_modules/tailwindcss                   frontend
typescript                      5.9.3    5.9.3    7.0.2  node_modules/typescript                    frontend
vitest                         4.1.12   4.1.12    5.1.2  node_modules/vitest                        frontend
```

## `npm outdated` after

Only the held packages and their next majors remain.

```text
$ npm outdated
Package                    Current   Wanted   Latest  Location                                Depended by
@mediapipe/tasks-vision      1.2.3    1.2.3    1.3.0  node_modules/@mediapipe/tasks-vision    frontend
@testing-library/jest-dom    6.9.1    6.9.1    8.0.0  node_modules/@testing-library/jest-dom  frontend
@types/node                24.19.5  24.19.5  26.6.12  node_modules/@types/node                frontend
@vitejs/plugin-react         4.7.0    4.7.0    6.3.1  node_modules/@vitejs/plugin-react       frontend
date-fns                     3.6.0    3.6.0    4.4.0  node_modules/date-fns                  frontend
eslint                      9.39.5   9.39.5  10.16.0  node_modules/eslint                     frontend
jsdom                       30.1.3   30.1.3   31.1.0  node_modules/jsdom                      frontend
knip                        5.88.1   5.88.1   6.55.0  node_modules/knip                       frontend
lucide-react               0.441.0  0.441.0   1.89.0  node_modules/lucide-react               frontend
tailwind-merge               2.6.2    2.6.2    3.7.3  node_modules/tailwind-merge             frontend
tailwindcss                 3.4.19   3.4.19    4.3.5  node_modules/tailwindcss                frontend
typescript                   5.9.3    5.9.3    7.0.2  node_modules/typescript                 frontend
vitest                      4.1.12   4.1.12    5.1.2  node_modules/vitest                     frontend
```

## Changed direct dependencies

| Package | Old range | New range | Installed |
|---|---|---|---|
| @fontsource/roboto-mono | ^5.2.9 | ^5.3.1 | 5.3.1 |
| @playwright/test | ^1.60.0 | ^1.65.2 | 1.65.2 |
| @radix-ui/react-alert-dialog | ^1.1.18 | ^1.2.4 | 1.2.4 |
| @radix-ui/react-dialog | ^1.1.1 | ^1.3.4 | 1.3.4 |
| @radix-ui/react-popover | ^1.1.18 | ^1.3.4 | 1.3.4 |
| @radix-ui/react-select | ^2.1.1 | ^2.4.4 | 2.4.4 |
| @tanstack/react-query | ^5.101.0 | ^5.108.7 | 5.108.7 |
| @testing-library/react | ^16.3.2 | ^16.3.3 | 16.3.3 |
| @testing-library/user-event | ^14.6.1 | ^14.6.15 | 14.6.15 |
| @types/node | ^24 | ^24.19.5 | 24.19.5 |
| autoprefixer | ^10.0.1 | ^10.7.1 | 10.7.1 |
| jsdom | ^30.0.1 | ^30.1.3 | 30.1.3 |
| playwright | ^1.58.2 | ^1.65.2 | 1.65.2 |
| postcss | ^8 | ^8.5.34 | 8.5.34 |
| recharts | ^3.8.0 | ^3.11.3 | 3.11.3 |
| tailwind-merge | ^2.5.2 | ^2.6.2 | 2.6.2 |

Already newest patch, unchanged: `next` 16.5.1, `react` 19.3.1, `react-dom` 19.3.1,
`eslint-config-next` 16.5.1. `next` and `eslint-config-next` remain on the same version.

## Checks

### `npm ci`

```text
$ npm ci
added 596 packages, and audited 597 packages in 9s

182 packages are looking for funding
  run `npm fund` for details

found 0 vulnerabilities
npm warn allow-scripts 2 packages have install scripts not yet covered by allowScripts:
npm warn allow-scripts   esbuild@0.28.2 (postinstall: node install.js)
npm warn allow-scripts   unrs-resolver@1.12.2 (postinstall: node postinstall.js)
exit 0
```

### `npm run lint`

Base worktree at `e5e2ad0` and this branch both report 23 warnings, 0 errors.

```text
$ npm run lint   # base e5e2ad0
✖ 23 problems (0 errors, 23 warnings)
exit 0

$ npm run lint   # this branch
✖ 23 problems (0 errors, 23 warnings)
exit 0
```

### `npm run type-check`

```text
$ npm run type-check
> jobpilot-frontend@0.20.0 type-check
> tsc --noEmit
exit 0
```

### `npx vitest run`

```text
$ npx vitest run
 Test Files  127 passed (127)
      Tests  786 passed (786)
   Start at  13:58:45
   Duration  58.40s
exit 0
```

The known flaky ConversationSession "preserves the legacy page" passed on the first
run; no rerun was needed.

### `npm run build`

```text
$ npm run build
▲ Next.js 16.5.1 (Turbopack)
✓ Compiled successfully in 9.9s
  Finished TypeScript in 17.2s ...
✓ Generating static pages using 7 workers (28/28) in 403ms
ƒ Proxy (Middleware)
exit 0
```

### `npm audit`

```text
$ npm audit
found 0 vulnerabilities
exit 0
```

### Playwright version and browser

```text
$ npx playwright --version
Version 1.65.2          # was 1.60.0 before the update

$ npx playwright install chromium
Chrome for Testing 159.0.8154.6 (playwright chromium v1255)
Chrome Headless Shell 159.0.8154.6 (playwright chromium-headless-shell v1255)
FFmpeg v1013
exit 0
```

The Playwright package moved from 1.60.0 to 1.65.2, so the browser build changed and
Chromium 159.0.8154.6 was installed.

### Browser tests

Test backend on `127.0.0.1:8414` with `HATCH_APP_LOCK_ENABLED=false` (fresh test data),
frontend production server on `127.0.0.1:3420` rebuilt with
`API_URL=http://127.0.0.1:8414`.

```text
$ PLAYWRIGHT_BASE_URL=http://127.0.0.1:3420 \
    npx playwright test e2e/h5-csp.spec.ts e2e/h5-camera.spec.ts e2e/route-contract.spec.ts \
    --project=chromium
  71 passed (1.1m)
exit 0
```

Both test servers were stopped afterwards; `ss` shows 3420 and 8414 free.
`e2e/api-flows.spec.ts` was not run, and no live container or live Hatch port was used.

### Repository checks

```text
$ python scripts/check_docs.py
Documentation validation passed.
exit 0

$ git diff --check
exit 0
```

## Notes

- No source change was needed for any update, so D1 did not touch
  `frontend/eslint.config.mjs` or any application file.
- The backend test server used a temporary venv with
  `backend/requirements-core.txt`; the optional local-AI imports are lazy, so the
  API starts without them. This is test environment setup, not a repo change.
