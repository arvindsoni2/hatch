# Hatch Release Checklist

This is the canonical release checklist and evidence record for public Hatch releases. Keep this file aligned with the exact commit being prepared for release. Do not create a parallel release checklist elsewhere.

## 0.30.0 Release Preparation

This section records preparation for `v0.30.0`. It is intentionally unticked until each item is run. The `v0.20.0` and `v0.1.0` evidence below is historical and unchanged.

### Release identity and scope

- [x] Repository confirmed as `arvindsoni2/hatch`. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] Target release confirmed as `v0.30.0`. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] Release title confirmed as `Hatch v0.30.0 — Next.js 16 and the 0.20.0 follow-up fixes`. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] Default branch confirmed as `main`. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] Base SHA recorded: `03039c2136b7002227e2f620d7f696f7a346ad8e` (R1); R2 verified `fc5634c90afb33141ed6a982d7cbb25825cad1b2`. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] Exact verified release commit SHA recorded after final `main` verification: `d106884d65b87e84ceb859545def2bd553ac5ed3` (annotated tag target). — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] Publication date confirmed in `CHANGELOG.md` at tag time: `2026-12-11`. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] Release scope limited to version, changelog, notes, security documentation, and release evidence. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] No tag or GitHub release created before maintainer approval. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).

### Notes and documentation

- [x] `docs/releases/v0.30.0.md` exists with highlights, what's new, security, opt-in features, upgrading, known limits, looking ahead, and exact install commands. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [ ] Every release-note claim traces to a merged PR. Not covered by step d.
- [x] `CHANGELOG.md` has `[0.30.0]` above the unchanged `[0.20.0]` and `[0.1.0]` sections. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] README release references point to `0.30.0`. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] `SECURITY.md` and `docs/architecture/SECURITY_AND_PRIVACY.md` state `0.30.x` support and current controls. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] Release date in notes and `CHANGELOG.md` set to the publication date: `2026-12-11` in both. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] README and `SECURITY.md` current-release wording checked at publication: `0.30.0` and `0.30.x` at `d106884`. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] Documentation links resolve. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] `python scripts/check_docs.py` passes. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] `python scripts/check_readme_contract.py` passes. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).

### Security and dependency checks

- [x] `python -m pytest -q --no-cov scripts/tests` passes. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] `make audit-scripts` passes. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] Blocking Python, frontend, and template audits pass with the allowlist. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] CodeQL state reviewed; no unreviewed Critical or High finding. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] Dependabot alerts and open PRs reviewed. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] No release-blocking secret or generated artifact is tracked. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).

### Backend and frontend verification

- [x] `cd backend && python -m pytest` passes. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] `cd backend && ruff check app/ tests/` passes. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] `cd backend && alembic heads` shows one head. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] `cd frontend && npm ci` passes. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] `cd frontend && npm run type-check` passes. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] `cd frontend && npm test` passes. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] `cd frontend && npm run build` passes. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] `cd frontend && npm run lint` passes. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).

### Compose and installer verification

- [x] `docker compose config --quiet` passes. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [ ] Every documented Compose combination passes `config --quiet`. R2a ran `config --quiet` for the default and easy files; step d used the Podman override; the other combinations were not run.
- [x] `bash -n` passes for the in-scope shell scripts. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] `shellcheck -S warning` passes for the in-scope shell scripts. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] Linux installer tests pass. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] Windows installer tests and PowerShell 5.1 compatibility pass. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] Windows tag-install tests pass. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md).
- [x] Tag-install commands for `v0.30.0` are checked in the notes: the Linux and Windows commands use `v0.30.0`. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).

### Upgrade and smoke testing

R2 step d covers the clean-install, upgrade, trusted-host, first-run and restart cases below with no manual workarounds.

