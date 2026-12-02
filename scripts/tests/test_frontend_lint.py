"""Makefile and CI wiring contracts for developer and audit commands."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAKEFILE = ROOT / "Makefile"
PACKAGE = ROOT / "frontend" / "package.json"
CI = ROOT / ".github" / "workflows" / "ci.yml"

def test_npm_lint_uses_the_eslint_cli() -> None:
    scripts = json.loads(PACKAGE.read_text(encoding="utf-8"))["scripts"]

    assert scripts["lint"] != "next lint"
    assert "eslint" in scripts["lint"]
    assert "src" in scripts["lint"]
    assert "e2e" in scripts["lint"]
    assert "--ignore-pattern" not in scripts["lint"]
    assert "e2e/fixtures.ts" not in scripts["lint"]
