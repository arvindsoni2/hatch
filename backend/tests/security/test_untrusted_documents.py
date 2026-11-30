"""H4 untrusted document and content contract."""
from __future__ import annotations

import io
import os
import tempfile
import time
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from docx import Document
from pypdf import PdfWriter
from sqlalchemy import func, select
from starlette.requests import Request as StarletteRequest

from app.models.application import Application, InterviewRound
from app.models.async_job import AsyncJob
from app.models.coach_session import SessionRecording
from app.routers import coach as coach_router
from app.routers import resume as resume_router
from app.schemas.email import GeneratedEmail
from app.services import document_limits
from app.services.coach_session_plan import SessionPlanError, _read_supported_cv
from app.services.document_limits import (
    DocumentLimitError,
    check_docx_archive,
    extract_pdf_text,
    read_docx_member,
)
from app.services.docx_quality_parser import parse_docx_quality
from app.services.email_generator import EmailGenerator
from app.services.email_sender import (
    EmailSender,
    EmailValidationError,
    _validate_header_value,
)
from app.services.tailor_service import _validate_rendered_cv_artifact
from app.schemas.tailor import TailoredCVResult

_DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_PDF_MIME = "application/pdf"
_BIG = 50 * 1024 * 1024


def _valid_docx(path: Path, text: str = "Synthetic candidate CV") -> Path:
    document = Document()
    document.add_paragraph(text)
    document.save(path)
    return path


def _valid_pdf(path: Path, pages: int = 1) -> Path:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=595, height=842)
    with path.open("wb") as output:
        writer.write(output)
    return path


def _add_hatch_cv(path: Path) -> None:
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr(
            "hatch/cv.json",
            TailoredCVResult(summary="Synthetic candidate CV").model_dump_json(),
        )


def _replace_member(path: Path, name: str, payload: bytes) -> None:
    with zipfile.ZipFile(path) as source:
        entries = [(info, source.read(info)) for info in source.infolist()]
    temporary = path.with_suffix(".tmp")
    with zipfile.ZipFile(temporary, "w") as target:
        for info, data in entries:
            target.writestr(info, payload if info.filename == name else data)
    temporary.replace(path)


def _mark_entry_encrypted(path: Path, name: str) -> None:
    data = bytearray(path.read_bytes())
    encoded = name.encode()
    for signature, name_offset, flag_offset in (
        (b"PK\x03\x04", 30, 6),
        (b"PK\x01\x02", 46, 8),
    ):
        index = data.find(signature)
        while index != -1:
            start = index + name_offset
            if data[start:start + len(encoded)] == encoded:
                flags = int.from_bytes(
                    data[index + flag_offset:index + flag_offset + 2], "little"
                ) | 0x1
                data[index + flag_offset:index + flag_offset + 2] = flags.to_bytes(2, "little")
                break
            index = data.find(signature, index + 4)
    path.write_bytes(data)


