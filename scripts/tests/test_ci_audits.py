"""CI hardening contracts for D4."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CI = ROOT / ".github" / "workflows" / "ci.yml"

def test_audits_are_blocking_and_allowlisted() -> None:
    text = CI.read_text(encoding="utf-8")
    assert re.search(r"pip-audit -r \"?\$req\"?", text)
    assert "npm audit --audit-level=high" in text
    assert "check_audit_allowlist.py npm" in text
    assert "|| true" not in "\n".join(
        line for line in text.splitlines() if "audit" in line.lower()
    )
