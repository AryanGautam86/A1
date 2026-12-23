"""Connects to Figma with a personal access token.

Figma allows a free account only a few file reads each month. So the outline of
every file and every exported image is kept in data/figma on this computer, and
a file is read again only when Figma says that it has changed.
"""

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

import asyncpg
import httpx

from app.config import BACKEND_DIR
from app.connectors.vault import KEY_FILE, decrypt, encrypt
from app.tools.base import ConnectError, ToolError, UnclearResult

log = logging.getLogger("uvicorn.error")

API = "https://api.figma.com/v1"
FOLDER = BACKEND_DIR.parent / "data" / "figma"
MAX_FILE = 60_000_000
MAX_IMAGE = 20_000_000
FRAMES = {"FRAME", "COMPONENT", "COMPONENT_SET", "INSTANCE", "SLIDE"}


@dataclass(frozen=True)
class Link:
    key: str
    node: str = ""  # the frame that the link points to


def read_link(text: str) -> Link:
    """Accepts a Figma link, or the key of a file."""
    text = text.strip()
    if re.fullmatch(r"[A-Za-z0-9]{15,64}", text):
        return Link(text)
    url = urlsplit(text if "://" in text else f"https://{text}")
    parts = [p for p in url.path.split("/") if p]
    if url.hostname in ("figma.com", "www.figma.com") and len(parts) >= 2:
        key = parts[3] if len(parts) >= 4 and parts[2] == "branch" else parts[1]
        node = parse_qs(url.query).get("node-id", [""])[0].replace("-", ":")
        if re.fullmatch(r"[A-Za-z0-9]{15,64}", key):
            return Link(key, node if re.fullmatch(r"I?\d+:\d+(;\d+:\d+)*", node) else "")
    raise ToolError("That is not a link to a Figma file. Ask the user to copy the link in Figma.")


def outline(data: dict) -> dict:
    """The useful part of a file: pages, their frames and the words in each frame."""

    def words(node: dict, found: list[str]) -> list[str]:
        if node.get("visible") is False:
            return found
        if node.get("type") in ("TEXT", "STICKY", "SHAPE_WITH_TEXT") and node.get("characters"):
            found.append(" ".join(node["characters"].split())[:500])
        for child in node.get("children", []):
            words(child, found)
        return found

    def frames(node: dict) -> list[dict]:
        result = []
        for child in node.get("children", []):
            if child.get("type") == "SECTION":
                result += frames(child)
                continue
            texts = words(child, [])
            if child.get("type") in FRAMES or texts:
                box = child.get("absoluteBoundingBox") or {}
                result.append(
                    {
                        "id": child["id"], "name": child.get("name", "")[:120],
                        "frame": child.get("type") in FRAMES,
                        "width": round(box.get("width") or 0),
                        "height": round(box.get("height") or 0), "texts": texts,
                    }
                )
        return result

    return {
        "name": data.get("name", ""), "version": data.get("version"),
        "pages": [
            {"name": page.get("name", ""), "frames": frames(page)}
            for page in data.get("document", {}).get("children", [])
        ],
    }


