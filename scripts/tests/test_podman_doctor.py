"""Release 0.30.0 F5: hatch doctor reports the engine and repairs foreign-owned paths."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("hatch_cli", ROOT / "scripts" / "hatch_cli.py")
assert SPEC and SPEC.loader
hatch_cli = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(hatch_cli)


def configure_doctor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, engine: str) -> None:
    install_dir = tmp_path / "install"
    home = tmp_path / "hatch-home"
    (install_dir / "data").mkdir(parents=True)
    (install_dir / "data" / "profile.yaml").write_text("{}", encoding="utf-8")
    for name in ("config", "models", "probe"):
        (home / name).mkdir(parents=True)
    monkeypatch.setattr(hatch_cli, "ROOT", install_dir)
    monkeypatch.setattr(hatch_cli, "HATCH_HOME", home)
    monkeypatch.setattr(hatch_cli, "CONFIG_DIR", home / "config")
    monkeypatch.setattr(hatch_cli, "MODELS_DIR", home / "models")
    monkeypatch.setattr(hatch_cli, "PROBE_DIR", home / "probe")
    monkeypatch.setattr(hatch_cli, "INSTALL_PATH", home / "config" / "install.json")
    monkeypatch.setattr(hatch_cli, "detect_container_engine", lambda: engine)
    monkeypatch.setattr(hatch_cli, "docker_running", lambda: True)
    monkeypatch.setattr(hatch_cli, "compose_available", lambda: True)


def doctor_args(*, yes: bool = False):
    return type("Args", (), {"yes": yes})()


def test_doctor_prints_docker_engine_without_ownership_repair(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_doctor(tmp_path, monkeypatch, "docker")
    monkeypatch.setattr(
        hatch_cli, "repair_ownership", lambda *_, **__: pytest.fail("no repair on Docker")
    )
    removed = tmp_path / "not-owned"
    monkeypatch.setattr(hatch_cli, "foreign_owned_paths", lambda: [removed])

    hatch_cli.cmd_doctor(doctor_args())

    output = capsys.readouterr().out
    assert "Container engine: docker" in output
    assert "not owned" not in output
    assert str(removed) not in output


def test_doctor_lists_and_repairs_foreign_files_on_rootless_podman(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_doctor(tmp_path, monkeypatch, "podman-rootless")
    foreign = [hatch_cli.CONFIG_DIR / "secrets.env", hatch_cli.MODELS_DIR]
    calls: list[tuple[list[Path], bool]] = []
    monkeypatch.setattr(hatch_cli, "foreign_owned_paths", lambda: foreign)
    monkeypatch.setattr(
        hatch_cli,
        "repair_ownership",
        lambda paths, *, assume_yes: calls.append((paths, assume_yes)) or True,
    )

    hatch_cli.cmd_doctor(doctor_args(yes=True))

    output = capsys.readouterr().out
    assert "Container engine: podman-rootless" in output
    assert str(foreign[0]) in output
    assert "podman unshare chown -R 0:0" in output
    assert calls == [(foreign, True)]


def test_doctor_does_not_repair_without_consent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_doctor(tmp_path, monkeypatch, "podman-rootless")
    monkeypatch.setattr(hatch_cli, "foreign_owned_paths", lambda: [hatch_cli.CONFIG_DIR])
    monkeypatch.setattr("builtins.input", lambda _: "n")
    monkeypatch.setattr(
        hatch_cli, "repair_ownership", lambda *_, **__: pytest.fail("consent was refused")
    )

    hatch_cli.cmd_doctor(doctor_args())
