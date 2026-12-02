"""CI hardening contracts for D4."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CI = ROOT / ".github" / "workflows" / "ci.yml"

def test_every_action_is_pinned_by_commit_with_version_comment() -> None:
    for line in CI.read_text(encoding="utf-8").splitlines():
        if "uses:" not in line:
            continue
        assert re.search(r"uses:\s+\S+@[0-9a-f]{40}\s+#\s+v\d", line), line
