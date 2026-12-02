"""Makefile and CI wiring contracts for developer and audit commands."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAKEFILE = ROOT / "Makefile"
PACKAGE = ROOT / "frontend" / "package.json"
CI = ROOT / ".github" / "workflows" / "ci.yml"

def test_format_target_does_not_use_an_unpinned_prettier() -> None:
    text = MAKEFILE.read_text(encoding="utf-8")

    assert "npx prettier" not in text
    assert "ruff format" in text