- [ ] Pre-upgrade backup command verified. Step d case 3 took a manual backup per the notes; the documented backup command was not verified on its own.
- [x] Clean install tested on a Docker host and reaches frontend and backend health. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] Clean install tested on rootless Podman and reaches frontend and backend health. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] Upgrade from `0.20.0` tested on a Docker host. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] Upgrade from `0.20.0` tested on rootless Podman, including `hatch doctor` and `hatch restart`; no manual workaround. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] Upgrade from `0.1.0` with a password set and onboarding unfinished completes onboarding without `reset-app-lock` (F1). — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [ ] `hatch update` stays within the installed major version. Not covered by step d; only the `--to` validation path was exercised.
- [x] `hatch update --to vX.Y.Z` validates a specific tag: bad targets `v9.9.9` and `not-a-tag` exited 1. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [ ] MiniCPM5-2B triage download and apply flow tested. Not tested.
- [x] Trusted-host setting verified for the default and a reverse-proxy hostname: `hatch.example.test` returned 200 after restart and other `Host` values returned 400. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] First-run app lock, onboarding, and AI-later mode verified. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [ ] Local model selection and one AI-enabled workflow verified if hardware is available. No AI-enabled workflow was exercised.
- [x] Restart persistence and update flow verified. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).

### Publication

- [x] Final `main` CI and CodeQL runs are green: seven check runs on `d106884` completed successfully. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] Maintainer approves the verified commit: owner instruction on 2026-12-11 to tag, install-test and publish; tag and release made by the reviewer with the owner's GitHub credential. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] Annotated tag `v0.30.0` created and pushed only after approval: tag object `aa93da6`, target `d106884`. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] Draft GitHub release prepared from `docs/releases/v0.30.0-github-body.md`: the published body matches. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [ ] Screenshots and release notes reviewed: all 16 links returned 200; screenshot images not visually reviewed.
- [ ] Tagged installers tested on clean Linux and Windows environments. A clean Windows tag install was not run; step d covered clean Linux installs.
- [x] Maintainer approves publication: owner instruction on 2026-12-11 to tag, install-test and publish; tag and release made by the reviewer with the owner's GitHub credential. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] Release published and marked as expected: `2026-12-11T19:57:41Z`, Latest, not draft or prerelease. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).
- [x] Release evidence table completed: see the Result and Publication tables in R2 evidence. — 2026-12-11, [R2 evidence](../implementation-reports/release-0.30.0/R2-evidence.md#publication).

## 0.20.0 Release Preparation

This section records preparation for `v0.20.0`. It is intentionally unticked until each item is run. The `v0.1.0` evidence below is historical and unchanged.

### Release identity and scope

- [x] Repository confirmed as `arvindsoni2/hatch`. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Target release confirmed as `v0.20.0`. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Release title confirmed as `Hatch v0.20.0 — Coach readiness and security refresh`. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Default branch confirmed as `main`. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Base SHA recorded: `284d49afa955e4925075fb7a79d2f87badceade2`. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Exact verified release commit SHA recorded after final `main` verification. [`e0e0d053e83cebf9e190407ac2001aa752b8b418`] — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Publication date confirmed in `CHANGELOG.md` at tag time. [`2026-12-04`] — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Release scope limited to version, changelog, notes, security documentation, and release evidence. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] No tag or GitHub release created before maintainer approval. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).

### Notes and documentation

- [x] `docs/releases/v0.20.0.md` exists with highlights, what's new, security, opt-in features, upgrading, known limits, looking ahead, and exact install commands. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [ ] Every release-note claim traces to a merged PR.
- [x] `CHANGELOG.md` has `[0.20.0]` above the unchanged `[0.1.0]` section. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] README release references point to `0.20.0`. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] `SECURITY.md` and `docs/architecture/SECURITY_AND_PRIVACY.md` state `0.20.x` support and current controls. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Release date in notes and `CHANGELOG.md` set to the publication date: `2026-12-04` — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] README and `SECURITY.md` current-release wording checked at publication. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Documentation links resolve. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] `python scripts/check_docs.py` passes. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] `python scripts/check_readme_contract.py` passes. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).

