#!/usr/bin/env bash
# Hatch managed installer for Linux and macOS.
# Usage: curl -fsSL https://raw.githubusercontent.com/arvindsoni2/hatch/main/install.sh | bash
# Tag install: curl -fsSL https://raw.githubusercontent.com/arvindsoni2/hatch/vX.Y.Z/install.sh | HATCH_REF=vX.Y.Z bash
# Tag installs verify every installer module against the embedded SHA-256 block.
# Refresh that block after editing scripts/installer:
#   python3 - <<'PY'
#   import hashlib, pathlib
#   for path in sorted(pathlib.Path("scripts/installer").glob("*.sh")):
#       print(f"{path.name}={hashlib.sha256(path.read_bytes()).hexdigest()}")
#   PY
set -euo pipefail

SCRIPT_SOURCE=${BASH_SOURCE[0]:-}
if [ -n "$SCRIPT_SOURCE" ]; then
  SCRIPT_DIR=$(cd "$(dirname "$SCRIPT_SOURCE")" && pwd)
else
  SCRIPT_DIR=""
fi

# Host Python minimum is 3.10; the container image uses Python 3.12. Node 24 is for local frontend development.
HATCH_MIN_PYTHON_VERSION=3.10
HATCH_MIN_NODE_VERSION=24
export HATCH_MIN_PYTHON_VERSION HATCH_MIN_NODE_VERSION

