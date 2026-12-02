#!/usr/bin/env python3
"""Validate dependency-audit exceptions and filter npm audit output."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ALLOWLIST_PATH = ROOT / "scripts" / "audit_allowlist.json"
REQUIRED_FIELDS = (
    "id",
    "ecosystem",
    "package",
    "reason",
    "approved_by",
    "added",
    "expires",
)
ECOSYSTEMS = {"npm", "pip"}
GHSA = re.compile(r"GHSA-[A-Za-z0-9-]+")


def load_entries(path: Path = ALLOWLIST_PATH) -> list[dict[str, Any]]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, list):
        raise ValueError("allowlist must be a JSON array")
    return value


def _parse_date(value: object) -> date:
    if not isinstance(value, str):
        raise ValueError("date must be a string")
    return datetime.strptime(value, "%Y-%m-%d").date()


def validate_entries(
    entries: list[dict[str, Any]], *, today: date | None = None
) -> list[str]:
    today = today or date.today()
    errors: list[str] = []
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            errors.append(f"entry {index}: must be an object")
            continue
        for field in REQUIRED_FIELDS:
            if not entry.get(field):
                errors.append(f"entry {index}: missing {field}")
        if entry.get("ecosystem") not in ECOSYSTEMS:
            errors.append(f"entry {index}: unsupported ecosystem {entry.get('ecosystem')!r}")
        try:
            added = _parse_date(entry.get("added"))
            expires = _parse_date(entry.get("expires"))
        except (TypeError, ValueError):
            errors.append(f"entry {index}: dates must use YYYY-MM-DD")
            continue
        if expires < today:
            errors.append(f"entry {index}: expired {expires.isoformat()}")
        if expires > added + timedelta(days=60):
            errors.append(f"entry {index}: expiry exceeds 60 days after added")
        if expires < added:
            errors.append(f"entry {index}: expiry is before added")
    return errors


def _advisory_id(via: dict[str, Any]) -> str | None:
    match = GHSA.search(str(via.get("url") or ""))
    return match.group(0) if match else None


def npm_unlisted(
    payload: dict[str, Any], entries: list[dict[str, Any]]
) -> list[tuple[str, str | None]]:
    allowed = {
        (entry.get("package"), entry.get("id"))
        for entry in entries
        if entry.get("ecosystem") == "npm"
    }
    unlisted: list[tuple[str, str | None]] = []
    vulnerabilities = payload.get("vulnerabilities")
    if not isinstance(vulnerabilities, dict):
        return [("<invalid>", None)]
    for package, vulnerability in vulnerabilities.items():
        if not isinstance(vulnerability, dict):
            continue
        if vulnerability.get("severity") not in {"high", "critical"}:
            continue
        via_values = vulnerability.get("via", [])
        dict_vias = [via for via in via_values if isinstance(via, dict)]
        if not dict_vias and any(isinstance(via, str) for via in via_values):
            continue
        advisories = [_advisory_id(via) for via in dict_vias] or [None]
        for advisory in advisories:
            if (package, advisory) not in allowed:
                unlisted.append((package, advisory))
    return unlisted


def pip_ignore_args(entries: list[dict[str, Any]]) -> list[str]:
    result: list[str] = []
    for entry in entries:
        if entry.get("ecosystem") == "pip" and entry.get("id"):
            result.extend(["--ignore-vuln", str(entry["id"])])
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("validate", "npm", "pip-ignores"))
    parser.add_argument("--allowlist", type=Path, default=ALLOWLIST_PATH)
    args = parser.parse_args()

    try:
        entries = load_entries(args.allowlist)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Allowlist error: {exc}", file=sys.stderr)
        return 1
    errors = validate_entries(entries)
    if errors:
        for error in errors:
            print(f"Allowlist error: {error}", file=sys.stderr)
        return 1

    if args.mode == "validate":
        print(f"Allowlist OK ({len(entries)} entries)")
        return 0
    if args.mode == "pip-ignores":
        print(" ".join(pip_ignore_args(entries)))
        return 0

    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError as exc:
        print(f"npm audit output is not JSON: {exc}", file=sys.stderr)
        return 1
    unlisted = npm_unlisted(payload, entries)
    if unlisted:
        for package, advisory in unlisted:
            print(f"Unlisted npm advisory: {package} {advisory or '<unknown>'}",
                  file=sys.stderr)
        return 1
    print("npm audit is covered by the allowlist")
    return 0


if __name__ == "__main__":
    sys.exit(main())
