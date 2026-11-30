"""Shared, content-free limits for untrusted DOCX and PDF documents."""
from __future__ import annotations

import multiprocessing
import re
import zipfile
from pathlib import Path


MAX_DOCX_ENTRIES = 512
MAX_DOCX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_DOCX_COMPRESSION_RATIO = 100
MAX_DOCX_XML_BYTES = 10 * 1024 * 1024
MAX_DOCX_JSON_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 50
MAX_PDF_CHARS = 2_000_000
PDF_TIMEOUT_SECONDS = 10.0

_DRIVE_LETTER_RE = re.compile(r"^[A-Za-z]:")
_XML_SUFFIXES = (".xml", ".rels")


class DocumentLimitError(ValueError):
    """A content-free document limit or archive-structure failure."""

    def __init__(self) -> None:
        super().__init__("document_rejected")


def _safe_member_name(name: str) -> bool:
    if not isinstance(name, str) or not name or "\x00" in name:
        return False
    normalized = name.replace("\\", "/")
    if normalized.startswith("/") or _DRIVE_LETTER_RE.match(normalized):
        return False
    return all(part != ".." for part in normalized.split("/"))


def check_docx_archive(path: str | Path) -> zipfile.ZipFile:
    """Open a DOCX archive and validate its structure before any XML parse."""
    try:
        archive = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile):
        raise DocumentLimitError() from None

    try:
        entries = archive.infolist()
        if len(entries) > MAX_DOCX_ENTRIES:
            raise DocumentLimitError()
        if sum(entry.file_size for entry in entries) > MAX_DOCX_UNCOMPRESSED_BYTES:
            raise DocumentLimitError()
        for entry in entries:
            if entry.flag_bits & 0x1:
                raise DocumentLimitError()
            if not _safe_member_name(entry.filename):
                raise DocumentLimitError()
            if entry.compress_size == 0:
                if entry.file_size:
                    raise DocumentLimitError()
            elif entry.file_size > entry.compress_size * MAX_DOCX_COMPRESSION_RATIO:
                raise DocumentLimitError()
        return archive
    except BaseException:
        archive.close()
        raise


def read_docx_member(archive: zipfile.ZipFile, name: str, max_bytes: int) -> bytes:
    """Read one member with a hard byte bound and reject XML declarations."""
    if max_bytes < 0:
        raise DocumentLimitError()
    try:
        info = archive.getinfo(name)
    except KeyError:
        raise DocumentLimitError() from None
    if info.file_size > max_bytes:
        raise DocumentLimitError()
    try:
        with archive.open(info) as handle:
            data = handle.read(max_bytes + 1)
    except (OSError, RuntimeError, zipfile.BadZipFile):
        raise DocumentLimitError() from None
    if len(data) > max_bytes:
        raise DocumentLimitError()
    if name.casefold().endswith(_XML_SUFFIXES):
        if b"\x00" in data or data.startswith(
            (b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff", b"\xff\xfe", b"\xfe\xff")
        ):
            raise DocumentLimitError()
        upper = data.upper()
        if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
            raise DocumentLimitError()
    return data


def _pdf_extract_child(
    path: str,
    max_pages: int,
    max_chars: int,
    connection,
) -> None:
    try:
        from pypdf import PdfReader  # type: ignore  # noqa: PLC0415

        reader = PdfReader(path)
        if reader.is_encrypted:
            raise DocumentLimitError()
        pages = reader.pages
        if len(pages) > max_pages:
            raise DocumentLimitError()
        chunks: list[str] = []
        total = 0
        for page in pages:
            text = page.extract_text() or ""
            total += len(text)
            if total > max_chars:
                raise DocumentLimitError()
            chunks.append(text)
        connection.send(("ok", "\n".join(chunks)))
    except BaseException:
        try:
            connection.send(("error", ""))
        except Exception:
            pass
    finally:
        try:
            connection.close()
        except Exception:
            pass


def extract_pdf_text(
    path: str | Path, *, timeout_seconds: float = PDF_TIMEOUT_SECONDS
) -> str:
    """Extract PDF text in a child process with page, character and time bounds."""
    try:
        context = multiprocessing.get_context("forkserver")
    except ValueError:
        context = multiprocessing.get_context("spawn")
    receive, send = context.Pipe(duplex=False)
    process = context.Process(
        target=_pdf_extract_child,
        args=(str(path), MAX_PDF_PAGES, MAX_PDF_CHARS, send),
        daemon=True,
    )
    try:
        process.start()
    except OSError:
        receive.close()
        send.close()
        raise DocumentLimitError() from None
    send.close()
    try:
        if not receive.poll(timeout_seconds):
            raise DocumentLimitError()
        try:
            status, payload = receive.recv()
        except EOFError:
            raise DocumentLimitError() from None
    finally:
        receive.close()
        if process.is_alive():
            process.terminate()
        process.join(5)
        if process.is_alive():
            process.kill()
            process.join(5)
    if status != "ok":
        raise DocumentLimitError()
    return payload
