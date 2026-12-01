# X1 evidence — installers, shell and PowerShell

Task / spec sections / ACs: X1, §2, §9, §11, §12, §14. Scope: scripts, installers, runtime checks and the audit harness.

Baseline SHA → head SHA: `ea1d62bd9eb8a57dc62b05ba9d8390ffb206f1e5` (`origin/main`) → branch `refresh/x1-installers`.

OpenCode version · model ID · effort · switches: OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; harness-managed effort; no model switch.

No protected spec, plan, `AGENTS.md`, `CLAUDE.md`, `opencode.json`, `.claude/`, visual-evidence, `P*-red.md` test, `data/` file, llama.cpp pin or promoted model was edited. Tests use stubs and temporary directories only.

## Files changed

- `install.sh` — one validated `HATCH_REF`, module download to temp files, tag checksums, tag checkout, host Python 3.10 minimum, shared runtime check, refresh instructions.
- `scripts/installer/docker.sh` — shared `require_container_runtime` check.
- `scripts/installer/preflight.sh` — host Python minimum from `HATCH_MIN_PYTHON_VERSION` (3.10).
- `scripts/reset-app-lock.sh` — `--yes` parsing and forwarding on both container and host paths.
- `scripts/verify_runtime.sh` — compose-pin image default, port 8099 preflight, shellcheck fix.
- `scripts/reset-user-data.sh`, `scripts/report_docker_sizes.sh` — shared runtime check.
- `install.ps1`, `hatch.ps1` — host Python 3.10 and Node 24 constants; parser/token checks.
- `Makefile` — `audit-scripts` runs the new shell tests and the PowerShell test.
- `README.md`, `docs/getting-started/INSTALLATION.md` — host Python 3.10+, local backend Python 3.12+, Node.js 24+ and the corrected tag command.
- `scripts/tests/test_installer_contract.py` (new) — checksum freshness, ref URL, tag tamper, tag command, ref validation, version strings and PowerShell parser/token scan.
- `scripts/tests/test_reset_app_lock.sh` (new) — both reset paths with stubs.
- `scripts/tests/test_docker_runtime.sh` (new) — missing Docker, Podman shim, Compose and daemon states.
- `scripts/tests/test_verify_runtime.sh` (new) — compose pin and occupied 8099.
- `scripts/tests/test_linux_installer.sh` — 3.10 contract label and preflight Python check.
- `docs/implementation-reports/security-refresh/X1-evidence.md` — this report.

## RED

1. `reset-app-lock.sh` host path dropped `--yes`:

```text
$ bash scripts/tests/test_reset_app_lock.sh
ok 1 - docker path honours --yes
ok 2 - docker path prompts without --yes
not ok - --yes should be forwarded (missing '--yes')
```

2. The shared runtime check did not exist:

```text
$ bash scripts/tests/test_docker_runtime.sh
not ok - missing docker exit code (expected '11', got '127')
```

3. Installer pinning/checksum/version contracts did not exist:

```text
$ python -m pytest -q --no-cov scripts/tests/test_installer_contract.py
6 failed, 1 passed
```

4. `verify_runtime.sh` used the unpinned default and had no port check:

```text
$ bash scripts/tests/test_verify_runtime.sh
not ok - default verify run (expected '0', got '2')
```

5. PowerShell parser/token tests passed before the change; the 5.1 scan is a guard against future syntax drift.

## GREEN

```text
$ bash scripts/tests/test_linux_installer.sh
1..25 (25 passed)

$ bash scripts/tests/test_reset_app_lock.sh
1..5 (5 passed)

$ bash scripts/tests/test_docker_runtime.sh
1..5 (5 passed)

$ bash scripts/tests/test_verify_runtime.sh
1..2 (2 passed)

$ bash scripts/tests/test_reset_user_data.sh
reset-user-data isolated test passed

$ python -m pytest -q --no-cov scripts/tests
50 passed in 0.89s

$ pwsh -NoLogo -NoProfile -File scripts/tests/test_windows_installer.ps1
[PASS] check-only non-interactive run exits deterministically without cloning install directory
[PASS] copied hatch.ps1 wrapper runs CLI from configured source_dir with spaces
```

`make audit-scripts` passed with the repository virtual environment first on `PATH`, three times in a row. No exit 141 occurred.

```text
$ PATH="$HOME/.venvs/hatch-p312/bin:$PATH" make audit-scripts
run 1 exit=0
run 2 exit=0
run 3 exit=0
```

`docker compose config` was checked for every documented composition. The overlays that require explicit model filenames or the observability profile were given synthetic values/profile only:

```text
easy: ok
easy + browser: ok
easy + local-embeddings: ok
easy + full: ok
docker-compose.yml: ok
docker-compose.yml + browser: ok
docker-compose.yml + local-embeddings: ok
docker-compose.yml + full: ok
easy + local-ai (primary/triage profiles): ok
easy + local-ai (primary/triage/deep profiles): ok
docker-compose.yml + observability (observability profile): ok
```