def _unsafe_docx(path: Path, kind: str) -> Path:
    _valid_docx(path)
    _add_hatch_cv(path)
    if kind == "entries":
        with zipfile.ZipFile(path, "a") as archive:
            for index in range(512):
                archive.writestr(f"extra-{index}.xml", "x")
    elif kind == "total":
        block = os.urandom(1024 * 1024) + b"\x00" * (7 * 1024 * 1024)
        with zipfile.ZipFile(path, "a", compression=zipfile.ZIP_DEFLATED) as archive:
            for index in range(7):
                archive.writestr(f"extra-{index}.bin", block)
    elif kind == "ratio":
        with zipfile.ZipFile(path, "a", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("extra.bin", b"x" * (2 * 1024 * 1024))
    elif kind == "encrypted":
        with zipfile.ZipFile(path, "a") as archive:
            archive.writestr("extra.bin", "x")
        _mark_entry_encrypted(path, "extra.bin")
    elif kind == "dotdot":
        with zipfile.ZipFile(path, "a") as archive:
            archive.writestr("../outside.xml", "x")
    elif kind in {"utf16", "utf32"}:
        xml = (
            '<?xml version="1.0" encoding="UTF-16"?>'
            "<!DOCTYPE w:document>"
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body><w:p><w:r><w:t>Synthetic</w:t></w:r></w:p></w:body></w:document>"
        )
        encoding = "utf-16" if kind == "utf16" else "utf-32"
        _replace_member(path, "word/document.xml", xml.encode(encoding))
    elif kind in {"doctype", "entity"}:
        with zipfile.ZipFile(path) as archive:
            xml = archive.read("word/document.xml")
        declaration = b"<!DOCTYPE w:document>"
        if kind == "entity":
            declaration = b'<!DOCTYPE w:document [<!ENTITY custom "value">]>'
        marker = xml.find(b"?>")
        if marker == -1:
            raise AssertionError("missing XML declaration")
        _replace_member(path, "word/document.xml", xml[:marker + 2] + declaration + xml[marker + 2:])
    else:
        raise AssertionError(kind)
    return path


@pytest.fixture(scope="module")
def bombs(tmp_path_factory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("h4-docx")
    return {kind: _unsafe_docx(root / f"{kind}.docx", kind) for kind in (
        "entries", "total", "ratio", "encrypted", "dotdot", "doctype", "entity",
        "utf16", "utf32"
    )}


def _call_entry(entry: str, path: Path) -> None:
    if entry == "resume":
        with patch("docx.Document", side_effect=AssertionError("parsed")):
            resume_router._extract_text_from_docx(str(path))
    elif entry == "quality":
        with patch(
            "app.services.docx_quality_parser.ElementTree.fromstring",
            side_effect=AssertionError("parsed"),
        ):
            parse_docx_quality(str(path))
    elif entry == "staged":
        with patch(
            "app.services.tailor_service.ElementTree.fromstring",
            side_effect=AssertionError("parsed"),
        ):
            _validate_rendered_cv_artifact(
                str(path), path.stat().st_size, TailoredCVResult(summary="Synthetic")
            )
    elif entry == "runtime":
        from app.runtime_bindings.migration.cv_tailor import read_artifact_cv

        read_artifact_cv(str(path))
    elif entry == "coach_plan":
        with patch("docx.Document", wraps=Document) as parser:
            _read_supported_cv(str(path), managed_cv_roots=(path.parent,))
            assert parser.call_count == 0
    else:
        raise AssertionError(entry)


def _expected_error(entry: str) -> type[BaseException]:
    if entry == "staged":
        return ValueError
    if entry == "coach_plan":
        return SessionPlanError
    return DocumentLimitError


_ENTRIES = ["resume", "quality", "staged", "runtime", "coach_plan"]
_ATTACKS = ["entries", "total", "ratio", "encrypted", "dotdot", "doctype", "utf16", "utf32"]


@pytest.mark.parametrize("kind", _ATTACKS)
@pytest.mark.parametrize("entry", _ENTRIES)
def test_docx_attack_is_rejected_at_each_entry(
    entry: str, kind: str, bombs: dict[str, Path]
) -> None:
    path = bombs[kind]

    with pytest.raises(_expected_error(entry)):
        _call_entry(entry, path)


def test_entity_declaration_is_rejected_before_xml_parse(bombs: dict[str, Path]) -> None:
    with pytest.raises(DocumentLimitError):
        _call_entry("quality", bombs["entity"])


def test_valid_docx_still_parses_at_each_entry(tmp_path: Path) -> None:
    path = _valid_docx(tmp_path / "valid.docx", "Synthetic candidate CV")
    assert "Synthetic candidate CV" in resume_router._extract_text_from_docx(str(path))
    assert "Synthetic candidate CV" in parse_docx_quality(str(path))["text"]
    _validate_rendered_cv_artifact(
        str(path),
        path.stat().st_size,
        TailoredCVResult(summary="Synthetic candidate CV"),
    )
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr(
            "hatch/cv.json",
            TailoredCVResult(summary="Synthetic candidate CV").model_dump_json(),
        )
    from app.runtime_bindings.migration.cv_tailor import read_artifact_cv

    assert read_artifact_cv(str(path)).summary == "Synthetic candidate CV"
    assert "Synthetic candidate CV" in _read_supported_cv(
        str(path), managed_cv_roots=(tmp_path,)
    )


def test_valid_pdf_still_parses(tmp_path: Path) -> None:
    path = _valid_pdf(tmp_path / "valid.pdf")
    assert isinstance(resume_router._extract_text_from_pdf(str(path)), str)
    assert isinstance(extract_pdf_text(str(path)), str)


def test_pdf_page_limit_is_rejected(tmp_path: Path) -> None:
    path = _valid_pdf(tmp_path / "pages.pdf", pages=51)
    with pytest.raises(DocumentLimitError):
        extract_pdf_text(str(path))


def test_pdf_character_limit_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(document_limits, "MAX_PDF_CHARS", -1)
    path = _valid_pdf(tmp_path / "chars.pdf")

    with pytest.raises(DocumentLimitError):
        extract_pdf_text(str(path))


def test_encrypted_pdf_is_rejected(tmp_path: Path) -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    writer.encrypt("")
    path = tmp_path / "encrypted.pdf"
    with path.open("wb") as output:
        writer.write(output)

    with pytest.raises(DocumentLimitError):
        extract_pdf_text(str(path))


def test_pdf_timeout_is_bounded(tmp_path: Path) -> None:
    path = tmp_path / "slow.pdf"
    os.mkfifo(path)

    started = time.monotonic()
    with pytest.raises(DocumentLimitError):
        extract_pdf_text(str(path), timeout_seconds=0.2)
    assert time.monotonic() - started < 3


@pytest.mark.asyncio
async def test_resume_upload_removes_its_temp_file_on_rejection(
    client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    temp_root = tmp_path / "tmp"
    temp_root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp_root))
    monkeypatch.setattr(resume_router, "_data_dir", lambda: tmp_path / "data")
    monkeypatch.setattr("app.services.resume_store.save_resume_text", lambda *_: None)
    payload = bombs_for_upload(tmp_path)

    response = await await_client_post(client, payload)

    assert response.status_code == 422
    assert list(temp_root.iterdir()) == []


def bombs_for_upload(tmp_path: Path) -> bytes:
    path = _unsafe_docx(tmp_path / "upload.docx", "doctype")
    return path.read_bytes()


async def await_client_post(client, payload: bytes):
    return await client.post(
        "/api/resume/upload",
        files={"file": ("resume.docx", io.BytesIO(payload), _DOCX_MIME)},
    )


@pytest.mark.asyncio
async def test_resume_upload_success_removes_its_temp_file(
    client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    temp_root = tmp_path / "tmp"
    temp_root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp_root))
    monkeypatch.setattr(resume_router, "_data_dir", lambda: tmp_path / "data")
    monkeypatch.setattr("app.services.resume_store.save_resume_text", lambda *_: None)
    monkeypatch.setattr(
        resume_router,
        "_extract_text_from_docx",
        lambda _path: "Synthetic candidate CV",
    )
    monkeypatch.setattr(
        resume_router,
        "_heuristic_cv",
        lambda _text: {
            "personal": {"full_name": "Synthetic Candidate"},
            "experience": [{"role": "Engineer"}],
        },
    )
    monkeypatch.setattr(resume_router, "_is_complete_parse", lambda _parsed: True)
    payload = _valid_docx(tmp_path / "success.docx").read_bytes()

    response = await client.post(
        "/api/resume/upload",
        files={"file": ("resume.docx", io.BytesIO(payload), _DOCX_MIME)},
    )

    assert response.status_code == 200
    assert list(temp_root.iterdir()) == []


