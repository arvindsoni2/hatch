# F5 evidence — rootless Podman support

Task: 0.30.0 F5, spec §4 F5. Branch: `release-030/f5-podman-support`.
RED commit: `97fc8c5d65d0c23e3663bb7018e885108deb7c6c`. Merge of `origin/main`: `63eb2c7b067a9cb84832db82e661e0eab961ff1f`.

OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; no model switch. The launch spec was not staged.

## Files changed

- `scripts/installer/docker.sh` — `classify_container_engine`, `detect_container_engine`, `installer_compose_files`, and the shared `find_foreign_owned_paths` helper.
- `install.sh` — detects the engine after Docker access, builds `COMPOSE_FILES` through `installer_compose_files`, records `container_engine` in `install.json`, repairs foreign-owned files with consent on `podman-rootless`, and carries the regenerated module checksum block.
- `scripts/hatch_cli.py` — engine classification/detection/recording, ownership repair with path validation, Podman-only Compose file selection, doctor output and repair, and engine recording after `hatch update`.
- `docker-compose.podman.yml` (new) — only `services.backend.userns_mode: "keep-id:uid=1000,gid=1000"`.
- `Makefile` — `audit-scripts` runs `test_podman_installer.sh` after `test_linux_installer.sh`.
- `docs/getting-started/INSTALLATION.md` — supported rootless Podman setup, ownership repair, and the `podman-compose` limitation.
- `scripts/tests/test_podman_doctor.py` (new, owned) — doctor engine output, repair consent and repairs on rootless Podman.
- `docs/implementation-reports/release-0.30.0/F5-evidence.md` — this report.

No existing Compose file changed.

## RED runs before the fix

```text
$ python -m pytest -q --no-cov scripts/tests/test_podman_support.py
FAILED test_classify_container_engine[...] (4 cases)
FAILED test_podman_engine_adds_podman_compose_file (2 cases)
FAILED test_cli_uses_podman_compose_file_for_every_command
FAILED test_detect_and_record_container_engine_preserves_install_config
FAILED test_ownership_repair_needs_consent
FAILED test_ownership_repair_limited_to_hatch_paths
FAILED test_podman_override_sets_keep_id_on_backend
11 failed, 10 passed in 0.39s
```

```text
$ bash scripts/tests/test_podman_installer.sh
scripts/tests/test_podman_installer.sh: line 65: detect_container_engine: command not found
not ok - engine detection uses docker_exec
scripts/tests/test_podman_installer.sh: line 70: installer_compose_files: command not found
not ok - podman engine adds podman compose file
not ok - docker engine compose files unchanged
not ok - install.sh must build COMPOSE_FILES through installer_compose_files
not ok - install.sh uses module compose files and records engine
0 passed, 5 failed
```

## GREEN runs after the fix

```text
$ python -m pytest -q --no-cov scripts/tests/test_podman_support.py scripts/tests/test_hatch_cli.py scripts/tests/test_installer_contract.py
87 passed in 1.28s

$ python -m pytest -q --no-cov scripts/tests/test_podman_support.py scripts/tests/test_podman_doctor.py scripts/tests/test_hatch_cli.py scripts/tests/test_installer_contract.py
90 passed in 1.30s
```

```text
$ bash scripts/tests/test_podman_installer.sh
ok - container engine classification
ok - engine detection uses docker_exec
ok - podman engine adds podman compose file
ok - docker engine compose files unchanged
ok - install.sh uses module compose files and records engine
5 passed, 0 failed

$ bash scripts/tests/test_linux_installer.sh
ok 25 - non-interactive Local remains pending without download
1..25
```

```text
$ shellcheck -S warning install.sh scripts/installer/*.sh scripts/tests/*.sh
exit 0

$ docker compose -f docker-compose.easy.yml -f docker-compose.podman.yml config --quiet
exit 0

$ python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
exit 0
```

`make audit-scripts` failed on the first run because the host `python` had no pytest (`No module named pytest`). The same target passed with the repository Python environment on `PATH`:

```text
$ PATH="/home/asoni/.venvs/hatch-p312/bin:$PATH" make audit-scripts
exit 0
132 passed in 1.31s
```

## Service ownership check

- `backend` runs as `appuser` (uid 1000) and mounts `./data`, `${HATCH_HOME}/config`, `${HATCH_HOME}/probe` and `${HATCH_HOME}/models`. It is the only service in the Podman override.
- `frontend` runs as `nextjs` (uid 1001) but the easy and profile Compose files give it no host bind mount, so it needs no `keep-id` entry.
- `llm-primary`, `llm-triage` and `llm-deep` use `ghcr.io/ggml-org/llama.cpp:server-b12124`. `skopeo inspect --config` reports `"User": ""`, so the image runs as root; the only mount is `${HATCH_HOME}/models:/models:ro,z`. They are left alone.

## Protected-file check

```text
$ git diff --name-only 97fc8c5..HEAD -- scripts/tests/test_podman_support.py scripts/tests/test_podman_installer.sh
(no output)
```

The working tree also has no changes to either RED test file.

## Repair cycle 1

Review finding: with the Podman socket down, `record_container_engine()` replaced a recorded `podman-rootless` with `docker`, so the next `hatch start` dropped the keep-id override.

### Changes

- `record_container_engine()` now checks `docker_running()` first. When the runtime is down it returns the recorded engine (or `docker` when none is recorded) and leaves `install.json` unchanged. `hatch doctor` prints `Container engine: <value> (not checked: container engine not running)` in that case.
- `foreign_owned_paths()` and the shell `find_foreign_owned_paths` now return only the top-most foreign path and do not descend into a foreign directory.
- A failed `podman unshare chown` in `hatch doctor` prints `Ownership repair failed; run the command above manually and check for files owned by root.` and exits non-zero. The installer distinguishes a declined repair from a failed chown and names the command on failure.
- `Callable` now comes from `collections.abc`.

New tests in `scripts/tests/test_podman_doctor.py`:

- `test_record_container_engine_keeps_recorded_engine_when_runtime_is_down`
- `test_record_container_engine_returns_docker_when_nothing_recorded`
- `test_record_container_engine_updates_when_runtime_is_up`
- `test_doctor_marks_engine_unchecked_when_runtime_is_down`
- `test_foreign_owned_paths_lists_only_top_most_directory`
- `test_doctor_reports_failed_ownership_repair`

### Checks after the repair

```text
$ python -m pytest -q scripts/tests
138 passed in 1.21s

$ bash scripts/tests/test_podman_installer.sh
5 passed, 0 failed

$ bash scripts/tests/test_linux_installer.sh
ok 25 - non-interactive Local remains pending without download
1..25
```

```text
$ shellcheck -S warning install.sh scripts/installer/*.sh scripts/tests/*.sh
exit 0

$ python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
exit 0

$ git diff --name-only 97fc8c5..HEAD -- scripts/tests/test_podman_support.py scripts/tests/test_podman_installer.sh
(no output)
```

The module checksum block in `install.sh` was regenerated after the `docker.sh` change.
