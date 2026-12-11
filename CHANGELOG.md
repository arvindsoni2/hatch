# Changelog

All notable changes to Hatch are documented here.

## [0.30.0] - 2026-12-11

### Added

- Rootless Podman support with a recorded container engine and a `keep-id` Compose override (#142).
- Ownership repair in `hatch doctor` for files left with a subordinate uid after a 0.20.0 Podman upgrade (#142).
- Windows tag installs through `HATCH_REF=vX.Y.Z` (#143).
- Structured API error messages: `{"detail": {"code", "message"}}` is shown as its message (#139).

### Changed

- Frontend moved to Next.js 16: `middleware.ts` is now `proxy.ts` and exports `proxy` (#155).
- React 19, including the updated type packages (#145).
- ESLint 9 with flat config and the `eslint-config-next` 16 rule set, including the react-hooks 7 rules (#148, #155, #156, #157, #158).
- Frontend minor and patch dependency refresh: Next.js 16.5, React 19.3, TypeScript 5.9, Playwright 1.65 (#159).
- Backend dependency refresh: FastAPI 0.165, OpenTelemetry 1.46, uvicorn 0.56, transformers 5.26, huggingface-hub 2.7, Playwright 1.65 (#149, #162).
- Node 24 image digests refreshed (#151, #152).
- Installer failures now print the failure reason and log path in normal mode (#147).

### Fixed

- Onboarding finalization when the app lock is disabled or a password is already configured from the database or `HATCH_APP_PASSWORD`, including 0.1.0 installs with a password set and onboarding unfinished (#141).
- `scripts/reset-app-lock.sh` now finds the easy-install backend container (`hatch-backend-1`) as well as the development container (#140).
- Onboarding review and success copy when AI setup is deferred (#144).

### Security

- Request traces and the backend access log no longer record URL query strings (#150).
- The 0.20.0 trusted-host, origin, CSP, app-lock, guarded-fetch, path-containment, document-bound, and debug-only `/docs` controls are unchanged.
- Blocking dependency audits are unchanged. The orjson advisories PYSEC-2026-4403 through PYSEC-2026-4406 are allowlisted until 2027-02-09 because no fixed release exists; Hatch does not call orjson directly.

### Known limitations

- A custom `HATCH_DIR` name can produce a container project name that `scripts/reset-app-lock.sh` does not find.
- On Podman, after an engine change, run `hatch doctor` then `hatch restart`.
- A release-tag install is a detached checkout. Re-running the main one-liner does not move it to `main`; to change release, re-run the installer with that tag or a newer tag.
- `httpx` 0.29 and `uuid-utils` 1 are deferred because upstream packages still pin the older lines; `SQLAlchemy` 2.1 and `sentence-transformers` 6 are held.
- ESLint 10 is a later upgrade.
- The F7 installer failure path uses `sed -l` on non-GNU `sed`; that path was not run on macOS.
- 0.30.0 still includes cloud AI providers; 1.0.0 removes them.

## [0.20.0] - 2026-12-04

### Added

- Conversational interview coach (Coach Phase 1), behind `HATCH_COACH_CONVERSATIONAL_ENABLED` (off by default) (#53, #55, #56, #59, #68–#74).
- Onboarding and AI setup with host-managed secrets and explicit model selection (#34).
- Optional local AI observability, disabled by default (#42, #44, #47).
- Coach model-quality benchmark harness and published benchmark specification (#45, #46).
- Coach Phase 2 readiness loop: story coverage, practice patterns, focus plans, pre-interview briefs, real-interview signals, and "What Hatch remembers" (#82, #83, #85, #86, #88, #89, #91).
- Bench-gated local model tiers and the MiniCPM5-2B triage default (#84, #90).
- Host-side model installation, verification, and apply flow (#41, #90).
- Guided installers with pinned refs, module checksums, and PowerShell 5.1 checks (#33, #34, #106).
- Security surface inventory and architecture documentation (#98, #100).
- Grouped weekly Dependabot updates for npm, pip, Docker, Compose, and GitHub Actions (#108, #125).

### Changed

- Local boundary hardening: trusted hosts, origin checks, bounded rate limits, and app-lock checks (#101).
- Guarded outbound fetching for user and advert URLs (#99); shared path checks (#102); bounded document and content handling (#103); enforced browser CSP and local MediaPipe assets (#104).
- AI, privacy, log, and policy controls, including fixed error codes, trace-preview defaults, URL/exception redaction, and grounded output checks (#105).
- Durable runtime migration for scoring and CV tailoring (#60, #61, #63, #64, #66, #67, #80).
- Node 24 runtime images and digest pins (#97); refreshed frontend and Python dependency sets (#92, #94); frozen Python constraints (#94).
- ESLint CLI linting, script audits, and SHA-pinned CI actions (#107, #108, #125).
- Archived superseded documentation and refreshed the architecture set (#100).

### Fixed

- Coach acceptance repairs for transcript edits, audio restarts, voice drafts, audio cleanup, and legacy report parity (#75, #76, #77, #78, #79).
- Cover-letter contract, shared evidence prompts, writing orchestration, and prompt grounding (#37, #38, #39, #40).
- Database bootstrap validation (#57) and Ruff baseline (#52).
- Onboarding first-run lock routing (#35).

### Security

- Blocking dependency audits for every Python requirements file, the frontend, and the template package (#108, #125).
- Tag installs verify installer-module checksums (#106); CI actions are pinned by commit SHA (#108).
- Logs no longer include full URLs with query strings or raw exception text (#105).
- `/docs` is available only in debug mode (`LOG_LEVEL=DEBUG`) and the browser CSP is enforced (#104).
- Public GHSA/CVE IDs of upgraded dependencies are tracked through Dependabot and audit evidence (#92, #94, #97, #108, #125).
- lxml updated to 6.2.1 for upstream security fixes.

### Known limitations

- A Coach generation already running when all readiness data is deleted may write its text afterwards; finalise fencing re-checks sources, not deletion events (#91).
- Competency cache rows keyed by a job-description hash are not purged when the description changes (#91).
- Full Playwright integration specs need a seeded, unlocked backend; the Phase 2 specs are mocked (#91).

## [0.1.0] - 2026-07-11

### Added

- Guided Windows installer preflight and bootstrap validation for the public install path.
- Reproducible README screenshots using fictional demo data.
- Canonical public-release notes and release evidence checklist under `docs/`.

### Changed

- Reorganized release-facing documentation around the current installation, operations, and troubleshooting paths.
- Clarified route taxonomy, capability-profile guidance, and release governance contracts.
- Improved the Applications board and Pipeline workflow for review and preparation tasks.

### Fixed

- Kept review-queue interactions responsive during CV generation work.
- Corrected the Windows installer test contract so CI evaluates check-only behavior deterministically across hosts.

### Security

- Added documentation and validation guardrails for release links, install commands, privacy boundaries, and tracked-artifact review.

### Known limitations

- Hatch remains human-in-the-loop and does not auto-apply or message recruiters.
- Job-source reliability can vary because third-party boards change access patterns, rate limits, and markup.
- Local model quality and performance depend on the selected model and the host machine.
