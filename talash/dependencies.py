"""Dependencies shared by the routers."""

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .auth import read_token
from .db_connect import get_db
from .db_models import Candidate

_bearer = HTTPBearer(auto_error=False, description="The token from POST /auth/login")


def require_user(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    username = read_token(credentials.credentials) if credentials else None
    if username is None:
        raise HTTPException(status_code=401, detail="Please sign in", headers={"WWW-Authenticate": "Bearer"})
    return username


def get_candidate(candidate_id: int, db: Session = Depends(get_db)) -> Candidate:
    candidate = db.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail=f"Candidate {candidate_id} not found")
    return candidate