HATCH_REF=${HATCH_REF:-main}
if [ "$HATCH_REF" != main ] && ! [[ "$HATCH_REF" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  printf '[hatch] Invalid HATCH_REF "%s". Use main or vX.Y.Z.\n' "$HATCH_REF" >&2
  exit 2
fi
INSTALLER_BASE_URL=${HATCH_INSTALLER_BASE_URL:-https://raw.githubusercontent.com/arvindsoni2/hatch/$HATCH_REF}
INSTALLER_LIB_BASE_URL=${HATCH_INSTALLER_LIB_BASE_URL:-$INSTALLER_BASE_URL/scripts/installer}

# BEGIN INSTALLER MODULE CHECKSUMS
MODULE_CHECKSUMS="
common.sh=c0cee6a94d731d7029def4d2b8fa2a62f2685174fc5238f9c12b2151e7f12001
platform.sh=9588dc3888f22ec7085dffbcc7ee29eb957dd8ca8c27dfb7485f65bd7a5b1be1
docker.sh=39fdc7914ddb84701d40d5444283a897a6894ebd2e967e1d13b88935c2d36bce
preflight.sh=1b1d7fa9bd3b06cb3f287fc8856f4f5f4642db85a118f11a547da14ae89224a8
state.sh=05439a53f0c9c10832344ba89b73f51858e93c20ef754c66175fe80f8965f842
"
# END INSTALLER MODULE CHECKSUMS

module_expected_sha256() {
  printf '%s\n' "$MODULE_CHECKSUMS" | awk -F= -v name="$1" '$1 == name { print $2; exit }'
}

module_sha256() {
  local file=$1
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$file" | awk '{print $1}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$file" | awk '{print $1}'
  else
    printf '[hatch] Neither sha256sum nor shasum -a 256 is available for module verification.\n' >&2
    return 1
  fi
}

load_installer_modules() {
  local names=(common.sh platform.sh docker.sh preflight.sh state.sh)
  local local_dir="$SCRIPT_DIR/scripts/installer"
  local name all_local=false
  if [ -n "$SCRIPT_DIR" ] && [ -d "$local_dir" ]; then
    all_local=true
    for name in "${names[@]}"; do
      [ -r "$local_dir/$name" ] || all_local=false
    done
  fi
  if [ "$all_local" = true ]; then
    for name in "${names[@]}"; do
      # shellcheck disable=SC1090
      source "$local_dir/$name"
    done
    return 0
  fi

  command -v curl >/dev/null 2>&1 || {
    printf '[hatch] curl is required to load installer modules.\n' >&2
    exit 11
  }
  local tmp_dir
  tmp_dir=$(mktemp -d "${TMPDIR:-/tmp}/hatch-installer.XXXXXX") || {
    printf '[hatch] Could not create a temporary directory for installer modules.\n' >&2
    exit 11
  }
  # shellcheck disable=SC2064
  trap "rm -rf '$tmp_dir'" EXIT
  for name in "${names[@]}"; do
    if ! curl -fsSL "$INSTALLER_LIB_BASE_URL/$name" >"$tmp_dir/$name"; then
      printf '[hatch] Could not download installer module %s from %s.\n' "$name" "$INSTALLER_LIB_BASE_URL" >&2
      exit 11
    fi
    if [ "$HATCH_REF" != main ]; then
      local expected actual
      expected=$(module_expected_sha256 "$name")
      actual=$(module_sha256 "$tmp_dir/$name") || exit 11
      if [ -z "$expected" ] || [ "$actual" != "$expected" ]; then
        printf '[hatch] Installer module checksum mismatch for %s. Refusing to source %s.\n' "$name" "$name" >&2
        exit 11
      fi
    fi
  done
  for name in "${names[@]}"; do
    # shellcheck disable=SC1090
    source "$tmp_dir/$name"
  done
  rm -rf "$tmp_dir"
  trap - EXIT
}

load_installer_modules

INSTALL_DIR=${HATCH_DIR:-$HOME/.local/share/hatch}
HATCH_HOME=${HATCH_HOME:-$HOME/.hatch}
CONTAINER_ENGINE=docker
export HATCH_HOME

say() { printf '[hatch] %s\n' "$*" >&2; }
warn() { printf '[hatch] WARNING: %s\n' "$*" >&2; }

finish_failure() {
  if [ -n "${ACTIVE_PHASE:-}" ] && [ -n "${STATE_PATH:-}" ] && json_python_available; then
    mark_phase "$ACTIVE_PHASE" failed || true
  fi
  set_failure "$1" "$2" "$3" "$4" "${5:-false}"
  emit_final_result
  exit "$1"
}

# shellcheck disable=SC2329 # Invoked indirectly by the EXIT trap.
installer_exit_trap() {
  local status=$?
  local final_status=$status
  trap - EXIT
  if [ "$status" -ne 0 ] && [ "${RESULT_EMITTED:-false}" = false ]; then
    if [ -n "${ACTIVE_PHASE:-}" ] && [ -n "${STATE_PATH:-}" ] && json_python_available; then
      mark_phase "$ACTIVE_PHASE" failed || true
    fi
    if [ -z "${ERROR_CODE:-}" ]; then
      set_failure "$EXIT_UNEXPECTED" installer installer.unexpected_failure \
        "Installer stopped unexpectedly. Review the sanitized log and resume state." true
      final_status=$EXIT_UNEXPECTED
    fi
    emit_final_result || true
  fi
  exit "$final_status"
}

prompt_line() {
  local prompt=$1 answer
  if [ "$NON_INTERACTIVE" = true ] || [ ! -r /dev/tty ] || [ ! -w /dev/tty ]; then
    return "$EXIT_USAGE"
  fi
  if [ -t 3 ]; then
    printf '%s\n' "$prompt" >&2
  else
    printf '%s' "$prompt" >/dev/tty
  fi
  IFS= read -r answer </dev/tty
  printf '%s' "$answer"
}

prompt_yes() {
  local prompt=$1 answer
  answer=$(prompt_line "$prompt [y/N] ") || return "$?"
  [[ "$answer" =~ ^[Yy]$ ]]
}

choose_mode() {
  [ -n "$MODE" ] && return 0
  local choice
  choice=$(prompt_line 'Generative AI: [1] configure later, [2] cloud, [3] local, [4] advanced: ') || return "$?"
  case "$choice" in
    2) MODE=cloud ;;
    3) MODE=local ;;
    4) MODE=advanced ;;
    *) MODE=ai-later ;;
  esac
}