def test_read_docx_member_has_a_hard_byte_bound(tmp_path: Path) -> None:
    path = _valid_docx(tmp_path / "bounded.docx")

    with check_docx_archive(path) as archive:
        with pytest.raises(DocumentLimitError):
            read_docx_member(archive, "word/document.xml", 1)


@pytest.mark.asyncio
async def test_resume_pdf_limit_removes_its_temp_file(
    client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    temp_root = tmp_path / "tmp"
    temp_root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp_root))
    monkeypatch.setattr(resume_router, "_data_dir", lambda: tmp_path / "data")
    monkeypatch.setattr(
        resume_router,
        "_extract_text_from_pdf",
        lambda _path: (_ for _ in ()).throw(DocumentLimitError()),
    )

    response = await client.post(
        "/api/resume/upload",
        files={"file": ("resume.pdf", io.BytesIO(b"%PDF-1.7\n%%EOF\n"), _PDF_MIME)},
    )

    assert response.status_code == 422
    assert list(temp_root.iterdir()) == []


# ---------------------------------------------------------------------------
# Bounded legacy audio
# ---------------------------------------------------------------------------


class _TrackedAudio:
    def __init__(self, payload: bytes) -> None:
        self.payload = payload
        self.requested: int | None = None

    async def read(self, size: int = -1) -> bytes:
        self.requested = size
        return self.payload[:size]


