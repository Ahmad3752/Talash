"""Background queue that scores uploaded CVs one at a time.

Scoring blocks for minutes, so it runs on its own thread instead of the event
loop. A single worker keeps two uploads of the same CV from racing each other.
The queue lives in memory: a restart loses whatever has not been scored yet.
"""

import logging
import threading
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from .log_utils import log_failure
from .runner import process_cv

logger = logging.getLogger(__name__)

_MAX_TRACKED_UPLOADS = 200

_lock = threading.Lock()
_uploads: OrderedDict[str, dict] = OrderedDict()
_executor: ThreadPoolExecutor | None = None


def submit_upload(cvs: list[tuple[str, str]]) -> str:
    """Queue the (candidate_id, text) pairs of one upload. Returns the upload id."""
    global _executor
    upload_id = uuid.uuid4().hex
    with _lock:
        _uploads[upload_id] = {
            "upload_id":       upload_id,
            "status":          "queued",  # queued, processing or completed
            "current_cv":      0,
            "total_cvs":       len(cvs),
            "completed_count": 0,
            "failed_count":    0,
            "failed_cv_ids":   [],
            "last_updated":    _now(),
        }
        while len(_uploads) > _MAX_TRACKED_UPLOADS:
            _uploads.popitem(last=False)
        if _executor is None:
            _executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="cv-worker")
        _executor.submit(_run_upload, upload_id, cvs)
    return upload_id


def get_upload_status(upload_id: str) -> dict | None:
    with _lock:
        status = _uploads.get(upload_id)
        if status is None:
            return None
        waiting = sum(upload["status"] == "queued" for upload in _uploads.values())
        return {**status, "failed_cv_ids": list(status["failed_cv_ids"]), "queue_depth": waiting}


def shutdown() -> None:
    """Drop queued uploads and stop after the CV being processed."""
    global _executor
    with _lock:
        executor, _executor = _executor, None
    if executor is not None:
        executor.shutdown(wait=False, cancel_futures=True)


def _now() -> datetime:
    return datetime.now(UTC)


def _update(upload_id: str, **changes) -> None:
    with _lock:
        if upload_id in _uploads:
            _uploads[upload_id].update(changes, last_updated=_now())


def _run_upload(upload_id: str, cvs: list[tuple[str, str]]) -> None:
    failed: list[str] = []
    for number, (candidate_id, cv_text) in enumerate(cvs, 1):
        _update(upload_id, status="processing", current_cv=number)
        try:
            process_cv(candidate_id, cv_text)
        except Exception as exc:
            log_failure(logger, f"Processing failed for {candidate_id}", exc)
            failed.append(candidate_id)
        _update(
            upload_id,
            completed_count=number - len(failed),
            failed_count=len(failed),
            failed_cv_ids=list(failed),
        )
    _update(upload_id, status="completed")