choose_backend_profile() {
  [ -n "$BACKEND_PROFILE" ] && return 0
  local choice
  choice=$(prompt_line 'Capabilities: [1] core, [2] browser, [3] local embeddings, [4] full: ') || return "$?"
  case "$choice" in
    2) BACKEND_PROFILE=browser ;;
    3) BACKEND_PROFILE=local-embeddings ;;
    4) BACKEND_PROFILE=full ;;
    *) BACKEND_PROFILE=core ;;
  esac
}

backend_enabled_json() {
  case "$1" in
    core) printf '[]' ;;
    browser) printf '["browser"]' ;;
    local-embeddings) printf '["local-embeddings"]' ;;
    full) printf '["browser","local-embeddings","perception","advanced-coach"]' ;;
  esac
}

compose_files() {
  installer_compose_files "$BACKEND_PROFILE" "$CONTAINER_ENGINE"
}

repair_podman_ownership() {
  local -a foreign=()
  local path repair_command
  while IFS= read -r -d '' path; do
    foreign+=("$path")
  done < <(find_foreign_owned_paths \
    "$INSTALL_DIR/data" "$HATCH_HOME/config" "$HATCH_HOME/probe" "$HATCH_HOME/models")

  if [ "${#foreign[@]}" -eq 0 ]; then
    return 0
  fi

  repair_command=$(printf 'podman unshare chown -R 0:0'; printf ' %q' "${foreign[@]}")
  say "Files left by an earlier rootless Podman install are not owned by $(id -un)."
  printf '  %s\n' "${foreign[@]}" >&2
  say "Run: $repair_command"

  if [ "$ASSUME_YES" != true ]; then
    prompt_yes 'Repair ownership of these files?' || return 1
  fi
  if ! podman unshare chown -R 0:0 "${foreign[@]}"; then
    say "Ownership repair failed; run: $repair_command"
    return 2
  fi
}

