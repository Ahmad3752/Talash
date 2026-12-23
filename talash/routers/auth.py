"""Sign-in. There is no sign-out call: the client forgets its token, which expires by itself."""

import logging

from fastapi import APIRouter, HTTPException

from .. import auth
from ..schemas import LoginRequest, LoginResponse
from ..settings import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Sign-in"])


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest):
    """Exchange the staff username and password for a token to send as `Authorization: Bearer …`."""
    try:
        token = auth.sign_in(body.username, body.password)
    except auth.LoginNotConfigured as exc:
        logger.error("Sign-in is not set up: %s", exc)
        raise HTTPException(status_code=503, detail="Sign-in is not set up on this server") from exc
    except auth.TooManyAttempts as exc:
        raise HTTPException(
            status_code=429,
            detail="Too many failed attempts. Wait a minute and try again",
            headers={"Retry-After": str(auth.FAILURE_WINDOW_SECONDS)},
        ) from exc
    if token is None:
        logger.warning("Failed sign-in attempt")
        raise HTTPException(status_code=401, detail="Wrong username or password")
    return LoginResponse(access_token=token, expires_in=get_settings().session_seconds)
