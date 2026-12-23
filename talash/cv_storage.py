"""Saving extracted CVs and loading candidates for scoring."""

import enum
import re

from sqlalchemy import inspect

from .db_connect import get_session
from .db_models import (
    Book,
    Candidate,
    Education,
    Experience,
    Patent,
    Publication,
    Skill,
    SupervisedStudent,
)

_DEGREE_LEVELS = {
    "school":    "ssc ssic hssc matric intermediate ics",
    "undergrad": "bs bsc be beng btech barch bachelor bachelors diploma",
    "postgrad":  "ms msc me meng mengg mtech march mphil mba master masters pgdip",
    "doctorate": "phd ph dsc dphil doctorate",
}
_LEVEL_BY_ABBREVIATION = {
    abbreviation: level
    for level, abbreviations in _DEGREE_LEVELS.items()
    for abbreviation in abbreviations.split()
}

_CHILD_MODELS = {
    "education":           Education,
    "experience":          Experience,
    "publications":        Publication,
    "books":               Book,
    "patents":             Patent,
    "supervised_students": SupervisedStudent,
}


def degree_level_for(degree: str | None) -> str:
    """Level from the first word: "B.Sc. (Hons)", "BSc" and "Bachelor's" are all undergrad."""
    name = (degree or "").lower().replace(".", "").strip()
    if name.startswith("doctor of philosophy"):
        return "doctorate"
    first_word = re.match(r"[a-z]*", name).group()
    if re.fullmatch(r"(bs|ms)[a-z]{2}", first_word):  # BSCS, MSEE
        first_word = first_word[:2]
    return _LEVEL_BY_ABBREVIATION.get(first_word, "other")


def _to_columns(section: str, record: dict) -> dict:
    record = dict(record)
    if section == "education":
        record["degree_level"] = degree_level_for(record.get("degree"))
    elif section == "publications":
        record["pub_type"] = record.pop("type")
    for people in ("authors", "inventors"):
        if people in record:
            record[people] = ", ".join(record[people])
    return record


def save_candidate(candidate_id: str, extracted: dict) -> int:
    """Insert or update a candidate from cv_extraction.extract_cv. Returns the row id."""
    with get_session() as session, session.begin():
        candidate = session.query(Candidate).filter_by(candidate_id=candidate_id).first()
        if candidate is None:
            candidate = Candidate(candidate_id=candidate_id)
            session.add(candidate)

        info = extracted["personal_info"]
        candidate.name, candidate.email, candidate.phone = info["name"], info["email"], info["phone"]
        session.flush()

        for section, model in _CHILD_MODELS.items():
            session.query(model).filter_by(candidate_id=candidate.id).delete()
            session.add_all(
                model(candidate_id=candidate.id, **_to_columns(section, record))
                for record in extracted[section]
            )

        session.query(Skill).filter_by(candidate_id=candidate.id).delete()
        session.add_all(
            Skill(candidate_id=candidate.id, skill_name=name, inferred=extracted["skills_inferred"])
            for name in extracted["skills"]
        )
        return candidate.id


def _row_to_dict(row) -> dict:
    values = ((column.key, getattr(row, column.key)) for column in inspect(row).mapper.column_attrs)
    return {key: value.value if isinstance(value, enum.Enum) else value for key, value in values}


def load_candidate(db_id: int) -> dict:
    """Everything the scoring modules need, as plain dicts."""
    with get_session() as session:
        candidate = session.get(Candidate, db_id)
        if candidate is None:
            raise LookupError(f"Candidate {db_id} not found")
        return {
            **_row_to_dict(candidate),
            **{section: [_row_to_dict(row) for row in getattr(candidate, section)] for section in _CHILD_MODELS},
            "skills": [_row_to_dict(row) for row in candidate.skills],
        }


def known_candidates(candidate_ids: list[str]) -> dict[str, bool]:
    """For the ids already stored: whether each one has an overall summary."""
    with get_session() as session:
        rows = session.query(Candidate).filter(Candidate.candidate_id.in_(candidate_ids))
        return {row.candidate_id: row.cv_summary is not None for row in rows}