write_install_config() {
  local install_payload capabilities_payload intent_payload
  install_payload=$(python3 - "$INSTALL_DIR" "$MODE" "$BACKEND_PROFILE" "$CONTAINER_ENGINE" <<'PY'
import json, sys
print(json.dumps({"schema_version": 1, "managed": True, "source_dir": sys.argv[1], "installed_mode": sys.argv[2], "backend_capability_profile": sys.argv[3], "container_engine": sys.argv[4]}, indent=2))
PY
  ) || return "$?"
  capabilities_payload=$(python3 - "$BACKEND_PROFILE" "$(backend_enabled_json "$BACKEND_PROFILE")" <<'PY'
import datetime, json, sys
print(json.dumps({"schema_version": 1, "profile": sys.argv[1], "enabled": json.loads(sys.argv[2]), "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "updated_by": "install"}, indent=2))
PY
  ) || return "$?"
  atomic_write_text "$HATCH_HOME/config/install.json" "$install_payload" || return "$?"
  atomic_write_text "$HATCH_HOME/config/backend_capabilities.json" "$capabilities_payload" || return "$?"
  if [ "$MODE" = local ]; then
    intent_payload=$(python3 - "$BACKEND_PROFILE" <<'PY'
import json, sys
print(json.dumps({"schema_version": 1, "ai_mode": "local", "experience": "essential", "backend_profile": sys.argv[1], "selected_model_ids": [], "provider": None, "provider_metadata": {}, "restart_required": True}, indent=2))
PY
    ) || return "$?"
    atomic_write_text "$HATCH_HOME/config/ai_setup_intent.json" "$intent_payload" || return "$?"
  fi
}

install_wrapper() {
  local wrapper
  wrapper=$(cat <<EOF
#!/usr/bin/env bash
set -euo pipefail
exec python3 "$INSTALL_DIR/scripts/hatch_cli.py" "\$@"
EOF
  )
  atomic_write_text "$HATCH_HOME/bin/hatch" "$wrapper" || return "$?"
  chmod 700 "$HATCH_HOME/bin/hatch" || return "$?"
}

prepare_checkout() {
  if [ -d "$INSTALL_DIR/.git" ]; then
    if [ -n "$(git -C "$INSTALL_DIR" status --porcelain)" ]; then
      return "$EXIT_CHECKOUT"
    fi
    if [ "$HATCH_REF" = main ]; then
      git -C "$INSTALL_DIR" pull --ff-only >&2 || return "$EXIT_CHECKOUT_OPERATION"
    else
      git -C "$INSTALL_DIR" fetch --tags --force origin >&2 || return "$EXIT_CHECKOUT_OPERATION"
      git -C "$INSTALL_DIR" checkout --detach "$HATCH_REF" >&2 || return "$EXIT_CHECKOUT_OPERATION"
    fi
  else
    if [ "$HATCH_REF" = main ]; then
      git clone https://github.com/arvindsoni2/hatch.git "$INSTALL_DIR" >&2 || return "$EXIT_CHECKOUT_OPERATION"
    else
      git clone --branch "$HATCH_REF" --depth 1 https://github.com/arvindsoni2/hatch.git "$INSTALL_DIR" >&2 || return "$EXIT_CHECKOUT_OPERATION"
    fi
  fi
}

prepare_host_directories() {
  mkdir -p "$HATCH_HOME"/{bin,config,models,probe,logs,backups} || return "$?"
  chmod 700 "$HATCH_HOME" "$HATCH_HOME"/{bin,config,models,probe,logs,backups} || return "$?"
  if [ ! -f "$INSTALL_DIR/data/profile.yaml" ]; then
    cp "$INSTALL_DIR/data/profile.yaml.example" "$INSTALL_DIR/data/profile.yaml" || return "$?"
  fi
  if [ ! -f "$INSTALL_DIR/.env" ]; then
    cp "$INSTALL_DIR/.env.example" "$INSTALL_DIR/.env" || return "$?"
  fi
}

resume_artifact_valid() {
  case "$1" in
    repository_ready)
      [ -d "$INSTALL_DIR/.git" ] && [ -z "$(git -C "$INSTALL_DIR" status --porcelain 2>/dev/null)" ]
      ;;
    host_directories_ready)
      [ -d "$HATCH_HOME/bin" ] && [ -d "$HATCH_HOME/config" ] && [ -d "$HATCH_HOME/probe" ] \
        && [ -f "$INSTALL_DIR/data/profile.yaml" ] && [ -f "$INSTALL_DIR/.env" ]
      ;;
    install_config_written)
      validate_install_config_artifacts "$INSTALL_DIR" "$HATCH_HOME" "$MODE" "$BACKEND_PROFILE"
      ;;
    wrapper_installed) validate_wrapper_artifact "$INSTALL_DIR" "$HATCH_HOME" ;;
    probe_complete)
      python3 - "$HATCH_HOME/probe/hardware_probe_latest.json" <<'PY' >/dev/null 2>&1
import json, pathlib, sys
value = json.loads(pathlib.Path(sys.argv[1]).read_text())
assert value.get("sanitised") is True
PY
      ;;
    compose_started)
      compose_files
      local services
      services=$(docker_exec compose "${COMPOSE_FILES[@]}" ps --status running --services 2>/dev/null) || return 1
      grep -qx backend <<<"$services" && grep -qx frontend <<<"$services"
      ;;
    *) return 1 ;;
  esac
}

resume_skip_phase() {
  local phase=$1
  [ "$RESUME" = true ] && phase_was_completed "$phase" || return 1
  resume_artifact_valid "$phase" || finish_failure "$EXIT_RESUME" resume resume.inconsistent_artifact \
    "Resume state says $phase completed, but its artifacts are missing or invalid."
  say "Resume validated completed phase: $phase"
  return 0
}

