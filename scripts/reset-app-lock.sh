#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ASSUME_YES=false
PASSTHROUGH=()

for arg in "$@"; do
  case "$arg" in
    --yes) ASSUME_YES=true ;;
    *) PASSTHROUGH+=("$arg") ;;
  esac
done

if ((${#PASSTHROUGH[@]} > 0)); then
  if [ "$ASSUME_YES" = true ]; then
    exec python3 "$SCRIPT_DIR/reset_app_lock.py" --yes "${PASSTHROUGH[@]}"
  fi
  exec python3 "$SCRIPT_DIR/reset_app_lock.py" "${PASSTHROUGH[@]}"
fi

backend_containers() {
  command -v docker &>/dev/null || return 0
  docker ps --format "{{.Names}}" 2>/dev/null | grep -E '^hatch-backend(-[0-9]+)?$' || true
}

BACKEND_CONTAINERS=$(backend_containers)
BACKEND_COUNT=$(printf '%s\n' "$BACKEND_CONTAINERS" | sed '/^$/d' | wc -l)

if [ "$BACKEND_COUNT" -gt 1 ]; then
  echo "Multiple Hatch backend containers are running:" >&2
  printf '%s\n' "$BACKEND_CONTAINERS" >&2
  echo "Refusing to reset the app lock because the target is ambiguous." >&2
  exit 1
fi

if [ "$BACKEND_COUNT" -eq 1 ]; then
  BACKEND_CONTAINER=$BACKEND_CONTAINERS
  echo "This clears the app-lock password and active sessions. User data is preserved."
  if [ "$ASSUME_YES" = false ]; then
    read -r -p "Type RESET_APP_LOCK to continue: " CONFIRM
    if [[ "$CONFIRM" != "RESET_APP_LOCK" ]]; then
      echo "Reset cancelled."
      exit 1
    fi
  fi

  docker exec "$BACKEND_CONTAINER" python -c '
import sqlite3
db = sqlite3.connect("/app/data/jobpilot.db")
tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='\''table'\''")}
required = {"app_lock_config", "app_lock_sessions"}
if not required <= tables:
    raise SystemExit("Database does not contain the app-lock tables. Start Hatch once so migrations can complete.")
with db:
    db.execute("DELETE FROM app_lock_sessions")
    db.execute(
        "UPDATE app_lock_config SET password_hash=NULL, failed_attempt_count=0, "
        "last_failed_attempt_at=NULL, last_unlocked_at=NULL, "
        "last_password_changed_at=NULL"
    )
db.close()
'
  echo "App lock reset. Restart Hatch and open /unlock to set a new app password."
else
  if [ "$ASSUME_YES" = true ]; then
    exec python3 "$SCRIPT_DIR/reset_app_lock.py" --yes
  fi
  exec python3 "$SCRIPT_DIR/reset_app_lock.py"
fi
