# F3 evidence — reset-app-lock finds the easy-install backend container

Task: 0.30.0 F3, spec §4 F3. Base: `7dcaa0b2d23b67d14fc3225a6fd11aed15d33ae2` (`origin/main` after F2). Branch: `release-030/f3-reset-app-lock-container`.

OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; no model switch.

## Files changed

- `scripts/reset-app-lock.sh` — discovers the running backend by `^hatch-backend(-[0-9]+)?$`, refuses ambiguity, and passes the matched name to `docker exec`.
- `scripts/tests/test_reset_app_lock.sh` — fake `docker` now prints a configurable container list and four named tests cover both install names, the host path and ambiguity.
- `docs/implementation-reports/release-0.30.0/F3-evidence.md` — this report.

## RED run before the fix

```text
$ bash scripts/tests/test_reset_app_lock.sh
not ok - reset should target hatch-backend-1 (missing 'docker exec hatch-backend-1 python')
exit 1
```

The test harness stops at the first failing assertion. The old script matched only the exact name `hatch-backend`, so it took the host path for `hatch-backend-1`.

## GREEN run after the fix

```text
$ bash scripts/tests/test_reset_app_lock.sh
ok 1 - reset targets easy-install container name
ok 2 - reset targets dev container name
ok 3 - reset uses host path when no container
ok 4 - reset refuses ambiguous containers
ok 5 - docker path honours --yes
ok 6 - docker path prompts without --yes
ok 7 - host path forwards --yes
ok 8 - host path keeps --yes absent
ok 9 - database argument forwards --yes
1..9
exit 0
```

The script takes exactly one matching container name, uses `docker exec <name>`, exits non-zero with a clear message for multiple matches, and keeps the existing host path when none is running. The confirmation prompt, SQL and passthrough behaviour are unchanged.

## Checks

```text
$ bash -n scripts/reset-app-lock.sh
exit 0

$ shellcheck scripts/reset-app-lock.sh
exit 0

$ python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
exit 0
```

The script was never run against a real Hatch install or the live containers.
