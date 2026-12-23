"""Health check and cache administration."""

import logging
import secrets
from typing import Optional

import redis
from fastapi import APIRouter, Header, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from .. import redis_cache
from ..db_connect import get_session
from ..schemas import CacheResetResponseSchema
from ..settings import get_settings

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/", tags=["Health"])
def root():
    return {"message": "CV Processing API", "status": "running", "version": "1.0.0"}


@router.get("/health", tags=["Health"])
def health_check():
    try:
        with get_session() as session:
            session.execute(text("SELECT 1"))
        db_ok = True
    except (SQLAlchemyError, RuntimeError) as exc:
        logger.warning("Health check cannot reach the database: %s", type(exc).__name__)
        db_ok = False

    redis_ok = redis_cache.ping()

    return {
        "status":   "healthy" if db_ok and redis_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "redis":    "connected" if redis_ok else "error",
    }


@router.post("/admin/cache/cv-hashes/reset", response_model=CacheResetResponseSchema, tags=["Admin"])
def reset_cv_hash_cache(x_admin_token: Optional[str] = Header(default=None)):
    """
    Clear only Redis CV hash cache keys (cv_hash:*).

    This endpoint is intended as a temporary production escape hatch for hosts
    without shell access. It is disabled unless CV_CACHE_RESET_TOKEN is set.
    """
    expected_token = get_settings().cv_cache_reset_token
    if not expected_token:
        raise HTTPException(
            status_code=503,
            detail="CV cache reset endpoint is disabled. Set CV_CACHE_RESET_TOKEN to enable it.",
        )

    # Compared as bytes because compare_digest rejects non-ASCII text.
    if not x_admin_token or not secrets.compare_digest(x_admin_token.encode(), expected_token.encode()):
        raise HTTPException(status_code=403, detail="Invalid admin token")

    try:
        matched_before = redis_cache.count_cv_hash_cache()
        deleted = redis_cache.clear_cv_hash_cache()
        matched_after = redis_cache.count_cv_hash_cache()
    except redis.RedisError as exc:
        logger.error("CV hash cache reset failed: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to reset CV hash cache") from exc

    return CacheResetResponseSchema(
        pattern=redis_cache.CV_HASH_PATTERN,
        matched_before=matched_before,
        deleted=deleted,
        matched_after=matched_after,
        status="cleared",
    )
