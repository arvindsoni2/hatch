"""Makefile and CI wiring contracts for developer and audit commands."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAKEFILE = ROOT / "Makefile"
PACKAGE = ROOT / "frontend" / "package.json"
CI = ROOT / ".github" / "workflows" / "ci.yml"

def test_ci_runs_the_script_audit_on_linux() -> None:
    text = CI.read_text(encoding="utf-8")

    assert "shellcheck" in text
    assert "make audit-scripts" in text
    assert "scripts/tests" in text
