"""Recommendation emails to candidates."""

import json

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db_connect import get_db
from ..db_models import Candidate, CVSummary
from ..dependencies import get_candidate
from ..schemas import FetchEmailResponse, SendEmailResponse
from ..utils.email import build_recommendation_email_html, send_email

router = APIRouter(prefix="/candidates/{candidate_id}", tags=["Email"])

MAX_RECOMMENDATIONS = 10


def _parse_json(text: str | None, expected: type):
    """Stored JSON of the expected type, or an empty value of that type."""
    try:
        parsed = json.loads(text or "")
    except ValueError:
        return expected()
    return parsed if isinstance(parsed, expected) else expected()


def _recommendations(candidate: Candidate, summary: dict) -> list[str]:
    """Research recommendations first, then the overall ones, without repeats."""
    found = _parse_json(candidate.research_scores[0].recommendations, list) if candidate.research_scores else []
    overall = summary.get("recommendations")
    if isinstance(overall, list):
        found = found + overall
    texts = [item for item in found if isinstance(item, str)]
    return list(dict.fromkeys(texts))[:MAX_RECOMMENDATIONS]


def _interpretation(cv_summary: CVSummary, summary: dict) -> str:
    text = summary.get("summary_interpretation")
    if isinstance(text, str) and text:
        return text
    grade = (cv_summary.overall_grade or "good").lower()
    return (
        f"Your CV demonstrates {grade} overall profile strength "
        f"with a score of {cv_summary.overall_score or 0:.1f}/100."
    )


@router.get("/fetch-email", response_model=FetchEmailResponse)
def fetch_candidate_email(candidate: Candidate = Depends(get_candidate)):
    """Return the email address found in the candidate's CV, if there was one."""
    email = (candidate.email or "").strip()
    return FetchEmailResponse(email=email or None, found=bool(email))


@router.post("/send-recommendation-email", response_model=SendEmailResponse)
def send_recommendation_email(
    candidate: Candidate = Depends(get_candidate), db: Session = Depends(get_db)
):
    """Email the candidate their score, recommendations and summary."""
    recipient = (candidate.email or "").strip()
    if not recipient:
        return SendEmailResponse(success=False, error="Candidate has no email address")

    cv_summary = candidate.cv_summary
    if cv_summary is None:
        return SendEmailResponse(success=False, error="CV summary not found for this candidate")

    summary = _parse_json(cv_summary.summary_data, dict)
    name = candidate.name or "Candidate"
    html_body = build_recommendation_email_html(
        candidate_name=name,
        overall_score=cv_summary.overall_score or 0,
        overall_grade=cv_summary.overall_grade or "N/A",
        recommendations=_recommendations(candidate, summary),
        summary_interpretation=_interpretation(cv_summary, summary),
    )
    db.close()  # do not hold a database connection while waiting for the mail server

    result = send_email(
        to_email=recipient,
        subject=f"CV Evaluation Recommendations — {name}",
        html_body=html_body,
    )
    return SendEmailResponse(**result)