configure_systemd_user_service() {
  local service_file="$INSTALL_DIR/infrastructure/systemd/hatch.service"
  [ "$NON_INTERACTIVE" = false ] || return 0
  command -v systemctl >/dev/null 2>&1 || return 0
  [ -f "$service_file" ] || return 0
  prompt_yes 'Install systemd user service (auto-start on login)?' || return 0
  mkdir -p "$HOME/.config/systemd/user" || return "$?"
  sed "s|WorkingDirectory=.*|WorkingDirectory=$INSTALL_DIR|g" "$service_file" \
    >"$HOME/.config/systemd/user/hatch.service" || return "$?"
  systemctl --user daemon-reload || return "$?"
  systemctl --user enable hatch.service || return "$?"
}

health_check() {
  local _attempt
  for _attempt in $(seq 1 "${HATCH_HEALTH_RETRIES:-30}"); do
    if curl -fsS -o /dev/null http://127.0.0.1:8000/api/health \
      && curl -fsS -o /dev/null http://127.0.0.1:3000; then
      return 0
    fi
    sleep "${HATCH_HEALTH_RETRY_DELAY:-2}"
  done
  return "$EXIT_HEALTH"
}

parse_status=0
parse_installer_args "$@" || parse_status=$?
if [ "$parse_status" -ne 0 ]; then
  set_failure "$parse_status" arguments installer.usage "Invalid installer arguments." false
  emit_final_result
  exit "$parse_status"
fi

validate_status=0
validate_installer_args || validate_status=$?
if [ "$validate_status" -ne 0 ]; then
  set_failure "$validate_status" arguments installer.usage "Invalid installer argument combination." false
  emit_final_result
  exit "$validate_status"
fi

trap installer_exit_trap EXIT

if [ "$SHOW_HELP" = true ]; then
  installer_usage
  exit 0
fi

if [ "${EUID_OVERRIDE:-$EUID}" -eq 0 ]; then
  say 'Run the installer as your normal user, without sudo. It requests narrow privileges when required.'
  finish_failure "$EXIT_ROOT" privilege privilege.root_invocation "Whole-installer root invocation is not supported."
fi

if [ "$CHECK_ONLY" = true ]; then
  init_phase_json
  run_consolidated_preflight
  if [ "$PLATFORM_ARCH" = unsupported ]; then
    finish_failure "$EXIT_UNSUPPORTED" platform platform.unsupported_architecture "Unsupported CPU architecture."
  fi
  case "$DOCKER_STATE" in
    ready) ;;
    compose_missing) finish_failure "$EXIT_COMPOSE" docker docker.compose_missing "Docker Compose is unavailable." ;;
    *) finish_failure "$EXIT_PREREQUISITE" docker "docker.$DOCKER_STATE" "Docker requires remediation before installation." ;;
  esac
  if [ "$PREFLIGHT_PREREQUISITE_FAILURES" -gt 0 ]; then
    finish_failure "$EXIT_PREREQUISITE" prerequisite prerequisite.missing "One or more required host prerequisites are unavailable."
  fi
  emit_final_result
  exit 0
fi

if [ "$RESUME" != true ]; then
  choose_mode || finish_failure "$EXIT_USAGE" arguments installer.mode_required "An explicit AI mode is required when no terminal is available."
  choose_backend_profile || finish_failure "$EXIT_USAGE" arguments installer.profile_required "An explicit backend profile is required when no terminal is available."
fi

init_mutating_state
exec 3>&2
exec 2> >(redact_installer_log | tee -a "$LOG_PATH" >&3)
[ "$VERBOSE_LOG" = true ] && set -x
say "Installer operation: $OPERATION; mode: $MODE; backend profile: $BACKEND_PROFILE"

if [ "$RESUME" = true ]; then
  load_resume_state || finish_failure "$EXIT_RESUME" resume resume.invalid_state "Installer resume state is missing or invalid."
  [ -n "$MODE" ] && [ -n "$BACKEND_PROFILE" ] \
    || finish_failure "$EXIT_RESUME" resume resume.incomplete_state "Resume state does not contain the required mode and backend profile."
