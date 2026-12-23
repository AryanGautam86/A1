"""Serves the built web page, so that A1 is one program at one address.

The page itself has no private data. Everything under /api needs a login.
"""

from pathlib import Path

from starlette.responses import Response
from starlette.staticfiles import StaticFiles

from app.config import BACKEND_DIR

FOLDER = BACKEND_DIR.parent / "frontend" / "dist"


class Page(StaticFiles):
    def __init__(self, folder: Path = FOLDER):
        super().__init__(directory=folder, html=True, check_dir=False)

    def file_response(self, full_path, *args, **kwargs) -> Response:
        answer = super().file_response(full_path, *args, **kwargs)
        # Files in assets/ get a new name with each build. The others must never be an old copy.
        lasting = Path(full_path).parent.name == "assets"
        answer.headers["Cache-Control"] = "max-age=31536000, immutable" if lasting else "no-cache"
        # Another website must not show A1 inside itself and trick somebody into clicking Approve.
        answer.headers["Content-Security-Policy"] = "frame-ancestors 'none'"
        answer.headers["X-Content-Type-Options"] = "nosniff"
        return answer
