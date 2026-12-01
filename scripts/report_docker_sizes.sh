#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=installer/common.sh
source "$SCRIPT_DIR/installer/common.sh"
# shellcheck source=installer/docker.sh
source "$SCRIPT_DIR/installer/docker.sh"
require_container_runtime

BACKEND_IMAGE="${BACKEND_IMAGE:-hatch-backend:latest}"
FRONTEND_IMAGE="${FRONTEND_IMAGE:-hatch-frontend:latest}"

echo "== Hatch image sizes =="
docker images --format 'table {{.Repository}}\t{{.Tag}}\t{{.ID}}\t{{.Size}}' \
  | awk 'NR == 1 || $1 ~ /^hatch-/'

echo
echo "== Running container writable sizes =="
docker ps --size --filter "name=hatch-" \
  --format 'table {{.Names}}\t{{.Image}}\t{{.Size}}\t{{.Status}}'

echo
echo "== Backend image layer history: ${BACKEND_IMAGE} =="
docker history --human "${BACKEND_IMAGE}" || true

echo
echo "== Frontend image layer history: ${FRONTEND_IMAGE} =="
docker history --human "${FRONTEND_IMAGE}" || true