fi

mark_phase preflight_complete running
run_consolidated_preflight
if [ "$PLATFORM_ARCH" = unsupported ]; then
  mark_phase preflight_complete failed
  finish_failure "$EXIT_UNSUPPORTED" platform platform.unsupported_architecture "Unsupported CPU architecture."
fi
mark_phase preflight_complete complete

if [ "$PREFLIGHT_PREREQUISITE_FAILURES" -gt 0 ]; then
  finish_failure "$EXIT_PREREQUISITE" prerequisite prerequisite.missing "One or more required host prerequisites are unavailable."
fi

if [ "${#DETECTED_CONFLICTS[@]}" -gt 0 ] && [ "$DOCKER_STATE" != ready ]; then
  finish_failure "$EXIT_PREREQUISITE" docker docker.conflicting_packages \
    "Conflicting packages must be reviewed and removed manually: ${DETECTED_CONFLICTS[*]}"
fi

mark_phase docker_ready running
if [ "$DOCKER_STATE" = missing ]; then
  if [ "$PLATFORM_SUPPORTED_AUTO_INSTALL" != true ]; then
    finish_failure "$EXIT_PREREQUISITE" docker docker.manual_install_required "Install Docker manually on this platform, then rerun Hatch."
  fi
  if [ "$NON_INTERACTIVE" = true ] && [ -z "$INSTALL_DOCKER" ]; then
    finish_failure "$EXIT_PREREQUISITE" docker docker.install_choice_required "Use --install-docker or --no-install-docker."
  fi
  if [ "$INSTALL_DOCKER" = false ]; then
    finish_failure "$EXIT_PREREQUISITE" docker docker.install_forbidden "Docker is absent and installation was forbidden."
  fi
  if [ "$INSTALL_DOCKER" != true ]; then
    printf '%s\n' "$(docker_security_disclosure)" >&2
    prompt_yes 'Install Docker Engine from Docker official packages?' || finish_failure "$EXIT_PREREQUISITE" docker docker.install_declined "Docker installation was not approved."
  else
    printf '%s\n' "$(docker_security_disclosure)" >&2
  fi
  install_docker_engine || finish_failure "$EXIT_DOCKER_INSTALL" docker docker.install_failed "Docker package installation failed." true
fi

ensure_docker_daemon || finish_failure "$EXIT_DOCKER_DAEMON" docker docker.daemon_unavailable "Docker daemon is unavailable." true
if ! docker info >/dev/null 2>&1 && [ "$NON_INTERACTIVE" != true ] && [ "$ALLOW_DOCKER_GROUP" != true ]; then
  printf '%s\n' "$(docker_security_disclosure)" >&2
  prompt_yes 'Add your user to the docker group?' && ALLOW_DOCKER_GROUP=true
fi
configure_docker_access || finish_failure "$EXIT_DOCKER_PERMISSION" docker docker.permission_failed "Docker access could not be established." true
runtime_status=0
require_container_runtime || runtime_status=$?
if [ "$runtime_status" -ne 0 ]; then
  finish_failure "$runtime_status" docker docker.runtime_unavailable "Container runtime or Compose is unavailable." true
fi
docker_exec compose version >/dev/null || finish_failure "$EXIT_COMPOSE" docker docker.compose_missing "Docker Compose is unavailable."
CONTAINER_ENGINE=$(detect_container_engine)
mark_phase docker_ready complete

if ! resume_skip_phase repository_ready; then
  mark_phase repository_ready running
  prepare_checkout || {
    status=$?
    if [ "$status" -eq "$EXIT_CHECKOUT" ]; then
      finish_failure "$EXIT_CHECKOUT" checkout checkout.dirty "Managed checkout has uncommitted changes."
    else
      finish_failure "$EXIT_CHECKOUT_OPERATION" checkout checkout.update_failed "Repository clone or update failed." true
    fi
  }
  mark_phase repository_ready complete
