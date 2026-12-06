"""Release 0.30.0 F5: rootless Podman support in the hatch CLI and Compose files.

Rootless Podman maps container uid 1000 to a subordinate host uid, so the
backend cannot write its bind mounts. A Podman-only Compose override with
``userns_mode: keep-id:uid=1000,gid=1000`` fixes this. Docker installs must
keep exactly the 0.20.0 Compose file list.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("hatch_cli", ROOT / "scripts" / "hatch_cli.py")
assert SPEC and SPEC.loader
hatch_cli = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(hatch_cli)

PODMAN_FILE = "docker-compose.podman.yml"
KEEP_ID = "keep-id:uid=1000,gid=1000"

# Shapes captured from `docker version --format json` / `docker info --format json`
# on rootless Podman 6.2.1 behind the Docker socket (4 December 2026), trimmed.
PODMAN_COMPONENTS = [
    {"Name": "Podman Engine", "Version": "6.2.1"},
    {"Name": "Conmon", "Version": "conmon version 2.2.1"},
    {"Name": "OCI Runtime (crun)", "Version": "crun version 1.31"},
    {"Name": "Engine", "Version": "6.2.1"},
]
ROOTLESS_OPTIONS = ["name=seccomp,profile=default", "name=rootless", "name=selinux"]
ROOTFUL_OPTIONS = ["name=seccomp,profile=default", "name=selinux"]
DOCKER_COMPONENTS = [
    {"Name": "Engine", "Version": "29.1.0"},
    {"Name": "containerd", "Version": "2.2.0"},
    {"Name": "runc", "Version": "1.3.3"},
    {"Name": "docker-init", "Version": "0.19.0"},
]


def configure_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    install_dir = tmp_path / "install"
    home = tmp_path / "hatch-home"
    (install_dir / "data").mkdir(parents=True)
    monkeypatch.setattr(hatch_cli, "ROOT", install_dir)
    monkeypatch.setattr(hatch_cli, "HATCH_HOME", home)
    monkeypatch.setattr(hatch_cli, "HATCH_HOME_INPUT", home)
    monkeypatch.setattr(hatch_cli, "CONFIG_DIR", home / "config")
    monkeypatch.setattr(hatch_cli, "MODELS_DIR", home / "models")
    monkeypatch.setattr(hatch_cli, "PROBE_DIR", home / "probe")
    monkeypatch.setattr(hatch_cli, "LOGS_DIR", home / "logs")
    monkeypatch.setattr(hatch_cli, "BACKUPS_DIR", home / "backups")
    monkeypatch.setattr(hatch_cli, "RUNTIME_PATH", home / "config" / "ai_runtime.json")
    monkeypatch.setattr(hatch_cli, "INTENT_PATH", home / "config" / "ai_setup_intent.json")
    monkeypatch.setattr(hatch_cli, "SECRETS_PATH", home / "config" / "secrets.env")
    monkeypatch.setattr(hatch_cli, "INSTALL_PATH", home / "config" / "install.json")
    monkeypatch.setattr(
        hatch_cli,
        "BACKEND_CAPABILITIES_PATH",
        home / "config" / "backend_capabilities.json",
        raising=False,
    )
    for name in ("config", "models", "probe"):
        (home / name).mkdir(parents=True, exist_ok=True)
    return install_dir


def write_install(engine: str | None) -> None:
    payload = {
        "schema_version": 1,
        "managed": True,
        "source_dir": str(hatch_cli.ROOT),
        "installed_mode": "ai-later",
        "backend_capability_profile": "core",
    }
    if engine is not None:
        payload["container_engine"] = engine
    hatch_cli.INSTALL_PATH.write_text(json.dumps(payload), encoding="utf-8")


def compose_file_names(args: list[str]) -> list[str]:
    return [Path(args[index + 1]).name for index, value in enumerate(args) if value == "-f"]


@pytest.mark.parametrize(
    ("components", "options", "expected"),
    [
        (PODMAN_COMPONENTS, ROOTLESS_OPTIONS, "podman-rootless"),
        (PODMAN_COMPONENTS, ROOTFUL_OPTIONS, "podman"),
        (DOCKER_COMPONENTS, ROOTFUL_OPTIONS, "docker"),
        ([], [], "docker"),
    ],
)
def test_classify_container_engine(components: list[dict], options: list[str], expected: str) -> None:
    assert hatch_cli.classify_container_engine(components, options) == expected


@pytest.mark.parametrize(
    ("local", "expected"),
    [
        (False, ["docker-compose.easy.yml", PODMAN_FILE]),
        (True, ["docker-compose.easy.yml", "docker-compose.local-ai.yml", PODMAN_FILE]),
    ],
)
def test_podman_engine_adds_podman_compose_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    local: bool,
    expected: list[str],
) -> None:
    configure_home(tmp_path, monkeypatch)
    write_install("podman-rootless")

    args = hatch_cli.compose_files(local=local, backend_profile="core")

    assert compose_file_names(args) == expected


@pytest.mark.parametrize("engine", ["docker", "podman", None])
@pytest.mark.parametrize(
    ("profile", "expected"),
    [
        ("core", ["docker-compose.easy.yml"]),
        ("browser", ["docker-compose.easy.yml", "docker-compose.browser.yml"]),
        ("full", ["docker-compose.easy.yml", "docker-compose.full.yml"]),
    ],
)
def test_docker_engine_compose_files_unchanged(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    engine: str | None,
    profile: str,
    expected: list[str],
) -> None:
    """Docker, rootful Podman and installs without a recorded engine keep 0.20.0 files."""
    configure_home(tmp_path, monkeypatch)
    write_install(engine)

    args = hatch_cli.compose_files(local=False, backend_profile=profile)

    assert compose_file_names(args) == expected


def test_compose_files_never_probe_docker(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Compose file selection reads the recorded engine; it never shells out."""
    configure_home(tmp_path, monkeypatch)
    write_install(None)

    def forbidden(*_args, **_kwargs):
        raise AssertionError("compose_files must not run commands")

    monkeypatch.setattr(hatch_cli, "run", forbidden)

    assert compose_file_names(hatch_cli.compose_files(local=False, backend_profile="core")) == [
        "docker-compose.easy.yml"
    ]


