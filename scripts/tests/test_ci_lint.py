"""CI hardening contracts for D4."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CI = ROOT / ".github" / "workflows" / "ci.yml"

def test_frontend_lint_runs_and_script_pytest_is_not_duplicated() -> None:
    text = CI.read_text(encoding="utf-8")
    assert "npm run lint" in text
    assert "python -m pytest -q --no-cov scripts/tests" not in text
