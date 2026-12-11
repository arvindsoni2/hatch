# R1 evidence — notes and version for 0.30.0

Task: 0.30.0 R1, spec `docs/implementation-specs/active/2026-12-04-release-0.30.0.md` §7. Branch: `release-030/r1-notes-version`. Base: `03039c2136b7002227e2f620d7f696f7a346ad8e` (`origin/main` after N4 #163). Worktree: `/tmp/opencode/hatch-r1`. Node `v24.19.0`.

The local-only governing spec was read from the main checkout and is not present in, staged by, or edited in this worktree. No product code, dependency upgrade, tag, GitHub release, push, or merge. Docs and release tooling only.

## Files changed

- `frontend/package.json`, `frontend/package-lock.json` — version only, `0.30.0`.
- `CHANGELOG.md` — new `[0.30.0]` section above the unchanged `[0.20.0]` and `[0.1.0]` sections.
- `docs/releases/v0.30.0.md` (new) — user-facing release notes.
- `docs/releases/v0.30.0-github-body.md` (new) — generated release body with tag-pinned links.
- `README.md` — current release reference and notes link.
- `SECURITY.md`, `docs/architecture/SECURITY_AND_PRIVACY.md` — supported `0.30.x` line.
- `docs/operations/RELEASE_CHECKLIST.md` — new unticked 0.30.0 preparation section; the 0.20.0 and 0.1.0 sections are unchanged.
- `docs/operations/OPERATIONS.md` — Next.js middleware wording corrected to proxy (`proxy.ts`).
- `scripts/make_release_body.py` — tag argument instead of hard-coded `v0.20.0`.
- `scripts/tests/test_make_release_body.py` — tests use `v0.30.0`; argument-error tests added.
- `docs/implementation-reports/release-0.30.0/R1-evidence.md` — this report.

## Version hits

The 0.20.0 version commit changed only the frontend package and lockfile:

```text
$ git show 6d2b6a9 --stat
 frontend/package-lock.json | 4 ++--
 frontend/package.json      | 2 +-
 2 files changed, 3 insertions(+), 3 deletions(-)
```

The 0.30.0 bump changed the same three version fields, and no dependency changed:

```text
$ git diff --stat -- frontend/package.json frontend/package-lock.json
 frontend/package-lock.json | 4 ++--
 frontend/package.json      | 2 +-
 2 files changed, 3 insertions(+), 3 deletions(-)
```

### Changed

| File | Previous hit | Change |
|---|---|---|
| `frontend/package.json:3` | `"version": "0.20.0"` | `"version": "0.30.0"` |
| `frontend/package-lock.json:3` | root `"version": "0.20.0"` | `"version": "0.30.0"` |
| `frontend/package-lock.json:9` | root package `"version": "0.20.0"` | `"version": "0.30.0"` |
| `README.md:378` | `Current release: 0.20.0` | `Current release: 0.30.0` and link to the new notes |

### Left alone

`git grep -n "0\.20\.0" -- ':!docs/releases/v0.20.0.md' ':!CHANGELOG.md'` returns 126 lines. Every remaining hit and its reason:

| File | Lines | Reason |
|---|---|---|
| `backend/constraints.txt` | 554 | `uuid-utils==0.20.0` is a dependency version, not the Hatch version. |
| `docs/architecture/DECISION_LAYER.md` | 151 | Historical roadmap text: work starts after release 0.20.0. |
| `docs/architecture/Hatch_Runtime_Architecture_Pre_Coach_Phase2_v8_FINAL.md` | 2295 | Historical decision record: implementation follows release 0.20.0. |
| `docs/archive/jobpilot-v2/cve-report-2026-06-02.md` | 70 | Archived report; `aiosqlite` 0.20.0 is a package version. |
| `docs/getting-started/INSTALLATION.md` | 94 | Intentional upgrade note for installs coming from 0.20.0. |
| `docs/implementation-reports/coach-phase2/P9-evidence.md` | 115 | Historical 0.20.0 evidence. |
| `docs/implementation-reports/coach-phase2/P9-red.md` | 65 | Historical 0.20.0 evidence. |
| `docs/implementation-reports/coach-phase2/P9-release.md` | 1, 80, 100, 106 | Historical 0.20.0 release evidence. |
| `docs/implementation-reports/release-0.30.0/D1-evidence.md` | 144 | Captured npm output shows `jobpilot-frontend@0.20.0` before the 0.30.0 bump; evidence is historical. |
| `docs/implementation-reports/release-0.30.0/D4-evidence.md` | 87, 132, 158 | `uuid-utils` 0.20.0 dependency evidence; not the Hatch version. |
| `docs/implementation-reports/release-0.30.0/F5-red.md` | 36, 51, 77 | Historical RED report uses the 0.20.0 Compose list and upgrade path as its baseline. |
| `docs/implementation-reports/security-refresh/R1-evidence.md` | 1, 11, 12, 13, 15, 64, 65, 105, 106, 112, 127, 130 | Historical 0.20.0 release evidence. |
| `docs/implementation-reports/security-refresh/R2-evidence.md` | 1, 9, 18, 23, 91, 132 | Historical 0.20.0 release evidence. |
| `docs/implementation-reports/security-refresh/R3-evidence.md` | 1, 9, 13, 14, 15, 250, 257, 282, 283, 284, 290, 291, 292, 302, 307, 311, 352, 365, 370, 372, 373, 375, 381, 384, 388, 393, 394, 420, 603, 607, 615, 616, 623, 634 | Historical 0.20.0 publication evidence. |
| `docs/implementation-reports/security-refresh/X2-evidence.md` | 126 | Historical tag-update test fixture uses `v0.20.0`. |
| `docs/implementation-specs/completed/2026-10-22-coach-phase2-readiness-loop.md` | 50, 729, 1017 | Completed spec records the 0.20.0 milestone. |
| `docs/operations/RELEASE_CHECKLIST.md` | 7, 13, 25, 70, 71 | New 0.30.0 text that intentionally names 0.20.0 as the upgrade source or follow-up release. |
| `docs/operations/RELEASE_CHECKLIST.md` | 93, 95, 100, 101, 111, 113, 114, 150, 170, 171, 173 | Historical 0.20.0 section, unchanged. |
| `docs/releases/v0.20.0-github-body.md` | 1, 3, 63, 67, 71, 75, 79, 83, 87, 95, 97, 98, 101, 117, 120, 147, 155, 162, 165, 177, 178, 179, 180, 181, 182 | Historical generated body; release notes are immutable after publication. |
| `frontend/e2e/readme-screenshots.spec.ts` | 25 | Screenshot clock is deliberately pinned to the 0.20.0 notes date for the committed image baseline. |
| `scripts/tests/test_hatch_cli.py` | 927, 960, 980, 995, 1012, 1027, 1078, 1093 | Tag-update fixtures use arbitrary `v0.20.x` strings; they do not assert the product version. |
| `scripts/tests/test_podman_support.py` | 6, 138 | Test docstrings use the 0.20.0 Compose list as the unchanged Docker baseline. |

`docs/releases/v0.20.0.md` and `CHANGELOG.md` are excluded from the grep by the task brief. The local-only governing spec is untracked and therefore absent from `git grep`.

The new `docs/releases/v0.30.0.md` and generated `docs/releases/v0.30.0-github-body.md` intentionally name 0.20.0 as the upgrade source and as the line corrected in Looking ahead. This report also cites 0.20.0 in the base and historical evidence. Those files were untracked when the 126-line grep was captured and are not counted as leftover version hits.

## Release notes

`docs/releases/v0.30.0.md` follows the 0.20.0 structure: intro, Highlights, What's new, Security, Opt-in features, Screenshots, Upgrading, Known limits, Looking ahead, Install this exact release, Documentation.

- Upgrade from 0.20.0: backup, tagged installer, and the Podman `hatch doctor` then `hatch restart` sequence.
- Upgrade from 0.1.0: a password set and onboarding unfinished now completes onboarding without `reset-app-lock` (F1).
- Contributors: Next.js 16 with `proxy.ts`, React 19, ESLint 9 flat config with the react-hooks 7 rules, Node 24 images, TypeScript 5.9, Playwright 1.65.
- Fixes: rootless Podman and ownership repair (F5), Windows tag install (F6), installer failure reason and log path (F7), structured API messages (F2), `reset-app-lock` container discovery (F3), AI-later onboarding copy (F4), onboarding finalization (F1).
- Privacy: query strings are no longer recorded in traces or the access log (F8); the section gives no exploit detail.
- Dependencies: FastAPI 0.165, OpenTelemetry 1.46, uvicorn 0.56, transformers 5.26 with huggingface-hub 2.x.
- Looking ahead corrects 0.20.0: 0.30.0 still includes cloud AI providers; 1.0.0 removes them.
- Known limits cover the custom `HATCH_DIR` reset name, the Podman engine-change sequence, the detached tag install, the deferred and held dependency lines, the orjson allowlist and its 2027-02-09 expiry, ESLint 10, and the unrun macOS `sed -l` path.

The `CHANGELOG.md` `[0.30.0]` section has Added, Changed, Fixed, Security, and Known limitations. The release date is recorded as `2026-12-11` for preparation; the checklist keeps final date confirmation unticked until tag time.

`SECURITY.md` and `docs/architecture/SECURITY_AND_PRIVACY.md` now state `0.30.x` as the supported line. `README.md` points at the 0.30.0 notes.

`docs/operations/RELEASE_CHECKLIST.md` gains an unticked 0.30.0 section. Its upgrade block lists a clean install on Docker and on rootless Podman, an upgrade from 0.20.0 on Docker and on rootless Podman (including `hatch doctor` and `hatch restart`), and the 0.1.0 password-set/onboarding-unfinished F1 case, with no manual workaround.

`docs/operations/OPERATIONS.md:161` now says the Next.js proxy (`proxy.ts`) applies the trusted-host list.

## make_release_body.py

```text
$ python scripts/make_release_body.py
usage: make_release_body.py <tag>
exit 2

$ python scripts/make_release_body.py v0.30.0
Wrote docs/releases/v0.30.0-github-body.md
exit 0
```

The script now requires exactly one tag argument. It derives `docs/releases/<tag>.md` and `docs/releases/<tag>-github-body.md`, passes the tag into `rewrite_markdown`, and has no `v0.20.0` constant. A missing source file or an unresolvable path prints `release body failed: ...` and exits 1. The tests use `v0.30.0`, and two tests assert that a missing or extra argument exits 2 with the usage line.

## Checks

```text
$ python scripts/check_docs.py
Documentation validation passed.

$ python scripts/check_readme_contract.py
README contract passed.

$ python -m pytest -q scripts/tests
141 passed in 2.65s

$ python -m pytest -q scripts/tests/test_make_release_body.py
14 passed in 0.28s
```

`python` in the repository checkout has no pytest, so the commands above ran with `/home/asoni/.venvs/hatch-p312/bin/python`.

```text
$ cd frontend && npm ci
added 596 packages, and audited 597 packages in 11s
found 0 vulnerabilities

$ npm run type-check
exit 0

$ npm run build
▲ Next.js 16.5.1 (Turbopack)
✓ Compiled successfully in 10.4s
✓ Generating static pages using 7 workers (28/28)
ƒ Proxy (Middleware)
exit 0
```

```text
$ git diff --check
clean
```

## Link resolution

Every Markdown link in `docs/releases/v0.30.0.md` was resolved from `docs/releases/`. All 16 internal links, including the 7 screenshot images and the two anchored installation links, resolve to existing repository files. The notes contain no external Markdown link. Install commands in code fences are not links; their `v0.30.0` tag URLs cannot return 200 until the tag exists.

```text
16 links, 0 failures
```

The generated body's tag-pinned links are checked by `test_committed_body_matches_generated`; the URLs themselves are not HTTP-checked before the tag exists.

## Not run / known limits

- No tag, GitHub release, push, or merge.
- The backend suite, Docker/Podman install and upgrade, Windows installer run, and macOS `sed -l` path were not run; those belong to R2 and the platform matrix.
- The generated body's `v0.30.0` URLs will not resolve until publication.
- The 0.30.0 checklist is intentionally unticked; it is a preparation record, not a claim that release steps ran.

## Ready for review

Yes, after CI is green on the pushed branch.