def test_cli_uses_podman_compose_file_for_every_command(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_home(tmp_path, monkeypatch)
    write_install("podman-rootless")
    calls: list[list[str]] = []
    monkeypatch.setattr(hatch_cli, "run", lambda command, **_kwargs: calls.append(command))

    for action in ("up", "down", "logs", "restart"):
        hatch_cli.compose(action)

    assert len(calls) == 4
    for command in calls:
        assert compose_file_names(command)[-1] == PODMAN_FILE

    source = (ROOT / "scripts" / "hatch_cli.py").read_text(encoding="utf-8")
    for line in source.splitlines():
        if '"docker", "compose",' in line and '"version"' not in line:
            assert "compose_files()" in line, f"Compose call bypasses compose_files(): {line.strip()}"


def test_detect_and_record_container_engine_preserves_install_config(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_home(tmp_path, monkeypatch)
    write_install(None)
    monkeypatch.setattr(hatch_cli, "detect_container_engine", lambda: "podman-rootless")

    assert hatch_cli.record_container_engine() == "podman-rootless"

    saved = json.loads(hatch_cli.INSTALL_PATH.read_text(encoding="utf-8"))
    assert saved["container_engine"] == "podman-rootless"
    assert saved["installed_mode"] == "ai-later"
    assert saved["backend_capability_profile"] == "core"


def test_ownership_repair_needs_consent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_dir = configure_home(tmp_path, monkeypatch)
    calls: list[list[str]] = []
    monkeypatch.setattr(hatch_cli, "run", lambda command, **_kwargs: calls.append(command))
    targets = [install_dir / "data", hatch_cli.CONFIG_DIR]

    assert hatch_cli.repair_ownership(targets, assume_yes=False, confirm=lambda: False) is False
    assert calls == []

    assert hatch_cli.repair_ownership(targets, assume_yes=False, confirm=lambda: True) is True
    assert hatch_cli.repair_ownership(targets, assume_yes=True) is True
    expected = ["podman", "unshare", "chown", "-R", "0:0", *(str(path.resolve()) for path in targets)]
    assert calls == [expected, expected]


def test_ownership_repair_limited_to_hatch_paths(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_dir = configure_home(tmp_path, monkeypatch)
    calls: list[list[str]] = []
    monkeypatch.setattr(hatch_cli, "run", lambda command, **_kwargs: calls.append(command))
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    escape_link = install_dir / "data" / "escape"
    escape_link.symlink_to(outside, target_is_directory=True)

    for target in (
        outside,
        install_dir,
        hatch_cli.HATCH_HOME,
        hatch_cli.CONFIG_DIR / ".." / ".." / "elsewhere",
        escape_link,
    ):
        with pytest.raises(SystemExit):
            hatch_cli.repair_ownership([target], assume_yes=True)

    assert calls == []

    allowed = [install_dir / "data" / "generated", hatch_cli.MODELS_DIR, hatch_cli.PROBE_DIR]
    for path in allowed:
        path.mkdir(parents=True, exist_ok=True)
    assert hatch_cli.repair_ownership(allowed, assume_yes=True) is True
    assert len(calls) == 1


def test_podman_override_sets_keep_id_on_backend() -> None:
    override = yaml.safe_load((ROOT / PODMAN_FILE).read_text(encoding="utf-8"))
    easy = yaml.safe_load((ROOT / "docker-compose.easy.yml").read_text(encoding="utf-8"))

    services = override["services"]
    assert services["backend"] == {"userns_mode": KEEP_ID}
    assert set(override) == {"services"}
    for name, service in services.items():
        assert name in easy["services"], f"{name} is not an easy-install service"
        assert service == {"userns_mode": KEEP_ID}, f"{name} may only set userns_mode"
