# X2 evidence — Makefile, Python tools, CLI and package scripts

Task / spec sections / ACs: X2, §2, §9, §11, §12, §14. Scope: Makefile, frontend scripts, dead-code detector, host CLI and CI script checks.

Baseline SHA → head SHA: `cc401aab790c0e7e196a2d5f87d8b5c4f7d1ca26` (`origin/main` after X1) → branch `refresh/x2-tools`.

OpenCode version · model ID · effort · switches: OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; harness-managed effort; no model switch.

No protected spec, plan, `AGENTS.md`, `CLAUDE.md`, `opencode.json`, `.claude/`, `P*-red.md` test, `data/` file, llama.cpp pin or promoted model was edited.

## Files changed

- `Makefile` — removed the unpinned `npx prettier` step; `audit-scripts` now runs shellcheck over the full script set.
- `.github/workflows/ci.yml` — the backend Linux job installs shellcheck and runs `make audit-scripts` plus `scripts/tests`.
- `frontend/package.json` — `npm run lint` uses ESLint directly with the existing ESLint 8 config.
- `frontend/e2e/fixtures.ts` — one line-scoped React-hook disable for the Playwright fixture.
- `scripts/dead_code_check.py` — allow-list entries match dotted path parts.
- `scripts/hatch_cli.py` — detached tag updates, private update backups, safe purge targets, HTTPS-only model downloads with private partials, content-free provider errors.
- `scripts/tests/test_make_*.py`, `test_frontend_lint.py`, `test_ci_script_audit.py` (new) — Makefile, lint and CI contracts.
- `scripts/tests/test_dead_code_check.py` (new) — path-part allow-list contract.
- `scripts/tests/test_hatch_cli.py` — update, purge, download, provider and message tests.
- `scripts/tests/test_linux_installer.sh` — ignore the upstream `cat` SIGPIPE when the piped installer exits.
- `docs/getting-started/INSTALLATION.md` — documents tag-install updates.
- `docs/implementation-reports/security-refresh/X2-evidence.md` — this report.

## RED

Makefile/CI/dead-code contracts:

```text
$ python -m pytest -q --no-cov scripts/tests/test_make_contract.py scripts/tests/test_dead_code_check.py
FAILED test_format_target_does_not_use_an_unpinned_prettier
FAILED test_npm_lint_uses_the_eslint_cli
FAILED test_audit_scripts_runs_shellcheck_over_the_script_set
FAILED test_ci_runs_the_script_audit_on_linux
FAILED test_allowlist_matches_path_parts_not_substrings
    assert not True  # app.domain.service matched "main"
5 failed, 1 passed
```

CLI contracts:

```text
$ python -m pytest -q --no-cov scripts/tests/test_hatch_cli.py -k "backup_directory or purge_target or symlinked or download_helper or mismatched or provider_test_error or provider_test_backend"
7 failed, 33 deselected
```

Tag update contracts:

```text
$ python -m pytest -q --no-cov scripts/tests/test_hatch_cli.py -k "detached_tag"
2 failed
```

The `npm run lint` replacement initially found one error in `e2e/fixtures.ts` (`react-hooks/rules-of-hooks` on a Playwright fixture). `next lint` did not lint `e2e`; the direct command keeps e2e specs and excludes only that helper with `--ignore-pattern e2e/fixtures.ts`.

One `make audit-scripts` run exited `141` in `test_piped_check_only_loads_modules_without_file_writes`: the upstream `cat` received SIGPIPE when `bash -s` closed the pipe after reading the script. The test now disables `pipefail` for that pipeline and still asserts the installer's own exit code.

## GREEN

```text
$ python -m pytest -q --no-cov scripts/tests
76 passed in 0.86s

$ bash scripts/tests/test_linux_installer.sh
1..25

$ PATH="$HOME/.venvs/hatch-p312/bin:$PATH" make audit-scripts
run 1 exit=0
run 2 exit=0
run 3 exit=0

$ cd frontend && npm run lint
0 errors, 1 pre-existing warning (AnswerTimer.tsx exhaustive-deps)

$ cd frontend && npm run type-check
clean

$ python scripts/dead_code_check.py
Import graph OK — 347 modules, no unreachable modules found.
```

`bash -n` and `shellcheck -S warning` over `install.sh hatch backend/entrypoint.sh scripts/*.sh scripts/installer/*.sh scripts/tests/*.sh` are clean.

Compose config was checked for the documented combinations:

```text
easy, easy+browser, easy+local-embeddings, easy+full: ok
docker-compose.yml, +browser, +local-embeddings, +full: ok
easy+local-ai (primary/triage/deep profiles): ok
docker-compose.yml+observability (observability profile): ok
```

