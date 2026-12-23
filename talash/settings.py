"""All environment configuration in one place."""

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


def _first(*names: str) -> str | None:
    """First non-empty variable, so an empty line in .env counts as unset."""
    for name in names:
        value = (os.getenv(name) or "").strip()
        if value:
            return value
    return None


def _int(name: str, default: int) -> int:
    value = _first(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        raise ValueError(f"{name} must be a whole number") from None


def _numbered(prefix: str) -> tuple[str, ...]:
    keys = (_first(f"{prefix}{i}") for i in range(1, 6))
    return tuple(key for key in keys if key)


@dataclass(frozen=True, repr=False)
class Settings:
    database_url: str | None
    redis_url: str
    redis_cv_ttl_seconds: int

    frontend_urls: tuple[str, ...]
    cv_cache_reset_token: str | None
    admin_username: str | None
    admin_password_hash: str | None
    auth_secret: str | None
    session_hours: int
    max_upload_mb: int
    max_upload_pages: int
    log_level: str

    openrouter_key: str | None
    groq_keys: tuple[str, ...]
    gemini_keys: tuple[str, ...]
    llm_timeout_seconds: int

    smtp_server: str
    smtp_port: int
    smtp_username: str | None
    smtp_password: str | None
    smtp_timeout_seconds: int
    sender_email: str | None
    sender_name: str

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def session_seconds(self) -> int:
        return self.session_hours * 3600


@lru_cache
def get_settings() -> Settings:
    load_dotenv(PROJECT_ROOT / ".env")

    database_url = _first("DATABASE_URL", "SUPABASE_DATABASE_URL")
    if database_url and database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)

    groq_fallback = _first("GROQ_API_KEY")
    gemini_fallback = _first("GEMINI_API_KEY")
    frontend_urls = _first("FRONTEND_URL") or "http://localhost:5173"

    return Settings(
        database_url=database_url,
        redis_url=_first("REDIS_URL") or "redis://localhost:6379/0",
        redis_cv_ttl_seconds=_int("REDIS_CV_TTL_SECONDS", 0),
        frontend_urls=tuple(url.strip() for url in frontend_urls.split(",") if url.strip()),
        cv_cache_reset_token=_first("CV_CACHE_RESET_TOKEN"),
        admin_username=_first("ADMIN_USERNAME"),
        admin_password_hash=_first("ADMIN_PASSWORD_HASH"),
        auth_secret=_first("AUTH_SECRET"),
        session_hours=_int("SESSION_HOURS", 12),
        max_upload_mb=_int("MAX_UPLOAD_MB", 50),
        max_upload_pages=_int("MAX_UPLOAD_PAGES", 500),
        log_level=(_first("LOG_LEVEL") or "INFO").upper(),
        openrouter_key=_first("OPENROUTER_KEY", "OPENROUTER_API_KEY"),
        groq_keys=_numbered("LITELLM_GROQ_API_KEY") or ((groq_fallback,) if groq_fallback else ()),
        gemini_keys=_numbered("LITELLM_GEMINI_API_KEY") or ((gemini_fallback,) if gemini_fallback else ()),
        llm_timeout_seconds=_int("LLM_TIMEOUT_SECONDS", 180),
        smtp_server=_first("SMTP_SERVER") or "smtp.gmail.com",
        smtp_port=_int("SMTP_PORT", 587),
        smtp_username=_first("EMAIL_USER"),
        smtp_password=_first("EMAIL_PASSWORD"),
        smtp_timeout_seconds=_int("SMTP_TIMEOUT_SECONDS", 15),
        sender_email=_first("SENDER_EMAIL", "EMAIL_USER"),
        sender_name=_first("SENDER_NAME") or "TALASH System",
    )
