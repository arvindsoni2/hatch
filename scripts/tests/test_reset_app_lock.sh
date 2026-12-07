#!/usr/bin/env bash
# Exercise reset-app-lock.sh without touching a real container or app-lock data.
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

assert_not_contains() {
  local haystack=$1 needle=$2 message=$3
  [[ "$haystack" != *"$needle"* ]] || fail "$message (found '$needle')"
}

make_stubs() {
  local bin=$1
  mkdir -p "$bin"
  cat >"$bin/docker" <<'SH'
#!/usr/bin/env bash
printf 'docker %s\n' "$*" >>"$HATCH_TEST_LOG"
if [ "$1" = "ps" ]; then
  if [ -n "${HATCH_TEST_CONTAINERS:-}" ]; then
    printf '%s\n' "$HATCH_TEST_CONTAINERS"
  elif [ "${HATCH_TEST_BACKEND_RUNNING:-0}" = "1" ]; then
    printf 'hatch-backend\n'
  fi
  exit 0
fi
exit 0
SH
  cat >"$bin/python3" <<'SH'
#!/usr/bin/env bash
printf 'python3 %s\n' "$*" >>"$HATCH_TEST_LOG"
exit 0
SH
  chmod +x "$bin/docker" "$bin/python3"
}

test_docker_path_honours_yes_without_prompt() {
  local log=$TMP/docker-yes.log status
  make_stubs "$TMP/bin"
  set +e
  PATH="$TMP/bin:/usr/bin:/bin" HATCH_TEST_BACKEND_RUNNING=1 HATCH_TEST_LOG="$log" \
    bash "$ROOT/scripts/reset-app-lock.sh" --yes >/dev/null 2>&1
  status=$?
  set -e
  assert_eq 0 "$status" "--yes should succeed on the docker path"
  assert_contains "$(<"$log")" "docker exec hatch-backend" "docker exec should run"
  assert_not_contains "$(<"$log")" "python3" "docker path should not fall back to host Python"
}

test_docker_path_prompts_without_yes() {
  local log=$TMP/docker-no.log status
  make_stubs "$TMP/bin"
  : >"$log"
  set +e
  printf 'wrong\n' | PATH="$TMP/bin:/usr/bin:/bin" HATCH_TEST_BACKEND_RUNNING=1 HATCH_TEST_LOG="$log" \
    bash "$ROOT/scripts/reset-app-lock.sh" >/dev/null 2>&1
  status=$?
  set -e
  assert_eq 1 "$status" "wrong confirmation should cancel"
  assert_not_contains "$(<"$log")" "docker exec" "cancelled reset must not call docker exec"
}

test_host_path_forwards_yes() {
  local log=$TMP/host-yes.log status
  make_stubs "$TMP/bin"
  set +e
  PATH="$TMP/bin:/usr/bin:/bin" HATCH_TEST_BACKEND_RUNNING=0 HATCH_TEST_LOG="$log" \
    bash "$ROOT/scripts/reset-app-lock.sh" --yes >/dev/null 2>&1
  status=$?
  set -e
  assert_eq 0 "$status" "--yes should succeed on the host path"
  assert_contains "$(<"$log")" "python3" "host path should run Python"
  assert_contains "$(<"$log")" "--yes" "--yes should be forwarded"
}

test_host_path_without_yes_does_not_invent_it() {
  local log=$TMP/host-no.log status
  make_stubs "$TMP/bin"
  set +e
  PATH="$TMP/bin:/usr/bin:/bin" HATCH_TEST_BACKEND_RUNNING=0 HATCH_TEST_LOG="$log" \
    bash "$ROOT/scripts/reset-app-lock.sh" >/dev/null 2>&1
  status=$?
  set -e
  assert_eq 0 "$status" "host path should run"
  assert_not_contains "$(<"$log")" "--yes" "host path must not add --yes when absent"
}

test_database_argument_stays_on_host_path_with_yes() {
  local log=$TMP/database.log status
  make_stubs "$TMP/bin"
  set +e
  PATH="$TMP/bin:/usr/bin:/bin" HATCH_TEST_BACKEND_RUNNING=1 HATCH_TEST_LOG="$log" \
    bash "$ROOT/scripts/reset-app-lock.sh" --yes --database /tmp/synthetic.db >/dev/null 2>&1
  status=$?
  set -e
  assert_eq 0 "$status" "--database should use the host path"
  assert_contains "$(<"$log")" "python3" "host path should run Python"
  assert_contains "$(<"$log")" "--yes" "--yes should be forwarded with --database"
  assert_contains "$(<"$log")" "--database /tmp/synthetic.db" "database argument should be forwarded"
}

