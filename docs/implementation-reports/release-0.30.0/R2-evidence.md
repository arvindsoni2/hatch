# R2a evidence — 0.30.0 release-candidate verification

Task: 0.30.0 R2a, release-candidate verification before the tag. Branch: `release-030/r2-release-candidate`. Base: `origin/main` `fc5634c90afb33141ed6a982d7cbb25825cad1b2` (`Merge pull request #166 from arvindsoni2/release-030/r1-notes-version`). Worktree: `/tmp/opencode/hatch-r2`. Node `v24.19.0`; fresh Python 3.12 venv at `/tmp/opencode/r2-venv`.

No product code, dependency, version, tag, release, push, or merge change. No e2e suite was run. No test server was started. Ports 3000, 8000, 8080, 8081, 8082 and 8090 had no listeners during and after the run.

## Result

All required checks passed. CI and CodeQL completed successfully for `fc5634c`. GitHub authentication was invalid (HTTP 401), so open Dependabot and CodeQL alert state could not be read; open PRs were read through the unauthenticated REST endpoint. No tag `v0.30.0` and no `v0.30.0` release exist.

| Area | Result |
|---|---|
| Frontend install, lint, type-check, tests, build, audits | pass (lint 0 errors, 2 warnings; 788 tests) |
| Template install and audit | pass (0 vulnerabilities) |
| Backend fresh-venv install, `pip check`, ruff, pytest, alembic | pass (4457 tests, one head) |
| pip-audit, seven profiles | pass with the four orjson allowlist entries |
| Repository root tests, `make audit-scripts`, docs/README checks, `git diff --check` | pass |
| Backend and frontend images, DOCX render, Compose config | pass |
| GitHub CI / CodeQL for `fc5634c` | pass |
| GitHub open PRs | 1 open PR (#167) |
| GitHub Dependabot / CodeQL alerts | skipped: HTTP 401 |

## Environment

```text
$ node -v
v24.19.0
$ npm -v
11.17.0
$ /tmp/opencode/r2-venv/bin/python --version
Python 3.12.16
$ docker --version
Docker version 29.10.2, build 57d3ebd
$ docker compose version
Docker Compose version v5.1.4
$ shellcheck --version
version: 0.11.0
$ pwsh --version
PowerShell 7.7.1
```

## Frontend

```text
$ cd frontend && npm ci
added 596 packages, and audited 597 packages in 11s
found 0 vulnerabilities
exit 0
```

`npm ci` also printed npm's `allow-scripts` notice for `esbuild@0.28.2` and `unrs-resolver@1.12.2`; it is a warning, not a failure.

```text
$ npm run lint
> jobpilot-frontend@0.30.0 lint
> eslint src e2e

/tmp/opencode/hatch-r2/frontend/src/components/coach/AnswerTimer.tsx
  30:6  warning  React Hook useEffect has missing dependencies: 'elapsed' and 'onElapsed'. ...  react-hooks/exhaustive-deps

/tmp/opencode/hatch-r2/frontend/src/components/jobs/JobUrlImportModal.tsx
  48:9  warning  Do not use `window.location.assign()` to navigate to internal Next.js pages. ...  @next/next/no-location-assign-relative-destination

✖ 2 problems (0 errors, 2 warnings)
exit 0
```

```text
$ npm run type-check
> jobpilot-frontend@0.30.0 type-check
> tsc --noEmit
exit 0
```

```text
$ TZ=UTC npx vitest run
 RUN  v4.1.12 /tmp/opencode/hatch-r2/frontend

 Test Files  128 passed (128)
      Tests  788 passed (788)
   Start at  16:06:47
   Duration  73.17s (transform 10.72s, setup 21.16s, import 54.86s, tests 131.42s, environment 240.08s)
exit 0
```

```text
$ npm run build
> jobpilot-frontend@0.30.0 build
> next build

▲ Next.js 16.5.1 (Turbopack)
✓ Compiled successfully in 6.9s
  Finished TypeScript in 11.2s ...
✓ Generating static pages using 7 workers (28/28) in 284ms
ƒ Proxy (Middleware)
exit 0
```

```text
$ npm audit
found 0 vulnerabilities
exit 0

$ npm audit --omit=dev
found 0 vulnerabilities
exit 0

$ npm audit --audit-level=high --json | python ../scripts/check_audit_allowlist.py npm
npm audit is covered by the allowlist
exit 0
```

## Backend

Fresh venv install, exactly the requested profile set:

```text
$ python -m venv /tmp/opencode/r2-venv
$ /tmp/opencode/r2-venv/bin/pip install -r requirements-dev.txt \
    -r requirements-observability.txt -c constraints.txt \
    --extra-index-url https://download.pytorch.org/whl/cpu
Successfully installed ... orjson-3.13.0 torch-2.15.0+cpu ... transformers-5.26.0 ...
exit 0
```

```text
$ pip check
No broken requirements found.
exit 0

$ ruff check app/ tests/
All checks passed!
exit 0

$ alembic heads
6e209652647a (head)
exit 0
```

One head only, so no branch or merge point.

```text
$ python -m pytest -q --no-cov
4457 passed, 19 warnings in 745.47s (0:12:25)
exit 0
```

The warnings are existing `UserWarning`/deprecation output from the LLM factory and pytest-asyncio configuration; there are no failures.

### pip-audit

Allowlist validation and the ignore set:

```text
$ python scripts/check_audit_allowlist.py validate
Allowlist OK (4 entries)

$ python scripts/check_audit_allowlist.py pip-ignores
--ignore-vuln PYSEC-2026-4403 --ignore-vuln PYSEC-2026-4404 --ignore-vuln PYSEC-2026-4405 --ignore-vuln PYSEC-2026-4406
```

Every profile was audited with the constraints file, the CPU PyTorch index, and those ignores:

```text
$ PIP_CONSTRAINT=$PWD/backend/constraints.txt pip-audit -r backend/requirements-<profile>.txt \
    --extra-index-url https://download.pytorch.org/whl/cpu --progress-spinner off \
    --ignore-vuln PYSEC-2026-4403 --ignore-vuln PYSEC-2026-4404 \
    --ignore-vuln PYSEC-2026-4405 --ignore-vuln PYSEC-2026-4406
```

| Profile | Output | Exit |
|---|---|---|
| core | `No known vulnerabilities found, 4 ignored` | 0 |
| browser | `No known vulnerabilities found, 4 ignored` | 0 |
| local-ai | `No known vulnerabilities found, 4 ignored`; `torch ... could not be audited` | 0 |
| observability | `No known vulnerabilities found, 4 ignored` | 0 |
| perception | `No known vulnerabilities found`; `torch ... could not be audited` | 0 |
| full | `No known vulnerabilities found, 4 ignored`; `torch ... could not be audited` | 0 |
| dev | `No known vulnerabilities found, 4 ignored`; `torch ... could not be audited` | 0 |

The local-ai, perception and full profiles use the CPU torch wheel, which is not on PyPI; pip-audit prints `Dependency not found on PyPI and could not be audited: torch (2.15.0+cpu)` for each. This is the same limitation as the CI audit.

Without the ignores, core reports exactly the four allowlisted advisories and nothing else:

```text
$ PIP_CONSTRAINT=$PWD/backend/constraints.txt pip-audit -r backend/requirements-core.txt --progress-spinner off
Found 4 known vulnerabilities in 1 package
Name   Version ID              Fix Versions
------ ------- --------------- ------------
orjson 3.13.0  PYSEC-2026-4404
orjson 3.13.0  PYSEC-2026-4405
orjson 3.13.0  PYSEC-2026-4403
orjson 3.13.0  PYSEC-2026-4406
exit 1
```

## Templates

```text
$ cd backend/app/templates && npm ci
added 22 packages, and audited 23 packages in 857ms
found 0 vulnerabilities
exit 0

$ npm audit
found 0 vulnerabilities
exit 0

$ npm audit --audit-level=high --json | python ../../../scripts/check_audit_allowlist.py npm
npm audit is covered by the allowlist
exit 0
```

## Repository root

```text
$ python -m pytest -q --no-cov scripts/tests
141 passed in 1.59s
exit 0

$ make audit-scripts
...
141 passed in 1.12s
reset-user-data isolated test passed
3 passed in 0.16s
[PASS] tag fresh install clones only the tag
[PASS] tag existing install checks out instead of pulling
[PASS] failed tag checkout stops the install
[PASS] HATCH_REF reaches the installer
[PASS] hatch.ps1 resolves CLI from managed install config instead of wrapper directory only
[PASS] check-only non-interactive run exits deterministically without cloning install directory
[PASS] copied hatch.ps1 wrapper runs CLI from configured source_dir with spaces
exit 0
```

`make audit-scripts` ran `bash -n`, `shellcheck -S warning`, the Linux and Podman installer suites, reset-app-lock, Docker runtime, verify-runtime, the scripts pytest suite, `compileall`, the Windows installer suite through `pwsh`, the dead-code check, and `docker compose config --no-env-resolution --quiet`. The 31 TAP installer checks, 5 Podman checks, 10 reset checks, 5 runtime checks and 2 verify-runtime checks all passed.

```text
$ python scripts/check_docs.py
Documentation validation passed.
exit 0

$ python scripts/check_readme_contract.py
README contract passed.
exit 0

$ git diff --check
exit 0
```

`check_docs.py` validates relative Markdown links and images, so the links in the edited notes and checklist were resolved.

## Images and Compose

Both images were built from the `fc5634c` worktree. The default buildx driver did not load the first build, so each image was rebuilt with `--load`; the second build was cached and loaded.

```text
$ docker build --load -t hatch-r2-backend:fc5634c backend
exit 0

$ docker build --load -t hatch-r2-frontend:fc5634c frontend
exit 0

$ docker image inspect ...
backend  sha256:d1ad700f9d4474960dc808f3ab1349813b095036be7ef3ebd0c241e08b75396f
frontend sha256:714595d5cd9caece9c0f2759c6952626ab2000b2b379434e13b169a8d191df99

$ docker run --rm --entrypoint id hatch-r2-backend:fc5634c -u
1000

$ docker run --rm --entrypoint python hatch-r2-backend:fc5634c -m scripts.render_docx_check
render-ok
exit 0
```

```text
$ cp .env.example .env
$ docker compose -f docker-compose.yml config --quiet
exit 0
$ rm .env

$ docker compose -f docker-compose.easy.yml config --quiet
exit 0
```

The temporary `.env` was removed; `git status` does not list it.

The backend image runs as UID 1000, matching the non-root image contract.

## GitHub

`gh auth status` reports the stored token is invalid:

```text
$ gh auth status
github.com
  X Failed to log in to github.com account arvindsoni2 (default)
  - Error: HTTP 401: Bad credentials (https://api.github.com/)
exit 1
```

Unauthenticated reads for the public commit succeeded.

Check runs for `fc5634c90afb33141ed6a982d7cbb25825cad1b2`:

```text
Analyze (python)              completed  success
Analyze (actions)             completed  success
Analyze (javascript-typescript) completed success
backend                       completed  success
docs                          completed  success
frontend                      completed  success
windows-installer             completed  success
```

Workflow runs:

```text
CI              completed  success  fc5634c90afb33141ed6a982d7cbb25825cad1b2
Push on main    completed  success  fc5634c90afb33141ed6a982d7cbb25825cad1b2
```

`Push on main` is the dynamic GitHub CodeQL workflow. The three `Analyze` check runs are the CodeQL languages.

Open pull requests, read through the unauthenticated REST endpoint:

```json
[{"draft":false,"number":167,"title":"D5: hold tenacity and mpmath in Dependabot","user":"arvindsoni2"}]
```

Skipped with the recorded error:

```text
$ gh pr list --state open
HTTP 401: Requires authentication (https://api.github.com/graphql)

$ gh api repos/arvindsoni2/hatch/dependabot/alerts
{"message": "Requires authentication", "status": "401"}
exit 1

$ gh api repos/arvindsoni2/hatch/code-scanning/alerts
{"message": "Requires authentication", "status": "401"}
exit 1
```

No tag or release was created:

```text
$ git tag -l v0.30.0
(no output)
$ gh api repos/arvindsoni2/hatch/releases --jq '[.[] | select(.tag_name=="v0.30.0")] | length'
0
```

## Wording fix

`docs/releases/v0.30.0.md` and `CHANGELOG.md` Known limits now read:

Before:

```text
- The F7 installer failure path uses `sed -l` on non-GNU `sed`; that path was not run on macOS.
```

After:

```text
- On macOS the installer's failure message uses `sed -l`; that path was not run on macOS.
```

```text
$ python scripts/make_release_body.py v0.30.0
Wrote docs/releases/v0.30.0-github-body.md
exit 0
```

The regenerated body contains the same new sentence. `check_docs.py` and `check_readme_contract.py` were re-run after the edit and passed.

## Checklist

`docs/operations/RELEASE_CHECKLIST.md` 0.30.0 now ticks only these pre-tag items, each dated 2026-12-11 and linked to this report:

- Release identity: repository, target release, title, default branch, base SHA (R1 base plus the R2 `fc5634c` base), release scope, no tag/release before approval.
- Notes and documentation: notes exist, changelog section order, README references, `0.30.x` support wording, documentation links, `check_docs.py`, `check_readme_contract.py`.
- Security and dependency: `scripts/tests`, `make audit-scripts`, Python/frontend/template audits, no tracked secret or generated artifact.
- Backend and frontend: backend pytest, ruff, alembic, frontend `npm ci`, type-check, tests, build, lint.
- Compose and installer: default and easy `config --quiet`, `bash -n`, `shellcheck`, Linux installer tests, Windows installer and PowerShell 5.1 compatibility, Windows tag-install tests.

The PowerShell 5.1 compatibility step comes from the green `windows-installer` CI job on `fc5634c`; locally PowerShell 7.7.1 ran the mocked Windows installer and tag-install tests. `check_docs.py`, `check_readme_contract.py` and `git diff --check` were re-run after the checklist edit and passed.

Unticked: the verified release commit SHA, publication date, release-note claim tracing, publication-time wording, CodeQL alert review, Dependabot alert review, every Compose combination, tag-install command check, all upgrade and smoke tests, and all publication items.

## Ports

No test server was started. Ports checked after the run:

```text
$ ss -ltnp | grep -E ':(3000|8000|8080|8081|8082|8090)\b'
(no output)
```

## Skips and caveats

- GitHub authentication is invalid. Open Dependabot alerts and open CodeQL alerts were not read; CI and CodeQL check runs for the public commit were read unauthenticated.
- Open PR list uses the REST endpoint because `gh pr list` requires GraphQL authentication.
- `torch` from the CPU wheel index is not auditable by pip-audit on the local-ai, perception and full profiles; the CI job has the same limitation.
- The first image builds used the buildx `docker-container` driver without `--load`; they were rebuilt with `--load` before running the DOCX check.