## Repair cycle 1 (H1, L1, H2)

RED:

```text
$ pytest -q --no-cov scripts/tests/test_installer_contract.py
FAILED test_documented_tag_install_commands_pass_ref_to_bash
    assert 'HATCH_REF=vX.Y.Z bash' in ' bash'
FAILED test_installer_rejects_an_invalid_ref_before_loading_modules
    (invalid HATCH_REF=-oops exited 0)
FAILED test_runtime_minimums_match_d3
    assert HATCH_MIN_PYTHON_VERSION=3.10

$ bash scripts/tests/test_linux_installer.sh
scripts/tests/test_linux_installer.sh: line 375: python_minimum_ok: command not found
not ok - Python 3.10 should pass
```

GREEN:

```text
$ pytest -q --no-cov scripts/tests/test_installer_contract.py
10 passed

$ bash scripts/tests/test_linux_installer.sh
1..25 (25 passed)
```

- H1: the tag commands in `install.sh` and `INSTALLATION.md` now put `HATCH_REF=vX.Y.Z` after the pipe, before `bash`. The contract test extracts every documented tag command and asserts this placement.
- L1: `install.sh` rejects anything other than `main` or `^v[0-9]+\.[0-9]+\.[0-9]+$` before creating a URL or loading a module. The test covers a valid tag and `-oops`.
- H2: the host wrapper minimum is 3.10 again; the container image stays 3.12. `python_minimum_ok` is the preflight helper, and the stub test proves 3.10 passes and 3.9 fails. The test/label is back to the 3.10 contract. Node 24 is unchanged for local frontend development and images.

## Item dispositions

### 1. reset-app-lock

`--yes` is parsed once into `ASSUME_YES` and a `PASSTHROUGH` array. It is appended to the host Python invocation when present and never synthesised from `ASSUME_YES=false`. The docker path uses the same boolean and prompts only when it is false. `--database` and other Python options stay on the host path with `--yes` forwarded.

The tests use a stub `docker` and stub `python3` on `PATH`; they record argv and never touch a container or `data/`.

### 2. Docker and Podman

`require_container_runtime` in `scripts/installer/docker.sh` checks, in order: `docker` command (including a Podman `podman-docker` shim), `docker info` (daemon/socket), and `docker compose version`. It returns the existing prerequisite, daemon and compose exit codes with one clear message each. `verify_runtime.sh`, `reset-user-data.sh`, `report_docker_sizes.sh` and `install.sh` reuse it. `install.ps1` keeps its own Windows preflight because it must drive Docker Desktop and WSL.

### 3. Pinned installer source and checksums

`HATCH_REF` defaults to `main`, is validated as `main` or `vX.Y.Z` before any use, and is the only value used for the raw base URL and the managed checkout. A tag install downloads every module into a temporary directory, verifies each SHA-256 against the embedded block, and only then sources the set. The block is refreshed with the Python snippet in the script header; `test_installer_contract.py` recomputes it and fails on drift. Local checkout installs still source `scripts/installer/*.sh` beside `install.sh` and do not download.

### 4. verify_runtime.sh

The default image is parsed from the first `ghcr.io/ggml-org/llama.cpp` `image:` line in `docker-compose.yml`; the pin is not copied. Port 8099 is checked with `ss`, then `lsof`, then a Python bind before pulling or starting anything. The shellcheck SC2034 warning is fixed by using `_` as the loop variable.

### 5. Runtime versions and PowerShell 5.1

D3 uses Python 3.12 in the container image; the host wrapper stays at Python 3.10. `install.sh` exports `HATCH_MIN_PYTHON_VERSION=3.10` and `HATCH_MIN_NODE_VERSION=24`; `python_minimum_ok` in preflight enforces the host minimum. `install.ps1` and `hatch.ps1` declare the same host minimum. README and INSTALLATION state host Python 3.10+, local backend development Python 3.12+, and Node.js 24+ for local frontend development.

`test_installer_contract.py` parses `install.ps1` and `hatch.ps1` with `System.Management.Automation.Language.Parser` under `pwsh` and scans for `??`, `?.`, `&&`, `||` and `-Parallel`. Real Windows PowerShell 5.1 was not available on this host; the parser run was PowerShell `7.7.0`, so the token scan is the 5.1 guard.

### 6. download-models.sh

Verdict: **remove proposed**, no deletion. It only forwards to `fetch_models.sh`. References outside the file are confined to `docs/archive/superseded/`; current README, Makefile, scripts and operations docs do not call it. Removal needs owner approval.

### 7. Script inventory