test_reset_targets_easy_install_container_name() {
  local log=$TMP/easy-container.log status
  make_stubs "$TMP/bin"
  set +e
  PATH="$TMP/bin:/usr/bin:/bin" HATCH_TEST_CONTAINERS="hatch-backend-1" HATCH_TEST_LOG="$log" \
    bash "$ROOT/scripts/reset-app-lock.sh" --yes >/dev/null 2>&1
  status=$?
  set -e
  assert_eq 0 "$status" "easy-install container reset should succeed"
  assert_contains "$(<"$log")" "docker exec hatch-backend-1 python" "reset should target hatch-backend-1"
  assert_not_contains "$(<"$log")" "python3" "easy-install reset must not use host Python"
}

test_reset_targets_dev_container_name() {
  local log=$TMP/dev-container.log status
  make_stubs "$TMP/bin"
  set +e
  PATH="$TMP/bin:/usr/bin:/bin" HATCH_TEST_CONTAINERS="hatch-backend" HATCH_TEST_LOG="$log" \
    bash "$ROOT/scripts/reset-app-lock.sh" --yes >/dev/null 2>&1
  status=$?
  set -e
  assert_eq 0 "$status" "dev container reset should succeed"
  assert_contains "$(<"$log")" "docker exec hatch-backend python" "reset should target hatch-backend"
  assert_not_contains "$(<"$log")" "python3" "dev container reset must not use host Python"
}

test_reset_uses_host_path_when_no_container() {
  local log=$TMP/no-container.log status
  make_stubs "$TMP/bin"
  set +e
  PATH="$TMP/bin:/usr/bin:/bin" HATCH_TEST_CONTAINERS="" HATCH_TEST_LOG="$log" \
    bash "$ROOT/scripts/reset-app-lock.sh" --yes >/dev/null 2>&1
  status=$?
  set -e
  assert_eq 0 "$status" "host path should run when no container is present"
  assert_contains "$(<"$log")" "python3" "host path should run Python"
  assert_not_contains "$(<"$log")" "docker exec" "host path must not run docker exec"
}

test_reset_refuses_ambiguous_containers() {
  local log=$TMP/ambiguous.log status output
  make_stubs "$TMP/bin"
  set +e
  output=$(PATH="$TMP/bin:/usr/bin:/bin" HATCH_TEST_CONTAINERS=$'hatch-backend\nhatch-backend-1' HATCH_TEST_LOG="$log" \
    bash "$ROOT/scripts/reset-app-lock.sh" --yes 2>&1)
  status=$?
  set -e
  [ "$status" -ne 0 ] || fail "ambiguous containers should exit non-zero"
  assert_contains "$output" "Multiple Hatch backend containers" "ambiguous containers should be reported"
  assert_not_contains "$(<"$log")" "docker exec" "ambiguous containers must not run docker exec"
  assert_not_contains "$(<"$log")" "python3" "ambiguous containers must not use host Python"
}

test_reset_ignores_similar_container_names() {
  local log=$TMP/similar.log status
  make_stubs "$TMP/bin"
  set +e
  PATH="$TMP/bin:/usr/bin:/bin" HATCH_TEST_CONTAINERS=$'hatch-frontend-1\nold-hatch-backend-1' HATCH_TEST_LOG="$log" \
    bash "$ROOT/scripts/reset-app-lock.sh" --yes >/dev/null 2>&1
  status=$?
  set -e
  assert_eq 0 "$status" "similar names should not match a backend container"
  assert_contains "$(<"$log")" "python3" "similar names should use host path"
  assert_not_contains "$(<"$log")" "docker exec" "similar names must not run docker exec"
}

run_test() {
  local name=$1
  shift
  "$@"
  PASS_COUNT=$((PASS_COUNT + 1))
  printf 'ok %d - %s\n' "$PASS_COUNT" "$name"
}

run_test "reset targets easy-install container name" test_reset_targets_easy_install_container_name
run_test "reset targets dev container name" test_reset_targets_dev_container_name
run_test "reset uses host path when no container" test_reset_uses_host_path_when_no_container
run_test "reset refuses ambiguous containers" test_reset_refuses_ambiguous_containers
run_test "reset ignores similar container names" test_reset_ignores_similar_container_names
run_test "docker path honours --yes" test_docker_path_honours_yes_without_prompt
run_test "docker path prompts without --yes" test_docker_path_prompts_without_yes
run_test "host path forwards --yes" test_host_path_forwards_yes
run_test "host path keeps --yes absent" test_host_path_without_yes_does_not_invent_it
run_test "database argument forwards --yes" test_database_argument_stays_on_host_path_with_yes
printf '1..%d\n' "$PASS_COUNT"
