"""Resume file validation and text extraction (PDF text layer or plain text)."""
from __future__ import annotations

from pathlib import Path
import unicodedata

import fitz  # PyMuPDF

from app.config import (
    ALLOWED_RESUME_SUFFIXES,
    MAX_PDF_PAGES,
    MAX_RESUME_BYTES,
    MIN_PDF_ALNUM,
)
from app.errors import AppError
from app.engine.text import normalize_newlines


def _unreadable() -> AppError:
    return AppError(
        "unreadable_text",
        "This file doesn't look like readable plain text. Upload a UTF-8 .txt file or a text-based PDF.",
        status_code=422,
        field="resume",
    )


def _extract_text_file(data: bytes) -> str:
    if b"\x00" in data[:4] and data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            text = data.decode("utf-16")
        except (UnicodeDecodeError, UnicodeError) as exc:
            raise _unreadable() from exc
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise _unreadable() from exc
    if "\x00" in text:
        raise _unreadable()
    non_ws = [ch for ch in text if not ch.isspace()]
    if non_ws:
        controls = sum(1 for ch in non_ws if unicodedata.category(ch) == "Cc")
        if controls / len(non_ws) > 0.01:
            raise _unreadable()
    if not text.strip():
        raise AppError(
            "empty_resume",
            "This text file is empty. Upload a resume with your experience, skills, or projects.",
            status_code=422,
            field="resume",
        )
    return normalize_newlines(text)


def _extract_pdf(data: bytes) -> str:
    if not data.lstrip().startswith(b"%PDF-"):
        raise AppError(
            "invalid_pdf",
            "We couldn't open this PDF. It may be damaged or not a real PDF — try exporting it again or upload a .txt version.",
            status_code=422,
            field="resume",
        )
    doc = None
    try:
        doc = fitz.open(stream=data, filetype="pdf")
        if getattr(doc, "needs_pass", False):
            raise AppError(
                "encrypted_pdf",
                "This PDF is password-protected. Remove the password, export a fresh PDF, or upload a .txt version.",
                status_code=422,
                field="resume",
            )
        if doc.page_count <= 0:
            raise AppError(
                "invalid_pdf",
                "We couldn't open this PDF. It may be damaged or not a real PDF — try exporting it again or upload a .txt version.",
                status_code=422,
                field="resume",
            )
        if doc.page_count > MAX_PDF_PAGES:
            raise AppError(
                "pdf_too_many_pages",
                f"This PDF has more than {MAX_PDF_PAGES} pages. Upload a concise resume of up to {MAX_PDF_PAGES} pages.",
                status_code=422,
                field="resume",
            )
        parts: list[str] = []
        for page in doc:
            parts.append(page.get_text("text", sort=True))
        text = normalize_newlines("\n\n".join(parts))
    except AppError:
        raise
    except Exception as exc:  # PyMuPDF raises several parser-specific types
        raise AppError(
            "invalid_pdf",
            "We couldn't open this PDF. It may be damaged or not a real PDF — try exporting it again or upload a .txt version.",
            status_code=422,
            field="resume",
        ) from exc
    finally:
        if doc is not None:
            try:
                doc.close()
            except Exception:
                pass

    alnum = sum(1 for ch in text if ch.isalnum())
    if alnum < MIN_PDF_ALNUM:
        raise AppError(
            "scanned_pdf_no_text",
            "This PDF has little or no extractable text — it may be scanned or image-only. Shortlist Lens does not use OCR yet; upload a text-based PDF or a .txt version.",
            status_code=422,
            field="resume",
        )
    return text


def extract_resume(data: bytes, filename: str | None) -> tuple[str, str]:
    """Validate upload bytes and return ``(extracted_text, format)``."""
    suffix = Path(filename or "").suffix.lower()
    if suffix not in ALLOWED_RESUME_SUFFIXES:
        raise AppError(
            "unsupported_file_type",
            "Please upload a PDF or plain-text (.txt) resume.",
            status_code=415,
            field="resume",
        )
    if len(data) > MAX_RESUME_BYTES:
        raise AppError(
            "resume_too_large",
            "This resume is larger than 5 MB. Upload a smaller PDF or a plain-text .txt resume.",
            status_code=413,
            field="resume",
        )
    if not data:
        raise AppError(
            "empty_resume",
            "This resume file is empty. Upload a resume with your experience, skills, or projects.",
            status_code=422,
            field="resume",
        )
    if suffix == ".txt":
        return _extract_text_file(data), "txt"
    return _extract_pdf(data), "pdf"
