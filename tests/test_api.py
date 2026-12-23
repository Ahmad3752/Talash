"""Candidate, system and email routes."""

import json

import pytest
import redis
from sqlalchemy.exc import OperationalError

from talash import redis_cache
from talash.cv_storage import save_candidate
from talash.db_connect import get_session
from talash.db_models import CVSummary, EducationScore, ResearchScore
from talash.routers import emails

from .test_uploads import EMPTY_CV


def add_candidate(candidate_id="cv_1", *, name="Jane Sample", email=None):
    return save_candidate(candidate_id, {**EMPTY_CV, "personal_info": {"name": name, "email": email, "phone": None}})


def add_rows(*rows):
    with get_session() as session, session.begin():
        session.add_all(rows)


def test_root_and_health(client):
    assert client.get("/").json() == {"message": "CV Processing API", "status": "running", "version": "1.0.0"}
    assert client.get("/health").json() == {"status": "healthy", "database": "connected", "redis": "connected"}


def test_health_is_degraded_when_redis_is_down(client, monkeypatch):
    monkeypatch.setattr(redis_cache, "ping", lambda: False)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "degraded", "database": "connected", "redis": "error"}


def test_public_routes_and_methods_are_unchanged(client):
    paths = client.get("/openapi.json").json()["paths"]
    candidate = "/candidates/{candidate_id}"
    assert {(path, method) for path, methods in paths.items() for method in methods} == {
        ("/", "get"), ("/health", "get"), ("/upload", "post"), ("/live-updates", "get"),
        ("/admin/cache/cv-hashes/reset", "post"), ("/auth/login", "post"), ("/candidates", "get"), (candidate, "get"),
        *((f"{candidate}/{part}", "get") for part in (
            "education", "experience", "skills", "publications", "fetch-email", "scores/education",
            "scores/research", "scores/experience", "scores/skills", "scores/summary")),
        (f"{candidate}/send-recommendation-email", "post"),
    }


def test_list_and_detail(client):
    db_id = add_candidate()
    add_rows(CVSummary(candidate_id=db_id, overall_score=71.5, overall_grade="GOOD"))

    listed = client.get("/candidates").json()
    assert [(c["id"], c["name"], c["cv_summary"]["overall_score"]) for c in listed] == [(db_id, "Jane Sample", 71.5)]

    detail = client.get(f"/candidates/{db_id}").json()
    assert detail["candidate_id"] == "cv_1"
    assert detail["education"] == detail["research_scores"] == []


@pytest.mark.parametrize("path", ["", "/education", "/skills", "/scores/research", "/scores/summary", "/fetch-email"])
def test_unknown_candidate(client, path):
    response = client.get(f"/candidates/999{path}")
    assert (response.status_code, response.json()["detail"]) == (404, "Candidate 999 not found")


def test_summary_not_ready(client):
    db_id = add_candidate()
    response = client.get(f"/candidates/{db_id}/scores/summary")
    assert response.status_code == 404
    assert "scoring may still be running" in response.json()["detail"]


def test_newest_score_comes_first(client):
    """Older versions inserted a new row on every scoring run, and clients read row 0."""
    db_id = add_candidate()
    add_rows(EducationScore(candidate_id=db_id, raw_score=40, reasons='{"a": "old"}'))
    add_rows(EducationScore(candidate_id=db_id, raw_score=80, reasons='{"a": "new"}'))
    scores = client.get(f"/candidates/{db_id}/scores/education").json()
    assert [s["raw_score"] for s in scores] == [80, 40]
    assert scores[0]["reasons"] == '{"a": "new"}'


def test_database_errors_do_not_leak_details(client, monkeypatch):
    def broken(*args, **kwargs):
        raise OperationalError("SELECT secret_column", {}, Exception("password=hunter2"))

    monkeypatch.setattr("sqlalchemy.orm.Query.all", broken)
    response = client.get("/candidates")
    assert (response.status_code, response.json()) == (500, {"detail": "The database request failed"})


