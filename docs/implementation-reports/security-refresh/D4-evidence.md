# D4 evidence — CI, audits, Dependabot

Task / spec sections / ACs: D4, §2, §6 D4, §11, §12, §13, §14. Base: `6fc2195662ced0e6f7ec2275a36ef2590c2e2b1a` after PR #107 merged. Branch: `refresh/d4-keep-clean`.

OpenCode version · model ID · effort · switches: OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; harness-managed effort; no model switch.

No protected spec, plan, `AGENTS.md`, `CLAUDE.md`, `opencode.json`, `.claude/`, `P*-red.md` test, `data/` file, llama.cpp image pin or promoted model was edited.

## Files changed

- `.github/workflows/ci.yml` — read-only token, SHA-pinned actions, blocking audits, frontend lint, duplicate script-test removal.
- `.github/dependabot.yml` (new) — grouped weekly updates.
- `scripts/audit_allowlist.json` (new) — owner-approved cross-spawn exception.
- `scripts/check_audit_allowlist.py` (new) — schema/expiry checker, npm filter and pip ignore arguments.
- `scripts/tests/test_audit_allowlist.py`, `test_dependabot_config.py`, `test_ci_permissions.py`, `test_ci_action_pins.py`, `test_ci_audits.py`, `test_ci_lint.py` (new) — D4 contracts.
- `docs/implementation-reports/security-refresh/D4-evidence.md` — this report.

## 1. Workflow permissions

Top-level `permissions: contents: read`. No job needs `security-events`; CodeQL uses default setup. `test_ci_permissions.py` is the guard.

## 2. Action pins

Resolved with `gh api repos/<owner>/<action>/git/ref/tags/<tag>`; annotated tags were dereferenced to their commit.

| Action | Tag | Commit SHA |
|---|---|---|
| `actions/checkout` | `v7` | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| `actions/setup-python` | `v6` | `ece7cb06caefa5fff74198d8649806c4678c61a1` |
| `actions/setup-node` | `v6` | `249970729cb0ef3589644e2896645e5dc5ba9c38` |

Every `uses:` is pinned by full SHA with a version comment; `test_ci_action_pins.py` enforces it.

## 3. Blocking audits

- Python: every `backend/requirements*.txt` is audited with `PIP_CONSTRAINT=backend/constraints.txt`, `PIP_INDEX_STRATEGY=unsafe-best-match` and the CPU PyTorch index. No `|| true` remains.
- Frontend and templates: `npm audit --audit-level=high --json` is filtered by `scripts/check_audit_allowlist.py npm`. The checker fails on any high/critical advisory not in the allowlist. The npm exit status 1 is accepted only so the checker can read the JSON; the checker is the gate.
- `npx knip || true` remains unchanged because it is not an audit.

Current audit state:

```text
frontend npm audit: 1 critical, cross-spawn 7.0.0-7.0.6
  GHSA-ghv9-86vm-4v8m
  owner-approved allowlist entry, expires 2027-01-31
templates npm audit: 0 vulnerabilities
pip-audit (requirements.txt, core, browser, local-ai, observability,
  perception, full, dev, test): 0 vulnerabilities each
```

The allowlist ships with only that owner-approved entry. The checker validates required fields, rejects expired entries, and rejects any expiry more than 60 days after `added`. The expired-entry failure is covered by `test_expired_entry_fails`; the 60-day and missing-field cases are separate tests.

## 4. Dependabot

`.github/dependabot.yml` is version 2, weekly, with grouped minor+patch updates for:

- npm `/frontend`
- npm `/backend/app/templates`
- pip `/backend`
- docker `/backend`
- docker `/frontend`
- docker-compose `/`
- github-actions `/`

`ghcr.io/ggml-org/llama.cpp` is ignored for docker and docker-compose. Every ecosystem also ignores `version-update:semver-major`; the backend Docker entry ignores Python minor updates to stay on 3.12; both Docker entries ignore Node major and minor updates to stay on Node 24; frontend npm ignores `@types/node` major updates. `test_dependabot_config.py` checks the ecosystem/directory set, weekly schedule, minor+patch groups, the major/runtime ignores and the llama ignore. No schema validator was available; the structural test is the recorded check.

## 5. Carried from X2

The frontend job runs `npm run lint`. The duplicate `python -m pytest -q --no-cov scripts/tests` was removed because `make audit-scripts` already runs it. `test_ci_lint.py` enforces both.

## Acceptance proof

A throwaway commit `3a27b91` added `lodash@4.17.15` to frontend devDependencies. CI run:

`https://github.com/arvindsoni2/hatch/actions/runs/46867055522`

Failing step: `frontend / Audit frontend dependencies`.

```text
Unlisted npm advisory: lodash GHSA-35jh-r3h4-6jhm
Unlisted npm advisory: lodash GHSA-p6mc-m468-83gw
Unlisted npm advisory: lodash GHSA-29mw-wpgm-hmr9
Unlisted npm advisory: lodash GHSA-r5fr-rjxr-66jc
Unlisted npm advisory: lodash GHSA-xxjr-mmjv-4gpg
##[error]Process completed with exit code 1.
```

