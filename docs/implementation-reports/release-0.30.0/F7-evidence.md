# F7 evidence — show why the installer stopped

Task: owner-approved on 7 December 2026 as an addition to the 0.30.0 spec, lane B (scripts and installers). The spec file is unchanged; this report cites that approval.
Branch: `release-030/f7-installer-failure-message`.
Base: `f469e3a09635366c5a376c35d5e0f25bd36b0ce8` (`origin/main`).

OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; no model switch. The launch spec was not staged.

## Files changed

- `scripts/installer/common.sh` — human-mode failure output in `emit_final_result`; line-buffered `redact_installer_log` using `sed -u` when supported, otherwise `sed -l`.
- `install.sh` — module checksum block regenerated for `common.sh`.
- `scripts/tests/test_linux_installer.sh` — four new tests.
- `docs/implementation-reports/release-0.30.0/F7-evidence.md` — this report.

No exit code, error code or message text changed.

## RED run before the fix

```text
$ bash scripts/tests/test_linux_installer.sh
...
ok 23 - installer logs redact secrets
not ok - human failure prints its reason (missing '[hatch] ERROR: Synthetic human failure.')
```

The suite stops at the first failing assertion. The JSON test already passed on the old code; the human-output and buffering tests were the new behavior.

## Fix

`emit_final_result` now does:

- JSON mode: `emit_result_json` only, unchanged.
- Human mode with `RESULT_STATUS=failure`: writes
  `[hatch] ERROR: <ERROR_MESSAGE>` to stderr, plus
  `[hatch] Log: <LOG_PATH>` when `LOG_PATH` is set.
- Human mode success: no extra output.

`installer_exit_trap` already calls the same function for the unexpected-failure path, so it gets the same line.

`redact_installer_log` decides once at module load:

```text
sed -u   if the local sed accepts it (GNU sed)
sed -l   otherwise (BSD/macOS)
```

The redaction expressions and all callers are unchanged.

## GREEN runs

```text
$ bash scripts/tests/test_linux_installer.sh
ok 24 - human failure prints its reason
ok 25 - JSON failure prints only JSON
ok 26 - human check-only resume failure prints its reason
ok 27 - installer log redaction is line buffered
...
1..29
exit 0

$ bash scripts/tests/test_podman_installer.sh
5 passed, 0 failed

$ python -m pytest -q scripts/tests
139 passed in 2.04s

$ PATH="/home/asoni/.venvs/hatch-p312/bin:$PATH" make audit-scripts
exit 0
```

`make audit-scripts` also passed the Podman git-path tests, reset-app-lock tests, 132 script tests and the installer contract.

```text
$ shellcheck -S warning install.sh scripts/installer/*.sh scripts/tests/*.sh
exit 0
```

## Manual human-mode failure

```text
$ HOME=<temp> HATCH_HOME=<temp>/.hatch EUID_OVERRIDE=1000 bash install.sh --check-only --resume
status=2
stdout_bytes=0
--- stderr
[hatch] --check-only and --resume are mutually exclusive.
[hatch] ERROR: Invalid installer argument combination.
home_created=no
```

No files were written. `--json` behavior is covered by the updated JSON test: valid JSON on stdout, no human error line on stderr.

## Repository checks

```text
$ python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
exit 0
```

## Repair cycle 1

Review findings after the first green run:

- Medium: prompts still printed before the messages that belong to them. `prompt_line` wrote the question straight to `/dev/tty`, while earlier `say`/`printf` output went through `redact_installer_log | tee`, which lags by a few milliseconds even with `sed` line buffering.
- Low: no test asserted that human-mode success prints nothing.

### Fix

In `install.sh`, `prompt_line` now checks whether fd 3 is a terminal. That is true only after `exec 3>&2; exec 2> >(redact_installer_log | tee -a "$LOG_PATH" >&3)`, which is when the log pipeline is active. In that case the prompt is written to stderr, ending in a newline, so it travels the same ordered pipeline and reaches the log:

```bash
if [ -t 3 ]; then
  printf '%s\n' "$prompt" >&2
else
  printf '%s' "$prompt" >/dev/tty
fi
```

Before the pipeline the fallback still writes to `/dev/tty`. The answer is still read from `/dev/tty`. The `NON_INTERACTIVE` and `/dev/tty` checks are unchanged. A prompt contains no secrets, so including it in the log is acceptable. No installer module changed, so `MODULE_CHECKSUMS` is unchanged.

### RED run before the fix

New pty test sources the modules, extracts the real `prompt_line`/`prompt_yes` from `install.sh`, installs the same stderr pipeline, writes three synthetic lines, then calls `prompt_yes 'Synthetic question?'`. It sends `n` when `[y/N]` appears and checks the line order.

```text
$ bash scripts/tests/test_linux_installer.sh
...
ok 28 - installer log redaction is line buffered
  File "<stdin>", line 46, in <module>
AssertionError: 'synthetic line one' printed after the prompt:
Synthetic question? [y/N] n
synthetic line one
synthetic line two
synthetic line three

not ok - prompt printed before earlier stderr messages
exit 1
```

The "human success prints nothing" test was added at the same time and already passed.

### GREEN runs after the fix

Same pty harness, fixed code:

```text
synthetic line one
synthetic line two
synthetic line three
Synthetic question? [y/N]
n
```

```text
$ bash scripts/tests/test_linux_installer.sh
...
ok 25 - human success prints nothing
...
ok 29 - prompt prints after earlier messages
...
1..31
exit 0

$ bash scripts/tests/test_podman_installer.sh
5 passed, 0 failed
exit 0

$ python -m pytest -q scripts/tests
139 passed in 3.48s
exit 0

$ PATH="/home/asoni/.venvs/hatch-p312/bin:$PATH" make audit-scripts
exit 0

$ shellcheck -S warning install.sh scripts/installer/*.sh scripts/tests/*.sh
exit 0

$ python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
exit 0
```

Cycle 1 files: `install.sh`, `scripts/tests/test_linux_installer.sh`, this report.
