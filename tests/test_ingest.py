from __future__ import annotations

import fitz
import pytest

from app.ingest import extract_resume
from app.errors import AppError


def test_real_two_page_text_layer_pdf_extracts() -> None:
    from pathlib import Path

    data_dir = Path(__file__).resolve().parent.parent / "test_data"
    raw = (data_dir / "resumes" / "rohan_verma_fde.pdf").read_bytes()
    assert raw.startswith(b"%PDF-")
    text, fmt = extract_resume(raw, "rohan_verma_fde.pdf")
    assert fmt == "pdf"
    assert len(text) > 800
    assert "ROHAN VERMA" in text
    assert "Python, REST APIs" in text
    assert "WORK EXPERIENCE" in text
    assert "SELECTED PROJECTS" in text


def test_real_pdf_has_two_pages_and_extractable_text() -> None:
    from pathlib import Path

    data_dir = Path(__file__).resolve().parent.parent / "test_data"
    doc = fitz.open(data_dir / "resumes" / "rohan_verma_fde.pdf")
    try:
        assert doc.page_count == 2
        assert all(page.get_text().strip() for page in doc)
    finally:
        doc.close()


def test_plain_text_resume_extracts_utf8() -> None:
    raw = "JOSÉ EXAMPLE\nBuilt Python tools that reduced reporting time by 40%.".encode("utf-8")
    text, fmt = extract_resume(raw, "resume.TXT")
    assert fmt == "txt"
    assert "JOSÉ EXAMPLE" in text
    assert "Python" in text


def test_utf8_bom_and_crlf_supported() -> None:
    raw = b"\xef\xbb\xbfBuilt a Python tool.\r\nReduced review time by 40%.\r\n"
    text, fmt = extract_resume(raw, "resume.txt")
    assert fmt == "txt"
    assert "\r" not in text
    assert "Built a Python tool." in text


def test_utf16_bom_text_supported() -> None:
    raw = "Built a Python tool that reduced review time by 40%.".encode("utf-16")
    text, fmt = extract_resume(raw, "resume.txt")
    assert fmt == "txt"
    assert "Python" in text


@pytest.mark.parametrize(
    ("name", "expected_code", "expected_status"),
    [
        ("empty_resume.txt", "empty_resume", 422),
        ("whitespace_resume.txt", "empty_resume", 422),
        ("scanned_resume.pdf", "scanned_pdf_no_text", 422),
        ("corrupt_resume.pdf", "invalid_pdf", 422),
        ("masqueraded.pdf", "invalid_pdf", 422),
        ("encrypted_resume.pdf", "encrypted_pdf", 422),
        ("binary_resume.txt", "unreadable_text", 422),
        ("not_a_resume.docx", "unsupported_file_type", 415),
    ],
)
def test_edge_fixture_codes(data_dir, name, expected_code, expected_status) -> None:
    raw = (data_dir / "edge" / name).read_bytes()
    with pytest.raises(AppError) as caught:
        extract_resume(raw, name)
    assert caught.value.code == expected_code
    assert caught.value.status_code == expected_status
    assert caught.value.field == "resume"
    assert caught.value.message


def test_scanned_fixture_is_genuinely_image_only() -> None:
    from pathlib import Path

    data_dir = Path(__file__).resolve().parent.parent / "test_data"
    doc = fitz.open(data_dir / "edge" / "scanned_resume.pdf")
    try:
        assert doc.page_count == 1
        assert doc[0].get_text().strip() == ""
        assert len(doc[0].get_images(full=True)) >= 1
    finally:
        doc.close()


def test_encrypted_fixture_really_needs_password() -> None:
    from pathlib import Path

    data_dir = Path(__file__).resolve().parent.parent / "test_data"
    doc = fitz.open(data_dir / "edge" / "encrypted_resume.pdf")
    try:
        assert doc.needs_pass
    finally:
        doc.close()


def test_empty_pdf_with_blank_pages_is_not_scored() -> None:
    doc = fitz.open()
    doc.new_page()
    doc.new_page()
    raw = doc.tobytes()
    doc.close()
    with pytest.raises(AppError) as caught:
        extract_resume(raw, "blank.pdf")
    assert caught.value.code == "scanned_pdf_no_text"


def test_invalid_utf8_text_rejected() -> None:
    with pytest.raises(AppError) as caught:
        extract_resume(b"\x80\x81\x82\x83plain-ish", "bad.txt")
    assert caught.value.code == "unreadable_text"


def test_nul_in_otherwise_valid_text_rejected() -> None:
    with pytest.raises(AppError) as caught:
        extract_resume(b"Python\x00SQL\x00REST APIs", "bad.txt")
    assert caught.value.code == "unreadable_text"


def test_no_suffix_or_wrong_extension_rejected() -> None:
    for name in ("resume", "resume.doc", "resume.png", "resume.md", "resume.rtf"):
        with pytest.raises(AppError) as caught:
            extract_resume(b"Python SQL REST APIs automation", name)
        assert caught.value.code == "unsupported_file_type"


def test_oversize_resume_rejected_before_parsing() -> None:
    raw = b"x" * (5 * 1024 * 1024 + 1)
    with pytest.raises(AppError) as caught:
        extract_resume(raw, "huge.txt")
    assert caught.value.code == "resume_too_large"
    assert caught.value.status_code == 413


def test_pdf_over_25_pages_rejected() -> None:
    doc = fitz.open()
    for number in range(26):
        page = doc.new_page()
        page.insert_text((72, 72), f"Synthetic page {number + 1}: Python, SQL and REST APIs experience.")
    raw = doc.tobytes()
    doc.close()
    with pytest.raises(AppError) as caught:
        extract_resume(raw, "long.pdf")
    assert caught.value.code == "pdf_too_many_pages"
    assert caught.value.status_code == 422


def test_pdf_exactly_25_pages_accepted() -> None:
    doc = fitz.open()
    for number in range(25):
        page = doc.new_page()
        page.insert_text((72, 72), f"Synthetic page {number + 1}: Python, SQL and REST APIs experience.")
    raw = doc.tobytes()
    doc.close()
    text, fmt = extract_resume(raw, "twentyfive.pdf")
    assert fmt == "pdf"
    assert "Synthetic page 25" in text


def test_pdf_header_but_garbage_body_rejected() -> None:
    with pytest.raises(AppError) as caught:
        extract_resume(b"%PDF-1.7\nnot a real pdf at all\n%%EOF", "fake.pdf")
    assert caught.value.code == "invalid_pdf"
