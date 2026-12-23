"""Keeps uploaded files in Supabase Storage, so that they survive a restart of the server.

The server's own disk is only a quick copy: a missing file is fetched back from Storage.
Without SUPABASE_SERVICE_KEY, files stay on the disk only, as before.
"""

import logging
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

import httpx

from app.config import Settings

log = logging.getLogger("uvicorn.error")
BUCKET = "a1-files"


def project_url(settings: Settings) -> str | None:
    """https://<project>.supabase.co, from SUPABASE_URL or from the database address."""
    if settings.supabase_url:
        return settings.supabase_url.rstrip("/")
    if settings.database_url is None:
        return None
    user = unquote(urlsplit(settings.database_url.get_secret_value()).username or "")
    # The pooler's user is "postgres.<project>".
    found = re.fullmatch(r"postgres\.([a-z0-9]{15,30})", user)
    return f"https://{found.group(1)}.supabase.co" if found else None


class Cloud:
    """A private bucket. Every person's files are in a folder named after their id."""

    def __init__(self, web: httpx.AsyncClient, url: str, key: str):
        self.web = web
        self.base = f"{url}/storage/v1"
        self.headers = {"apikey": key, "Authorization": f"Bearer {key}"}
        self._bucket_ready = False

    @classmethod
    def from_settings(cls, web: httpx.AsyncClient, settings: Settings) -> "Cloud | None":
        url, key = project_url(settings), settings.supabase_service_key
        if not url or key is None:
            return None
        return cls(web, url, key.get_secret_value())

    async def _bucket(self) -> None:
        if self._bucket_ready:
            return
        answer = await self.web.get(f"{self.base}/bucket/{BUCKET}", headers=self.headers)
        if answer.status_code != 200:
            made = await self.web.post(
                f"{self.base}/bucket", headers=self.headers,
                json={"id": BUCKET, "name": BUCKET, "public": False},
            )
            # Two servers may make it at the same time.
            if made.status_code not in (200, 201) and "already exists" not in made.text.lower():
                raise RuntimeError(f"Supabase Storage refused the bucket ({made.status_code})")
        self._bucket_ready = True

    async def put(self, name: str, path: Path) -> None:
        await self._bucket()
        answer = await self.web.post(
            f"{self.base}/object/{BUCKET}/{name}", content=path.read_bytes(), timeout=120,
            headers={**self.headers, "Content-Type": "application/octet-stream", "x-upsert": "true"},
        )
        if answer.status_code not in (200, 201):
            raise RuntimeError(f"Supabase Storage did not keep the file ({answer.status_code})")

    async def get(self, name: str, path: Path) -> bool:
        """Saves the file at `path`. False if Storage does not have it."""
        await self._bucket()
        answer = await self.web.get(f"{self.base}/object/{BUCKET}/{name}", headers=self.headers, timeout=120)
        if answer.status_code in (400, 404):
            return False
        answer.raise_for_status()
        part = path.with_suffix(path.suffix + ".part")
        part.write_bytes(answer.content)
        part.replace(path)
        return True

    async def names(self, folder: str) -> set[str]:
        await self._bucket()
        answer = await self.web.post(
            f"{self.base}/object/list/{BUCKET}", headers=self.headers,
            json={"prefix": f"{folder}/", "limit": 1000, "offset": 0},
        )
        answer.raise_for_status()
        return {f"{folder}/{item['name']}" for item in answer.json()}

    async def delete(self, names: list[str]) -> None:
        if not names:
            return
        await self._bucket()
        answer = await self.web.request(
            "DELETE", f"{self.base}/object/{BUCKET}", headers=self.headers, json={"prefixes": names},
        )
        if answer.status_code not in (200, 204):
            log.error("Supabase Storage did not delete a file (%s)", answer.status_code)
