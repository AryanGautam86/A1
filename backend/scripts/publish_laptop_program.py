"""Puts companions/windows/dist/A1 laptop.exe on Supabase Storage, where A1's page links to it.

Build it first with companions/windows/build.cmd. Run from the backend folder:
    .venv\\Scripts\\python scripts\\publish_laptop_program.py
The bucket "a1-downloads" is public and holds only this program, never anyone's files.
"""

import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import get_settings  # noqa: E402
from app.files.cloud import project_url  # noqa: E402

BUCKET, NAME = "a1-downloads", "A1-laptop.exe"
EXE = Path(__file__).resolve().parents[2] / "companions" / "windows" / "dist" / "A1 laptop.exe"


def main() -> None:
    settings = get_settings()
    url, key = project_url(settings), settings.supabase_service_key
    if not url or key is None:
        sys.exit("Set DATABASE_URL and SUPABASE_SERVICE_KEY in backend/.env first.")
    if not EXE.exists():
        sys.exit(f"Build it first: {EXE} is missing.")
    secret = key.get_secret_value()
    headers = {"apikey": secret, "Authorization": f"Bearer {secret}"}
    with httpx.Client(base_url=f"{url}/storage/v1", headers=headers, timeout=300) as web:
        if web.get(f"/bucket/{BUCKET}").status_code != 200:
            made = web.post("/bucket", json={
                "id": BUCKET, "name": BUCKET, "public": True, "file_size_limit": 50_000_000,
                "allowed_mime_types": ["application/octet-stream"],
            })
            made.raise_for_status()
        sent = web.post(f"/object/{BUCKET}/{NAME}", content=EXE.read_bytes(), headers={
            "Content-Type": "application/octet-stream", "x-upsert": "true", "cache-control": "max-age=300",
        })
        sent.raise_for_status()
    print(f"Published {EXE.stat().st_size // 1_000_000} MB: {url}/storage/v1/object/public/{BUCKET}/{NAME}")


if __name__ == "__main__":
    main()
