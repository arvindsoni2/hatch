#!/usr/bin/env bash
# Exercise verify_runtime.sh with a stub docker/curl/ss; no image or container is used.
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

make_fixture() {
  local home=$1
  mkdir -p "$home/config" "$home/models"
  local model="$home/models/synthetic.gguf"
  printf 'synthetic model\n' >"$model"
  python3 - "$home" "$model" <<'PY'
import hashlib, json, pathlib, sys
home = pathlib.Path(sys.argv[1])
model = pathlib.Path(sys.argv[2])
digest = hashlib.sha256(model.read_bytes()).hexdigest()
(home / "config" / "ai_setup_intent.json").write_text(
    json.dumps({"local_primary_model": "synthetic-model"})
)
(home / "config" / "model_verification.json").write_text(
    json.dumps({"synthetic-model": {"path": str(model), "size_bytes": model.stat().st_size, "sha256": digest}})
)
PY
}

make_stubs() {
  local bin=$1
  mkdir -p "$bin"
  cat >"$bin/docker" <<'SH'
#!/usr/bin/env bash
printf 'docker %s\n' "$*" >>"$HATCH_TEST_LOG"
case "$1" in
  pull) exit 0 ;;
  run)
    if [[ "$*" == *"--version"* ]]; then
      printf 'server version\n'
    else
      printf 'container-id\n'
    fi
    ;;
  inspect) printf 'synthetic-image\n' ;;
  stop) exit 0 ;;
  *) exit 0 ;;
esac
SH
  cat >"$bin/curl" <<'SH'
#!/usr/bin/env bash
if [[ "$*" == *"/health"* ]]; then
  exit 0
fi
printf '{"choices":[{"message":{"content":"OK"}}]}\n'
SH
  cat >"$bin/ss" <<'SH'
#!/usr/bin/env bash
if [ "${HATCH_TEST_PORT_TAKEN:-0}" = "1" ]; then
  printf 'LISTEN 0 128 127.0.0.1:8099 0.0.0.0:*\n'
fi
exit 0
SH
  chmod +x "$bin/docker" "$bin/curl" "$bin/ss"
}

run_verify() {
  local home=$1 log=$2
  shift 2
  set +e
  PATH="$TMP/bin:/usr/bin:/bin" HATCH_HOME="$home" HATCH_TEST_LOG="$log" \
    bash "$ROOT/scripts/verify_runtime.sh" >"$TMP/stdout" 2>"$TMP/stderr"
  local status=$?
  set -e
  printf '%s' "$status"
}

test_default_image_comes_from_compose_pin() {
  local home=$TMP/home log=$TMP/default.log status pin
  make_fixture "$home"
  make_stubs "$TMP/bin"
  pin=$(awk '/^[[:space:]]*image:[[:space:]]*ghcr.io\/ggml-org\/llama.cpp:/ {sub(/^[[:space:]]*image:[[:space:]]*/, ""); print; exit}' "$ROOT/docker-compose.yml")
  status=$(run_verify "$home" "$log")
  assert_eq 0 "$status" "default verify run"
  assert_contains "$(<"$log")" "pull $pin" "default image should be the compose pin"
}

test_occupied_port_fails_before_starting() {
  local home=$TMP/home2 log=$TMP/port.log status
  make_fixture "$home"
  make_stubs "$TMP/bin"
  status=$(HATCH_TEST_PORT_TAKEN=1 run_verify "$home" "$log")
  assert_eq 1 "$status" "occupied port exit"
  assert_contains "$(<"$TMP/stderr")" "8099" "port number in error"
  assert_not_contains "$(<"$log")" "run -d" "must not start a container on an occupied port"
}

run_test() {
  local name=$1
  shift
  "$@"
  PASS_COUNT=$((PASS_COUNT + 1))
  printf 'ok %d - %s\n' "$PASS_COUNT" "$name"
}

run_test "default image is the compose pin" test_default_image_comes_from_compose_pin
run_test "occupied 8099 stops before start" test_occupied_port_fails_before_starting
printf '1..%d\n' "$PASS_COUNT"
