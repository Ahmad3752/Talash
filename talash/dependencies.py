"""Dependencies shared by the routers."""

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from .db_connect import get_db
from .db_models import Candidate


def get_candidate(candidate_id: int, db: Session = Depends(get_db)) -> Candidate:
    candidate = db.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail=f"Candidate {candidate_id} not found")
    return candidate
