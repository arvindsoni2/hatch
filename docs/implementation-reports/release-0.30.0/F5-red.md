# F5 RED report — rootless Podman support

Task: release 0.30.0, F5 (high-assurance). Branch `release-030/f5-podman-support`, base `7dcaa0b` (main after #139).
RED commit: `97fc8c5d65d0c23e3663bb7018e885108deb7c6c`.

## Test files OpenCode must not edit

- `scripts/tests/test_podman_support.py`
- `scripts/tests/test_podman_installer.sh`

## Spike behind the design

Run on 4 December 2026 on Fedora with SELinux enforcing, rootless Podman 6.2.1, and Docker Compose v5.1.4 on the Podman socket. The backend image was run with `userns_mode: "keep-id:uid=1000,gid=1000"` and a `:z` bind mount.

- The container ran as `uid=1000(appuser)`.
- A file it wrote was owned by the host user (uid 1000).
- This held with `podman run` and with `docker compose up -d`.
- `docker compose up` without `-d` hung.
- `docker version` lists a component named `Podman Engine`, and `docker info` security options include `name=rootless`.

Rootful Podman rejects `keep-id`, so the override applies only to rootless Podman.

## Observed results on the RED commit

`python -m pytest -q scripts/tests/test_podman_support.py`: 11 failed, 10 passed.

| Test | Result | Failure |
|---|---|---|
| `test_classify_container_engine` (4 cases) | FAIL | `module 'hatch_cli' has no attribute 'classify_container_engine'` |
| `test_podman_engine_adds_podman_compose_file` (2 cases) | FAIL | `['docker-compose.easy.yml'] == [..., 'docker-compose.podman.yml']` |
| `test_cli_uses_podman_compose_file_for_every_command` | FAIL | `'docker-compose.easy.yml' == 'docker-compose.podman.yml'` |
| `test_detect_and_record_container_engine_preserves_install_config` | FAIL | no attribute `detect_container_engine` |
| `test_ownership_repair_needs_consent` | FAIL | no attribute `repair_ownership` |
| `test_ownership_repair_limited_to_hatch_paths` | FAIL | no attribute `repair_ownership` |
| `test_podman_override_sets_keep_id_on_backend` | FAIL | `docker-compose.podman.yml` not found |
| `test_docker_engine_compose_files_unchanged` (9 cases) | PASS | Guard: Docker, rootful Podman and installs with no recorded engine keep the 0.20.0 list. |
| `test_compose_files_never_probe_docker` | PASS | Guard: choosing the Compose files never runs a command. |

`bash scripts/tests/test_podman_installer.sh`: 0 passed, 5 failed. The first four fail with `command not found` for `classify_container_engine`, `detect_container_engine` and `installer_compose_files`. The fifth fails because `install.sh` does not call `installer_compose_files`.

`ruff check` and `shellcheck` are clean on both files.

## Assumed interfaces (binding once approved)

**Shell, in `scripts/installer/docker.sh`:**

| Interface | Behaviour |
|---|---|
| `classify_container_engine <components_json> <security_options_json>` | Prints `podman-rootless` when a component is named `Podman Engine` and the options contain `name=rootless`. Prints `podman` for Podman without `name=rootless`. Prints `docker` otherwise, including for empty or unparseable input. |
| `detect_container_engine` | Calls `docker_exec version --format '{{json .Server.Components}}'` and `docker_exec info --format '{{json .SecurityOptions}}'`, then prints the classification. On a command failure it prints `docker`. |
| `installer_compose_files <backend_profile> <engine>` | Sets the global `COMPOSE_FILES` array: the 0.20.0 list for the profile, with `-f docker-compose.podman.yml` appended last only for `podman-rootless`. |

**`install.sh`:**

- `compose_files` becomes `installer_compose_files "$BACKEND_PROFILE" "$CONTAINER_ENGINE"`.
- `CONTAINER_ENGINE=$(detect_container_engine)` runs after Docker access is established (after `require_container_runtime`).
- `write_install_config` adds `"container_engine"` to `install.json`.
- The module checksum block is regenerated (`test_installer_checksum_block_matches_modules`).

**Python, in `scripts/hatch_cli.py`:**

| Interface | Behaviour |
|---|---|
| `classify_container_engine(components: list[dict], security_options: list[str]) -> str` | Same rules as the shell function. |
| `detect_container_engine() -> str` | Runs `docker version --format json` and `docker info --format json` through `run(..., check=False, capture=True)` and classifies the result. It returns `docker` on any failure. |
| `record_container_engine() -> str` | Detects the engine and writes `container_engine` into `install.json`, keeping every other key. Called by `hatch doctor`, and by `hatch update` after the checkout. |
| `compose_files(...)` | Reads `container_engine` from `INSTALL_PATH` only, with a missing value treated as `docker`. It never runs a command. It appends `-f <ROOT>/docker-compose.podman.yml` as the last `-f` only for `podman-rootless`. |
| `repair_ownership(paths: list[Path], *, assume_yes: bool, confirm: Callable[[], bool] \| None = None) -> bool` | Resolves each path, following symlinks. It calls `fail()` before running anything if any path is not `ROOT/data`, `CONFIG_DIR`, `PROBE_DIR`, `MODELS_DIR` or inside one of them. Without `assume_yes` it asks `confirm()`, and returns `False` with no command run on refusal. Otherwise it runs `podman unshare chown -R 0:0 <resolved paths>` once and returns `True`. |

**Compose:** `docker-compose.podman.yml` contains only `services:`. `backend` gets `userns_mode: "keep-id:uid=1000,gid=1000"`. Any other entry must be an easy-install service, and may set only that key.

## Not covered by these tests (review and real-host acceptance)

1. **Finding foreign-owned files.** Detecting files under the allowed paths that a subordinate uid owns (a `foreign_owned_paths` helper, or similar) cannot be unit-tested without root. OpenCode tests what it can, and the real-host run in spec §4 F5 covers the rest.
2. **`hatch doctor` output.** The engine line and the repair prompt are checked at review and on the real host.
3. **Make target.** `scripts/tests/test_podman_installer.sh` must be added to the `audit-scripts` target in the `Makefile`, next to `test_linux_installer.sh`.
4. **Upgrade note.** `hatch update` from 0.20.0 runs the 0.20.0 CLI code, which starts the containers without the override. The next `hatch` command, or `hatch restart`, uses the new code. The 0.30.0 notes must tell Podman users to run `hatch doctor`, then `hatch restart`, after upgrading.
