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

    def entry(ecosystem: str, directory: str) -> dict[str, object]:
        return next(
            item for item in config["updates"]
            if item["package-ecosystem"] == ecosystem and item["directory"] == directory
        )

    def ignores(item: dict[str, object]) -> dict[str, set[str]]:
        return {
            ignore["dependency-name"]: set(ignore.get("update-types", []))
            | set(ignore.get("versions", []))
            for ignore in item.get("ignore", [])
        }

    for item in config["updates"]:
        assert "version-update:semver-major" in ignores(item)["*"]

    backend_pip = entry("pip", "/backend")
    backend_docker = entry("docker", "/backend")
    frontend_docker = entry("docker", "/frontend")
    frontend_npm = entry("npm", "/frontend")

    assert ">=2.1" in ignores(backend_pip)["sqlalchemy"]
    assert ">=6" in ignores(backend_pip)["sentence-transformers"]
    assert ">=0.29" in ignores(backend_pip)["httpx"]
    assert ">=9.2" in ignores(backend_pip)["tenacity"]
    assert ">=1.4" in ignores(backend_pip)["mpmath"]

    assert "version-update:semver-minor" in ignores(backend_docker)["python"]
    for docker_entry in (backend_docker, frontend_docker):
        assert {"version-update:semver-major", "version-update:semver-minor"}.issubset(
            ignores(docker_entry)["node"]
        )
    assert "version-update:semver-major" in ignores(frontend_npm)["@types/node"]

    for ecosystem in ("docker", "docker-compose"):
        ecosystem_entries = [
            item for item in config["updates"]
            if item["package-ecosystem"] == ecosystem
        ]
        assert any(
            "ghcr.io/ggml-org/llama.cpp" in ignores(item)
            for item in ecosystem_entries
        )
