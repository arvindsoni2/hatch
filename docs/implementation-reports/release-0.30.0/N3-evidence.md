# N3 evidence — Next.js 16 and `proxy`

Task: 0.30.0 N3, spec §5 N3 and §3. Branch: `release-030/n3-nextjs-16-proxy`.

## Start state and merges

- Base: `f469e3a09635366c5a376c35d5e0f25bd36b0ce8` (`origin/main` before N2 merged).
- RED commits: `0738af9`, `ccbe4bb`, `82283f3`.
- Merge `origin/release-030/n2-eslint-9` (`1875b6c`): `56cac14f5a686c3e86598ac3dc3ee2bbba55399e`.
- Merge `origin/main` (`2530de95a43e9b37ef806cdf00cf7e7345f31093`, N2 PR #148): `4df81d4e17c5123b37109829f20a75cd430e412f`. N2 `1875b6c` is in history; no conflicts.
- Worktree: `/home/asoni/hatch-review/n3`. Node `v24.19.0`.

## Owner decisions, 9 December 2026

1. Option A for the `react-hooks` v7 findings: temporarily set exactly `react-hooks/refs`, `react-hooks/set-state-in-effect` and `react-hooks/purity` to `warn` with the comment `Temporary: 0.30.0 L1 fixes these and restores error.` No rule disabled.
2. Include `frontend/tsconfig.json` in N3 scope, keeping Next 16's required `jsx`/`include` updates and formatting.

## Baseline before the bump

```text
$ npx vitest run src/__tests__/proxy.test.ts src/__tests__/security/h5-browser-code.test.tsx
FAIL src/__tests__/proxy.test.ts
Error: Failed to resolve import "@/proxy" from "src/__tests__/proxy.test.ts". Does the file exist?
FAIL src/__tests__/security/h5-browser-code.test.tsx
Error: Failed to resolve import "@/proxy" from "src/__tests__/security/h5-browser-code.test.tsx". Does the file exist?
Test Files  2 failed (2)
Tests  no tests
exit 1
```

```text
$ npm run lint
✖ 1 problem (0 errors, 1 warning)
exit 0
```

## Next.js 16 bump and codemod

`next` and `eslint-config-next`: `^15.5.29` → `^16.5.1` (latest 16.x; 16.5.0 has the same `eslint-plugin-react-hooks ^7.1.0`). Installed `next@16.5.1`, `eslint-config-next@16.5.1`.

```text
$ npx @next/codemod@16.5.1 middleware-to-proxy .
Processing 406 files...
Results:
0 errors
405 unmodified
1 skipped
0 ok
exit 0
```

Result matches the binding interfaces: `src/middleware.ts` deleted, `src/proxy.ts` created, only `export function middleware` renamed to `export function proxy`; body unchanged; `config = { matcher: "/:path*" }`; no `runtime`; no default export.

Next 16's build rewrote `frontend/tsconfig.json`: `jsx` `preserve` → `react-jsx`, added `.next/dev/types/**/*.ts` to `include`, and reformatted the file. The owner approved keeping it in N3 scope.

## ESLint native 16.x flat export

`frontend/eslint.config.mjs` now uses `defineConfig`, `globalIgnores` and `eslint-config-next/core-web-vitals`; `@eslint/eslintrc` removed. The three v7 rules are set to `warn` after `...nextVitals` per the 9 December decision.

### Lint before the owner override

Before the bump: 1 problem (0 errors, 1 warning), exit 0.
With the native v7 config: **109 problems (107 errors, 2 warnings)**, exit 1.

| Rule | Severity | Count | Files |
|---|---|---:|---:|
| `react-hooks/refs` | error | 60 | 3 |
| `react-hooks/set-state-in-effect` | error | 44 | 36 |
| `react-hooks/purity` | error | 3 | 3 |
| `react-hooks/exhaustive-deps` (pre-existing) | warning | 1 | 1 |
| `@next/next/no-location-assign-relative-destination` | warning | 1 | 1 |

### Lint after the owner override

**109 problems (0 errors, 109 warnings)**, exit 0. All 107 errors became warnings; no count changed.

| Rule | Severity | Count | Files |
|---|---|---:|---:|
| `react-hooks/refs` | warning | 60 | 3 |
| `react-hooks/set-state-in-effect` | warning | 44 | 36 |
| `react-hooks/purity` | warning | 3 | 3 |
| `react-hooks/exhaustive-deps` (pre-existing) | warning | 1 | 1 |
| `@next/next/no-location-assign-relative-destination` | warning | 1 | 1 |

`rules-of-hooks` was probed by putting `useEffect` inside an `if` in `HatchTopBar.tsx`; lint reported `react-hooks/rules-of-hooks` as an error and exited 1. The probe was reverted.

## `next` override

`npm audit` with the override: 0 vulnerabilities. Removed the `next` override block, ran `npm install` (`removed 2 packages, changed 4 packages`), ran `npm audit`: still 0 vulnerabilities. Override stays removed.

## Security surface

`docs/architecture/SECURITY_SURFACE.md` row changed to `frontend/src/proxy.ts:proxy`, matcher `/:path*`; rest of the row unchanged.

## Async request APIs

```text
$ grep -rnE '\b(cookies|headers|draftMode)\s*\(' src e2e
src/app/layout.tsx:37:  const nonce = (await headers()).get("x-nonce") ?? "";
src/lib/server-api.ts:8:  const cookieHeader = (await cookies()).toString();
# no draftMode matches

$ grep -rnE '(params|searchParams)\s*:' src/app --include='page.tsx' --include='layout.tsx' --include='route.ts'
src/app/coach/report/[id]/page.tsx:10:  params: Promise<{ id: string }>;
src/app/jobs/[id]/page.tsx:134:  params: Promise<{ id: string }>,
src/app/readme-preview/[screen]/page.tsx:126:  params: Promise<{ screen: string }>,
```

Both request APIs are awaited; server page `params` are typed `Promise` and awaited. `useParams`/`useSearchParams` usages are client hooks. No synchronous access found.

## Build

```text
$ npm run build
▲ Next.js 16.5.1 (Turbopack)
✓ Compiled successfully in 1185ms
✓ Finished TypeScript
exit 0
ƒ Proxy (Middleware)
```

## Browser check (production mode, port 3410)

Frontend `next start -p 3410` with the local backend on `127.0.0.1:8000`.

```text
route=/        nonce fresh yes  script tags with nonce: 19
route=/today   nonce fresh yes  script tags with nonce: 19
route=/tracker nonce fresh yes  script tags with nonce: 20
route=/unlock  nonce fresh yes  script tags with nonce: 19
untrusted_host_status=400 body={"error":{"code":"untrusted_host"}}
readme_preview_x_status=404

PLAYWRIGHT_BASE_URL=http://127.0.0.1:3410 \
  npx playwright test e2e/h5-csp.spec.ts e2e/h5-camera.spec.ts e2e/route-contract.spec.ts --project=chromium
71 passed (1.2m)
exit 0
```

A first browser run without the backend produced 20 console `Minified React error #441` failures on server-rendered pages; the CSP violation arrays were empty. Starting the local backend (no test changes) made the full set pass.

## Final checks

```text
$ npm ci
added 677 packages, and audited 678 packages in 18s
found 0 vulnerabilities
exit 0

$ npm run lint
✖ 109 problems (0 errors, 109 warnings)
exit 0

$ npm run type-check
exit 0

$ npx vitest run
Test Files  125 passed (125)
     Tests  783 passed (783)
exit 0
# Known flaky ConversationSession "preserves the legacy page" passed on the first run; no rerun needed.

$ npm run build
exit 0

$ npm audit
found 0 vulnerabilities
exit 0

$ python -m pytest -q scripts/tests
139 passed in 2.05s
exit 0

$ python scripts/check_docs.py
Documentation validation passed.
exit 0

$ git diff --check
exit 0
```

## Protected files

```text
$ git diff 0738af9..HEAD -- frontend/src/__tests__/proxy.test.ts frontend/src/__tests__/security/h5-browser-code.test.tsx
(empty, 0 bytes)
```

## Files changed

- `docs/architecture/SECURITY_SURFACE.md`
- `docs/implementation-reports/release-0.30.0/N3-evidence.md`
- `frontend/eslint.config.mjs`
- `frontend/package.json`
- `frontend/package-lock.json`
- `frontend/src/middleware.ts` (deleted)
- `frontend/src/proxy.ts` (added; Git rename)
- `frontend/tsconfig.json` (owner-approved Next 16 update)
