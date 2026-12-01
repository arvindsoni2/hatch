"""Allow-list matching for the dead-module detector."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "dead_code_check", ROOT / "scripts" / "dead_code_check.py"
)
assert SPEC and SPEC.loader
dead_code_check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dead_code_check)


def test_allowlist_matches_path_parts_not_substrings() -> None:
    assert dead_code_check._is_allowlisted("app.main")
    assert not dead_code_check._is_allowlisted("app.domain.service")
    assert not dead_code_check._is_allowlisted("app.maintenance")
    assert dead_code_check._is_allowlisted("app.models.job")
    assert dead_code_check._is_allowlisted("app.skills.runner.scripts.step")
    assert dead_code_check._is_allowlisted("app.conftest")