The throwaway commit was reverted as `607a836` (`Revert "test(ci): prove the audit gate fails on a vulnerable package"`). No force-push or amend was used. The expired allowlist case is proven by the unit test; no live expired entry was committed.

## Verification

```text
$ python -m pytest -q --no-cov scripts/tests
90 passed in 1.47s

$ PATH="$HOME/.venvs/hatch-p312/bin:$PATH" make audit-scripts
make=0

$ cd frontend && npm run lint
0 errors, 1 pre-existing warning (AnswerTimer.tsx exhaustive-deps)

$ cd frontend && npm run type-check
clean

$ python scripts/check_audit_allowlist.py validate
Allowlist OK (1 entries)

$ python scripts/check_docs.py
Documentation validation passed.

$ python scripts/check_readme_contract.py
README contract passed.

$ git diff --check
clean
```

`actionlint` was not installed, so it was not run. Frontend/templates npm audits and all pip-audit profiles were run locally before the final evidence; the audit commands are now blocking in CI.

## Not run / known limits

- `actionlint` unavailable; CI YAML was checked structurally and by the CI tests.
- Real Dependabot scheduling cannot be exercised locally; the file is validated structurally.
- The cross-spawn exception is temporary and expires `2027-01-31`; it must be removed after the dependency graph is updated.
- The throwaway CI run above also carried the explicit requirement-file fix; its only failing job after that fix was `frontend`.
- CI after the revert and this evidence commit is checked on the pushed branch before review.

## Ready for review

Yes, after the final CI run is green.

## Follow-up: audit gates

Base: `c444f9dc4b61c871661f418c24558846658e3ced` after PR #108 merged. Branch: `refresh/d4-audit-gates`.

RED — guard removal proof against `scripts/tests/test_ci_audits.py`:

```text
$ pytest -q --no-cov scripts/tests/test_ci_audits.py
FAILED test_audits_are_blocking_and_allowlisted
FAILED test_no_audit_command_is_bypassed_with_true
FAILED test_frontend_and_template_audits_pipe_json_into_the_allowlist_checker
3 failed
```

The temporary CI changes added `|| true` to the pip-audit and both npm audit commands and removed the checker stdin pipes. Restoring the guards gives:

```text
$ pytest -q --no-cov scripts/tests/test_ci_audits.py
3 passed
```

RED — npm `via` string entries before the checker fix:

```text
FAILED test_name_only_parent_entry_is_ignored_when_child_is_allowlisted
FAILED test_unlisted_child_is_reported_without_its_parent
2 failed
```

GREEN:

```text
$ pytest -q --no-cov scripts/tests
95 passed in 0.99s

$ make audit-scripts
make=0

$ cd frontend && npm ci && npm audit --audit-level=high
found 0 vulnerabilities
exit 0

$ cd frontend && npm run lint
0 errors, 1 existing warning (AnswerTimer.tsx exhaustive-deps)

$ cd frontend && npm run type-check
clean

$ python scripts/check_docs.py && python scripts/check_readme_contract.py
Documentation validation passed.
README contract passed.

$ git diff --check
clean
```

Changes:
- `test_ci_audits.py` now rejects any audit command ending in `|| true` and requires both npm audit steps to feed their JSON to `check_audit_allowlist.py npm`.
- `npm_unlisted` skips a vulnerability whose `via` contains only package-name strings; the named package is checked separately. A dict via without a GHSA URL still fails as `<unknown>`.
- `cross-spawn` is `7.1.2` in the frontend lockfile; `package.json` is unchanged. The allowlist is now `[]`.
- `PIP_INDEX_STRATEGY=unsafe-best-match` was removed from the pip-audit command.

Known limits: actionlint is still unavailable.

## Follow-up 2: continued audit lines

Base: `96784768b2432b31235d95ba4e1c2ced2bf1fe33` after PR #125 merged. Branch: `refresh/d4-audit-test`.

The test now joins `\\` continuation lines before checking audit steps. Each bypass below was applied temporarily to `ci.yml`, the test was run, then `ci.yml` was restored unchanged.

Bypass A, `--progress-spinner off $ignores || true`:

```text
FAILED test_no_audit_command_is_bypassed_with_true
FAILED test_continued_audit_bypasses_are_rejected
2 failed, 2 passed
assert '|| test $? -eq 1' in '... --progress-spinner off $ignores || true'
```

Bypass B, `done || true` on the requirements loop:

```text
FAILED test_continued_audit_bypasses_are_rejected
1 failed, 3 passed
assert '|| test $? -eq 1' in 'done || true'
```

Bypass C, `$ignores || exit 0`:

```text
FAILED test_continued_audit_bypasses_are_rejected
1 failed, 3 passed
assert '|| test $? -eq 1' in '... --progress-spinner off $ignores || exit 0'
```

Restored `ci.yml`:

```text
$ pytest -q --no-cov scripts/tests/test_ci_audits.py
4 passed
```

GREEN:

```text
$ pytest -q --no-cov scripts/tests
96 passed in 2.04s

$ python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
clean
```

The only file changed by this follow-up is `scripts/tests/test_ci_audits.py`; `.github/workflows/ci.yml` is unchanged.
