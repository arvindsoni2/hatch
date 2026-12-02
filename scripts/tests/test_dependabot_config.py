"""Dependabot configuration shape for grouped weekly updates."""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_dependabot_config_groups_weekly_updates_and_ignores_llama() -> None:
    path = ROOT / ".github" / "dependabot.yml"
    config = yaml.safe_load(path.read_text(encoding="utf-8"))

    assert config["version"] == 2
    updates = {entry["package-ecosystem"]: entry for entry in config["updates"]}
    assert set(updates) == {"npm", "pip", "docker", "docker-compose", "github-actions"}

    npm_dirs = {entry["directory"] for entry in config["updates"] if entry["package-ecosystem"] == "npm"}
    assert npm_dirs == {"/frontend", "/backend/app/templates"}
    docker_dirs = {entry["directory"] for entry in config["updates"] if entry["package-ecosystem"] == "docker"}
    assert docker_dirs == {"/backend", "/frontend"}

    for entry in config["updates"]:
        assert entry["schedule"]["interval"] == "weekly"
        groups = entry["groups"]
        assert groups
        for group in groups.values():
            assert {"minor", "patch"}.issubset(set(group["update-types"]))

    for ecosystem in ("docker", "docker-compose"):
        ecosystem_entries = [
            entry for entry in config["updates"]
            if entry["package-ecosystem"] == ecosystem
        ]
        assert any(
            ignore["dependency-name"] == "ghcr.io/ggml-org/llama.cpp"
            for entry in ecosystem_entries
            for ignore in entry.get("ignore", [])
        )