| Path | Verdict | Why | Covering test |
|---|---|---|---|
| `install.sh` | fix | validated ref, tag checksums, tag checkout, host 3.10 minimum, shared runtime check | `test_installer_contract.py`, `test_linux_installer.sh` |
| `scripts/installer/common.sh` | keep | shared option/result/state helpers | `test_linux_installer.sh` |
| `scripts/installer/docker.sh` | fix | shared Docker/Podman/Compose preflight | `test_docker_runtime.sh` |
| `scripts/installer/platform.sh` | keep | OS/architecture classification | `test_linux_installer.sh` |
| `scripts/installer/preflight.sh` | fix | host Python minimum is 3.10; container stays 3.12 | `test_linux_installer.sh` |
| `scripts/installer/state.sh` | keep | resume phase state | `test_linux_installer.sh` |
| `install.ps1` | fix | D3 minimum constants; 5.1 parser/token check | `test_installer_contract.py`, `test_windows_installer.ps1` |
| `install-hatch.cmd` | keep | already centralises `HATCH_REPO_REF` and local/remote launch | `test_windows_installer.ps1` |
| `hatch.ps1` | fix | D3 minimum constants; 5.1 parser/token check | `test_installer_contract.py`, `test_windows_installer.ps1` |
| `scripts/verify_runtime.sh` | fix | compose pin default, 8099 preflight, shellcheck | `test_verify_runtime.sh` |
| `scripts/reset-app-lock.sh` | fix | `--yes` on both paths | `test_reset_app_lock.sh` |
| `scripts/reset_app_lock.py` | keep | database-only reset; no change needed | `backend/tests/test_scripts/test_reset_app_lock.py` |
| `scripts/download-models.sh` | remove proposed | forwarding wrapper only; owner approval needed | no dedicated test |
| `scripts/fetch_models.sh` | keep | compatibility wrapper to `hatch models install` | `test_hatch_cli.py::test_fetch_models_without_ids_does_not_download` |
| `scripts/reset-user-data.sh` | fix | shared runtime check when not offline | `test_reset_user_data.sh` |
| `scripts/report_docker_sizes.sh` | fix | shared runtime check | `test_docker_runtime.sh` |
| `backend/entrypoint.sh` | keep | DB setup and uvicorn launch; no Docker call | backend suite / image CI |
| `infrastructure/systemd/hatch.service` | keep | documented user service; Docker Compose commands are explicit | compose/installer docs |
| `scripts/check_docs.py` | keep | docs validation | `test_check_docs.py` |
| `scripts/check_readme_contract.py` | keep | README contract | CI docs job |
| `scripts/dead_code_check.py` | X2 | no change in X1 | X2 |
| `scripts/hatch_cli.py` | X2 | no change in X1 | X2 |
| `scripts/tests/test_check_docs.py` | keep | docs tests | `python -m pytest scripts/tests` |
| `scripts/tests/test_hatch_cli.py` | keep | CLI and fetch wrapper | `python -m pytest scripts/tests` |
| `scripts/tests/test_linux_installer.sh` | fix | 3.10 contract label and preflight check | itself |
| `scripts/tests/test_windows_installer.ps1` | keep | Windows installer contract | itself |
| `scripts/tests/test_reset_user_data.sh` | keep | isolated reset contract | itself |
| `scripts/tests/test_reset_app_lock.sh` | new | reset `--yes` paths | itself |
| `scripts/tests/test_docker_runtime.sh` | new | runtime preflight | itself |
| `scripts/tests/test_verify_runtime.sh` | new | compose pin and port | itself |
| `scripts/tests/test_installer_contract.py` | new | checksums, ref, versions, PowerShell | itself |
| `Makefile` | fix (X1 audit target) | new tests wired into `audit-scripts` | `make audit-scripts` |
| `Makefile` (other targets) | X2 | no change in X1 | X2 |
| `frontend/package.json` scripts | X2 | no change in X1 | X2 |
| `backend/app/templates/package.json` scripts | X2 | no change in X1 | X2 |

## Verification commands

```text
bash -n install.sh backend/entrypoint.sh scripts/*.sh scripts/installer/*.sh scripts/tests/*.sh
shellcheck -S warning install.sh backend/entrypoint.sh scripts/*.sh scripts/installer/*.sh scripts/tests/*.sh
python -m pytest -q --no-cov scripts/tests
make audit-scripts
python scripts/check_docs.py
python scripts/check_readme_contract.py
git diff --check
```

All passed. `make audit-scripts` was run with the repository virtual environment first on `PATH` because the host `python` is not the project environment.

## Model calls in tests

None. Every test uses stubs, fake HTTP, fake Docker or temporary files.

## Privacy / deletion / fencing evidence

No real container, `data/`, `${HATCH_HOME}`, app-lock database or model file was touched. Stub `docker`, `python3`, `curl`, `ss` and temp directories only. No network was used.

## Migration

None.

## Not run / known limits

- Real Windows PowerShell 5.1 was unavailable; `pwsh` 7.7.0 parser plus the PS7-token scan is the recorded substitute.
- Real Docker and Podman containers were not started; runtime behavior is covered by PATH stubs and `docker compose config`.
- Tag installs verify the installer modules; the git checkout trusts the tag (no commit pin); the full chain (release SHA256SUMS, commit pin) is R3 / the install track.
- `download-models.sh` remains for owner-approved removal.
- X2 items are listed but unchanged.

## Ready for review

Yes, after CI is green on the pushed branch.
