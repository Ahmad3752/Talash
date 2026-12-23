"""CV upload and processing status."""

from fastapi import APIRouter, File, HTTPException, UploadFile

from .. import queue_manager
from ..cv_parsing import PDFError, extract_cvs
from ..cv_storage import known_candidates
from ..runner import is_scored
from ..schemas import UploadResponseSchema, UploadStatusSchema
from ..settings import get_settings

router = APIRouter(tags=["Upload"])

_NEW = "new — will be processed"
_REFRESH = "already in DB — will be refreshed"
_UP_TO_DATE = "already in DB — up to date"


# Plain `def`, so reading and parsing the PDF runs in a worker thread.
@router.post("/upload", response_model=UploadResponseSchema)
def upload_pdf(file: UploadFile = File(...)):
    """
    Upload a PDF containing one or more CVs.

    - CVs are identified by content fingerprint, not upload order.
    - Re-uploading the same CV (in any PDF) will NOT create duplicates. It is
      skipped if it was fully scored before, otherwise its row is updated.
    - The response immediately reports how many CVs are new vs already stored.
    - Extraction and scoring run in the background. Follow them with
      GET /live-updates?upload_id=...
    """
    settings = get_settings()
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    # One extra byte is enough to tell that the file is over the limit.
    contents = file.file.read(settings.max_upload_bytes + 1)
    if len(contents) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"The file is larger than {settings.max_upload_mb} MB")

    try:
        cvs = extract_cvs(contents, max_pages=settings.max_upload_pages)
    except PDFError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not cvs:
        raise HTTPException(
            status_code=400,
            detail="No CV text was found in this PDF. Scanned pages without selectable text are not supported",
        )

    known = known_candidates([candidate_id for candidate_id, _ in cvs])

    def status_of(candidate_id: str, text: str) -> str:
        if candidate_id not in known:
            return _NEW
        return _UP_TO_DATE if is_scored(candidate_id, text) else _REFRESH

    candidates = [
        {
            "cv_id":   candidate_id,
            "status":  status_of(candidate_id, text),
            "preview": text[:80].replace("\n", " ").strip(),
        }
        for candidate_id, text in cvs
    ]
    upload_id = queue_manager.submit_upload(cvs)

    new_count = len(cvs) - len(known)
    return UploadResponseSchema(
        message=(
            f"PDF uploaded. {len(cvs)} CV(s) detected "
            f"({new_count} new, {len(known)} already in DB). "
            "Processing queued."
        ),
        candidates_count=len(cvs),
        new_count=new_count,
        existing_count=len(known),
        candidates=candidates,
        status="processing",
        upload_id=upload_id,
    )


@router.get("/live-updates", response_model=UploadStatusSchema)
def live_updates(upload_id: str):
    """Progress of one upload. Statuses are kept in memory, so a restart forgets them."""
    status = queue_manager.get_upload_status(upload_id)
    if status is None:
        raise HTTPException(status_code=404, detail="Unknown upload")
    return status