### Security and dependency checks

- [x] `python -m pytest -q --no-cov scripts/tests` passes. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] `make audit-scripts` passes. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Blocking Python, frontend, and template audits pass with the allowlist. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] CodeQL state reviewed; no unreviewed Critical or High finding. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Dependabot alerts and open PRs reviewed. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] No release-blocking secret or generated artifact is tracked. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).

### Backend and frontend verification

- [x] `cd backend && python -m pytest` passes. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] `cd backend && ruff check app/ tests/` passes. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] `cd backend && alembic heads` shows one head. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] `cd frontend && npm ci` passes. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] `cd frontend && npm run type-check` passes. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] `cd frontend && npm test` passes. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] `cd frontend && npm run build` passes. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] `cd frontend && npm run lint` passes. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).

### Compose and installer verification

- [x] `docker compose config --quiet` passes. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Every documented Compose combination passes `config --quiet`. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] `bash -n` passes for the in-scope shell scripts. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] `shellcheck -S warning` passes for the in-scope shell scripts. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Linux installer tests pass. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Windows installer tests and PowerShell 5.1 compatibility pass. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Tag-install commands for `v0.20.0` are checked in the notes. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).

### Upgrade and smoke testing

- [x] Pre-upgrade backup command verified. [with the wrapper `stop` fix above] — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Upgrade from `0.1.0` tested on an isolated copy. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] `hatch update` stays within the installed major version. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [ ] `hatch update --to vX.Y.Z` validates a specific tag.
- [ ] MiniCPM5-2B triage download and apply flow tested.
- [ ] Trusted-host setting verified for the default and a reverse-proxy hostname.
- [x] Fresh install reaches frontend and backend health. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] First-run app lock, onboarding, and AI-later mode verified. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [ ] Local model selection and one AI-enabled workflow verified if hardware is available.
- [x] Restart persistence and update flow verified. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Removed `scripts/download-models.sh` and Prettier references verified absent. — 2026-12-03, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).

### Publication

- [x] Final `main` CI and CodeQL runs are green. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Maintainer approves the verified commit. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Annotated tag `v0.20.0` created and pushed only after approval. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Draft GitHub release prepared from `docs/releases/v0.20.0.md`. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Screenshots and release notes reviewed. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Tagged installers tested on a clean environment. [Linux only; a Windows tag install is not supported in 0.20.0 and was not run] — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Maintainer approves publication. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Release published and marked as expected. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).
- [x] Release evidence table completed. — 2026-12-04, [R3 evidence](../implementation-reports/security-refresh/R3-evidence.md).

## 1. Release identity


- [x] Repository confirmed as `arvindsoni2/hatch`.
- [x] Target release confirmed as `v0.1.0`.
- [x] Release title confirmed as `Hatch v0.1.0 — Public Portfolio Release`.
- [x] Default branch confirmed as `main`.
- [x] Final publication date confirmed in `CHANGELOG.md` at tag time: `2026-07-11`.
- [x] Exact verified release commit SHA recorded after final `main` verification: `aee460458cecf9b7da1287d699b67f6a88b35ed9`.

## 2. Scope freeze

- [x] Release-preparation work is limited to release readiness, documentation, evidence, and narrowly required release blockers.
- [x] The canonical checklist path remains `docs/operations/RELEASE_CHECKLIST.md`.
- [x] README installer commands remain pinned to `main` to preserve the rolling-install contract.
- [x] Release-note installer commands will use immutable `v0.1.0` URLs.
- [x] No tag or GitHub release will be created before maintainer approval.

## 3. Repository hygiene