fi
cd "$INSTALL_DIR"

if ! resume_skip_phase host_directories_ready; then
  mark_phase host_directories_ready running
  prepare_host_directories || finish_failure "$EXIT_CONFIGURATION" configuration configuration.host_directories "Could not prepare Hatch files."
  mark_phase host_directories_ready complete
fi

if ! resume_skip_phase install_config_written; then
  mark_phase install_config_written running
  write_install_config || finish_failure "$EXIT_CONFIGURATION" configuration configuration.write_failed "Could not write installer configuration."
  mark_phase install_config_written complete
fi

if ! resume_skip_phase wrapper_installed; then
  mark_phase wrapper_installed running
  install_wrapper || finish_failure "$EXIT_CONFIGURATION" configuration wrapper.install_failed "Could not install the Hatch wrapper."
  mark_phase wrapper_installed complete
fi

if ! resume_skip_phase probe_complete; then
  mark_phase probe_complete running
  "$HATCH_HOME/bin/hatch" probe >&2 || finish_failure "$EXIT_CONFIGURATION" probe probe.failed "Hardware probe failed." true
  mark_phase probe_complete complete
fi

compose_files
if [ "$CONTAINER_ENGINE" = podman-rootless ]; then
  repair_status=0
  repair_podman_ownership || repair_status=$?
  if [ "$repair_status" -eq 2 ]; then
    finish_failure "$EXIT_PREREQUISITE" docker podman.ownership_repair_failed \
      "Podman ownership repair failed; run podman unshare chown -R 0:0 manually, then retry."
  elif [ "$repair_status" -ne 0 ]; then
    finish_failure "$EXIT_PREREQUISITE" docker podman.ownership_required \
      "Repair the Podman file ownership before Hatch can start, or rerun with --yes to allow the repair."
  fi
fi
if ! resume_skip_phase compose_started; then
  mark_phase compose_started running
  docker_exec compose "${COMPOSE_FILES[@]}" config --quiet >&2 \
    || finish_failure "$EXIT_COMPOSE_START" compose compose.invalid "Selected Compose profile is invalid."
  docker_exec compose "${COMPOSE_FILES[@]}" up -d --build >&2 \
    || finish_failure "$EXIT_COMPOSE_START" compose compose.start_failed "Hatch containers failed to start." true
  mark_phase compose_started complete
fi

if [ "$MODE" = local ]; then
  RESULT_STATUS=warning
  add_check local.model_selection ai action_required "Select local model IDs before Local AI can become ready." \
    "Continue in onboarding or Settings, or run hatch models install with explicit catalog IDs." '{}'
fi
if [ "$MODE" = cloud ]; then
  RESULT_STATUS=warning
  add_check cloud.secret ai action_required "Configure the provider secret on the host." "Run hatch secrets set <provider>." '{}'
fi

mark_phase health_verified running
health_check || {
  docker_exec compose "${COMPOSE_FILES[@]}" logs --tail 50 >&2 || true
  finish_failure "$EXIT_HEALTH" health health.verification_failed "Backend or frontend health verification failed." true
}
mark_phase health_verified complete
configure_systemd_user_service \
  || finish_failure "$EXIT_CONFIGURATION" configuration systemd.user_service_failed "Could not configure the systemd user service."
mark_phase complete running
mark_phase complete complete
clear_resume_state || finish_failure "$EXIT_CONFIGURATION" configuration resume.cleanup_failed "Could not retire completed installer state."

if [ "$DOCKER_GROUP_CHANGED" = true ]; then
  warn 'Docker-group membership grants root-level privileges. Sign out and back in, then run: docker info'
fi
if [ "$RESULT_STATUS" = success ]; then
  say 'Hatch is running at http://localhost:3000'
else
  say 'Hatch is running; one or more setup actions remain.'
fi
emit_final_result
exit 0
