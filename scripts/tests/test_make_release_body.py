"""Release-body link rewriting tests."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "make_release_body.py"
SPEC = importlib.util.spec_from_file_location("make_release_body", SCRIPT)
assert SPEC and SPEC.loader
RELEASE_BODY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RELEASE_BODY)

ROOT = Path(__file__).resolve().parents[2]
TAG = "v0.20.0"


def notes(tmp_path: Path) -> Path:
    source = tmp_path / "docs" / "releases" / "v0.20.0.md"
    source.parent.mkdir(parents=True)
    return source


def write(path: Path, text: str = "content") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def rewrite(tmp_path: Path, markdown: str, source: Path) -> str:
    return RELEASE_BODY.rewrite_markdown(markdown, source, tmp_path, TAG)


def test_relative_link_becomes_blob_url(tmp_path: Path) -> None:
    source = notes(tmp_path)
    write(tmp_path / "docs" / "operations" / "OPERATIONS.md")

    result = rewrite(tmp_path, "[Operations](../operations/OPERATIONS.md)", source)

    assert result == (
        "[Operations](https://github.com/arvindsoni2/hatch/blob/"
        "v0.20.0/docs/operations/OPERATIONS.md)"
    )


def test_image_becomes_raw_url(tmp_path: Path) -> None:
    source = notes(tmp_path)
    write(tmp_path / "docs" / "visual-evidence" / "readme" / "readiness-dark.png")

    result = rewrite(tmp_path, "![Readiness](../visual-evidence/readme/readiness-dark.png)", source)

    assert result == (
        "![Readiness](https://raw.githubusercontent.com/arvindsoni2/hatch/"
        "v0.20.0/docs/visual-evidence/readme/readiness-dark.png)"
    )


def test_parent_paths_resolve_from_the_notes_directory(tmp_path: Path) -> None:
    source = notes(tmp_path)
    write(tmp_path / "docs" / "getting-started" / "INSTALLATION.md")

    result = rewrite(tmp_path, "[Install](../getting-started/INSTALLATION.md#linux)", source)

    assert result == (
        "[Install](https://github.com/arvindsoni2/hatch/blob/"
        "v0.20.0/docs/getting-started/INSTALLATION.md#linux)"
    )


def test_anchor_is_untouched(tmp_path: Path) -> None:
    source = notes(tmp_path)

    result = rewrite(tmp_path, "[Top](#top)", source)

    assert result == "[Top](#top)"


def test_absolute_url_is_untouched(tmp_path: Path) -> None:
    source = notes(tmp_path)

    result = rewrite(tmp_path, "[GitHub](https://github.com/arvindsoni2/hatch)", source)

    assert result == "[GitHub](https://github.com/arvindsoni2/hatch)"


def test_missing_path_fails(tmp_path: Path) -> None:
    source = notes(tmp_path)

    with pytest.raises(RELEASE_BODY.ReleaseBodyError, match="does not exist"):
        rewrite(tmp_path, "[Missing](../missing.md)", source)
