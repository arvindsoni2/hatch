"""Installer pinning, runtime-version and PowerShell compatibility contracts."""
from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INSTALL_SH = ROOT / "install.sh"
MODULE_DIR = ROOT / "scripts" / "installer"
CHECKSUM_BEGIN = "# BEGIN INSTALLER MODULE CHECKSUMS"
CHECKSUM_END = "# END INSTALLER MODULE CHECKSUMS"


def module_hashes() -> dict[str, str]:
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(MODULE_DIR.glob("*.sh"))
    }


def checksum_block(text: str) -> dict[str, str]:
    block = text.split(CHECKSUM_BEGIN, 1)[1].split(CHECKSUM_END, 1)[0]
    values: dict[str, str] = {}
    for line in block.splitlines():
        line = line.strip()
        if re.fullmatch(r"[A-Za-z0-9_.-]+=[0-9a-f]{64}", line):
            name, digest = line.split("=", 1)
            values[name] = digest
    return values


def test_installer_checksum_block_matches_modules() -> None:
    assert CHECKSUM_BEGIN in INSTALL_SH.read_text(encoding="utf-8")
    embedded = checksum_block(INSTALL_SH.read_text(encoding="utf-8"))
    assert embedded == module_hashes()


def test_installer_uses_one_ref_and_downloads_before_sourcing() -> None:
    text = INSTALL_SH.read_text(encoding="utf-8")
    assert "HATCH_REF" in text
    assert 'git clone --branch "$HATCH_REF"' in text
    assert "source <(curl" not in text
    assert "sha256sum" in text
    assert "shasum -a 256" in text


def test_tag_install_url_uses_hatch_ref(tmp_path: Path) -> None:
    app = tmp_path / "app"
    app.mkdir()
    shutil.copy2(INSTALL_SH, app / "install.sh")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "curl.log"
    curl = bin_dir / "curl"
    curl.write_text(
        "#!/usr/bin/env bash\n"
        'printf "%s\\n" "$*" >>"$HATCH_TEST_LOG"\n'
        "exit 22\n",
        encoding="utf-8",
    )
    curl.chmod(0o755)

    result = subprocess.run(
        ["bash", str(app / "install.sh"), "--help"],
        cwd=app,
        text=True,
        capture_output=True,
        env={
            "PATH": f"{bin_dir}:/usr/bin:/bin",
            "HATCH_REF": "v9.9.9",
            "HATCH_TEST_LOG": str(log),
        },
        check=False,
    )

    assert result.returncode != 0
    assert (
        "https://raw.githubusercontent.com/arvindsoni2/hatch/v9.9.9/scripts/installer/common.sh"
        in log.read_text(encoding="utf-8")
    )


def test_tag_install_rejects_tampered_module(tmp_path: Path) -> None:
    app = tmp_path / "app"
    app.mkdir()
    shutil.copy2(INSTALL_SH, app / "install.sh")
    fixture = tmp_path / "modules"
    fixture.mkdir()
    for module in MODULE_DIR.glob("*.sh"):
        shutil.copy2(module, fixture / module.name)
    with (fixture / "common.sh").open("a", encoding="utf-8") as handle:
        handle.write("\n# tampered\n")

    result = subprocess.run(
        ["bash", str(app / "install.sh"), "--help"],
        cwd=app,
        text=True,
        capture_output=True,
        env={
            "PATH": "/usr/bin:/bin",
            "HATCH_REF": "v9.9.9",
            "HATCH_INSTALLER_LIB_BASE_URL": f"file://{fixture}",
        },
        check=False,
    )

    assert result.returncode != 0
    assert "checksum" in result.stderr.lower()


def test_tag_install_sources_a_matching_module(tmp_path: Path) -> None:
    app = tmp_path / "app"
    app.mkdir()
    shutil.copy2(INSTALL_SH, app / "install.sh")
    fixture = tmp_path / "modules"
    fixture.mkdir()
    for module in MODULE_DIR.glob("*.sh"):
        shutil.copy2(module, fixture / module.name)

    result = subprocess.run(
        ["bash", str(app / "install.sh"), "--help"],
        cwd=app,
        text=True,
        capture_output=True,
        env={
            "PATH": "/usr/bin:/bin",
            "HOME": str(tmp_path),
            "HATCH_REF": "v9.9.9",
            "HATCH_INSTALLER_LIB_BASE_URL": f"file://{fixture}",
        },
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "Usage" in result.stdout or "usage" in result.stdout
