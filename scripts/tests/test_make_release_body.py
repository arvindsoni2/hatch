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

TAG = "v0.30.0"


def notes(tmp_path: Path) -> Path:
    source = tmp_path / "docs" / "releases" / "v0.30.0.md"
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
        "v0.30.0/docs/operations/OPERATIONS.md)"
    )


def test_image_becomes_raw_url(tmp_path: Path) -> None:
    source = notes(tmp_path)
    write(tmp_path / "docs" / "visual-evidence" / "readme" / "readiness-dark.png")

    result = rewrite(tmp_path, "![Readiness](../visual-evidence/readme/readiness-dark.png)", source)

    assert result == (
        "![Readiness](https://raw.githubusercontent.com/arvindsoni2/hatch/"
        "v0.30.0/docs/visual-evidence/readme/readiness-dark.png)"
    )


def test_parent_paths_resolve_from_the_notes_directory(tmp_path: Path) -> None:
    source = notes(tmp_path)
    write(tmp_path / "docs" / "getting-started" / "INSTALLATION.md")

    result = rewrite(tmp_path, "[Install](../getting-started/INSTALLATION.md#linux)", source)

    assert result == (
        "[Install](https://github.com/arvindsoni2/hatch/blob/"
        "v0.30.0/docs/getting-started/INSTALLATION.md#linux)"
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


def test_main_requires_a_tag(capsys: pytest.CaptureFixture[str]) -> None:
    assert RELEASE_BODY.main([]) == 2
    assert "usage: make_release_body.py <tag>" in capsys.readouterr().err


def test_main_rejects_extra_arguments(capsys: pytest.CaptureFixture[str]) -> None:
    assert RELEASE_BODY.main(["v0.30.0", "extra"]) == 2
    assert "usage: make_release_body.py <tag>" in capsys.readouterr().err


def test_path_outside_repository_fails(tmp_path: Path) -> None:
    source = notes(tmp_path)
    outside = tmp_path.parent / "outside-repair-cycle-1.md"
    write(outside)

    with pytest.raises(RELEASE_BODY.ReleaseBodyError, match="outside the repository"):
        rewrite(tmp_path, "[Outside](../../../outside-repair-cycle-1.md)", source)


def test_links_inside_code_fences_are_untouched(tmp_path: Path) -> None:
    source = notes(tmp_path)
    markdown = "```markdown\n[x](../missing.md)\n```\n"

    assert rewrite(tmp_path, markdown, source) == markdown


def test_link_title_is_preserved(tmp_path: Path) -> None:
    source = notes(tmp_path)
    write(tmp_path / "docs" / "operations" / "OPERATIONS.md")

    result = rewrite(
        tmp_path,
        '[Ops](../operations/OPERATIONS.md "Operations guide")',
        source,
    )

    assert result == (
        '[Ops](https://github.com/arvindsoni2/hatch/blob/'
        'v0.30.0/docs/operations/OPERATIONS.md "Operations guide")'
    )


def test_path_with_space_is_percent_encoded(tmp_path: Path) -> None:
    source = notes(tmp_path)
    write(tmp_path / "docs" / "operations" / "Release Notes.md")

    url = RELEASE_BODY.rewrite_target(
        "../operations/Release Notes.md",
        image=False,
        source_dir=source.parent,
        root=tmp_path,
        tag=TAG,
    )

    assert url == (
        "https://github.com/arvindsoni2/hatch/blob/"
        "v0.30.0/docs/operations/Release%20Notes.md"
    )


def test_mailto_is_untouched(tmp_path: Path) -> None:
    source = notes(tmp_path)
    markdown = "[Mail](mailto:someone@example.com)"

    assert rewrite(tmp_path, markdown, source) == markdown


def test_committed_body_matches_generated(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[2]
    source = root / "docs" / "releases" / "v0.30.0.md"
    committed = root / "docs" / "releases" / "v0.30.0-github-body.md"

    generated = RELEASE_BODY.rewrite_markdown(
        source.read_text(encoding="utf-8"),
        source,
        root,
        TAG,
    )

    assert generated == committed.read_text(encoding="utf-8")
