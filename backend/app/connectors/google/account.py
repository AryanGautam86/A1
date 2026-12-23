"""Connects one Google account and calls Google's APIs.

Sign-in happens in the user's browser, so A1 never sees the Google password.
Tokens are stored encrypted in the database (see connectors/vault.py).
"""

import asyncio
import base64
import hashlib
import json
import logging
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode
from uuid import UUID

import asyncpg
import httpx

from app.config import Settings
from app.connectors.vault import KEY_FILE, decrypt, encrypt
from app.tools.base import ConnectError, ToolError, UnclearResult

log = logging.getLogger("uvicorn.error")

SIGN_IN = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
REVOKE = "https://oauth2.googleapis.com/revoke"
USER_INFO = "https://openidconnect.googleapis.com/v1/userinfo"
SIGN_IN_SECONDS = 600

_SCOPE = "https://www.googleapis.com/auth/"
# The smallest permissions that cover version 1. Drive is read-only.
SCOPES = {
    "gmail.readonly": "read Gmail",
    "gmail.compose": "write and send email",
    "calendar.events": "see and change calendar events",
    "drive.readonly": "read Drive files",
}


@dataclass
class _Tokens:
    access: str
    refresh: str
    expires_at: float


class GoogleAccount:
    def __init__(
        self,
        pool: asyncpg.Pool,
        user_id: UUID,
        http: httpx.AsyncClient,
        settings: Settings,
        key_file: Path = KEY_FILE,
    ):
        self.pool = pool
        self.user_id = user_id
        self.http = http
        self.client_id = settings.google_client_id
        self.client_secret = settings.google_client_secret
        self.redirect_uri = f"{settings.backend_url}/api/connections/google/callback"
        self.key_file = key_file
        self.email: str | None = None
        self.status = "none"  # none, active or expired
        self.scopes: set[str] = set()
        self._tokens: _Tokens | None = None
        self._pending: dict[str, tuple[str, float]] = {}
        self._lock = asyncio.Lock()

    @property
    def connected(self) -> bool:
        return self.status == "active"

    def describe(self) -> dict:
        return {
            "configured": bool(self.client_id),
            "status": self.status,
            "email": self.email,
            "missing": [text for scope, text in SCOPES.items() if scope not in self.scopes]
            if self.connected else [],
        }

    async def load(self) -> None:
        row = await self.pool.fetchrow(
            "SELECT account_label, scopes, token_encrypted, status FROM connections "
            "WHERE user_id = $1 AND provider = 'google' ORDER BY created_at DESC LIMIT 1",
            self.user_id,
        )
        if row is None:
            return
        self.email, self.scopes, self.status = row["account_label"], set(row["scopes"]), "expired"
        if row["status"] != "active":
            return
        if saved := decrypt(row["token_encrypted"], self.key_file):
            self._tokens, self.status = _Tokens(**saved), "active"
        else:
            log.warning("The saved Google sign-in cannot be read. Connect Google again.")

    # ---------- Connect and disconnect ----------

    def start(self) -> str:
        """Returns the address of Google's sign-in page."""
        if not self.client_id:
            raise ConnectError("Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to backend/.env first.")
        now = time.monotonic()
        self._pending = {s: p for s, p in self._pending.items() if p[1] > now}
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
        self._pending[state] = (verifier, now + SIGN_IN_SECONDS)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        return f"{SIGN_IN}?" + urlencode(
            {
                "client_id": self.client_id,
                "redirect_uri": self.redirect_uri,
                "response_type": "code",
                "scope": " ".join(["openid", "email", *(_SCOPE + s for s in SCOPES)]),
                "state": state,
                "code_challenge": challenge.decode().rstrip("="),
                "code_challenge_method": "S256",
                "access_type": "offline",
                "prompt": "consent",
            }
        )

    def started(self, state: str) -> bool:
        return state in self._pending

    async def finish(self, state: str, code: str) -> None:
        """Called when Google sends the browser back. `state` proves that A1 started this."""
        verifier, until = self._pending.pop(state, ("", 0))
        if until < time.monotonic():
            raise ConnectError("This sign-in is too old or was not started by A1. Try again.")
        try:
            answer = await self._token_request(
                grant_type="authorization_code", code=code, code_verifier=verifier,
                redirect_uri=self.redirect_uri,
            )
            if answer.status_code != 200:
                log.error("Google sign-in failed: %s", _error_code(answer))
                raise ConnectError("Google did not accept the sign-in. Check the client ID and secret.")
            data = answer.json()
            tokens = _Tokens(
                data["access_token"], data["refresh_token"], time.time() + data["expires_in"]
            )
            who = await self.http.get(USER_INFO, headers=_bearer(tokens))
            email = who.raise_for_status().json()["email"]
        except (httpx.HTTPError, KeyError, ValueError) as error:
            raise ConnectError("Google did not answer as expected. Please try again.") from error
        granted = {s.removeprefix(_SCOPE) for s in data.get("scope", "").split()} & set(SCOPES)
        async with self.pool.acquire() as con, con.transaction():
            await con.execute(
                "DELETE FROM connections WHERE user_id = $1 AND provider = 'google'", self.user_id
            )
            await con.execute(
                "INSERT INTO connections (user_id, provider, account_label, scopes, "
                "token_encrypted) VALUES ($1, 'google', $2, $3, $4)",
                self.user_id, email, sorted(granted), self._encrypt(tokens),
            )
            await self._log(con, "connected")
        self.email, self.scopes, self.status = email, granted, "active"
        self._tokens = tokens

    async def disconnect(self) -> bool:
        """Deletes the sign-in here and at Google. Returns False if Google could not be told."""
        tokens = self._tokens
        async with self.pool.acquire() as con, con.transaction():
            await con.execute(
                "DELETE FROM connections WHERE user_id = $1 AND provider = 'google'", self.user_id
            )
            await self._log(con, "disconnected")
        self.email, self.scopes, self.status, self._tokens = None, set(), "none", None
        if tokens is None:
            return True
        try:
            answer = await self.http.post(REVOKE, data={"token": tokens.refresh})
            return answer.status_code in (200, 400)  # 400: it had already ended
        except httpx.HTTPError:
            return False

    async def _log(self, con: asyncpg.Connection, action: str) -> None:
        await con.execute(
            "INSERT INTO audit_log (user_id, actor, action, target) VALUES ($1, 'user', $2, 'google')",
            self.user_id, action,
        )

    def _encrypt(self, tokens: _Tokens) -> bytes:
        return encrypt(vars(tokens), self.key_file)

    async def _token_request(self, **form: str) -> httpx.Response:
        form["client_id"] = self.client_id or ""
        if self.client_secret:
            form["client_secret"] = self.client_secret.get_secret_value()
        return await self.http.post(TOKEN, data=form)

    # ---------- Calling Google ----------

    async def _access(self, renew: bool = False) -> _Tokens:
        async with self._lock:
            if not self.connected or self._tokens is None:
                raise ToolError("Google is not connected. The user can connect it on the Connections page.")
            if not renew and self._tokens.expires_at > time.time() + 60:
                return self._tokens
            try:
                answer = await self._token_request(
                    grant_type="refresh_token", refresh_token=self._tokens.refresh
                )
            except httpx.HTTPError as error:
                raise ToolError("Could not reach Google. Nothing was done.") from error
            if answer.status_code != 200:
                if _error_code(answer) == "invalid_grant":
                    self.status = "expired"
                    await self.pool.execute(
                        "UPDATE connections SET status = 'expired', token_encrypted = NULL "
                        "WHERE user_id = $1 AND provider = 'google'", self.user_id,
                    )
                    raise ToolError(
                        "The Google sign-in has ended. The user must connect Google again on the "
                        "Connections page."
                    )
                raise ToolError("Google did not renew the sign-in. Nothing was done.")
            data = answer.json()
            self._tokens = _Tokens(
                data["access_token"], data.get("refresh_token", self._tokens.refresh),
                time.time() + data["expires_in"],
            )
            await self.pool.execute(
                "UPDATE connections SET token_encrypted = $2 "
                "WHERE user_id = $1 AND provider = 'google'",
                self.user_id, self._encrypt(self._tokens),
            )
            return self._tokens

    async def request(
        self, scope: str, method: str, url: str, *, params: dict | None = None,
        body: dict | None = None, max_bytes: int = 10_000_000,
    ) -> bytes:
        """One call to Google. A change is never sent twice, because it may have worked."""
        if self.connected and scope not in self.scopes:
            raise ToolError(
                f"The user did not allow A1 to {SCOPES[scope]}. They can connect Google again on "
                "the Connections page and tick that box."
            )
        tokens = await self._access()
        changes = method != "GET"
        for attempt in (1, 2):
            try:
                async with self.http.stream(
                    method, url, params=params, json=body, headers=_bearer(tokens)
                ) as answer:
                    data = b""
                    async for part in answer.aiter_bytes():
                        data += part
                        if len(data) > max_bytes:
                            raise ToolError("This file is too large to read.")
            except (httpx.ConnectError, httpx.ConnectTimeout) as error:
                raise ToolError("Could not reach Google. Nothing was done.") from error
            except httpx.HTTPError as error:
                if changes:
                    raise UnclearResult from error
                raise ToolError("Google did not answer in time.") from error
            if answer.status_code == 401 and attempt == 1:
                # Refused before anything was done, so trying again is safe.
                tokens = await self._access(renew=True)
                continue
            break
        if answer.is_success:
            return data
        if changes and answer.status_code >= 500:
            raise UnclearResult
        raise ToolError(_explain(answer.status_code, data))

    async def json(self, scope: str, method: str, url: str, **options) -> dict:
        data = await self.request(scope, method, url, **options)
        return json.loads(data) if data else {}


def _bearer(tokens: _Tokens) -> dict:
    return {"Authorization": f"Bearer {tokens.access}"}


def _error_code(answer: httpx.Response) -> str:
    try:
        return str(answer.json().get("error"))[:80]
    except ValueError:
        return str(answer.status_code)


def _explain(status: int, data: bytes) -> str:
    text = data[:3000].decode(errors="replace")
    if "accessNotConfigured" in text or "SERVICE_DISABLED" in text:
        return "This Google API is not switched on yet. Enable it in the Google Cloud project."
    if status in (404, 410):
        return "Google could not find that item. Search for it again."
    if status == 429 or "rateLimitExceeded" in text:
        return "Google's limit was reached. Try again in a minute. Nothing was done."
    if status == 400:
        return "Google did not accept the details. Nothing was done."
    return f"Google refused this (error {status}). Nothing was done."
