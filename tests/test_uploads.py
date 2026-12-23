"""POST /upload, GET /live-updates and the worker behind them."""

import threading
import time

import fitz
import pytest

from talash import queue_manager
from talash.cv_parsing import cv_id_for, detect_cv_boundaries, read_pdf_pages
from talash.cv_storage import save_candidate
from talash.db_connect import get_session
from talash.db_models import CVSummary
from talash.redis_cache import mark_as_cached

from .sample_data import CV_PAGE, CV_PAGE_TWO

EMPTY_CV = {
    "personal_info": {"name": "Jane Sample", "email": None, "phone": None}, "skills_inferred": False,
    **{key: [] for key in ("education", "experience", "skills", "publications", "books", "patents", "supervised_students")},
}


@pytest.fixture
def processed(monkeypatch):
    """Replaces the pipeline and records which CVs reached it."""
    calls = []
    monkeypatch.setattr(queue_manager, "process_cv", lambda candidate_id, text: calls.append(candidate_id))
    return calls


def upload(client, contents, name="cvs.pdf"):
    return client.post("/upload", files={"file": (name, contents, "application/pdf")})


def wait_until_done(client, upload_id):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        status = client.get("/live-updates", params={"upload_id": upload_id}).json()
        if status["status"] == "completed":
            return status
        time.sleep(0.02)
    raise AssertionError(f"Upload did not finish: {status}")


def test_upload_reports_and_processes_each_cv(client, make_pdf, processed):
    response = upload(client, make_pdf(CV_PAGE, CV_PAGE_TWO))

    body = response.json()
    assert response.status_code == 200
    assert (body["candidates_count"], body["new_count"], body["existing_count"]) == (2, 2, 0)
    assert body["status"] == "processing"
    assert [c["status"] for c in body["candidates"]] == ["new — will be processed"] * 2
    assert body["candidates"][0]["preview"].startswith("Curriculum Vitae Jane Sample")

    status = wait_until_done(client, body["upload_id"])
    assert (status["completed_count"], status["failed_count"], status["total_cvs"]) == (2, 0, 2)
    assert processed == [c["cv_id"] for c in body["candidates"]]


def test_same_cv_twice_in_one_pdf_is_processed_once(client, make_pdf, processed):
    body = upload(client, make_pdf(CV_PAGE, CV_PAGE)).json()
    assert body["candidates_count"] == 1
    wait_until_done(client, body["upload_id"])
    assert len(processed) == 1


def test_existing_candidates_are_reported_by_whether_they_need_scoring(client, make_pdf, processed):
    pdf = make_pdf(CV_PAGE)
    text = detect_cv_boundaries(read_pdf_pages(pdf))[0]
    candidate_id = cv_id_for(text)
    db_id = save_candidate(candidate_id, EMPTY_CV)

    body = upload(client, pdf).json()
    assert (body["new_count"], body["existing_count"]) == (0, 1)
    assert body["candidates"][0]["status"] == "already in DB — will be refreshed"

    with get_session() as session, session.begin():
        session.add(CVSummary(candidate_id=db_id, overall_score=50.0, overall_grade="SATISFACTORY"))
    mark_as_cached(text, candidate_id)
    assert upload(client, pdf).json()["candidates"][0]["status"] == "already in DB — up to date"


@pytest.mark.parametrize(
    ("name", "contents", "status", "message"),
    [
        ("cv.docx", b"%PDF-1.7", 400, "Only PDF files are accepted"),
        ("cv.pdf", b"MZ this is a program", 400, "The file is not a PDF"),
        ("cv.pdf", b"%PDF-1.7 but nothing else", 400, "damaged"),
        ("cv.pdf", b"", 400, "The file is not a PDF"),
        ("cv.pdf", b"%PDF-" + b"0" * 1024 * 1024, 413, "larger than 1 MB"),
    ],
)
def test_unusable_files_are_rejected(client, processed, name, contents, status, message):
    response = upload(client, contents, name)
    assert response.status_code == status
    assert message in response.json()["detail"]
    assert processed == []


def test_password_protected_pdf_is_rejected(client, make_pdf, processed):
    pdf = make_pdf(CV_PAGE, encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="user")
    response = upload(client, pdf)
    assert (response.status_code, response.json()["detail"]) == (400, "The PDF is password protected")


def test_pdf_that_breaks_while_reading_pages_is_rejected(client, make_pdf, processed, monkeypatch):
    """Some damaged files open and only fail later, which used to answer 500."""

    def broken(page, *args, **kwargs):
        raise RuntimeError("malformed page tree")

    pdf = make_pdf(CV_PAGE)
    monkeypatch.setattr(fitz.Page, "get_text", broken)
    response = upload(client, pdf)
    assert (response.status_code, response.json()["detail"]) == (400, "The PDF is damaged and could not be read")


def test_pdf_with_too_many_pages_is_rejected(client, make_pdf, processed):
    response = upload(client, make_pdf(*["page"] * 11))
    assert response.status_code == 400
    assert "11 pages" in response.json()["detail"]


def test_pdf_without_readable_text_is_rejected(client, make_pdf, processed):
    """Used to answer 200 with 0 CVs, and the page then waited forever."""
    response = upload(client, make_pdf(""))
    assert response.status_code == 400
    assert "No CV text was found" in response.json()["detail"]


def test_huge_body_is_refused_before_it_is_read(client, processed):
    response = client.post(
        "/upload",
        content=b"",
        headers={"Content-Length": str(500 * 1024 * 1024), "Origin": "http://frontend.test"},
    )
    assert response.status_code == 413
    # Without the CORS header the browser would hide the message from the page.
    assert response.headers["access-control-allow-origin"] == "http://frontend.test"


def test_one_failing_cv_does_not_stop_the_others(client, make_pdf, monkeypatch, caplog):
    seen = []

    def process(candidate_id, text):
        seen.append(candidate_id)
        if len(seen) == 1:
            raise ValueError(f"cannot parse {text}")

    monkeypatch.setattr(queue_manager, "process_cv", process)
    body = upload(client, make_pdf(CV_PAGE, CV_PAGE_TWO)).json()
    status = wait_until_done(client, body["upload_id"])

    assert (status["completed_count"], status["failed_count"]) == (1, 1)
    assert status["failed_cv_ids"] == [body["candidates"][0]["cv_id"]]
    assert "ValueError" in caplog.text
    assert "Jane Sample" not in caplog.text


def test_api_answers_while_a_cv_is_being_scored(client, make_pdf, monkeypatch):
    """Scoring used to run on the event loop and froze every other request."""
    release = threading.Event()
    monkeypatch.setattr(queue_manager, "process_cv", lambda *_: release.wait(10))
    try:
        body = upload(client, make_pdf(CV_PAGE)).json()
        assert client.get("/candidates").status_code == 200
        status = client.get("/live-updates", params={"upload_id": body["upload_id"]}).json()
        assert status["status"] in {"queued", "processing"}
    finally:
        release.set()
    wait_until_done(client, body["upload_id"])


def test_unknown_upload_id(client):
    response = client.get("/live-updates", params={"upload_id": "nope"})
    assert (response.status_code, response.json()["detail"]) == (404, "Unknown upload")
