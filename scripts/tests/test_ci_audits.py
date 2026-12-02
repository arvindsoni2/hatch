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


def _step_runs() -> list[str]:
    import yaml

    config = yaml.safe_load(CI.read_text(encoding="utf-8"))
    return [
        step.get("run", "")
        for job in config["jobs"].values()
        for step in job.get("steps", [])
        if step.get("run")
    ]


def _audit_runs() -> list[str]:
    return [
        run.replace("\\\n", " ")
        for run in _step_runs()
        if "npm audit" in run or "pip-audit" in run
    ]


def test_no_audit_command_is_bypassed_with_true() -> None:
    command_lines = [
        line.rstrip()
        for run in _audit_runs()
        for line in run.splitlines()
        if "pip-audit -r" in line or "npm audit --audit-level=high" in line
    ]
    assert command_lines
    for line in command_lines:
        assert not line.endswith("|| true"), line


def test_continued_audit_bypasses_are_rejected() -> None:
    runs = _audit_runs()
    assert runs
    for run in runs:
        for line in run.splitlines():
            if "||" not in line:
                continue
            assert "|| test $? -eq 1" in line, line
            assert line.replace("|| test $? -eq 1", "").count("||") == 0, line
            assert "npm audit --audit-level=high" in line, line


def test_frontend_and_template_audits_pipe_json_into_the_allowlist_checker() -> None:
    import yaml

    config = yaml.safe_load(CI.read_text(encoding="utf-8"))
    steps = {
        step.get("name"): step.get("run", "")
        for job in config["jobs"].values()
        for step in job.get("steps", [])
    }
    for name, temp_name in (
        ("Audit frontend dependencies", "frontend-audit.json"),
        ("Audit template dependencies", "templates-audit.json"),
    ):
        run = steps[name]
        assert "npm audit --audit-level=high" in run
        assert f'< "$RUNNER_TEMP/{temp_name}"' in run
        assert "check_audit_allowlist.py npm" in run
        assert run.index("npm audit") < run.index("check_audit_allowlist.py npm")