@pytest.mark.asyncio
async def test_legacy_audio_read_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(coach_router, "_MAX_AUDIO_BYTES", 3)
    audio = _TrackedAudio(b"abcd")

    with pytest.raises(coach_router.HTTPException) as error:
        await coach_router._read_audio_bounded(audio)

    assert error.value.status_code == 413
    assert audio.requested == 4


def test_legacy_audio_rejects_oversized_content_length(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(coach_router, "_MAX_AUDIO_BYTES", 3)
    monkeypatch.setattr(coach_router, "_MAX_AUDIO_REQUEST_BYTES", 4)
    request = SimpleNamespace(headers={"content-length": "5"})

    with pytest.raises(coach_router.HTTPException) as error:
        coach_router._reject_oversized_content_length(request)

    assert error.value.status_code == 413


@pytest.mark.asyncio
async def test_legacy_audio_rejects_oversized_content_length_before_form(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fail_if_form_is_parsed(_request):
        raise AssertionError("multipart form parsing must not run")

    monkeypatch.setattr(StarletteRequest, "form", fail_if_form_is_parsed)

    response = await client.post(
        f"/api/coach/sessions/{uuid.uuid4()}/submit-audio",
        headers={"content-length": str(10**9)},
        data={"question_id": str(uuid.uuid4())},
        files={"audio": ("answer.wav", b"abcd", "audio/wav")},
    )

    assert response.status_code == 413


@pytest.mark.asyncio
async def test_legacy_audio_over_limit_has_no_side_effects(
    client, db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(coach_router, "_MAX_AUDIO_BYTES", 3)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))

    response = await client.post(
        f"/api/coach/sessions/{uuid.uuid4()}/submit-audio",
        data={"question_id": str(uuid.uuid4())},
        files={"audio": ("answer.wav", b"abcd", "audio/wav")},
    )

    assert response.status_code == 413
    assert not (tmp_path / "recordings").exists()
    assert await db_session.scalar(select(func.count(AsyncJob.id))) == 0
    assert await db_session.scalar(select(func.count(SessionRecording.id))) == 0


# ---------------------------------------------------------------------------
# Email and iCal
# ---------------------------------------------------------------------------


def test_email_html_escapes_untrusted_body_and_keeps_breaks() -> None:
    generator = EmailGenerator(MagicMock())
    generator._profile = {
        "personal": {"full_name": "Synthetic Candidate"},
        "professional_links": {},
    }
    email = GeneratedEmail(
        email_type="custom",
        subject="<script>alert(1)</script>",
        greeting="Dear <b>Team</b>,",
        body="<img src=x onerror=alert(1)>\nSecond line",
        sign_off="Regards",
    )

    html = generator.render_html(email)

    assert "&lt;script&gt;" in html
    assert "&lt;img" in html
    assert "<script>" not in html
    assert "<img" not in html
    assert "<br>" in html
    assert "Second line" in html


def test_email_html_drops_non_http_links() -> None:
    generator = EmailGenerator(MagicMock())
    generator._profile = {
        "personal": {"full_name": "Synthetic Candidate"},
        "professional_links": {
            "linkedin_url": "javascript:alert(1)",
            "portfolio_url": "https://example.test/portfolio",
        },
    }

    html = generator.render_html(
        GeneratedEmail(
            email_type="custom",
            subject="Subject",
            greeting="Hello",
            body="Body",
            sign_off="Regards",
        )
    )

    assert "javascript:" not in html
    assert "https://example.test/portfolio" in html


def _follow_up_email(**overrides) -> SimpleNamespace:
    values = {
        "id": "synthetic-email",
        "recipient_email": "recipient@example.test",
        "subject": "Synthetic subject",
        "body_plain": "Synthetic body",
        "body_html": "<p>Synthetic body</p>",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_header_value_rejects_crlf_and_nul() -> None:
    for value in ("subject\r\nBcc: attacker@example.test", "subject\x00tail"):
        with pytest.raises(EmailValidationError):
            _validate_header_value("subject", value)


@pytest.mark.asyncio
async def test_smtp_rejects_header_line_breaks_before_send(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.services.email_sender.settings.SMTP_USER", "sender@example.test")
    monkeypatch.setattr("app.services.email_sender.settings.SMTP_PASS", "secret")
    sender = EmailSender()
    sender._check_rate_limits = AsyncMock()
    email = _follow_up_email(subject="Subject\r\nBcc: attacker@example.test")

    with (
        patch("aiosmtplib.send", new=AsyncMock()) as send,
        pytest.raises(EmailValidationError),
    ):
        await sender.send_smtp(email, MagicMock())

    send.assert_not_called()


@pytest.mark.asyncio
async def test_smtp_rejects_recipient_line_breaks_before_send(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.services.email_sender.settings.SMTP_USER", "sender@example.test")
    monkeypatch.setattr("app.services.email_sender.settings.SMTP_PASS", "secret")
    sender = EmailSender()
    sender._check_rate_limits = AsyncMock()
    email = _follow_up_email(recipient_email="recipient@example.test\r\nBcc: attacker@example.test")

    with (
        patch("aiosmtplib.send", new=AsyncMock()) as send,
        pytest.raises(EmailValidationError),
    ):
        await sender.send_smtp(email, MagicMock())

    send.assert_not_called()


def test_mailto_rejects_multiple_recipients() -> None:
    sender = EmailSender()
    email = _follow_up_email(recipient_email="one@example.test, two@example.test")

    with pytest.raises(EmailValidationError):
        sender.generate_mailto_link(email)


def test_mailto_rejects_header_line_breaks() -> None:
    sender = EmailSender()
    email = _follow_up_email(subject="Subject\nBcc: attacker@example.test")

    with pytest.raises(EmailValidationError):
        sender.generate_mailto_link(email)


@pytest.mark.asyncio
async def test_ical_crlf_cannot_add_a_property_or_event(client, db_session) -> None:
    application_id = str(uuid.uuid4())
    interview_id = str(uuid.uuid4())
    db_session.add(
        Application(id=application_id, status="discovered", priority="normal")
    )
    db_session.add(
        InterviewRound(
            id=interview_id,
            application_id=application_id,
            round_number=1,
            type="video",
            scheduled_at=datetime.now(timezone.utc),
            location="Room 1\r\nATTENDEE:mailto:attacker@example.test",
            interviewer_name="Interviewer\r\nSUMMARY:Injected",
            prep_notes="Prepare\nBEGIN:VEVENT\nSUMMARY:Injected",
            status="scheduled",
        )
    )
    await db_session.commit()

    response = await client.get(f"/api/v2/interviews/{interview_id}/ical")

    assert response.status_code == 200
    payload = response.text
    assert sum(1 for line in payload.splitlines() if line == "BEGIN:VEVENT") == 1
    assert not any(
        line.startswith(("ATTENDEE:", "SUMMARY:Injected"))
        for line in payload.splitlines()
        if not line.startswith(" ")
    )
    assert "\r\nATTENDEE:mailto:attacker@example.test" not in payload
    assert "\r\nSUMMARY:Injected" not in payload

    from icalendar import Calendar

    calendar = Calendar.from_ical(payload)
    events = [item for item in calendar.walk() if item.name == "VEVENT"]
    assert len(events) == 1
    assert "ATTENDEE:mailto:attacker@example.test" in str(events[0].get("location"))
    assert "BEGIN:VEVENT" in str(events[0].get("description"))