class FigmaAccount:
    def __init__(
        self, pool: asyncpg.Pool, user_id: UUID, http: httpx.AsyncClient,
        folder: Path = FOLDER, key_file: Path = KEY_FILE,
    ):
        self.pool = pool
        self.user_id = user_id
        self.http = http
        self.folder = folder
        self.key_file = key_file
        self.name: str | None = None
        self.status = "none"  # none, active or expired
        self._token: str | None = None

    @property
    def connected(self) -> bool:
        return self.status == "active"

    def describe(self) -> dict:
        return {"status": self.status, "name": self.name}

    async def load(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        row = await self.pool.fetchrow(
            "SELECT account_label, token_encrypted, status FROM connections "
            "WHERE user_id = $1 AND provider = 'figma'", self.user_id,
        )
        if row is None:
            return
        saved = decrypt(row["token_encrypted"], self.key_file)
        self.name, self._token = row["account_label"], (saved or {}).get("token")
        self.status = "active" if self._token and row["status"] == "active" else "expired"

    async def connect(self, token: str) -> None:
        try:
            answer = await self.http.get(f"{API}/me", headers={"X-Figma-Token": token})
        except httpx.HTTPError as error:
            raise ConnectError("Could not reach Figma. Check your internet.") from error
        if answer.status_code in (401, 403):
            if "scope" in answer.text.lower():
                raise ConnectError("The token needs the permission current_user:read. Make a new one.")
            raise ConnectError("Figma did not accept this token. Copy it again, or make a new one.")
        if not answer.is_success:
            raise ConnectError("Figma did not answer as expected. Please try again.")
        who = answer.json()
        name = str(who.get("handle") or who.get("email") or "Figma")[:100]
        async with self.pool.acquire() as con, con.transaction():
            await con.execute(
                "DELETE FROM connections WHERE user_id = $1 AND provider = 'figma'", self.user_id
            )
            await con.execute(
                "INSERT INTO connections (user_id, provider, account_label, token_encrypted) "
                "VALUES ($1, 'figma', $2, $3)",
                self.user_id, name, encrypt({"token": token}, self.key_file),
            )
            await self._log(con, "connected")
        self.name, self._token, self.status = name, token, "active"

    async def disconnect(self) -> None:
        """Forgets the token and the text of the files. Pictures stay, as old chats show them."""
        async with self.pool.acquire() as con, con.transaction():
            await con.execute(
                "DELETE FROM connections WHERE user_id = $1 AND provider = 'figma'", self.user_id
            )
            await self._log(con, "disconnected")
        self.name, self._token, self.status = None, None, "none"
        for path in self.folder.glob("*.json"):
            path.unlink(missing_ok=True)

    async def _log(self, con: asyncpg.Connection, action: str) -> None:
        await con.execute(
            "INSERT INTO audit_log (user_id, actor, action, target) VALUES ($1, 'user', $2, 'figma')",
            self.user_id, action,
        )

    async def json(
        self, method: str, path: str, *, params: dict | None = None, body: dict | None = None
    ) -> dict:
        """One call to Figma. A change is never sent twice."""
        if not self.connected or not self._token:
            raise ToolError("Figma is not connected. The user can connect it on the Connections page.")
        changes = method != "GET"
        try:
            async with self.http.stream(
                method, API + path, params=params, json=body,
                headers={"X-Figma-Token": self._token}, timeout=25,
            ) as answer:
                data = b""
                async for part in answer.aiter_bytes():
                    data += part
                    if len(data) > MAX_FILE:
                        raise TooLarge("This Figma file is too large to read.")
        except (httpx.ConnectError, httpx.ConnectTimeout) as error:
            raise ToolError("Could not reach Figma. Nothing was done.") from error
        except httpx.HTTPError as error:
            if changes:
                raise UnclearResult from error
            raise ToolError("Figma did not answer in time.") from error
        if answer.is_success:
            return json.loads(data)
        if changes and answer.status_code >= 500:
            raise UnclearResult
        await self._explain(answer, data[:2000].decode(errors="replace"))

    async def _explain(self, answer: httpx.Response, text: str) -> None:
        status = answer.status_code
        if status == 429:
            wait = answer.headers.get("retry-after", "")
            raise ToolError(
                f"Figma's limit for this account is reached. Try again {_in_words(wait)}. "
                "Free accounts can read only a few files each month. Nothing was done."
            )
        if "invalid token" in text.lower() or "token expired" in text.lower():
            self.status = "expired"
            await self.pool.execute(
                "UPDATE connections SET status = 'expired' "
                "WHERE user_id = $1 AND provider = 'figma'", self.user_id,
            )
            raise ToolError("The Figma token has ended. The user must add a new one on the Connections page.")
        if "scope" in text.lower():
            needed = re.search(r"[a-z_]+:(?:read|write)", text.split("requires")[-1])
            raise ToolError(
                f"The Figma token does not have the permission {needed[0] if needed else 'needed'}. "
                "The user must make a new token with it."
            )
        if status in (403, 404):
            raise ToolError("This Figma file does not exist or this account cannot open it.")
        raise ToolError(f"Figma refused this (error {status}). Nothing was done.")

    # ---------- Files ----------

    def cached(self, key: str) -> dict | None:
        try:
            return json.loads((self.folder / f"{key}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    async def meta(self, key: str) -> dict:
        """Name and version. Figma allows this often, unlike reading a file."""
        return (await self.json("GET", f"/files/{key}/meta")).get("file", {})

    async def file(self, key: str) -> tuple[dict, str]:
        """The outline of a file, and a note if it may be out of date."""
        saved = self.cached(key)
        if saved and (await self.meta(key)).get("version") == saved["version"]:
            return saved, ""
        try:
            try:
                data = await self.json("GET", f"/files/{key}")
            except TooLarge:
                data = await self.json("GET", f"/files/{key}", params={"depth": 3})
        except ToolError as error:
            if saved and "limit" in str(error):
                return saved, "Figma's limit is reached, so this is an older copy of the file."
            raise
        result = outline(data)
        path = self.folder / f"{key}.json"
        path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        return result, ""

    async def image(self, key: str, node: str) -> str:
        """Exports one frame as PNG and returns the name of the local copy."""
        data = await self.json(
            "GET", f"/images/{key}", params={"ids": node, "format": "png", "scale": 1}
        )
        url = (data.get("images") or {}).get(node)
        if not url or not url.startswith("https://"):
            raise ToolError("Figma could not draw this frame. Check that it exists and is visible.")
        try:
            # The address is Figma's storage. It must not get the token.
            answer = await self.http.get(url, timeout=25)
            answer.raise_for_status()
        except httpx.HTTPError as error:
            raise ToolError("The image could not be downloaded from Figma.") from error
        if not answer.content.startswith(b"\x89PNG") or len(answer.content) > MAX_IMAGE:
            raise ToolError("Figma sent something that is not a normal image.")
        name = f"{uuid4()}.png"
        (self.folder / name).write_bytes(answer.content)
        return name


class TooLarge(ToolError):
    pass


def _in_words(seconds: str) -> str:
    try:
        wait = int(seconds)
    except ValueError:
        return "later"
    if wait > 86400:
        return f"in about {round(wait / 86400)} day(s)"
    if wait > 3600:
        return f"in about {round(wait / 3600)} hour(s)"
    return f"in about {max(1, round(wait / 60))} minute(s)"