- [x] Current local and remote `main` commit inspected before edits.
- [x] Existing local and remote tags inspected.
- [x] Existing GitHub releases inspected.
- [x] Open pull requests inspected.
- [x] Ignored files and tracked file patterns reviewed for release risks.
- [x] Release-preparation branch pushed and PR opened: <https://github.com/arvindsoni2/hatch/pull/32>.
- [x] Final release commit confirmed clean after merge.

## 4. Documentation and link validation

- [x] README release-checklist link resolves to this file.
- [x] README installer commands still reference `main/install.sh` and `main/install.ps1`.
- [x] Release notes file for `v0.1.0` created under `docs/releases/`.
- [x] Documentation validators pass on the release-preparation branch.
- [x] Modified documentation links rechecked after final edits.
- [x] GitHub rendered README and release-note links checked after publication.

## 5. Security and privacy checks

- [x] Tracked-file scan found no committed `.env`, database, export, or secret artefacts.
- [x] Secret-pattern grep reviewed; remaining matches are test fixtures or placeholder values.
- [x] Local reset performed before fresh-install validation: containers removed, app database cleared, profile reset, secrets blanked.
- [ ] Git history reviewed for release-blocking secrets if any new evidence appears.
- [ ] Fresh install and post-release logs reviewed for exposed secrets.

## 6. Backend verification

- [x] Backend test suite passed on the release-preparation branch.
- [ ] Backend lint/type checks passed if required by repository-native commands.
- [x] Backend health verified in a fresh runtime during smoke testing.

## 7. Frontend verification

- [x] `npm ci` completed in `frontend/`.
- [x] `npm run type-check` passed.
- [x] `npm test` passed.
- [x] `npm run build` passed.
- [ ] README screenshots confirmed to use fictional data only.

## 8. Compose and installer verification

- [x] `docker compose config --quiet` passed.
- [x] `docker compose -f docker-compose.easy.yml config --quiet` passed.
- [ ] Documented Compose override combinations validated as needed.
- [x] `bash -n install.sh` passed.
- [ ] `bash scripts/tests/test_linux_installer.sh` passed on the release candidate.
- [ ] Shell installer static analysis completed where tooling is available.
- [x] PowerShell installer parsing/static validation completed where tooling is available.
- [x] Windows installer regression in `scripts/tests/test_windows_installer.ps1` fixed for cross-platform CI determinism.

## 9. Clean-install smoke testing

- [x] Fresh local runtime rebuilt from the release-preparation candidate commit and validated at the documented ports.
- [ ] First-run app-lock setup verified manually in the browser.
- [ ] Onboarding completion verified manually in the browser.
- [ ] Starting new onboarding does not retain stale onboarding state.
- [ ] Manual job creation or import verified.
- [ ] AI-deferred mode verified without provider credentials.
- [ ] One safe AI-enabled workflow verified if infrastructure is available.
- [ ] Restart persistence verified.
- [ ] `hatch status`, `hatch doctor`, and `hatch probe` verified from the managed installer path.
- [ ] Uninstall or update flow verified when documented.
- [ ] Ubuntu 24.04 `x86_64` clean VM without Docker completed the managed installer and reached frontend/backend health.
- [ ] Fedora 44 `x86_64` clean VM without Docker completed the managed installer and reached frontend/backend health.
- [ ] Docker-installed/daemon-stopped recovery verified.
- [ ] Docker socket-permission recovery verified with and without separate group consent.
- [ ] Fedora 42 or another unsupported fixture followed the manual Docker path without host mutation.
- [ ] macOS without Docker Desktop produced the documented manual prerequisite result.
- [ ] Check-only created no log, state, repository, Docker, service, or group mutation.
- [ ] Non-interactive Local mode ran the probe, downloaded no model, and reported model selection as action required.

## 10. GitHub Actions and security checks

- [x] Workflow inventory reviewed under `.github/workflows/`.
- [x] Current `main` CI state inspected.
- [x] Current `main` CodeQL state inspected.
- [x] Release blocker identified: `windows-installer` test contract was failing on `main` due host-specific expectations.
- [x] Release-preparation PR checks all green.
- [x] Exact merged `main` commit has successful required CI and CodeQL runs.

