"""Database engine and session helpers. Nothing connects until first use."""

from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from .db_models import Base
from .settings import get_settings


@lru_cache
def get_engine() -> Engine:
    url = get_settings().database_url
    if not url:
        raise RuntimeError("DATABASE_URL environment variable not set")
    # hide_parameters keeps candidate names and emails out of logged database errors.
    return create_engine(url, pool_pre_ping=True, hide_parameters=True)


@lru_cache
def _session_factory() -> sessionmaker[Session]:
    return sessionmaker(autoflush=False, bind=get_engine())


def init_db() -> None:
    """Create any missing tables."""
    Base.metadata.create_all(get_engine())


def get_session() -> Session:
    """A new session. Use it as `with get_session() as session:`."""
    return _session_factory()()


def get_db():
    """FastAPI dependency that yields a session and always closes it."""
    with get_session() as session:
        yield session
