# F6 evidence — Windows tag install

Task: 0.30.0 F6, spec §4 F6. Branch: `release-030/f6-windows-tag-install`.
Base: `9db84d5d117f3f41c7bcee2f3c5154b51ac8a579` (`origin/main`).

OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; no model switch. The launch spec was not staged.

## Files changed

- `install.ps1` — reads and validates `HATCH_REF`, clones/checks out a tag, keeps the `main` paths, and records the actual ref in installer state.
- `install-hatch.cmd` — reads and validates `HATCH_REF` before downloading, uses it for the `install.ps1` URL, and passes it through.
- `scripts/tests/test_windows_installer.ps1` — three named `HATCH_REF` tests and a bootstrapper assertion.
- `docs/getting-started/WINDOWS_INSTALL.md` — tagged-release example, default-`main` behaviour, invalid-ref message and existing-install checkout.
- `scripts/tests/test_reset_app_lock.sh` — extra `reset_ignores_similar_container_names`.
- `scripts/tests/test_podman_doctor.py` — extra `foreign_owned_paths_lists_foreign_base_directory`.
- `docs/implementation-reports/release-0.30.0/F6-evidence.md` — this report.

No source file for the two extra test lanes changed.

## RED run before the implementation

```text
$ pwsh -NoLogo -NoProfile -File scripts/tests/test_windows_installer.ps1
[PASS] preflight reports all prerequisite states instead of stopping at Docker
[PASS] preflight emits stable JSON-ready schema and deterministic exit code
[PASS] redaction removes secret-like values from installer logs
[PASS] bootstrap cmd exists and declares local-or-remote pinned source contract
[FAIL] accepts a vX.Y.Z HATCH_REF
The term 'Resolve-HatchRepoRef' is not recognized as a name of a cmdlet, function, script file, or executable program.
```

## Extra tests against main before implementation

```text
$ bash scripts/tests/test_reset_app_lock.sh
ok 5 - reset ignores similar container names
...
1..10
exit 0

$ python -m pytest -q --no-cov scripts/tests/test_podman_doctor.py -k foreign_owned
2 passed, 8 deselected in 0.10s
```

Both passed before any implementation change.

## Mutation check for the foreign base directory

The base-directory guard in `foreign_owned_paths` was removed temporarily, then restored:

```text
$ python -m pytest -q --no-cov scripts/tests/test_podman_doctor.py::test_foreign_owned_paths_lists_foreign_base_directory
E       AssertionError: assert [PosixPath('/...install/data/generated'),
                              PosixPath('/...install/data/profile.yaml')] ==
                             [PosixPath('/...install/data')]
1 failed in 0.15s
```

Restored `scripts/hatch_cli.py` has no diff.

## GREEN runs after the implementation

```text
$ pwsh -NoLogo -NoProfile -File scripts/tests/test_windows_installer.ps1
[PASS] accepts a vX.Y.Z HATCH_REF
[PASS] rejects a branch or malformed HATCH_REF
[PASS] defaults to main without HATCH_REF
10 tests passed; exit 0

$ bash scripts/tests/test_reset_app_lock.sh
1..10
exit 0

$ python -m pytest -q scripts/tests
139 passed in 1.86s

$ bash scripts/tests/test_linux_installer.sh
1..25
exit 0
```

```text
$ python scripts/check_docs.py
Documentation validation passed.

$ python scripts/check_readme_contract.py
README contract passed.

$ git diff --check
exit 0
```

## HATCH_REF validation behaviour

`install.ps1` accepts `main` (also empty or unset) and `vX.Y.Z`; anything else exits with `InvalidArguments` and:

```text
Invalid HATCH_REF "<value>". Use main or vX.Y.Z.
```

The same PowerShell check in `install-hatch.cmd` was exercised directly:

```text
ref=v1.2.3       status=0
ref=main         status=0
ref=release-1    status=8  Invalid HATCH_REF "release-1". Use main or vX.Y.Z.
ref=main;calc    status=8  Invalid HATCH_REF "main;calc". Use main or vX.Y.Z.
```

## Checkout behaviour

- Tag, fresh install: `git clone --branch <tag> --depth 1 <repo> <dir>`.
- Tag, existing install: `git fetch --tags --force origin`, then `git checkout --detach <tag>`.
- `main`: fresh clone and `pull --ff-only` are unchanged.
- `installer_ref` in installer state reads `$script:HatchInstaller.RepoRef`, which is set from the validated `HATCH_REF`.

## Repair cycle 1

Review finding: PowerShell does not stop on a non-zero native exit code, so a failed tag checkout or `pull` could continue on the old code and exit 0.

### Changes

- Extracted the git steps into `Invoke-HatchGitCheckout`. After every `clone`, `fetch`, `checkout` and `pull`, it checks `$LASTEXITCODE` and throws before anything else runs.
  - Checkout failure: `Could not check out $repoRef. Check that the release tag exists.`
  - Clone, fetch or pull failure: `git <operation> failed with exit code $LASTEXITCODE.`
- Added git-path tests with a shadowed `git` that records arguments and sets `$global:LASTEXITCODE`:
  - `tag fresh install clones only the tag`
  - `tag existing install checks out instead of pulling`
  - `failed tag checkout stops the install`
  - `HATCH_REF reaches the installer`
- The failed-checkout test also shadows `docker` and asserts it was never called.
- Added `V1.2.3` to the rejected `HATCH_REF` list for the case-sensitive rule.
- `install-hatch.cmd` now uses `-cnotmatch` and copies `HATCH_REF` into `HATCH_REPO_REF` with delayed expansion (`!HATCH_REF!`).

### Checks after the repair

```text
$ pwsh -NoLogo -NoProfile -File scripts/tests/test_windows_installer.ps1
[PASS] tag fresh install clones only the tag
[PASS] tag existing install checks out instead of pulling
[PASS] failed tag checkout stops the install
[PASS] HATCH_REF reaches the installer
14 tests passed; exit 0
```

The child `-CheckOnly -Json` run wrote `installer/state.json` with `installer_ref` equal to `v1.2.3`, so the ref reaches the installer and is reported in state.

```text
$ bash scripts/tests/test_reset_app_lock.sh
1..10
exit 0

$ python -m pytest -q scripts/tests
139 passed in 1.20s

$ bash scripts/tests/test_linux_installer.sh
1..25
exit 0
```

```text
$ python scripts/check_docs.py
Documentation validation passed.

$ python scripts/check_readme_contract.py
README contract passed.

$ git diff --check
exit 0
```

The `install-hatch.cmd` validation command with `HATCH_REPO_REF=V1.2.3` exits 8:

```text
Invalid HATCH_REF "V1.2.3". Use main or vX.Y.Z.
```
