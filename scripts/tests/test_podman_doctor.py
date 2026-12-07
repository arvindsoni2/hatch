"""Release 0.30.0 F5: hatch doctor reports the engine and repairs foreign-owned paths."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess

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


def write_install(engine: str | None) -> None:
    payload = {"managed": True, "installed_mode": "ai-later"}
    if engine is not None:
        payload["container_engine"] = engine
    hatch_cli.write_json(hatch_cli.INSTALL_PATH, payload)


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


def test_record_container_engine_keeps_recorded_engine_when_runtime_is_down(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_doctor(tmp_path, monkeypatch, "podman-rootless")
    write_install("podman-rootless")
    before = hatch_cli.INSTALL_PATH.read_bytes()
    monkeypatch.setattr(hatch_cli, "docker_running", lambda: False)
    monkeypatch.setattr(
        hatch_cli, "detect_container_engine", lambda: pytest.fail("must not detect")
    )

    assert hatch_cli.record_container_engine() == "podman-rootless"
    assert hatch_cli.INSTALL_PATH.read_bytes() == before


def test_record_container_engine_returns_docker_when_nothing_recorded(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_doctor(tmp_path, monkeypatch, "docker")
    monkeypatch.setattr(hatch_cli, "docker_running", lambda: False)
    monkeypatch.setattr(
        hatch_cli, "detect_container_engine", lambda: pytest.fail("must not detect")
    )

    assert hatch_cli.record_container_engine() == "docker"
    assert not hatch_cli.INSTALL_PATH.exists()


def test_record_container_engine_updates_when_runtime_is_up(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_doctor(tmp_path, monkeypatch, "podman-rootless")
    write_install("podman-rootless")
    monkeypatch.setattr(hatch_cli, "docker_running", lambda: True)
    monkeypatch.setattr(hatch_cli, "detect_container_engine", lambda: "docker")

    assert hatch_cli.record_container_engine() == "docker"
    saved = json.loads(hatch_cli.INSTALL_PATH.read_text(encoding="utf-8"))
    assert saved["container_engine"] == "docker"
    assert saved["installed_mode"] == "ai-later"


def test_doctor_marks_engine_unchecked_when_runtime_is_down(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_doctor(tmp_path, monkeypatch, "podman-rootless")
    write_install("podman-rootless")
    before = hatch_cli.INSTALL_PATH.read_bytes()
    monkeypatch.setattr(hatch_cli, "docker_running", lambda: False)

    with pytest.raises(SystemExit):
        hatch_cli.cmd_doctor(doctor_args())

    output = capsys.readouterr().out
    assert (
        "Container engine: podman-rootless (not checked: container engine not running)"
        in output
    )
    assert hatch_cli.INSTALL_PATH.read_bytes() == before


def test_foreign_owned_paths_lists_only_top_most_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_doctor(tmp_path, monkeypatch, "docker")
    foreign = hatch_cli.ROOT / "data" / "old-install"
    nested = foreign / "nested"
    nested.mkdir(parents=True)
    (nested / "file.txt").write_text("synthetic", encoding="utf-8")
    monkeypatch.setattr(
        hatch_cli,
        "_is_foreign_owned",
        lambda path, _uid: path == foreign or path.is_relative_to(foreign),
    )

    assert hatch_cli.foreign_owned_paths() == [foreign]


def test_foreign_owned_paths_lists_foreign_base_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_doctor(tmp_path, monkeypatch, "docker")
    base = hatch_cli.ROOT / "data"
    nested = base / "generated"
    nested.mkdir()
    (nested / "file.txt").write_text("synthetic", encoding="utf-8")
    monkeypatch.setattr(
        hatch_cli,
        "_is_foreign_owned",
        lambda path, _uid: path == base or path.is_relative_to(base),
    )

    assert hatch_cli.foreign_owned_paths() == [base]


def test_doctor_reports_failed_ownership_repair(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_doctor(tmp_path, monkeypatch, "podman-rootless")
    monkeypatch.setattr(
        hatch_cli, "foreign_owned_paths", lambda: [hatch_cli.CONFIG_DIR]
    )

    def failed_repair(*_args, **_kwargs):
        raise subprocess.CalledProcessError(1, ["podman", "unshare"])

    monkeypatch.setattr(hatch_cli, "repair_ownership", failed_repair)

    with pytest.raises(SystemExit):
        hatch_cli.cmd_doctor(doctor_args(yes=True))

    error = capsys.readouterr().err
    assert (
        "Ownership repair failed; run the command above manually and check for files owned by root."
        in error
    )
