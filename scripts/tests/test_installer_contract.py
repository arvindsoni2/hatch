"""Installer pinning, runtime-version and PowerShell compatibility contracts."""
from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
from pathlib import Path

import pytest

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


def test_documented_tag_install_commands_pass_ref_to_bash() -> None:
    documents = [
        INSTALL_SH,
        ROOT / "docs" / "getting-started" / "INSTALLATION.md",
        ROOT / "README.md",
    ]
    commands = []
    for document in documents:
        for line in document.read_text(encoding="utf-8").splitlines():
            if "install.sh" in line and "HATCH_REF" in line:
                commands.append((document, line))
    assert commands
    for document, command in commands:
        before_pipe, separator, after_pipe = command.partition("|")
        assert separator, f"{document} tag command has no pipe: {command}"
        assert "HATCH_REF=vX.Y.Z bash" in after_pipe, (
            f"{document} must pass HATCH_REF after the pipe to bash: {command}"
        )
        assert before_pipe.strip().endswith("install.sh") or "/vX.Y.Z/install.sh" in before_pipe


def test_installer_rejects_an_invalid_ref_before_loading_modules(tmp_path: Path) -> None:
    app = tmp_path / "app"
    app.mkdir()
    shutil.copy2(INSTALL_SH, app / "install.sh")
    result = subprocess.run(
        ["bash", str(app / "install.sh"), "--help"],
        cwd=app,
        text=True,
        capture_output=True,
        env={
            "PATH": "/usr/bin:/bin",
            "HOME": str(tmp_path),
            "HATCH_REF": "-oops",
        },
        check=False,
    )

    assert result.returncode != 0
    assert "HATCH_REF" in result.stderr
    assert "vX.Y.Z" in result.stderr


def test_installer_accepts_a_valid_tag_ref(tmp_path: Path) -> None:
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


def test_runtime_minimums_match_d3() -> None:
    install_sh = INSTALL_SH.read_text(encoding="utf-8")
    install_ps1 = (ROOT / "install.ps1").read_text(encoding="utf-8")
    hatch_ps1 = (ROOT / "hatch.ps1").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    installation = (ROOT / "docs" / "getting-started" / "INSTALLATION.md").read_text(
        encoding="utf-8"
    )

    assert re.search(r"HATCH_MIN_PYTHON_VERSION=3\.10\b", install_sh)
    assert re.search(r"HATCH_MIN_NODE_VERSION=24\b", install_sh)
    assert re.search(r'MinimumPythonVersion\s*=\s*"3\.10"', install_ps1)
    assert re.search(r"MinimumNodeVersion\s*=\s*24\b", install_ps1)
    assert re.search(r'Python\s*=\s*"3\.10"', hatch_ps1)
    assert re.search(r"Node\s*=\s*24\b", hatch_ps1)
    assert "Python 3.10+" in readme
    assert "Node.js 24+" in readme
    assert "Python 3.10+" in installation
    assert "Python 3.12+" in installation


def test_powershell_51_parser_and_token_scan() -> None:
    pwsh = shutil.which("pwsh")
    if not pwsh:
        pytest.skip("pwsh is not available")
    for name in ("install.ps1", "hatch.ps1"):
        path = ROOT / name
        command = (
            f"$errors = $null; "
            f"[System.Management.Automation.Language.Parser]::ParseFile('{path}', "
            "[ref]$null, [ref]$errors) | Out-Null; "
            "if ($errors.Count -gt 0) { $errors | ForEach-Object { Write-Error $_.Message }; exit 1 }"
        )
        result = subprocess.run(
            [pwsh, "-NoLogo", "-NoProfile", "-Command", command],
            text=True,
            capture_output=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        text = path.read_text(encoding="utf-8")
        for token in ("??", "?.", "&&", "||", "-Parallel"):
            assert token not in text, f"{name} contains PowerShell 7 token {token}"