## 11. Tag verification

- [x] Maintainer approved the verified `main` commit for publication.
- [x] Annotated tag `v0.1.0` created locally from the verified commit.
- [x] Remote tag `v0.1.0` pushed successfully.
- [x] Remote tag SHA matches the approved verified commit SHA.
- [x] No prior `v0.1.0` tag existed unexpectedly.

## 12. GitHub release publication

- [x] `gh release create v0.1.0` executed with `docs/releases/v0.1.0.md`.
- [x] Release is public and not a prerelease.
- [x] Release is marked latest.
- [x] Release notes render correctly on GitHub.

## 13. Post-release verification

- [x] GitHub release page and source archives verified.
- [x] Tagged installer artifacts retested against `v0.1.0`.
- [x] README and documentation links verified from GitHub rendered pages.
- [x] No unexpected workflow failed on tag push.
- [x] Any known issue recorded without changing the tag.

## 14. Roll-forward policy

- [x] Published release tags must never be moved or rewritten.
- [x] Any correction after publication must use a later version, normally `v0.1.1`.
- [x] Unsupported claims, automatic application submission, and secret-in-browser flows remain out of scope.
- [x] README may continue using rolling `main` installer URLs while release notes pin the immutable release.

## 15. Release evidence

### Open PR decision

- [x] Open PR `#4` (`dependabot/pip/backend/pip-590e9db7b9`) reviewed.
- [x] Classification: safe to defer from `v0.1.0`.
- [x] Rationale: dependency bump is not required to publish the current portfolio release and should follow normal review.

### Repository metadata audit

- [x] Repository is public.
- [x] Current repository description captured for review: `Hatch — AI-powered job discovery board`.
- [x] Current repository topics appear unset through `gh repo view`.
- [ ] Maintainer decision on optional public description/topic refresh recorded.

### Evidence table

