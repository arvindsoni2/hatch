#!/bin/bash
# Exercise the shared container-runtime preflight with PATH stubs.
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

PASS_COUNT=0
fail() {
  printf 'not ok - %s\n' "$1" >&2
  exit 1
}

assert_eq() {
  local expected=$1 actual=$2 message=$3
  [ "$expected" = "$actual" ] || fail "$message (expected '$expected', got '$actual')"
}

assert_contains() {
  local haystack=$1 needle=$2 message=$3
  [[ "$haystack" == *"$needle"* ]] || fail "$message (missing '$needle')"
}

make_docker_stub() {
  local bin=$1
  mkdir -p "$bin"
  cat >"$bin/docker" <<'SH'
#!/bin/bash
case "$1" in
  info) exit "${HATCH_TEST_DOCKER_INFO_RC:-0}" ;;
  compose) exit "${HATCH_TEST_COMPOSE_RC:-0}" ;;
  *) exit 0 ;;
esac
SH
  chmod +x "$bin/docker"
}

load_check() {
  # shellcheck source=../installer/common.sh
  source "$ROOT/scripts/installer/common.sh"
  # shellcheck source=../installer/docker.sh
  source "$ROOT/scripts/installer/docker.sh"
}

run_check() {
  local path=$1 status
  set +e
  PATH="$path" require_container_runtime >"$TMP/stdout" 2>"$TMP/stderr"
  status=$?
  set -e
  printf '%s' "$status"
}

test_missing_docker_fails_clearly() {
  local bin=$TMP/missing status
  mkdir -p "$bin"
  load_check
  status=$(run_check "$bin")
  assert_eq "$EXIT_PREREQUISITE" "$status" "missing docker exit code"
  assert_contains "$(<"$TMP/stderr")" "docker" "missing docker message"
  assert_contains "$(<"$TMP/stderr")" "podman-docker" "missing shim guidance"
}

test_podman_docker_shim_is_accepted() {
  local bin=$TMP/shim status
  make_docker_stub "$bin"
  printf '#!/bin/bash\nexit 0\n' >"$bin/podman"
  chmod +x "$bin/podman"
  load_check
  status=$(run_check "$bin")
  assert_eq 0 "$status" "podman-docker shim should pass"
}

test_missing_compose_fails_clearly() {
  local bin=$TMP/no-compose status
  make_docker_stub "$bin"
  load_check
  status=$(HATCH_TEST_COMPOSE_RC=1 run_check "$bin")
  assert_eq "$EXIT_COMPOSE" "$status" "missing compose exit code"
  assert_contains "$(<"$TMP/stderr")" "Compose" "missing compose message"
}

test_stopped_daemon_fails_clearly() {
  local bin=$TMP/no-daemon status
  make_docker_stub "$bin"
  load_check
  status=$(HATCH_TEST_DOCKER_INFO_RC=1 run_check "$bin")
  assert_eq "$EXIT_DOCKER_DAEMON" "$status" "stopped daemon exit code"
  assert_contains "$(<"$TMP/stderr")" "daemon" "stopped daemon message"
}

test_scripts_use_the_shared_check() {
  for script in verify_runtime.sh reset-user-data.sh report_docker_sizes.sh; do
    if ! grep -q "require_container_runtime" "$ROOT/scripts/$script"; then
      fail "$script must call require_container_runtime"
    fi
  done
}

run_test() {
  local name=$1
  shift
  "$@"
  PASS_COUNT=$((PASS_COUNT + 1))
  printf 'ok %d - %s\n' "$PASS_COUNT" "$name"
}

run_test "missing docker" test_missing_docker_fails_clearly
run_test "podman docker shim" test_podman_docker_shim_is_accepted
run_test "missing compose" test_missing_compose_fails_clearly
run_test "stopped daemon" test_stopped_daemon_fails_clearly
run_test "scripts reuse the shared check" test_scripts_use_the_shared_check
printf '1..%d\n' "$PASS_COUNT"
