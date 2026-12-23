"""Redis cache that stops the same CV from being scored twice.

Key:   cv_hash:<sha256 of the first 1000 characters of the CV text>
Value: the candidate_id stored in the database
TTL:   none by default, or REDIS_CV_TTL_SECONDS

A hash is written only after a CV has been fully scored. Redis being down never
blocks processing: lookups just miss.
"""

import logging
from functools import lru_cache

import redis

from .cv_parsing import cv_digest
from .settings import get_settings

logger = logging.getLogger(__name__)

CV_HASH_PREFIX = "cv_hash:"
CV_HASH_PATTERN = f"{CV_HASH_PREFIX}*"

_TIMEOUT_SECONDS = 5

# redis.from_url raises ValueError when REDIS_URL is malformed.
_UNAVAILABLE = (redis.RedisError, ValueError)


@lru_cache
def _get_client() -> redis.Redis:
    return redis.from_url(
        get_settings().redis_url,
        decode_responses=True,
        socket_connect_timeout=_TIMEOUT_SECONDS,
        socket_timeout=_TIMEOUT_SECONDS,
    )


def _key(cv_text: str) -> str:
    return f"{CV_HASH_PREFIX}{cv_digest(cv_text)}"


def get_cached_candidate_id(cv_text: str) -> str | None:
    """The candidate_id stored for this CV, or None if unknown or Redis is down."""
    try:
        return _get_client().get(_key(cv_text))
    except _UNAVAILABLE as exc:
        logger.warning("Redis lookup failed, treating the CV as new: %s", exc)
        return None


def mark_as_cached(cv_text: str, candidate_id: str) -> None:
    """Remember that this CV has been fully scored."""
    ttl = get_settings().redis_cv_ttl_seconds
    try:
        _get_client().set(_key(cv_text), candidate_id, ex=ttl if ttl > 0 else None)
    except _UNAVAILABLE as exc:
        logger.warning("Could not cache the hash for %s: %s", candidate_id, exc)


def count_cv_hash_cache(batch_size: int = 500) -> int:
    """Count only cv_hash:* keys, using SCAN so other data is not blocked."""
    return sum(1 for _ in _get_client().scan_iter(match=CV_HASH_PATTERN, count=batch_size))


def clear_cv_hash_cache(batch_size: int = 500) -> int:
    """Delete only cv_hash:* keys, never FLUSHDB. Returns how many were deleted."""
    client = _get_client()
    deleted = 0
    batch: list[str] = []

    for key in client.scan_iter(match=CV_HASH_PATTERN, count=batch_size):
        batch.append(key)
        if len(batch) >= batch_size:
            deleted += client.delete(*batch)
            batch.clear()

    if batch:
        deleted += client.delete(*batch)

    return deleted


def ping() -> bool:
    """True if Redis is reachable."""
    try:
        return bool(_get_client().ping())
    except _UNAVAILABLE:
        return False