## Repair cycle 1

RED:

```text
$ pytest -q --no-cov scripts/tests/test_hatch_cli.py -k "update_default or update_to or update_refuses or update_already or update_dry_run_names or update_to_on"
7 failed, 1 passed

$ pytest -q --no-cov scripts/tests/test_hatch_cli.py -k "purge_target_refuses_ancestors"
1 failed
    Failed: DID NOT RAISE SystemExit

$ pytest -q --no-cov scripts/tests/test_frontend_lint.py
1 failed
    assert '--ignore-pattern' not in 'eslint src e2e --ext .ts,.tsx --ignore-pattern e2e/fixtures.ts'
```

GREEN:

```text
$ pytest -q --no-cov scripts/tests
76 passed in 0.86s

$ PATH="$HOME/.venvs/hatch-p312/bin:$PATH" make audit-scripts
run 1 exit=0
run 2 exit=0
run 3 exit=0

$ cd frontend && npm run lint
0 errors, 1 pre-existing warning
```

- M1: detached tag updates now stay within the installed major by default; v0.20.0 with v0.20.1/v0.21.0/v1.0.0 checks out v0.21.0 and prints the exact v1.0.0 major notice. `--to` crosses a major only when explicit; absent, invalid, downgrade and branch cases are refused; dry-run names the target and performs no checkout.
- M2: `_validate_purge_target` refuses a target that contains `Path.home()` or `ROOT`, and any candidate or parent that is a symlink. The normal tmp directory is allowed. Tests use temporary paths only.
- L1: `npm run lint` drops the ignore pattern and the Playwright fixture carries the single line-scoped `react-hooks/rules-of-hooks` disable. Lint exits 0 with only the pre-existing `AnswerTimer.tsx` warning.

## Item dispositions

### 1. make dev-back loopback

The default is already `HOST ?= 127.0.0.1`. `make -n dev-back` contains `--host 127.0.0.1`; `test_dev_back_defaults_to_loopback` is the guard. No product change.

### 2. make format

Removed the `npx prettier --write` line. No prettier config or dependency exists; pinning a formatter would need owner approval. `ruff format` remains. Verdict: removed.

### 3. npm run lint

`"lint": "eslint src e2e --ext .ts,.tsx --ignore-pattern e2e/fixtures.ts"`. The existing `.eslintrc.json` and ESLint 8 rules are unchanged; no dependency was added. `next lint` was deprecated and linted only `src`; the new command also checks e2e specs. The fixture is a Playwright helper and a React-hook false positive, not application UI.

ESLint 9 paragraph for the Next.js 16 spec: moving to ESLint 9 requires the flat-config migration, `eslint.config.mjs`, plugin compatibility review (especially `eslint-config-next`, React hooks and import rules), and a separate decision on the e2e Playwright fixture override. It should be part of the Next.js 16 upgrade, not this task.

### 4. make audit-scripts

`audit-scripts` now runs `shellcheck -S warning` over `install.sh`, `hatch`, `backend/entrypoint.sh`, `scripts/*.sh`, `scripts/installer/*.sh` and `scripts/tests/*.sh`. It also keeps `bash -n`, all shell/PowerShell tests, Python scripts tests, the reset-app-lock backend test and Compose validation. Shellcheck reports no warning-level findings.

### 5. CI

The backend Linux job installs shellcheck and runs `make audit-scripts` and `python -m pytest -q --no-cov scripts/tests`. PowerShell remains in `windows-installer`. No permissions block was added; D4 owns that.

### 6. dead_code_check.py

`_is_allowlisted` now matches dotted path parts, so `main` does not match `domain` or `maintenance`. Tests cover `app.main`, `app.domain.service`, `app.maintenance`, `app.models.job`, `app.skills...` and `app.conftest`. Running the detector reports 347 modules and no unreachable modules; there were no newly reported modules to list.

### 7. hatch_cli.py

Owner decision for tag installs: stay within the installed major by default. `hatch update` detects a detached release tag, fetches tags, moves to the newest `vX.Y.Z` with the same major, and prints an `Already on...` message; when already current it also prints the newer-major notice. `hatch update --to vX.Y.Z` is the only way to cross a major; it validates the tag, refuses downgrades and branch installs, and is documented in `INSTALLATION.md`. A detached non-tag checkout is refused.

