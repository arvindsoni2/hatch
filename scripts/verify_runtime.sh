#!/usr/bin/env bash
# Smoke-test the pinned llama.cpp image before committing the tag.
# Usage: ./scripts/verify_runtime.sh [IMAGE_TAG]
# Example: ./scripts/verify_runtime.sh ghcr.io/ggml-org/llama.cpp:server-b5068
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=installer/common.sh
source "$SCRIPT_DIR/installer/common.sh"
# shellcheck source=installer/docker.sh
source "$SCRIPT_DIR/installer/docker.sh"
require_container_runtime

COMPOSE_FILE="${HATCH_VERIFY_COMPOSE_FILE:-$SCRIPT_DIR/../docker-compose.yml}"
COMPOSE_IMAGE=$(awk '/^[[:space:]]*image:[[:space:]]*ghcr.io\/ggml-org\/llama.cpp:/ {sub(/^[[:space:]]*image:[[:space:]]*/, ""); print; exit}' "$COMPOSE_FILE")
IMAGE="${1:-$COMPOSE_IMAGE}"
[ -n "$IMAGE" ] || {
  echo "[verify_runtime] Could not read the llama.cpp image pin from $COMPOSE_FILE" >&2
  exit 2
}
HATCH_HOME="${HATCH_HOME:-$HOME/.hatch}"
CONFIG_DIR="$HATCH_HOME/config"
MODELS_DIR="$HATCH_HOME/models"
MODEL_PATH="$(python3 - "$CONFIG_DIR/ai_setup_intent.json" "$CONFIG_DIR/model_verification.json" "$MODELS_DIR" <<'PY'
import hashlib
import json
import pathlib
import sys

intent_path, manifest_path, models_dir = map(pathlib.Path, sys.argv[1:])
try:
    intent = json.loads(intent_path.read_text())
    manifest = json.loads(manifest_path.read_text())
    model_id = intent.get("local_triage_model") or intent.get("local_primary_model")
    evidence = manifest[model_id]
    path = pathlib.Path(evidence["path"]).resolve()
    root = models_dir.resolve()
    path.relative_to(root)
    if not path.is_file() or path.stat().st_size != evidence["size_bytes"]:
        raise ValueError("model file does not match verification evidence")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != evidence["sha256"]:
        raise ValueError("model checksum does not match verification evidence")
except (FileNotFoundError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
    print(f"[verify_runtime] No verified selected model: {exc}", file=sys.stderr)
    raise SystemExit(2)
print(path)
PY
)"
TRIAGE_MODEL="$(basename "$MODEL_PATH")"

port_in_use() {
  local port=$1
  if command -v ss >/dev/null 2>&1; then
    ss -ltn 2>/dev/null | awk '{print $4}' | grep -Eq "[:.]$port$"
  elif command -v lsof >/dev/null 2>&1; then
    lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1
  else
    python3 - "$port" <<'PY'
import socket, sys
sock = socket.socket()
try:
    sock.bind(("127.0.0.1", int(sys.argv[1])))
except OSError:
    raise SystemExit(0)
finally:
    sock.close()
raise SystemExit(1)
PY
  fi
}

if port_in_use 8099; then
  echo "[verify_runtime] FAIL: port 8099 is already in use. Stop the conflicting service and retry." >&2
  exit 1
fi

echo "[verify_runtime] Pulling image: $IMAGE"
docker pull "$IMAGE"

# Print the build number so the caller can pin it
echo "[verify_runtime] Image version:"
docker run --rm "$IMAGE" --version 2>&1 | head -3

echo "[verify_runtime] Starting smoke-test container on :8099 …"
CONTAINER=$(docker run -d --rm \
  -v "$(realpath "$MODELS_DIR"):/models:ro" \
  -p 127.0.0.1:8099:8099 \
  "$IMAGE" \
  --model "/models/$TRIAGE_MODEL" \
  --ctx-size 512 \
  --parallel 1 \
  --host 0.0.0.0 \
  --port 8099)

cleanup() { docker stop "$CONTAINER" 2>/dev/null || true; }
trap cleanup EXIT

echo "[verify_runtime] Waiting for server to start …"
for _ in $(seq 1 30); do
  if curl -sf http://127.0.0.1:8099/health &>/dev/null; then
    break
  fi
  sleep 2
done

if ! curl -sf http://127.0.0.1:8099/health &>/dev/null; then
  echo "[verify_runtime] FAIL: server did not start within 60s"
  exit 1
fi

echo "[verify_runtime] Server healthy. Sending test prompt …"
RESPONSE=$(curl -sf http://127.0.0.1:8099/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"test","messages":[{"role":"user","content":"Reply with the word OK only."}],"max_tokens":8}')

if echo "$RESPONSE" | grep -qi "content"; then
  echo "[verify_runtime] PASS: model responded."
  echo "Pin this image tag in docker-compose.yml:"
  docker inspect --format='{{index .RepoTags 0}}' "$IMAGE" 2>/dev/null || echo "$IMAGE"
else
  echo "[verify_runtime] FAIL: unexpected response: $RESPONSE"
  exit 1
fi