| Check | Command or method | Result | Evidence/reference | Verified by | Date |
|---|---|---|---|---|---|
| Repository identity and branch | `git status --short --branch`, `git log --oneline --decorate -10 origin/main` | Pass | `origin/main` at `4370ce6`; repository remote is `arvindsoni2/hatch` | Codex | 2026-07-11 |
| Existing tags | `git tag --list --sort=-version:refname`, `git ls-remote --tags origin` | Pass | No existing local or remote release tags found | Codex | 2026-07-11 |
| Existing GitHub releases | `gh release list` | Pass | No published GitHub releases found before `v0.1.0` | Codex | 2026-07-11 |
| Open pull requests | `gh pr list --state open` | Pass | One open PR: `#4` Dependabot pytest bump, classified safe to defer | Codex | 2026-07-11 |
| Workflow inventory | `find .github/workflows -maxdepth 1 -type f` | Pass | `CI` and `CodeQL` release-relevant workflows present | Codex | 2026-07-11 |
| Current GitHub checks on `main` | `gh run list --branch main --limit 20`, `gh run view 29145658843 --log-failed` | Action required | `CodeQL` green; `CI` failing on `windows-installer` test contract before this PR | Codex | 2026-07-11 |
| README release contract | README audit plus `scripts/check_readme_contract.py` rules review | Pass | README links this checklist and keeps installer URLs on `main` | Codex | 2026-07-11 |
| Tracked sensitive artefact scan | `git ls-files | grep -Ei '(\\.env$|\\.db$|\\.sqlite|\\.sqlite3|\\.log$|\\.mp4$|\\.mov$|\\.mkv$|\\.docx$|\\.pdf$|secret|credential|token)'` | Pass | No tracked sensitive artefacts matched | Codex | 2026-07-11 |
| Secret-pattern grep review | `git grep -nEI '(api[_-]?key|secret|token|password)...'` with manual review | Pass | Matches limited to tests and explicit placeholder values | Codex | 2026-07-11 |
| Local fresh-state reset | Docker container removal plus user-data reset script intent | Pass | All containers removed; app DB, generated data, recordings, uploads, profile, and saved secrets cleared before smoke testing | Codex | 2026-07-11 |
| Windows installer CI regression | `gh run view ... --log-failed`, local `pwsh -File scripts/tests/test_windows_installer.ps1` | Pass | Root cause traced to host-specific exit-code expectation; test now compares against live preflight result | Codex | 2026-07-11 |
| Backend tests | `cd backend && python -m pytest` | Pass | `773 passed, 2 skipped` in `99.70s`; warnings remain but suite is green | Codex | 2026-07-11 |
| Frontend checks | `cd frontend && npm ci && npm run type-check && npm test && npm run build` | Pass | `531 passed`; Next.js production build succeeded with one existing hook warning in `AnswerTimer.tsx` | Codex | 2026-07-11 |
| Compose validation | `docker compose config --quiet` and `docker compose -f docker-compose.easy.yml config --quiet` | Pass | Both documented Compose entry points validated successfully | Codex | 2026-07-11 |
| Installer static checks | `bash -n install.sh`; `pwsh -File scripts/tests/test_windows_installer.ps1` | Pass | Shell syntax clean; Windows installer suite passed after cross-platform exit-code fix | Codex | 2026-07-11 |
| Candidate runtime smoke test | `docker compose up -d --build backend frontend`; health, HTTP, and logs checks | Partial | Candidate branch runtime rebuilt cleanly; backend health and frontend HTTP verified, but browser-driven first-run/onboarding steps still pending | Codex | 2026-07-11 |
| Release-preparation PR | `git push`; `gh pr create` | Pass | Branch pushed and PR `#32` opened: <https://github.com/arvindsoni2/hatch/pull/32> | Codex | 2026-07-11 |
| Release-preparation PR checks | `gh pr checks 32`; `gh pr view 32 --json ...` | Pass | PR `#32` checks green at final branch head `8fa7998af7407c142d9402cbbbfdc37911c96699`; merge state `CLEAN` | Codex | 2026-07-11 |
| Final `main` verification | `gh run watch 29162277569 --exit-status`; `gh run view 29162277324 --json ...` | Pass | CI and CodeQL passed on `aee460458cecf9b7da1287d699b67f6a88b35ed9` after PR merge | Codex | 2026-07-11 |
| Local merged-release checks | `check_readme_contract.py`; `check_docs.py`; Compose config checks; `bash -n install.sh`; Windows installer suite | Pass | Local release validation passed on merged `main` before tagging | Codex | 2026-07-11 |
| Tag publication | `git tag -a v0.1.0`; `git push origin v0.1.0`; `git ls-remote --tags origin` | Pass | Annotated tag `v0.1.0` resolves to verified commit `aee460458cecf9b7da1287d699b67f6a88b35ed9` | Codex | 2026-07-11 |
| GitHub release publication | `gh release create v0.1.0 --notes-file docs/releases/v0.1.0.md --latest`; `gh release view v0.1.0`; `gh release list` | Pass | Release published at <https://github.com/arvindsoni2/hatch/releases/tag/v0.1.0>; not draft, not prerelease, listed as Latest | Codex | 2026-07-11 |
| Post-release public artifact checks | `curl -fsSI` release page, source archives, rendered README, rendered release notes, and tagged installer URLs | Pass | Release page, source archives, rendered docs, and immutable tagged installer URLs returned HTTP success/redirect responses | Codex | 2026-07-11 |
| Tagged installer artifact checks | Download tagged installers; `bash -n install.sh`; `install.ps1 -Mode invalid -NonInteractive -Json` | Pass | Tagged shell installer parsed; tagged PowerShell installer returned expected invalid-argument exit code `8` | Codex | 2026-07-11 |
