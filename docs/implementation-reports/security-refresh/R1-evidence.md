# R1 evidence — version, changelog and notes for 0.20.0

Task / spec sections / ACs: R1, §2, §4, §10, §11–§14. Base: `96784768b2432b31235d95ba4e1c2ced2bf1fe33` (`origin/main` after PR #125). Branch: `refresh/r1-release-notes`.

OpenCode version · model ID · effort · switches: OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; harness-managed effort; no model switch.

No protected spec or plan was edited or staged. No dependency upgrade, no tag, no GitHub release, no screenshots.

## Files changed

- `frontend/package.json`, `frontend/package-lock.json` — version only, `0.20.0`.
- `CHANGELOG.md` — new `[0.20.0]` section above the unchanged `[0.1.0]`.
- `docs/releases/v0.20.0.md` (new) — user-facing release notes.
- `README.md` — current release reference.
- `docs/operations/RELEASE_CHECKLIST.md` — new unticked 0.20.0 preparation section; 0.1.0 evidence unchanged.
- `SECURITY.md`, `docs/architecture/SECURITY_AND_PRIVACY.md` — supported 0.20.x line and current controls.
- `docs/implementation-reports/security-refresh/R1-evidence.md` — this report.

## Merge source

`git log v0.1.0..origin/main --merges` reports **77** merge commits at this base. The task brief said 78; no merged PR claim is excluded. PR #129 is not in this base and is not used. PR #125 is merged and is included.

## Claim mapping

| Notes claim | PR |
|---|---|
| Coach Phase 2 bench suite and readiness loop | #82, #91 |
| Story coverage | #83 |
| Model tiers | #84 |
| Practice patterns | #85 |
| Focus areas and practice plans | #86 |
| Source-change hook/cascade | #87 |
| Pre-interview briefs | #88 |
| Real-interview signals/debrief/proposals | #89 |
| MiniCPM5-2B Tier T promotion | #90 |
| "What Hatch remembers", deletion and rollout; known limits | #91 |
| Runtime characterization, contracts, workflow kernel, control plane, context, scoring, CV tailoring | #60, #61, #63, #64, #66, #67, #80 |
| Security surface inventory | #98, #100 |
| Guarded outbound fetching | #99 |
| Trusted hosts, origin checks, rate limits, app lock | #101 |
| Shared path checks and settings validation | #102 |
| Bounded untrusted documents and content | #103 |
| Enforced CSP, local browser assets, debug-only `/docs` | #104 |
| AI privacy, trace defaults, log redaction, output validation | #105 |
| Tag installs, module checksums, PowerShell 5.1, shell audits | #33, #34, #106 |
| Makefile, ESLint CLI, dead-code check, script tests, tag update rules | #107 |
| Blocking audits, Dependabot, SHA-pinned actions | #108, #125 |
| Frontend dependency refresh | #92 |
| Python dependency refresh and constraints | #94 |
| Node 24 runtimes and digest pins | #97 |
| Dependabot cleanup evidence | #96 |
| Documentation archive and architecture refresh | #100 |
| Coach Phase 1 and acceptance repairs | #53, #55, #56, #59, #75, #76, #77, #78, #79 |
| Prompt/cover-letter/writing contracts | #37, #38, #39, #40 |
| Onboarding, database bootstrap, Ruff baseline | #35, #57, #52 |
| Model selection and host apply flow | #41, #90 |
| Optional local AI observability | #42, #47 |

Untraceable roadmap statements: the end of cloud-provider support and the Next.js 16 timing are owner roadmap, not merged code claims; the local-only 1.0.0 direction is cited to the approved architecture PR #93. They are kept only in "Looking ahead".

## Version

```text
$ cd frontend && npm version 0.20.0 --no-git-tag-version
v0.20.0
```

`package.json` and the two lockfile version fields changed; no dependency changed.

## Verification

```text
$ python -m pytest -q --no-cov scripts/tests
95 passed in 2.82s

$ python scripts/check_docs.py
Documentation validation passed.

$ python scripts/check_readme_contract.py
README contract passed.

$ cd frontend && npm ci
exit 0

$ cd frontend && npm run type-check
exit 0

$ git diff --check
clean

$ git grep -n "0\.1\.0" -- README.md SECURITY.md
(no output)
```

Remaining `0.1.0` references are confined to `CHANGELOG.md` (historical section), the historical release note, and the unchanged 0.1.0 checklist evidence. There are none in `README.md` or `SECURITY.md`.

## Privacy

No personal names, emails, `/home` paths, real CV text, `data/` content, `.env*` content or `${HATCH_HOME}` content was read or added. The release notes use only generic commands and public GitHub URLs.

## Not run / known limits

- No tag or GitHub release created; R3 owns publication.
- No screenshots generated or changed; R2 owns screenshots.
- `0.20.0` publication date is recorded as `2026-12-02` for preparation; the checklist keeps final date confirmation unticked until tag time.
- The 0.20.0 checklist is intentionally all unticked; it is a preparation record, not a claim that release steps ran.

## Ready for review

Yes, after CI is green on the pushed branch.

## Follow-up 1: 0.20.0 notes corrections

Read before editing: PR #34 (onboarding and AI setup), #42/#44/#47 (optional local AI observability), #45/#46 (Coach benchmark specification and harness), #53/#55/#56/#59 (Coach Phase 1 foundation, capture, evaluation, promotion), and #68–#74 (Coach Phase 1 report/privacy, deletion, progress/export, and acceptance repairs). The PR bodies confirm the feature flag remains off and that the observability stack is optional and disabled by default.

Changed claims and their PRs:

| Claim | PR |
|---|---|
| Conversational interview coach behind `HATCH_COACH_CONVERSATIONAL_ENABLED` (off by default) | #53, #55, #56, #59, #68–#74 |
| Onboarding and AI setup with host-managed secrets and explicit model selection | #34 |
| Optional local AI observability, disabled by default | #42, #44, #47 |
| Coach model-quality benchmark harness and published benchmark specification | #45, #46 |

Corrections:

- Both install sections now state that `HATCH_REF` tag installs are Linux and macOS only in 0.20.0. The Windows section uses the documented `.\install-hatch.cmd` flow and says it installs the latest `main`; the `$env:HATCH_REF` lines are gone.
- The backup block changes into the managed checkout (`HATCH_DIR`), keeps the `data` and config copy, adds an optional local-AI models copy, and links the Windows backup procedure.
- `/docs` now says debug mode (`LOG_LEVEL=DEBUG`) in the notes and changelog.
- The 0.20.0 checklist adds unticked items for the publication date in notes/changelog and final README/`SECURITY.md` wording.

No product code changed. `python scripts/check_docs.py`, `python scripts/check_readme_contract.py` and `git diff --check` pass.
