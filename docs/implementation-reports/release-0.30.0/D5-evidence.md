# D5 evidence — Dependabot holds for tenacity and mpmath

- Branch: `release-030/d5-dependabot-holds`
- Base: `fc5634c90afb33141ed6a982d7cbb25825cad1b2` (`origin/main` at start)
- Date: 11 December 2026
- Context: Dependabot PRs #160 and #164 cannot install because `google-genai`
  requires `tenacity<9.2` and `sympy` requires `mpmath<1.4`.
- Scope: Dependabot configuration and its test only. No requirement or
  constraint file changed.
- Files changed: `.github/dependabot.yml`,
  `scripts/tests/test_dependabot_config.py`, this evidence file.

## Upstream constraints

From the PyPI metadata of the versions currently pinned in
`backend/constraints.txt`:

```text
$ python - <<'PY'
import json, urllib.request
for pkg, ver, dep in (("google-genai", "3.7.0", "tenacity"), ("sympy", "1.14.0", "mpmath")):
    data = json.load(urllib.request.urlopen(f"https://pypi.org/pypi/{pkg}/{ver}/json"))
    print(pkg, ver)
    for req in data["info"]["requires_dist"] or []:
        if req.lower().startswith(dep):
            print(" ", req)
PY
google-genai 3.7.0
  tenacity<9.2.0,>=8.2.3
sympy 1.14.0
  mpmath<1.4,>=1.1.0
```

`backend/constraints.txt` pins `google-genai==3.7.0`, `sympy==1.14.0`,
`tenacity==9.1.4` and `mpmath==1.3.0`.

## Dependabot ignore

The pip `/backend` ecosystem now also holds:

```yaml
  - dependency-name: tenacity
    versions: [">=9.2"]
  - dependency-name: mpmath
    versions: [">=1.4"]
```

`scripts/tests/test_dependabot_config.py` asserts `">=9.2"` in
`ignores(backend_pip)["tenacity"]` and `">=1.4"` in
`ignores(backend_pip)["mpmath"]`. The existing `ignores()` helper already
merges `versions` into the per-package set. Every existing assertion is kept.

## Checks

```text
$ python -m pytest -q --no-cov scripts/tests/test_dependabot_config.py
1 passed in 0.11s
exit 0
```

```text
$ python scripts/check_docs.py
Documentation validation passed.
exit 0
```

```text
$ git diff --check
exit 0
```