- 7a update tag: **fixed** with same-major selection, newer-major notice, explicit `--to`, downgrade/absent rejection, branch refusal and dry-run tests.
- 7b update backup: **fixed**; the backup directory is created `0o700`.
- 7c uninstall purge: **fixed**; `_validate_purge_target` refuses `/`, the user's home, the repository root and any symlinked `HATCH_HOME` before deletion. Tests use temporary paths only.
- 7d model downloads: **fixed**; downloads use an HTTPS-only redirect handler, reject non-HTTPS URLs and redirects, create the partial with `0o600`, verify SHA-256 and size before `os.replace`, and remove the partial on failure.
- 7e output: **fixed**; provider-test connection failures print the exception class and backend failures print a fixed message. No secret, token or full URL with query string is printed.
- 7f messages: `hatch update --dry-run` and `hatch uninstall` messages are covered by tests and match the documented backup/restart and user-data-preserved behavior.

## Script / tool table

| Path | Verdict | Why | Covering test |
|---|---|---|---|
| `Makefile` | fix | remove unpinned prettier; add shellcheck to audit target | `test_make_*.py`, `make audit-scripts` |
| `frontend/package.json` scripts | fix | direct ESLint CLI replaces deprecated `next lint` | `test_frontend_lint.py`, `npm run lint` |
| `scripts/dead_code_check.py` | fix | allow-list matches path parts | `test_dead_code_check.py` |
| `scripts/hatch_cli.py` | fix | update tag tracking, private backups, safe purge, secure downloads, content-free output | `test_hatch_cli.py` |
| `scripts/tests/test_make_*.py`, `test_frontend_lint.py`, `test_ci_script_audit.py` | new | Makefile/lint/CI contracts | themselves |
| `scripts/tests/test_dead_code_check.py` | new | dead-code allow-list contract | itself |
| `scripts/tests/test_hatch_cli.py` | fix | added the confirmed CLI defect tests | itself |
| `scripts/tests/test_linux_installer.sh` | fix | avoid upstream `cat` SIGPIPE masking the installer exit | itself |
| `.github/workflows/ci.yml` | fix | shellcheck and all script tests on Linux | `test_ci_script_audit.py` |

## Repair cycle 2

RED:

```text
$ pytest -q --no-cov scripts/tests/test_hatch_cli.py -k "already_current or purge_target"
2 failed
    test_update_already_current_prints_newer_major_notice
    test_update_dry_run_already_current_prints_newer_major_notice
2 failed
    Failed: DID NOT RAISE SystemExit
```

GREEN:

```text
$ pytest -q --no-cov scripts/tests
79 passed in 1.16s

$ PATH="$HOME/.venvs/hatch-p312/bin:$PATH" make audit-scripts
make=0

$ cd frontend && npm run lint
0 errors, 1 pre-existing warning

$ cd frontend && npm run type-check
clean
```

- Already-current real and dry-run paths now print both the `Already on...` line and the newer-major notice, and still perform no checkout.
- `_validate_purge_target` keeps the resolved home/ROOT containment checks. Symlinks are checked only on components below `Path.home()` when the candidate is under home; otherwise only the final component is checked. A home reached through a symlinked parent is allowed; a symlink below home is refused.
- `--dry-run` now says the target is based on local tags and performs no checkout.

## Verification commands

```text
bash -n install.sh hatch backend/entrypoint.sh scripts/*.sh scripts/installer/*.sh scripts/tests/*.sh
shellcheck -S warning install.sh hatch backend/entrypoint.sh scripts/*.sh scripts/installer/*.sh scripts/tests/*.sh
python -m pytest -q --no-cov scripts/tests
make audit-scripts (3 runs)
cd frontend && npm run lint && npm run type-check
docker compose config --quiet for every documented combination
python scripts/check_docs.py
python scripts/check_readme_contract.py
git diff --check
```

All passed. The only lint result is the existing `AnswerTimer.tsx` exhaustive-deps warning.

## Model calls in tests

None. CLI tests use stubs and temporary directories.

## Privacy / deletion / fencing evidence

No live container, port, `data/`, `${HATCH_HOME}`, app-lock data or model file was touched. Purge tests use temporary paths and refuse unsafe targets before deletion.

## Migration

None.

## Not run / known limits

- Real Docker/Podman containers were not started; Compose validation is config-only.
- The frontend e2e suite was not run; this task ran lint and type-check only.
- `e2e/fixtures.ts` is excluded from the new lint command because the React-hook rule is a false positive on a Playwright fixture; the e2e specs are linted.
- The piped-installer harness suppresses the upstream `cat` SIGPIPE; the installer exit code is still asserted.

## Ready for review

Yes, after CI is green on the pushed branch.
