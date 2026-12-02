"""Makefile and CI wiring contracts for developer and audit commands."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAKEFILE = ROOT / "Makefile"
PACKAGE = ROOT / "frontend" / "package.json"
CI = ROOT / ".github" / "workflows" / "ci.yml"

def test_audit_scripts_runs_shellcheck_over_the_script_set() -> None:
    text = MAKEFILE.read_text(encoding="utf-8")

    assert "shellcheck -S warning" in text
    assert "install.sh" in text
    assert "hatch" in text
    assert "backend/entrypoint.sh" in text
    assert "scripts/installer/*.sh" in text
    assert "scripts/tests/*.sh" in text
