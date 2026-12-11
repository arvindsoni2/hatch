#!/usr/bin/env python3
"""Generate the GitHub release body with links pinned to the release tag."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "arvindsoni2/hatch"
USAGE = "usage: make_release_body.py <tag>"

INLINE_LINK = re.compile(
    r'(?P<bang>!?)\[(?P<label>[^\]]*)\]'
    r'\((?P<target>[^)\s]+)(?P<title>\s+"[^"]*")?\)'
)
ABSOLUTE_PREFIXES = ("http://", "https://", "mailto:", "#", "//", "data:")


class ReleaseBodyError(Exception):
    """A release-note path cannot be published from this repository."""


def rewrite_target(
    target: str,
    image: bool,
    source_dir: Path,
    root: Path,
    tag: str,
) -> str:
    if target.startswith(ABSOLUTE_PREFIXES):
        return target

    path_part, separator, fragment = target.partition("#")
    path_part = path_part.split("?", 1)[0]
    resolved = (source_dir / path_part).resolve()
    try:
        relative = resolved.relative_to(root.resolve()).as_posix()
    except ValueError as exc:
        raise ReleaseBodyError(f"{path_part} is outside the repository") from exc
    if not resolved.exists():
        raise ReleaseBodyError(f"{path_part} does not exist in the repository")

    encoded = quote(relative, safe="/")
    if image:
        url = f"https://raw.githubusercontent.com/{REPOSITORY}/{tag}/{encoded}"
    else:
        url = f"https://github.com/{REPOSITORY}/blob/{tag}/{encoded}"
    if separator and fragment:
        url = f"{url}#{fragment}"
    return url


def rewrite_markdown(
    text: str,
    source_path: Path,
    root: Path,
    tag: str,
) -> str:
    source_dir = source_path.parent

    def replace(match: re.Match[str]) -> str:
        target = match.group("target")
        url = rewrite_target(
            target,
            image=bool(match.group("bang")),
            source_dir=source_dir,
            root=root,
            tag=tag,
        )
        title = match.group("title") or ""
        return f'{match.group("bang")}[{match.group("label")}]({url}{title})'

    rewritten: list[str] = []
    in_fence = False
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            rewritten.append(line)
            continue
        rewritten.append(line if in_fence else INLINE_LINK.sub(replace, line))
    return "".join(rewritten)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    tag = args[0]
    source = ROOT / "docs" / "releases" / f"{tag}.md"
    output = ROOT / "docs" / "releases" / f"{tag}-github-body.md"
    try:
        text = source.read_text(encoding="utf-8")
        body = rewrite_markdown(text, source, ROOT, tag)
    except (ReleaseBodyError, OSError) as exc:
        print(f"release body failed: {exc}", file=sys.stderr)
        return 1
    output.write_text(body, encoding="utf-8")
    print(f"Wrote {output.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
