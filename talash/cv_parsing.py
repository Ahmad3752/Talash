"""PDF text extraction, splitting a PDF into CVs, and CV fingerprints."""

import hashlib
import re

import fitz  # PyMuPDF

_EMAIL_RE = re.compile(r"\b[\w.+\-]+@[\w\-]+\.[a-z]{2,}\b", re.IGNORECASE)
_PHONE_RE = re.compile(r"(\+?\d[\d\s\-\(\)]{7,}\d)")
_CV_KEYWORD_RE = re.compile(r"curriculum\s+vitae|\bresume\b|\bbiodata\b", re.IGNORECASE)
_NAME_LABEL_RE = re.compile(r"^name\s*[:\-]", re.IGNORECASE | re.MULTILINE)

MIN_CV_CHARS = 200


class PDFError(ValueError):
    """The file cannot be processed. The message is safe to show to the user."""


def _looks_like_cv_start(page_text: str) -> bool:
    sample = page_text[:600]
    has_email = bool(_EMAIL_RE.search(sample))
    has_phone = bool(_PHONE_RE.search(sample))

    if _CV_KEYWORD_RE.search(sample) and (has_email or has_phone):
        return True
    return bool(_NAME_LABEL_RE.search(sample)) and has_email


def detect_cv_boundaries(pages: list[str]) -> list[str]:
    """Split page texts into CVs at blank pages and at pages that look like a new CV."""
    cvs: list[str] = []
    current: list[str] = []

    for page in pages:
        clean = page.strip()
        if not clean:
            if current:
                cvs.append("\n\n".join(current))
                current = []
        elif current and _looks_like_cv_start(clean):
            cvs.append("\n\n".join(current))
            current = [clean]
        else:
            current.append(clean)

    if current:
        cvs.append("\n\n".join(current))

    return [cv for cv in cvs if len(cv.strip()) >= MIN_CV_CHARS]


def cv_digest(text: str) -> str:
    """Hash identifying a CV by its first 1000 characters."""
    sample = text[:1000].strip()
    return hashlib.sha256(sample.encode("utf-8", errors="replace")).hexdigest()


def cv_id_for(text: str) -> str:
    """The candidate_id stored in the database for this CV text."""
    return f"cv_{cv_digest(text)[:12]}"


def read_pdf_pages(pdf: bytes, max_pages: int | None = None) -> list[str]:
    """Text of each page. Raises PDFError if the file cannot be used."""
    if b"%PDF-" not in pdf[:1024]:
        raise PDFError("The file is not a PDF")
    try:
        with fitz.open(stream=pdf, filetype="pdf") as document:
            if document.needs_pass:
                raise PDFError("The PDF is password protected")
            if max_pages is not None and document.page_count > max_pages:
                raise PDFError(f"The PDF has {document.page_count} pages. The limit is {max_pages}")
            return [page.get_text() for page in document]
    except PDFError:
        raise
    except Exception as exc:  # PyMuPDF raises several unrelated types, also while reading pages
        raise PDFError("The PDF is damaged and could not be read") from exc


def extract_cvs(pdf: bytes, max_pages: int | None = None) -> list[tuple[str, str]]:
    """Return (candidate_id, text) for each CV in the PDF, without repeats."""
    unique: dict[str, str] = {}
    for text in detect_cv_boundaries(read_pdf_pages(pdf, max_pages)):
        unique.setdefault(cv_id_for(text), text)
    return list(unique.items())