def test_cache_reset_needs_a_configured_and_matching_token(client, fake_redis, set_env):
    url = "/admin/cache/cv-hashes/reset"
    fake_redis.data = {"cv_hash:a": "cv_1", "cv_hash:b": "cv_2", "other": "kept"}

    assert client.post(url).status_code == 503
    set_env(CV_CACHE_RESET_TOKEN="right")
    assert client.post(url).status_code == 403
    assert client.post(url, headers={"X-Admin-Token": "wrong"}).status_code == 403
    assert client.post(url, headers={"X-Admin-Token": "é".encode()}).status_code == 403
    assert len(fake_redis.data) == 3

    body = client.post(url, headers={"X-Admin-Token": "right"}).json()
    assert body == {"pattern": "cv_hash:*", "matched_before": 2, "deleted": 2, "matched_after": 0, "status": "cleared"}
    assert fake_redis.data == {"other": "kept"}


def test_cache_reset_hides_redis_errors(client, monkeypatch, set_env):
    def broken():
        raise redis.ConnectionError("redis://user:password@host")

    set_env(CV_CACHE_RESET_TOKEN="right")
    monkeypatch.setattr(redis_cache, "count_cv_hash_cache", broken)
    response = client.post("/admin/cache/cv-hashes/reset", headers={"X-Admin-Token": "right"})
    assert (response.status_code, response.json()["detail"]) == (500, "Failed to reset CV hash cache")


# ---- emails

@pytest.fixture
def sent(monkeypatch):
    messages = []

    def fake_send(**message):
        messages.append(message)
        return {"success": True}

    monkeypatch.setattr(emails, "send_email", fake_send)
    return messages


def test_fetch_email(client):
    with_email, without = add_candidate("cv_1", email=" jane@example.com "), add_candidate("cv_2")
    assert client.get(f"/candidates/{with_email}/fetch-email").json() == {"email": "jane@example.com", "found": True}
    assert client.get(f"/candidates/{without}/fetch-email").json() == {"email": None, "found": False}


def test_email_needs_an_address_and_a_summary(client, sent):
    no_email, no_summary = add_candidate("cv_1"), add_candidate("cv_2", email="jane@example.com")
    url = "/candidates/{}/send-recommendation-email"
    assert client.post(url.format(no_email)).json() == {"success": False, "error": "Candidate has no email address"}
    assert client.post(url.format(no_summary)).json()["error"] == "CV summary not found for this candidate"
    assert sent == []


def test_email_combines_recommendations_without_repeats(client, sent):
    db_id = add_candidate(email="jane@example.com")
    add_rows(
        ResearchScore(candidate_id=db_id, recommendations=json.dumps(["Publish more", "Find co-authors"])),
        CVSummary(candidate_id=db_id, overall_score=71.5, overall_grade="GOOD", summary_data=json.dumps(
            {"recommendations": ["Publish more", "Add dates", {"odd": 1}], "summary_interpretation": "Solid."})),
    )
    assert client.post(f"/candidates/{db_id}/send-recommendation-email").json() == {"success": True, "error": None}
    html = sent[0]["html_body"]
    assert sent[0]["to_email"] == "jane@example.com"
    assert [html.count(text) for text in ("Publish more", "Find co-authors", "Add dates", "Solid.")] == [1, 1, 1, 1]


@pytest.mark.parametrize("summary_data", [None, "", "not json", "[]", "null", '{"recommendations": 5}'])
def test_email_survives_damaged_summaries(client, sent, summary_data):
    """A missing score or an unexpected JSON shape used to answer 500."""
    db_id = add_candidate(name=None, email="jane@example.com")
    add_rows(CVSummary(candidate_id=db_id, overall_score=None, overall_grade=None, summary_data=summary_data))
    assert client.post(f"/candidates/{db_id}/send-recommendation-email").json()["success"] is True
    assert "0.0" in sent[0]["html_body"]
