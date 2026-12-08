# N2 evidence — ESLint 9 and flat config

Task: 0.30.0 N2, spec §5 N2. Branch: `release-030/n2-eslint-9`.

Base: `f469e3a09635366c5a376c35d5e0f25bd36b0ce8` (`origin/main` after N1 React 19 and D2 merged).
Worktree: `/tmp/opencode/hatch-n2-eslint9` (outside the repository). Node `v24.19.0`.
Executed by Agent two; model `opencode-go/deepseek-v4.1-flash` (DeepSeek V4.1 Flash 1017). The launch spec was not staged or edited.

Owner decision, 7 December 2026: `eslint-config-next` stays at `^15.5.29` in N2. Version 15 has no flat export; 16.x does, but its config turns on `eslint-plugin-react-hooks` v7 rules and changes the rule set. N2 uses the documented Next.js 15 way, `FlatCompat` from `@eslint/eslintrc`; N3 later moves to the 16.x flat export.

## Baseline on main, before any change

```text
$ npm ci
added 679 packages, and audited 680 packages in 17s
6 vulnerabilities (1 low, 5 moderate)
npm warn deprecated eslint@8.57.1: This version is no longer supported...
npm warn deprecated inflight@1.0.6 ...
npm warn deprecated @humanwhocodes/config-array@0.13.0 ...
npm warn deprecated rimraf@3.0.2 ...
npm warn deprecated glob@7.2.3 ...
npm warn deprecated @humanwhocodes/object-schema@2.0.3 ...
npm warn allow-scripts 2 packages have install scripts not yet covered by allowScripts:
npm warn allow-scripts   esbuild@0.28.2 (postinstall: node install.js)
npm warn allow-scripts   unrs-resolver@1.12.2 (postinstall: node postinstall.js)
exit 0
```

No peer (`ERESOLVE`) warnings before or after.

```text
$ npm run lint
> eslint src e2e --ext .ts,.tsx

/tmp/opencode/hatch-n2-eslint9/frontend/src/components/coach/AnswerTimer.tsx
  26:6  warning  React Hook useEffect has missing dependencies: 'elapsed' and 'onElapsed'. ...  react-hooks/exhaustive-deps

✖ 1 problem (0 errors, 1 warning)
exit 0
```

```text
$ npx eslint src e2e --ext .ts,.tsx -f json -o /tmp/opencode/n2/before.json
exit 0
# 396 files linted, 1 message

$ npx eslint --print-config src/app/layout.tsx > /tmp/opencode/n2/before-config.json
exit 0
# 52 rules
```

## Change

`frontend/package.json`:

- `eslint`: `^8` → `^9.39.5` (installed `9.39.5`, latest 9.x; ESLint 10 not used)
- `@eslint/eslintrc`: added `^3.3.7` (installed `3.3.7`)
- `eslint-config-next`: unchanged at `^15.5.29`
- `lint`: `eslint src e2e --ext .ts,.tsx` → `eslint src e2e`

No other direct dependency changed. Lockfile diff is the ESLint 9 graph only: `eslint`/`@eslint/js`/`@eslint/eslintrc`/`espree`/`eslint-scope` and their transitive additions/removals; no product dependency moved.

`frontend/eslint.config.mjs` (new):

```js
import { FlatCompat } from "@eslint/eslintrc";

const compat = new FlatCompat({ baseDirectory: import.meta.dirname });

export default [
  { ignores: [".next/**", "node_modules/**", "out/**", "build/**", "next-env.d.ts"] },
  ...compat.extends("next/core-web-vitals").map((c) => ({ ...c, files: ["**/*.ts", "**/*.tsx"] })),
];
```

`frontend/.eslintrc.json` (`{"extends": "next/core-web-vitals"}`) deleted. The `files` scoping reproduces `--ext .ts,.tsx`. No preset was added and no rule was disabled or changed. `FlatCompat` loaded `next/core-web-vitals` without a shape adjustment.

`frontend/knip.json` not changed: it does not name the old config.

## After

```text
$ npm ci
added 674 packages, and audited 675 packages in 14s
6 low severity vulnerabilities
npm warn deprecated eslint@9.39.5: This version is no longer supported...
npm warn allow-scripts 2 packages have install scripts not yet covered by allowScripts:
npm warn allow-scripts   esbuild@0.28.2 (postinstall: node install.js)
npm warn allow-scripts   unrs-resolver@1.12.2 (postinstall: node postinstall.js)
exit 0
```

```text
$ npm run lint
> eslint src e2e

/tmp/opencode/hatch-n2-eslint9/frontend/src/components/coach/AnswerTimer.tsx
  26:6  warning  React Hook useEffect has missing dependencies: 'elapsed' and 'onElapsed'. ...  react-hooks/exhaustive-deps

✖ 1 problem (0 errors, 1 warning)
exit 0
```

Baseline: 1 problem (0 errors, 1 warning). After: 1 problem (0 errors, 1 warning).

### JSON comparison

`before.json` and `after.json` each contain 396 files and exactly one message. The sorted `(filePath, ruleId, severity)` lists are identical; the full message text is identical too:

```text
before: (src/components/coach/AnswerTimer.tsx, react-hooks/exhaustive-deps, 1)
after:  (src/components/coach/AnswerTimer.tsx, react-hooks/exhaustive-deps, 1)
```

### Rule-set comparison

`--print-config` grew from 4,326 to 28,209 bytes because flat config inlines the parser and `languageOptions` where eslintrc used references; the rule map did not change.

```text
$ python3 compare rules
rule counts: 52 52
only before: []
only after: []
severity diffs: 0
option/severity diffs: 0
```

ESLint 8 prints severities as `"warn"`/`"off"`/`"error"` and ESLint 9 prints `1`/`0`/`2`; after normalising that encoding, all 52 rule names, severities and options are identical. No difference remains.

## Checks

```text
$ npm run type-check
exit 0

$ npx vitest run
Test Files  125 passed (125)
     Tests  781 passed (781)
exit 0
# Known flaky ConversationSession "preserves the legacy page" passed on the first run; no rerun needed.

$ npm run build
✓ Compiled successfully
exit 0

$ npm audit --omit=dev
found 0 vulnerabilities
exit 0

$ python -m pytest -q scripts/tests/test_frontend_lint.py scripts/tests/test_ci_lint.py
..                                                                       [100%]
2 passed in 0.08s
exit 0
# Both tests unchanged; they assert `eslint`, `src`, `e2e`, and no `--ignore-pattern`, all still true.

$ python scripts/check_docs.py
Documentation validation passed.
exit 0

$ git diff --check
exit 0
```

## Files changed

- `frontend/eslint.config.mjs` (new)
- `frontend/.eslintrc.json` (deleted)
- `frontend/package.json`
- `frontend/package-lock.json`
- `docs/implementation-reports/release-0.30.0/N2-evidence.md`
