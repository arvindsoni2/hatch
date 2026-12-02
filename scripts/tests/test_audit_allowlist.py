"""Audit allow-list validation and npm advisory filtering."""
from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "check_audit_allowlist", ROOT / "scripts" / "check_audit_allowlist.py"
)
assert SPEC and SPEC.loader
allowlist = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(allowlist)


def _entry(**overrides: object) -> dict[str, object]:
    value = {
        "id": "GHSA-test-test-test",
        "ecosystem": "npm",
        "package": "example",
        "reason": "owner-approved test exception",
        "approved_by": "owner",
        "added": "2026-12-02",
        "expires": "2027-01-31",
    }
    value.update(overrides)
    return value


def test_valid_entry_passes() -> None:
    errors = allowlist.validate_entries([_entry()], today=date(2026, 12, 2))
    assert errors == []


def test_expired_entry_fails() -> None:
    errors = allowlist.validate_entries([_entry()], today=date(2027, 2, 1))
    assert any("expired" in error.lower() for error in errors)


def test_entry_over_60_days_fails() -> None:
    errors = allowlist.validate_entries([_entry(expires="2027-02-01")], today=date(2026, 12, 2))
    assert any("60" in error for error in errors)


def test_missing_field_fails() -> None:
    entry = _entry()
    del entry["approved_by"]
    errors = allowlist.validate_entries([entry], today=date(2026, 12, 2))
    assert any("approved_by" in error for error in errors)


def _npm_payload(package: str, advisory: str) -> dict[str, object]:
    return {
        "vulnerabilities": {
            package: {
                "severity": "high",
                "via": [
                    {
                        "source": 1,
                        "name": package,
                        "url": f"https://github.com/advisories/{advisory}",
                    }
                ],
            }
        }
    }


def test_unlisted_high_advisory_fails() -> None:
    unlisted = allowlist.npm_unlisted(
        _npm_payload("cross-spawn", "GHSA-ghv9-86vm-4v8m"),
        [_entry(id="GHSA-other-other-other", package="cross-spawn")],
    )
    assert unlisted == [("cross-spawn", "GHSA-ghv9-86vm-4v8m")]


def test_listed_high_advisory_passes() -> None:
    entries = [_entry(id="GHSA-ghv9-86vm-4v8m", package="cross-spawn")]
    assert allowlist.npm_unlisted(
        _npm_payload("cross-spawn", "GHSA-ghv9-86vm-4v8m"), entries
    ) == []


def _npm_parent_payload() -> dict[str, object]:
    return {
        "vulnerabilities": {
            "next": {"severity": "high", "via": ["postcss"]},
            "postcss": {
                "severity": "high",
                "via": [
                    {
                        "source": 1,
                        "name": "postcss",
                        "url": "https://github.com/advisories/GHSA-postcss-test",
                    }
                ],
            },
        }
    }


def test_name_only_parent_entry_is_ignored_when_child_is_allowlisted() -> None:
    entries = [_entry(id="GHSA-postcss-test", package="postcss")]
    assert allowlist.npm_unlisted(_npm_parent_payload(), entries) == []


def test_unlisted_child_is_reported_without_its_parent() -> None:
    unlisted = allowlist.npm_unlisted(
        _npm_parent_payload(), [_entry(id="GHSA-other-other-other", package="postcss")]
    )
    assert unlisted == [("postcss", "GHSA-postcss-test")]


def test_dict_via_without_a_ghsa_url_is_unknown() -> None:
    payload = {
        "vulnerabilities": {
            "next": {"severity": "high", "via": [{"source": 1, "name": "next"}]}
        }
    }
    assert allowlist.npm_unlisted(payload, []) == [("next", None)]
