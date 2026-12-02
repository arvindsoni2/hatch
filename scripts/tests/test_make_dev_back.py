"""Makefile and CI wiring contracts for developer and audit commands."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAKEFILE = ROOT / "Makefile"
PACKAGE = ROOT / "frontend" / "package.json"
CI = ROOT / ".github" / "workflows" / "ci.yml"

def test_dev_back_defaults_to_loopback() -> None:
    result = subprocess.run(
        ["make", "-n", "dev-back"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "--host 127.0.0.1" in result.stdout
