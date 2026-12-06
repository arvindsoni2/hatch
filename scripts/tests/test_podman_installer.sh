#!/usr/bin/env bash
# Release 0.30.0 F5: rootless Podman support in the Linux installer modules.
# shellcheck disable=SC2034,SC1091 # The suite sources modules that export shared state.
set -euo pipefail
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
PASS_COUNT=0
FAIL_COUNT=0

fail() {
  printf 'not ok - %s\n' "$1" >&2
  exit 1
}
assert_eq() {
  local expected=$1 actual=$2 message=$3
  [ "$expected" = "$actual" ] || fail "$message (expected '$expected', got '$actual')"
}
run_test() {
  local name=$1
  shift
  if ( "$@" ); then
    PASS_COUNT=$((PASS_COUNT + 1))
    printf 'ok - %s\n' "$name"
  else
    FAIL_COUNT=$((FAIL_COUNT + 1))
    printf 'not ok - %s\n' "$name"
  fi
}
load_modules() {
  source "$ROOT/scripts/installer/common.sh"
  source "$ROOT/scripts/installer/platform.sh"
  source "$ROOT/scripts/installer/preflight.sh"
  source "$ROOT/scripts/installer/docker.sh"
  source "$ROOT/scripts/installer/state.sh"
}

# Shapes captured on rootless Podman 6.2.1 behind the Docker socket (4 December 2026), trimmed.
PODMAN_COMPONENTS='[{"Name":"Podman Engine","Version":"6.2.1"},{"Name":"Conmon","Version":"conmon version 2.2.1"},{"Name":"Engine","Version":"6.2.1"}]'
DOCKER_COMPONENTS='[{"Name":"Engine","Version":"29.1.0"},{"Name":"containerd","Version":"2.2.0"},{"Name":"runc","Version":"1.3.3"}]'
ROOTLESS_OPTIONS='["name=seccomp,profile=default","name=rootless","name=selinux"]'
ROOTFUL_OPTIONS='["name=seccomp,profile=default","name=selinux"]'

joined_compose_files() {
  local IFS=' '
  printf '%s' "${COMPOSE_FILES[*]}"
}

test_container_engine_classification() {
  load_modules
  assert_eq podman-rootless "$(classify_container_engine "$PODMAN_COMPONENTS" "$ROOTLESS_OPTIONS")" "rootless Podman"
  assert_eq podman "$(classify_container_engine "$PODMAN_COMPONENTS" "$ROOTFUL_OPTIONS")" "rootful Podman"
  assert_eq docker "$(classify_container_engine "$DOCKER_COMPONENTS" "$ROOTFUL_OPTIONS")" "Docker Engine"
  assert_eq docker "$(classify_container_engine '' '')" "unknown output falls back to Docker"
}

test_detect_container_engine_uses_docker_exec() {
  load_modules
  # shellcheck disable=SC2329 # detect_container_engine invokes this test double.
  docker_exec() {
    case "$*" in
      "version --format {{json .Server.Components}}") printf '%s\n' "$PODMAN_COMPONENTS" ;;
      "info --format {{json .SecurityOptions}}") printf '%s\n' "$ROOTLESS_OPTIONS" ;;
      *) printf 'unexpected docker_exec %s\n' "$*" >&2; return 1 ;;
    esac
  }
  assert_eq podman-rootless "$(detect_container_engine)" "detection reads version and info through docker_exec"
}

test_podman_engine_adds_podman_compose_file() {
  load_modules
  installer_compose_files core podman-rootless
  assert_eq "-f docker-compose.easy.yml -f docker-compose.podman.yml" "$(joined_compose_files)" "core on rootless Podman"
  installer_compose_files browser podman-rootless
  assert_eq "-f docker-compose.easy.yml -f docker-compose.browser.yml -f docker-compose.podman.yml" \
    "$(joined_compose_files)" "browser on rootless Podman"
}

test_docker_engine_compose_files_unchanged() {
  load_modules
  local engine
  for engine in docker podman; do
    installer_compose_files core "$engine"
    assert_eq "-f docker-compose.easy.yml" "$(joined_compose_files)" "core on $engine"
    installer_compose_files browser "$engine"
    assert_eq "-f docker-compose.easy.yml -f docker-compose.browser.yml" "$(joined_compose_files)" "browser on $engine"
    installer_compose_files local-embeddings "$engine"
    assert_eq "-f docker-compose.easy.yml -f docker-compose.local-embeddings.yml" "$(joined_compose_files)" \
      "local-embeddings on $engine"
    installer_compose_files full "$engine"
    assert_eq "-f docker-compose.easy.yml -f docker-compose.full.yml" "$(joined_compose_files)" "full on $engine"
  done
}

# shellcheck disable=SC2016 # Matches literal install.sh source text.
test_install_sh_uses_module_compose_files_and_records_engine() {
  local text
  text=$(<"$ROOT/install.sh")
  [[ "$text" == *'installer_compose_files "$BACKEND_PROFILE" "$CONTAINER_ENGINE"'* ]] \
    || fail "install.sh must build COMPOSE_FILES through installer_compose_files"
  [[ "$text" == *'CONTAINER_ENGINE=$(detect_container_engine)'* ]] \
    || fail "install.sh must detect the container engine"
  [[ "$text" == *'"container_engine"'* ]] \
    || fail "install.sh must record container_engine in install.json"
}

run_test "container engine classification" test_container_engine_classification
run_test "engine detection uses docker_exec" test_detect_container_engine_uses_docker_exec
run_test "podman engine adds podman compose file" test_podman_engine_adds_podman_compose_file
run_test "docker engine compose files unchanged" test_docker_engine_compose_files_unchanged
run_test "install.sh uses module compose files and records engine" test_install_sh_uses_module_compose_files_and_records_engine
printf '%d passed, %d failed\n' "$PASS_COUNT" "$FAIL_COUNT"
[ "$FAIL_COUNT" -eq 0 ]
