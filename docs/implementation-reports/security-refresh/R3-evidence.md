# R3 evidence — publication preparation for v0.20.0

Task / spec sections / ACs: R3, §2, §10 R3, §11–§14. Base: `284d49afa955e4925075fb7a79d2f87badceade2` (`origin/main`, merge commit of PR #132). Branch: `refresh/r3-release-prep`.

OpenCode version · model ID · effort · switches: OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; harness-managed effort; no model switch.

Publication date supplied by the owner: `2026-12-04`.

No protected spec or plan was edited or staged. No product code changed. No tag, annotated tag, draft release or published release exists; `git tag -l v0.20.0`, `git ls-remote --tags origin v0.20.0` and `gh release view v0.20.0` are all empty. The stack was not started. Ports 3000, 8000, 8080, 8081, 8082 and 8090 were not used.

## Files changed

- `docs/releases/v0.20.0.md`, `CHANGELOG.md` — publication date only.
- `docs/releases/v0.20.0-github-body.md` (new) — generated release body with tag-pinned links and images.
- `docs/operations/RELEASE_CHECKLIST.md` — 0.20.0 section, ticking only the checks run here.
- `scripts/make_release_body.py`, `scripts/tests/test_make_release_body.py` (new).
- `docs/implementation-reports/security-refresh/R3-evidence.md` — this report.

## Verification environment

- Python 3.12.16 virtual environment at `/tmp/opencode/r3-venv`, installed from `backend/requirements-dev.txt` with `-c backend/constraints.txt --extra-index-url https://download.pytorch.org/whl/cpu`.
- Node 24.19.0 from `~/.nvm/versions/node/v24.19.0/bin`.
- `cp .env.example .env` for Compose validation, matching the manual install documentation. The file is ignored and was not staged.
- Local AI Compose validation supplied the documented model-file variables (`HATCH_PRIMARY_MODEL_FILE`, `HATCH_TRIAGE_MODEL_FILE`, `HATCH_DEEP_MODEL_FILE`) because the image only validates their presence.
- Docker Desktop's BuildKit instance did not load built images (`No output specified with docker-container driver`) and denied host networking. The image checks therefore used the classic builder with host networking (`DOCKER_BUILDKIT=0 docker build --network=host`); the build inputs and targets are unchanged.

## Frontend verification

```text
$ cd frontend && npm ci
exit 0

$ cd frontend && TZ=UTC npx vitest run
Test Files  122 passed (122)
     Tests  770 passed (770)
exit 0

$ cd frontend && npm run type-check
exit 0

$ cd frontend && npm run build
exit 0

$ cd frontend && npm run lint
✖ 1 problem (0 errors, 1 warning)
exit 0

$ cd frontend && npm audit
found 0 vulnerabilities
exit 0

$ cd frontend && npm audit --omit=dev
found 0 vulnerabilities
exit 0
```

The one lint warning is the existing `react-hooks/exhaustive-deps` warning in `src/components/coach/AnswerTimer.tsx`; there are no lint errors.

## Backend verification

```text
$ cd backend && ruff check app/ tests/
All checks passed!
exit 0

$ cd backend && python -m pytest -q --no-cov
4443 passed, 2 skipped, 19 warnings in 972.46s (0:16:12)
exit 0

$ cd backend && alembic heads
6e209652647a (head)
exit 0

$ cd backend && pip check
No broken requirements found.
exit 0
```

## Dependency audits

`pip-audit` ran for every `backend/requirements*.txt` with `PIP_CONSTRAINT=backend/constraints.txt`, the allowlist ignores, the CPU PyTorch index and the allowlist validation:

```text
$ python scripts/check_audit_allowlist.py validate
exit 0

$ PIP_CONSTRAINT=backend/constraints.txt pip-audit -r <file> --extra-index-url https://download.pytorch.org/whl/cpu --progress-spinner off <allowlist ignores>
```

| Requirements file | Result |
|---|---|
| `requirements.txt` | No known vulnerabilities found (exit 0) |
| `requirements-core.txt` | No known vulnerabilities found (exit 0) |
| `requirements-browser.txt` | No known vulnerabilities found (exit 0) |
| `requirements-local-ai.txt` | No known vulnerabilities found (exit 0) |
| `requirements-observability.txt` | No known vulnerabilities found (exit 0) |
| `requirements-perception.txt` | No known vulnerabilities found (exit 0) |
| `requirements-full.txt` | No known vulnerabilities found (exit 0) |
| `requirements-dev.txt` | No known vulnerabilities found (exit 0) |
| `requirements-test.txt` | No known vulnerabilities found (exit 0) |

The CPU PyTorch wheel is not published on PyPI, so `pip-audit` reports it as skipped in the files that include it; this is the same behaviour as CI.

Frontend and template audits:

```text
$ cd frontend && npm audit
found 0 vulnerabilities
$ cd frontend && npm audit --omit=dev
found 0 vulnerabilities
$ cd backend/app/templates && npm audit
found 0 vulnerabilities
$ cd backend/app/templates && npm audit --omit=dev
found 0 vulnerabilities
```

## Repository checks

```text
$ python scripts/check_docs.py
Documentation validation passed.
exit 0

$ python scripts/check_readme_contract.py
README contract passed.
exit 0

$ python -m pytest -q --no-cov scripts/tests
102 passed in 1.00s
exit 0

$ make audit-scripts
exit 0

$ git diff --check
exit 0
```

`make audit-scripts` ran `bash -n`, `shellcheck -S warning`, the Linux installer test, reset-app-lock, Docker runtime, runtime verification, the script tests, `compileall`, reset-user-data, the backend reset test, the dead-code check and the Windows installer test (including PowerShell 5.1 compatibility).

## Container images

Each target was built from `backend/` with tag `hatch-backend:r3-<target>`, then checked with:

```text
docker run --rm --entrypoint python hatch-backend:r3-<target> -m scripts.render_docx_check
docker run --rm --entrypoint id hatch-backend:r3-<target> -u
```

| Image | Image ID | Size | Render check | Runtime user |
|---|---|---|---|---|
| `hatch-backend:r3-core` | `sha256:43a04603bf8c4041dc8f053ffa44675ffc431340e6135c6d02aa1fec9e41edbd` | 542,837,507 B (517.7 MiB) | `render-ok` | uid 1000 |
| `hatch-backend:r3-browser` | `sha256:dedc49516e3be9ced8bcd799e14363008de9c69b1759b025acef8b31168e1f78` | 1,718,944,877 B (1639.3 MiB) | `render-ok` | uid 1000 |
| `hatch-backend:r3-local-ai` | `sha256:dfec1e2a9093aa2aaa73f4cd965db489b1551d5da0f5d12c2bba662680e81506` | 1,888,389,088 B (1800.9 MiB) | `render-ok` | uid 1000 |
| `hatch-backend:r3-observability` | `sha256:3d3e3b55702ce5445bdca448e921a79f5238aa758929fa19bd6ab2a109118dd6` | 571,812,317 B (545.3 MiB) | `render-ok` | uid 1000 |
| `hatch-backend:r3-full` | `sha256:f9c5c69718da873729ea2d0d93dd553d360af79f8e2c96be436a74858caafba0` | 3,395,876,975 B (3238.6 MiB) | `render-ok` | uid 1000 |
| `hatch-frontend:r3` | `sha256:21c016661f0b0e9cd79543d56878a13117b6cd9fe2c05bd0b8fe7b7a8066c1b0` | 298,038,251 B (284.2 MiB) | built | n/a |

All six `r3-*` images were removed after recording the IDs and sizes. No container was left running.

## Compose validation

`docker compose config --quiet` results after the documented `.env` copy:

| Compose combination | Exit |
|---|---|
| `-f docker-compose.yml` | 0 |
| `-f docker-compose.easy.yml` | 0 |
| `-f docker-compose.yml -f docker-compose.browser.yml` | 0 |
| `-f docker-compose.yml -f docker-compose.local-embeddings.yml` | 0 |
| `-f docker-compose.yml -f docker-compose.full.yml` | 0 |
| `-f docker-compose.yml -f docker-compose.local-ai.yml --profile local-primary --profile local-triage --profile deep` | 0 |
| `-f docker-compose.easy.yml -f docker-compose.local-ai.yml` | 0 |
| `-f docker-compose.yml -f docker-compose.observability.yml --profile observability` | 0 |

The first runs without `.env` failed because the documented manual-install step had not been performed; the local-AI combinations also require the model-file variables and the named profiles. With those documented inputs, every combination passed.

## Alerts and open changes

```text
$ gh api 'repos/arvindsoni2/hatch/code-scanning/alerts?state=open&per_page=100' --paginate --jq length
0

$ gh api 'repos/arvindsoni2/hatch/dependabot/alerts?state=open&per_page=100' --paginate --jq length
0

$ gh pr list --state open
(no output)
```

## Secret scan

`git grep -nIE` ran over all tracked files. The live-tree hits are below; the archive and lockfile additions follow. None is a live secret. This report documents the patterns, so the scan also matches its own text; those self-matches are documentation, not credentials.

| Hit | Why safe |
|---|---|
| `backend/tests/test_services/test_coach_session_plan.py:2190` | `-----BEGIN PRIVATE KEY-----` is an inline test canary; line 2213 asserts it is absent from the selected snapshot. |
| `backend/tests/test_services/test_coach_session_plan.py:2184,2213` | `AKIA-CANARY` is a fake test value. |
| `.env.example:29,30` | Commented placeholder examples (`sk-ant-...`, `sk-...`) with no value. |
| `backend/tests/test_routers/test_profile_router.py:75,80`; `test_settings_router.py:37,42,59`; `test_setup_provider.py:17,22`; `test_provider_catalog.py:37,51,52` | Fake keys used to assert redaction or absence. |
| `backend/tests/test_services/test_coach_session_plan.py:1447,1486`; `backend/tests/runtime/test_execution_gateway.py:749` | Fake canary strings for redaction tests. |
| `backend/benchmarks/coach/reporting.py:14`; `backend/benchmarks/coach/suite_loader.py:27`; `install.ps1:125` | Redaction regular expressions, not secret values. |
| `backend/tests/benchmarks/coach/test_conversational_fixture_contract.py:41`; `backend/tests/test_services/test_provider_catalog.py:23`; `frontend/src/__tests__/codebase/readme-demo-fixture-safety.test.ts:13` | Assertions that `sk-` prefixed text is absent. |
| `backend/app/runtime/intelligence/__init__.py:1`; `backend/app/runtime/intelligence/models.py:114`; `backend/app/services/coach_contracts.py:270`; `backend/tests/runtime/test_job_score_task.py:1`; docs prose in `docs/architecture/Hatch_Runtime_Architecture_Pre_Coach_Phase2_v8_FINAL.md`, `docs/implementation-notes/Hatch_Architecture_Foundation_Implementation_Plan_v2.md`, `docs/implementation-specs/completed/Hatch_Architecture_Foundation_Implementation_Spec_v2.md` and `docs/implementation-reports/coach-phase2/P7-evidence.md` | The pattern `sk-` is a substring of ordinary words such as “task-aware”, “task-specific” and “ask-them”; there is no key value. |
| `backend/tests/test_services/test_model_discovery.py:28,41,47,59,65,75,80` | `hf_client` is an httpx fixture name, not a Hugging Face token. |
| `scripts/tests/test_windows_installer.ps1:161,163` | Fake `sk-live-secret` value used to test redaction. |

Home-path scan hits:

| Hit | Why safe |
|---|---|
| `backend/tests/benchmarks/coach/test_suite_loader.py:173` | Test fixture path `/home/person/profile.yaml`. |
| `backend/tests/runtime/test_otel_correlation.py:104,114`; `test_otel_export_failure.py:48`; `test_runtime_privacy.py:195`; `test_observability/test_coach_failure_isolation.py:239`; `test_observability/test_privacy.py:23,39,58,73`; `test_repositories/test_conversational_session_repository.py:2104,3722`; `test_routers/test_coach_conversation_router.py:986` | Fake `/home/...` paths used as privacy canaries and redaction assertions. |
| `docs/implementation-reports/security-refresh/H0-evidence.md:107` | Records the local private findings path under `/home/asoni/.cache`; no secret and no file content is included. |

Additional secret-pattern hits in the full tracked scan:

| Hit | Why safe |
|---|---|
| `docs/archive/agent-instructions/coach-phase2/AGENTS.md:28`; `phase2-review.md:26`; `docs/archive/implementation-notes/2026-10-22-coach-phase2-readiness-loop-plan.md:118`; `docs/archive/implementation-reports/coach-phase1/coach-phase1-progress-export-repairs-2026-09-27.md:39,40,41,43,53,64,66,80`; `coach-phase1-report-repairs-2026-09-27.md:92,93`; `docs/archive/superseded/superpowers/plans/*.md` (the `task-by-task` lines and `2026-07-17-representative-local-model-selection.md:28`) | `sk-` is a substring of “task”, `task-by-task`, task IDs and historical log names. No key value. |
| `docs/archive/superseded/superpowers/plans/2026-06-02-hardening-llm-tests-security-deps.md:1125` | Fake `sk-test-key-12345` in an archived test plan. |
| `docs/archive/superseded/superpowers/plans/2026-07-14-release-blocker-onboarding-ai-pr2-pr3.md:469,470,474,475` | `hf_client` is an httpx fixture name in an archived plan. |
| `frontend/package-lock.json:9530` | The package name `queue-microtask-1.2.3.tgz` contains the `sk-` substring. |

Additional home-path hits in the full tracked scan:

| Hit | Why safe |
|---|---|
| `docs/archive/implementation-notes/cover-letter-contract-pr1-root-cause.md:45,48` | Historical benchmark directory under `/home/asoni/...`; no credentials or user data. |
| `docs/archive/implementation-reports/runtime/R3-evidence.md:63,88,103,121,143,155,227,290,340,359,370,378,386,420,421,423,503,582` | Historical Docker volume paths for a local worktree; no credentials. |
| `docs/archive/superseded/superpowers/plans/2026-06-01-onboarding-editorial.md:2608`; `2026-06-02-hardening-llm-tests-security-deps.md:1455`; `docs/archive/superseded/superpowers/specs/2026-07-14-release-blocker-onboarding-ai-pr2-pr3-design.md:19` | Historical local repository and source-spec paths; no credentials. |

These archive entries are internal development records, not release artifacts. They contain a local username in paths but no secret, key, token or personal data beyond that username.

## Removed-model and Prettier references

`git grep -n "download-models.sh\|prettier"` returned only historical evidence, the release checklist and a guard test:

- `docs/implementation-reports/security-refresh/X1-evidence.md:172,192` — records the owner-approved removal.
- `docs/implementation-reports/security-refresh/X2-evidence.md:13,32,138,173` — records the Prettier removal and the failing test before the fix.
- `docs/operations/RELEASE_CHECKLIST.md:76` — this checklist item.
- `scripts/tests/test_make_format.py:13,16` — the guard that still prevents an unpinned Prettier step.

No live script, Makefile target or dependency uses either name.

## Release body generation

```text
$ python scripts/make_release_body.py
Wrote docs/releases/v0.20.0-github-body.md
exit 0

$ python -m pytest -q --no-cov scripts/tests/test_make_release_body.py
6 passed in 0.18s
```

The generated body rewrites every relative link to `https://github.com/arvindsoni2/hatch/blob/v0.20.0/<path>` and every image to `https://raw.githubusercontent.com/arvindsoni2/hatch/v0.20.0/<path>`. It preserves anchors and absolute URLs, resolves `../` from `docs/releases/`, and exits non-zero on a missing path. The generated body has 7 raw image URLs and 6 blob links.

## Checklist

Ticked in `docs/operations/RELEASE_CHECKLIST.md` only for the checks run here: identity and base SHA, documentation checks, dependency and secret checks, backend and frontend verification, Compose and installer validation, tag-install command inspection, and the removed-reference check. Tagging, draft release, clean install, upgrade from 0.1.0, browser smoke and publication items remain unticked.

## Publication runbook — do not run

Each step requires owner approval. The installer accepts only `vX.Y.Z` tags, so there is no release-candidate tag; the release candidate is the verified commit in step a.

### a. Final check — Owner approval required

```bash
git fetch origin
RC=$(git rev-parse origin/main)
# Confirm RC is the merge commit of the lxml PR (refresh/r3-lxml).
gh run list --commit "$RC"
# Confirm CI and CodeQL runs are green.
```

Stop if `RC` is not the merge commit of the lxml PR (`refresh/r3-lxml`) or if any required run is not green.

### b. Tag — Owner approval required

```bash
git tag -a v0.20.0 "$RC" -m "Hatch v0.20.0"
git push origin v0.20.0
git ls-remote --tags origin v0.20.0
```

### c. Draft release — Owner approval required

```bash
gh release create v0.20.0 --draft --verify-tag \
  --title "Hatch v0.20.0 — Coach readiness and security refresh" \
  --notes-file docs/releases/v0.20.0-github-body.md
```

The owner opens the draft and confirms every image and link renders.

### d. Clean install and upgrade test — Owner approval required

Clean install, on a separate machine or VM with Docker and nothing on ports 3000 and 8000:

```bash
curl -fsSL https://raw.githubusercontent.com/arvindsoni2/hatch/v0.20.0/install.sh | HATCH_REF=v0.20.0 bash
```

Confirm:

- `git -C ~/.local/share/hatch describe --tags` prints `v0.20.0`.
- Frontend and backend health checks pass.
- App lock, onboarding and AI-later mode work.
- Restart persistence works.
- `hatch update` stays on `v0.20.0`.
- On Windows, the documented `install-hatch.cmd` path from `main` reaches health.

Upgrade from a genuine `v0.1.0` baseline, on a separate clean VM. Run from a checkout of this repository with the `v0.1.0` tag:

```bash
REPO="$(pwd)"
V010="$(git -C "$REPO" rev-parse 'v0.1.0^{commit}')"
V010_ORIGIN="$HOME/.hatch-v010-origin.git"
INSTALL_DIR="$HOME/.local/share/hatch"
HATCH_HOME="$HOME/.hatch"

test ! -e "$V010_ORIGIN"
test ! -e "$INSTALL_DIR"
test ! -e "$HATCH_HOME"

# A local origin whose main is the v0.1.0 commit keeps the v0.1.0 installer's
# git pull --ff-only on that commit instead of fast-forwarding to current main.
git init --bare "$V010_ORIGIN"
git --git-dir="$V010_ORIGIN" fetch "$REPO" "$V010:refs/heads/main"
git --git-dir="$V010_ORIGIN" symbolic-ref HEAD refs/heads/main
git clone "$V010_ORIGIN" "$INSTALL_DIR"
cd "$INSTALL_DIR"
./install.sh --mode ai-later --backend-profile core

# Baseline check.
test "$(git -C "$INSTALL_DIR" rev-parse HEAD)" = "$V010"
git -C "$INSTALL_DIR" rev-parse HEAD
git -C "$REPO" rev-parse 'v0.1.0^{commit}'
```

Answer `N` to the v0.1.0 installer's systemd prompt. Both commit hashes must match; this is the genuine v0.1.0 baseline. The v0.1.0 CLI only has `update --dry-run` (no `--to`), and its installer always clones `main` when no checkout exists, which is why the local origin above is required.

Add the primary fictional data through the v0.1.0 app. Complete first-run onboarding if prompted, open <http://localhost:3000/tracker>, and click **Add manually**. Enter exactly:

- **Job title:** `Fictional Upgrade Test Role`
- **Company:** `Northstar Fictional Systems`
- **Location:** `Fictional City`

Leave the URL, description, notes, date and Coach checkbox empty, then click **Save to Applications**. The card appears in **Applied**. This record is stored in `data/jobpilot.db`, which is ignored by the v0.1.0 `.gitignore`.

Add an ignored marker and restore the real GitHub origin so the v0.20.0 tag is fetchable:

```bash
mkdir -p "$INSTALL_DIR/data/generated"
printf 'fictional repair-cycle upgrade marker\n' > "$INSTALL_DIR/data/generated/repair-cycle-marker.txt"
git -C "$INSTALL_DIR" check-ignore -v data/generated/repair-cycle-marker.txt
git -C "$INSTALL_DIR" remote set-url origin https://github.com/arvindsoni2/hatch.git

test -z "$(git -C "$INSTALL_DIR" status --porcelain)"
```

The `check-ignore` output must name the v0.1.0 `data/generated/` rule. The empty `status --porcelain` is a hard gate: if it prints anything, stop and record the output; do not clean or delete anything.

Upgrade exactly as the 0.20.0 "Upgrading" section says:

```bash
export PATH="$HATCH_HOME/bin:$PATH"
hatch stop
mkdir -p "${HATCH_HOME}/backups/pre-0.20.0"
cd "${INSTALL_DIR}"
cp -a data "${HATCH_HOME}/config" "${HATCH_HOME}/backups/pre-0.20.0/"
cp -a "${HATCH_HOME}/models" "${HATCH_HOME}/backups/pre-0.20.0/"  # optional for local AI

curl -fsSL https://raw.githubusercontent.com/arvindsoni2/hatch/v0.20.0/install.sh | HATCH_REF=v0.20.0 bash
```

Confirm:

```bash
test "$(git -C "$INSTALL_DIR" describe --tags)" = "v0.20.0"
test -f "$INSTALL_DIR/data/generated/repair-cycle-marker.txt"
test -f "$INSTALL_DIR/data/jobpilot.db"
test -d "$HATCH_HOME/backups/pre-0.20.0"
hatch update --dry-run
```

Then open <http://localhost:3000/tracker> and confirm `Fictional Upgrade Test Role` at `Northstar Fictional Systems` is still in **Applied**. `hatch update --dry-run` must report `Already on the newest v0 release (v0.20.0).` The fictional app record, the ignored marker and the pre-upgrade backup folder must all still exist. Do not use `hatch update --to v0.20.0` for this test: the v0.1.0 CLI does not implement it, and the current CLI refuses `--to` on non-tag installs.

### e. Publish — Owner approval required

```bash
gh release edit v0.20.0 --draft=false --latest
gh release view v0.20.0
```

### f. After publication — Owner approval required

Open a follow-up PR that ticks the remaining checklist items and records the post-publication evidence.

## Repair cycle 1

Started from `2a7cca33cde5419f590e515499ef2ed87f324b84` after `git fetch origin` and `git merge origin/main` (fast-forward to the PR #133 merge commit). Repair branch: `refresh/r3-release-prep-repair-1`.

### Runbook upgrade test

The v0.1.0 baseline now uses a local bare origin whose `main` is the `v0.1.0` commit. A checkout is cloned from that origin before the v0.1.0 installer runs, so the installer's `git pull --ff-only` stays on the same commit instead of fast-forwarding to current `main`.

The expected v0.1.0 commit, from `git rev-parse 'v0.1.0^{commit}'`, is `aee460458cecf9b7da1287d699b67f6a88b35ed9`. Both values below must equal that commit:

```text
$ git -C "$INSTALL_DIR" rev-parse HEAD   # expected v0.1.0 commit
aee460458cecf9b7da1287d699b67f6a88b35ed9
$ git -C "$REPO" rev-parse 'v0.1.0^{commit}'
aee460458cecf9b7da1287d699b67f6a88b35ed9
```

The installer-and-upgrade sequence was not executed in this repair cycle; these are the expected values for the owner's clean-VM run.

The runbook restores `origin` to GitHub before the v0.20.0 tag install, then follows the notes' `hatch stop`, backup and tag-installer commands. The upgrade check ends with `hatch update --dry-run` reporting `Already on the newest v0 release (v0.20.0).`; `hatch update --to v0.20.0` is no longer used.

### Screenshots

```text
$ HATCH_README_PREVIEW=1 npm run build
exit 0

$ HATCH_README_PREVIEW=1 npx next start -p 3107
(started on the spare port; no backend running)

$ HATCH_README_PREVIEW=1 PLAYWRIGHT_BASE_URL=http://127.0.0.1:3107 \
    npx playwright test e2e/readme-screenshots.spec.ts
26 passed (30.7s)
```

The 26 passes are 13 captures in each of the two configured Playwright projects. Each test asserts the image is larger than 20 KB, the unmatched-API record is empty, and there are zero CSP violations.

Inspected images:

- `docs/visual-evidence/readme/today-ready.png` shows `Friday 4 December`.
- `docs/visual-evidence/readme/ai-capabilities.png` shows the primary local model `Qwen_Qwen3.5-4B-Q4_K_M.gguf`.

### Release-body guard mutations

Six tests were added. Each was run with its guard removed and restored afterward:

| Removed guard | Test | Failing output |
|---|---|---|
| Repository containment check | `test_path_outside_repository_fails` | `ValueError: ... is not in the subpath of ...` |
| Code-fence skip | `test_links_inside_code_fences_are_untouched` | `ReleaseBodyError: ../missing.md does not exist in the repository` |
| Link-title preservation | `test_link_title_is_preserved` | assertion diff removes `"Operations guide"` |
| Percent encoding | `test_path_with_space_is_percent_encoded` | expected `Release%20Notes.md`, received `Release Notes.md` |
| `mailto:` absolute prefix | `test_mailto_is_untouched` | `ReleaseBodyError: mailto:someone@example.com does not exist in the repository` |
| Committed body freshness | `test_committed_body_matches_generated` | assertion diff reports the appended `stale` text |

The script was restored after each mutation; `scripts/make_release_body.py` is unchanged.

### Repair checks

```text
$ python -m pytest -q --no-cov scripts/tests
108 passed in 1.13s
exit 0

$ python scripts/check_docs.py
Documentation validation passed.
exit 0

$ python scripts/check_readme_contract.py
README contract passed.
exit 0

$ cd frontend && npm run type-check
exit 0

$ cd frontend && npx vitest run
Test Files  122 passed (122)
     Tests  770 passed (770)
exit 0

$ git diff --check
exit 0
```

## Repair cycle 2

Started from `58350c40471de05242bca5cdfa6d424de97ba13c` after `git fetch origin` and `git merge origin/main` (already up to date). Repair branch: `refresh/r3-release-prep-repair-1`.

### v0.1.0 checkout-cleanliness check

A detached `v0.1.0` worktree was created and both marker paths were checked:

```text
$ git worktree add --detach /tmp/opencode/v010-check v0.1.0
HEAD is now at aee4604 Merge pull request #32 from arvindsoni2/release/v0.1.0-preparation

$ git check-ignore -v data/generated/repair-cycle-marker.txt
.gitignore:38:data/generated/	data/generated/repair-cycle-marker.txt
exit 0

$ git check-ignore -v data/repair-cycle-marker.txt
(no output)
exit 1

$ git status --porcelain
?? data/repair-cycle-marker.txt
```

The runbook now enters the primary fictional record through the v0.1.0 app, stores the marker at `data/generated/repair-cycle-marker.txt`, and gates the tag installer on an empty `git status --porcelain`. The worktree was removed after the check.

### Checks

```text
$ python scripts/check_docs.py
Documentation validation passed.
exit 0

$ git diff --check
exit 0
```

## lxml 6.2.1 update

Started from `0ce214554bcd12e75573179f4c9194c1cdf975a2` (`origin/main` after PR #134). Branch: `refresh/r3-lxml`.

The only lxml pins were `backend/constraints.txt`, `backend/requirements.txt` and `backend/requirements-core.txt`; no Dockerfile or other requirements file pins lxml. The update is limited to "upstream security fixes".

### Runtime and dependency check

```text
$ python -c "import lxml.etree as e; print(e.LXML_VERSION, e.LIBXML_VERSION)"
(6, 2, 1, 0) (2, 14, 6)

$ pip check
No broken requirements found.
```

`lxml==6.2.1` installed from the fresh Python 3.12 virtual environment built with `backend/requirements-dev.txt`, `backend/constraints.txt` and the CPU PyTorch index.

### Backend checks

```text
$ cd backend && ruff check app/ tests/
All checks passed!
exit 0

$ cd backend && python -m pytest -q --no-cov
4443 passed, 2 skipped, 19 warnings in 1069.50s (0:17:49)
exit 0

$ cd backend && alembic heads
6e209652647a (head)
exit 0
```

The first full-suite attempt failed because `backend/app/templates/node_modules` was absent; `npm ci` installed the renderer dependencies and the full suite then passed. This was an environment setup issue, not an lxml failure.

### Dependency audits

`python scripts/check_audit_allowlist.py validate` reported `Allowlist OK (0 entries)`. `pip-audit` ran for every `backend/requirements*.txt` with `PIP_CONSTRAINT=backend/constraints.txt`, the CPU PyTorch index and the allowlist ignores. All nine files reported `No known vulnerabilities found` (exit 0); the CPU torch wheel is skipped because it is not on PyPI, as in CI.

### Container images

Every target was rebuilt with the same classic Docker builder setting used in R3 (`DOCKER_BUILDKIT=0 docker build --network=host`), then checked for DOCX rendering, runtime user and lxml version:

| Image | Image ID | Size | Render | uid | lxml |
|---|---|---|---|---|---|
| `hatch-backend:r3-lxml-core` | `sha256:5bd8a75e9bef6959ecd29cf38c4f76c954c8d0194f4fe70d7480856fde6f18a2` | 543,891,931 B (518.7 MiB) | `render-ok` | 1000 | `(6, 2, 1, 0)` |
| `hatch-backend:r3-lxml-browser` | `sha256:3467aefa76688c58048340387c2900496b01924075e64c6aa3c5c2417b47e969` | 1,719,164,011 B (1639.5 MiB) | `render-ok` | 1000 | `(6, 2, 1, 0)` |
| `hatch-backend:r3-lxml-local-ai` | `sha256:cdc1fb381175e00cbfd66a027eb67f74aa275cf4ade912e84cdec3d70fd98c79` | 1,888,608,222 B (1801.1 MiB) | `render-ok` | 1000 | `(6, 2, 1, 0)` |
| `hatch-backend:r3-lxml-observability` | `sha256:896f3f84c27d541a5562a2402ce9836aea434751d1e222b0f5052eba0e7bfb90` | 572,031,452 B (545.5 MiB) | `render-ok` | 1000 | `(6, 2, 1, 0)` |
| `hatch-backend:r3-lxml-full` | `sha256:cd486a586c5b361ceb2c5228dd49a72cc8a0cb080182773e5df8c367d8795c1d` | 3,396,096,108 B (3238.8 MiB) | `render-ok` | 1000 | `(6, 2, 1, 0)` |

All five `r3-lxml-*` images were removed after recording the IDs and sizes. No container was left running and no stack was started.

### Release checks

```text
$ python -m pytest -q --no-cov scripts/tests
108 passed in 1.26s
exit 0

$ python scripts/check_docs.py
Documentation validation passed.
exit 0

$ python scripts/check_readme_contract.py
README contract passed.
exit 0

$ git diff --check
exit 0
```

## Publication (runbook steps a–e)

### a. Final check — owner approved

The release candidate was `e0e0d053e83cebf9e190407ac2001aa752b8b418`, the merge commit of PR #137 (`refresh/r3-lxml`). The `CI` push run and CodeQL run on that commit are green.

### b. Tag — owner approved

The annotated tag `v0.20.0` object `1fa155182379f74f0436b0fec6f9d41b55916826` was pushed and points at `e0e0d053e83cebf9e190407ac2001aa752b8b418`.

### c. Draft release — owner approved

The draft was created from `docs/releases/v0.20.0-github-body.md`. All seven raw image URLs and the pinned `install.sh` URL returned HTTP 200. The published body had two extra trailing blank lines; after normalising trailing newlines, the body generated from the repository notes matched the published body exactly (empty diff).

### d. Clean install and upgrade — owner approved, run by Claude Code

Run on Fedora with rootless Podman behind the Docker API socket, Docker Compose v5.1.4 and host Python 3.15.2.

Clean install:

- `HATCH_REF=v0.20.0 install.sh --mode ai-later --backend-profile core --non-interactive --yes --no-install-docker`.
- `git describe` reported `v0.20.0`.
- Backend and frontend health returned 200/200.
- Backend lxml reported 6.2.1.
- The 6-step onboarding completed.
- AI deferred showed "No AI".
- App lock was set and enforced at `/unlock`.
- A fictional record persisted across `hatch stop` / `hatch start`.
- `hatch update` printed `Already on the newest v0 release (v0.20.0).`
- No systemd unit was created in non-interactive mode.

The install needed Podman-only workarounds: ACLs for the mapped container uid on the data and state directories, then `--resume`. Docker is the documented runtime; rootless Podman is now listed as unsupported in the notes.

Upgrade from 0.1.0, following the runbook:

- The baseline HEAD equalled `aee460458cecf9b7da1287d699b67f6a88b35ed9`.
- The marker was ignored by `.gitignore:38` (`data/generated/`).
- The clean-checkout gate was empty.
- The pre-upgrade backup was copied.
- The tag installer checked out `v0.20.0`.
- Alembic upgraded to head `6e209652647a`.
- The marker, application database and backup folder survived.
- `hatch update --dry-run` reported the newest v0 release.
- The fictional record `Fictional Upgrade Test Role` at `Northstar Fictional Systems` was visible in `/tracker` under **Applied**.

Findings, fixed in the notes before publication:

1. `hatch stop` fails on 0.1.0 because its PATH symlink cannot find `scripts/`; the notes now use the install-directory wrapper.
2. A 0.1.0 install with an app-lock password but unfinished onboarding gets a 409 `password_not_configured` at finalize, and Retry loops; `scripts/reset-app-lock.sh`, then onboarding, completes it. The notes now say this.
3. Rootless Podman cannot write the bind mounts (this predates v0.1.0); the notes now say it is unsupported.

Not run: the Windows `install-hatch.cmd` path (no Windows host).

### e. Publish — owner approved

Published as Latest on `2026-12-04T11:25:40Z` with owner approval, using option A edits listed above.

## Not run / known limits

- The Windows clean-install path was not run (no Windows host).
- The 0.20.1 fixes are separate tasks.
- Docker BuildKit on this machine could not load images or use host networking; the classic builder was used for the image checks and all targets passed.
- The CPU PyTorch wheel is skipped by `pip-audit` because it is not on PyPI; the same allowlist and index are used in CI.

## Ready for review

Yes, after the owner approves the push and CI is green.
