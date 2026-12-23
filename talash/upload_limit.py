"""Rejects oversized uploads before their body is read."""

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from .settings import get_settings

# Room for the multipart boundaries and headers around the file.
_FORM_OVERHEAD_BYTES = 64 * 1024


class UploadSizeLimitMiddleware:
    """FastAPI spools the whole form to disk before a route runs, so the check is here.

    A client can leave out Content-Length. The route then checks the real size.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"] == "/upload":
            settings = get_settings()
            length = Headers(scope=scope).get("content-length", "")
            if length.isdigit() and int(length) > settings.max_upload_bytes + _FORM_OVERHEAD_BYTES:
                response = JSONResponse(
                    status_code=413,
                    content={"detail": f"The file is larger than {settings.max_upload_mb} MB"},
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
