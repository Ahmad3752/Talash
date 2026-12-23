"""Persistence shared by the scoring modules."""

from .db_connect import get_session


def replace_scores(candidate_id: int, *rows) -> None:
    """Store new score rows, deleting the candidate's previous row in each table.

    Everything is one transaction, so a failure leaves the old scores in place.
    """
    with get_session() as session, session.begin():
        for row in rows:
            session.query(type(row)).filter_by(candidate_id=candidate_id).delete()
            session.add(row)
