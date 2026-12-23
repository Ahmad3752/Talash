"""FastAPI entry point: `uvicorn talash.main:app`."""

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from . import queue_manager
from .auth import is_configured
from .db_connect import init_db
from .dependencies import require_user
from .log_utils import configure_logging, log_failure
from .routers import auth, candidates, emails, system, uploads
from .settings import get_settings
from .upload_limit import UploadSizeLimitMiddleware

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging(get_settings().log_level)
    if not is_configured(get_settings()):
        logger.warning("Sign-in is not set up, so candidate data cannot be opened. See the README.")
    init_db()
    yield
    queue_manager.shutdown()


app = FastAPI(
    title="CV Processing Backend",
    description="API for uploading CVs, processing them with AI, and retrieving candidate data",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(UploadSizeLimitMiddleware)
# Added last so it wraps the limit above and browsers can read its error.
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().frontend_urls,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(SQLAlchemyError)
def database_error(request: Request, exc: SQLAlchemyError):
    log_failure(logger, f"Database error in {request.method} {request.url.path}", exc)
    return JSONResponse(status_code=500, content={"detail": "The database request failed"})


# Public: the health check, the sign-in itself, and the cache reset, which has its own token.
app.include_router(system.router)
app.include_router(auth.router)

for protected in (uploads, candidates, emails):
    app.include_router(protected.router, dependencies=[Depends(require_user)])
