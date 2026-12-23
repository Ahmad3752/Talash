"""FastAPI entry point: `uvicorn talash.main:app`."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from . import queue_manager
from .db_connect import init_db
from .log_utils import configure_logging, log_failure
from .routers import candidates, emails, system, uploads
from .settings import get_settings
from .upload_limit import UploadSizeLimitMiddleware

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging(get_settings().log_level)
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


app.include_router(system.router)
app.include_router(uploads.router)
app.include_router(candidates.router)
app.include_router(emails.router)
