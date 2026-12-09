# N3 RED report — Next.js 16 and `proxy`

Task: release 0.30.0, N3 (high-assurance). Branch `release-030/n3-nextjs-16-proxy`, base `2783e9d` (main after #144).
RED commit: `0738af9`.

N3 starts after N2 merges. Bring this branch up to date with `git merge main` first; do not rebase.

## Test files OpenCode must not edit

- `frontend/src/__tests__/proxy.test.ts` (moved from `middleware.test.ts`)
- `frontend/src/__tests__/security/h5-browser-code.test.tsx`

## What the RED commit changes

`middleware.test.ts` moves to `proxy.test.ts` (Git records it as a rename). In the existing cases, only these change:

- the loader `loadMiddleware` is now `loadProxy`, and it imports `@/proxy` instead of `@/middleware`;
- each case destructures `proxy` instead of `middleware` and calls `proxy(...)`.

No `expect` line changed: `git diff -M 2783e9d 0738af9 -- frontend/src/__tests__/proxy.test.ts` removes no line that contains `expect`. The describe titles and the `x-middleware-request-*` header names stay as they were. Next.js 16.5.0 still uses that prefix in `NextResponse.next` (`dist/server/web/spec-extension/response.js`).

The commit also adds `node:fs` and `node:path` imports and a new `describe("Next.js 16 proxy file convention")` block with the two named tests.

In `h5-browser-code.test.tsx`, the two "CSP middleware" cases import `{ proxy }` from `@/proxy` and call `proxy(...)`. Nothing else in that file changed.

## Named tests

| Test | Asserts |
|---|---|
| `exports proxy and no middleware` | `proxy` is a function; the module has no `middleware` export; `src/proxy.ts` exists and `src/middleware.ts` does not. Next.js 16 stops the build when both files exist. |
| `matcher still covers every path` | `config` equals `{ matcher: "/:path*" }`, the same as today. |

## Observed results on the RED commit

```text
$ npx vitest run src/__tests__/proxy.test.ts src/__tests__/security/h5-browser-code.test.tsx
 FAIL  src/__tests__/proxy.test.ts
Error: Failed to resolve import "@/proxy" from "src/__tests__/proxy.test.ts". Does the file exist?
 FAIL  src/__tests__/security/h5-browser-code.test.tsx
Error: Failed to resolve import "@/proxy" from "src/__tests__/security/h5-browser-code.test.tsx". Does the file exist?
 Test Files  2 failed (2)
```

Vite resolves the import when it transforms each file, so both files fail before any case runs. This includes the unrelated H5 cases in `h5-browser-code.test.tsx`. That is the expected RED state: the module is missing.

`npm run type-check` also fails on this branch until `src/proxy.ts` exists.

## Reference check (not committed)

These steps ran in the worktree and were reverted before committing:

1. `src/middleware.ts` was copied to `src/proxy.ts` with only the export renamed, and `src/middleware.ts` was removed.
2. Both files then passed 35 of 35 tests. `main` has 33 tests in these two files, and the RED commit adds 2.

| Mutation | Result |
|---|---|
| `proxy.ts` also exports `middleware` | `exports proxy and no middleware` fails |
| `middleware.ts` left in place | `exports proxy and no middleware` fails |
| matcher narrowed to `/api/:path*` | `matcher still covers every path` fails |
| bearer added to `/api/health` | `does not inject the bearer token into health checks` fails |

## Assumed interfaces (binding once approved)

| Interface | File | Note |
|---|---|---|
| `export function proxy(request: NextRequest)`: same body as today's `middleware`, synchronous, returns `NextResponse` | `frontend/src/proxy.ts` | Today's `middleware.ts`, renamed. No logic change. No default export is needed. |
| `export const config = { matcher: "/:path*" }` | `frontend/src/proxy.ts` | Unchanged. Do not add `runtime`: `proxy` always runs on Node.js in Next.js 16. |
| `frontend/src/middleware.ts` is deleted | — | It must not remain alongside `proxy.ts`. |

If the pinned codemod (`@next/codemod@<installed next version> middleware-to-proxy`) produces anything other than this, keep the interface above, and record the codemod's output in the evidence.

## Owner approval

On 7 December 2026 the owner approved the assumed interfaces below, and added the `SECURITY_SURFACE.md` fix to N3's files.

## Mismatches for the owner

- `docs/architecture/SECURITY_SURFACE.md` line 299 still names `frontend/src/middleware.ts:middleware`. It says the matcher is `/api/:path*`, but it has been `/:path*` since H2. Owner decision: N3 also edits that line, so it names `frontend/src/proxy.ts:proxy` with matcher `/:path*`.

## Not covered by these tests

- The `Content-Security-Policy` nonce in a real response, script loading with the nonce, the untrusted `Host` response and the `/readme-preview/x` 404 in production. All of these need the Playwright browser check in spec §5 N3, on a spare port.
- That the production build loads `src/proxy.ts`: checked with `npm run build` and the browser check.
