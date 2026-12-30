"""The first check of every request: against floods, huge bodies, other websites and guessing.

Addresses are kept only in memory, for a few minutes, and never written anywhere.
"""

import time
from collections import deque

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import get_settings

KB = 1024
BODY = 256 * KB  # a normal request: JSON such as a message or a setting
BIG_BODIES = {  # these pages check their own, larger limit while reading
    "/api/files": 51 * KB * KB,
    "/api/voice/transcribe": 11 * KB * KB,
    "/api/profile/picture": 400 * KB,
}
LOCAL = {"127.0.0.1", "::1", "localhost", "testclient"}


class Limit:
    """At most `count` times in `seconds` for each key, such as an address or an email."""

    def __init__(self, count: int, seconds: float, keep: int = 10_000):
        self.count, self.seconds, self.keep = count, seconds, keep
        self._times: dict[str, deque[float]] = {}

    def wait(self, key: str) -> float:
        """0 when allowed (and counted), otherwise the seconds until the next try."""
        now = time.monotonic()
        times = self._times.get(key)
        if times is None:
            if len(self._times) >= self.keep:
                self._tidy(now)
            times = self._times[key] = deque()
        while times and times[0] <= now - self.seconds:
            times.popleft()
        if len(times) >= self.count:
            return times[0] + self.seconds - now
        times.append(now)
        return 0.0

    def _tidy(self, now: float) -> None:
        self._times = {k: t for k, t in self._times.items() if t and t[-1] > now - self.seconds}
        if len(self._times) >= self.keep:  # a flood of new addresses: forget the oldest half
            for key in list(self._times)[: self.keep // 2]:
                del self._times[key]


# (method, path): limits per address, and for everyone together where one address is easy to change.
TRIES = {
    ("POST", "/api/login"): [Limit(20, 60)],
    ("PUT", "/api/login/password"): [Limit(10, 60)],
    ("POST", "/api/login/new"): [Limit(5, 3600), Limit(60, 3600, keep=1)],
    ("PUT", "/api/login/new"): [Limit(20, 3600)],
    ("POST", "/api/login/reset"): [Limit(5, 3600), Limit(100, 3600, keep=1)],
    ("PUT", "/api/login/reset"): [Limit(20, 3600)],
    ("POST", "/api/devices/pair"): [Limit(10, 600), Limit(30, 60, keep=1)],
}
EVERYTHING = 600  # requests a minute from one address, far above what one person makes


def address(scope: Scope) -> str:
    headers = Headers(scope=scope)
    if get_settings().public_host:
        # Render's proxy (Cloudflare) sets this itself; X-Forwarded-For can be written by anybody.
        if found := headers.get("cf-connecting-ip") or headers.get("true-client-ip"):
            return found.strip()
        # Otherwise the last entry, which Render's own proxy added; the ones before it can be made up.
        if forwarded := headers.get("x-forwarded-for"):
            return forwarded.rsplit(",", 1)[-1].strip()
    client = scope.get("client")
    return client[0] if client else "unknown"


def _headers(scope: Scope, message: Message) -> None:
    headers = MutableHeaders(scope=message)
    headers.setdefault("X-Content-Type-Options", "nosniff")
    headers.setdefault("X-Frame-Options", "DENY")
    headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    headers.setdefault("Permissions-Policy", "camera=(), payment=(), usb=(), microphone=(self), geolocation=(self)")
    headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    if scope.get("scheme") == "https":
        headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    if scope["path"].startswith("/api/"):
        # Private answers must not stay in a shared or back-button cache.
        headers.setdefault("Cache-Control", "no-store")


class Guard:
    def __init__(self, app: ASGIApp):
        self.app = app
        self.everything = Limit(EVERYTHING, 60)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        path = scope["path"]
        api = path.startswith("/api/") or path == "/api"
        who = address(scope)
        method = scope.get("method", "GET")

        if api:
            origin = Headers(scope=scope).get("origin")
            if origin is not None and origin not in get_settings().origins:
                await self._refuse(scope, receive, send, 403, "This website may not use A1.")
                return
            here = who in LOCAL and not get_settings().public_host  # the laptop, used by its owner
            limits = [] if here else [self.everything]
            limits += TRIES.get((method, path), [])
            for limit in limits:
                key = "all" if limit.keep == 1 else who
                if (wait := limit.wait(key)) > 0:
                    await self._refuse(
                        scope, receive, send, 429,
                        f"Too many tries. Try again in {int(wait) + 1} seconds.",
                        {"Retry-After": str(int(wait) + 1)},
                    )
                    return

        if scope["type"] == "websocket":
            await self.app(scope, receive, send)
            return

        most = BIG_BODIES.get(path, BODY)
        length = Headers(scope=scope).get("content-length")
        if length is not None and (not length.isdigit() or int(length) > most):
            await self._refuse(scope, receive, send, 413, "This request is too large.")
            return
        read, started, refused = 0, False, False

        async def receive_limited() -> Message:
            nonlocal read, refused
            message = await receive()
            if message["type"] == "http.request":
                read += len(message.get("body", b""))
                if read > most:
                    if not started:  # answered here, so nothing later can answer differently
                        refused = True
                        await JSONResponse({"detail": "This request is too large."}, 413)(
                            scope, receive, lambda m: send(_with_headers(scope, m))
                        )
                    raise TooLarge
            return message

        async def send_with_headers(message: Message) -> None:
            nonlocal started
            if refused:
                return
            if message["type"] == "http.response.start":
                started = True
                _headers(scope, message)
            await send(message)

        try:
            await self.app(scope, receive_limited, send_with_headers)
        except Exception:
            if not refused:
                raise

    async def _refuse(self, scope, receive, send, status: int, detail: str, extra=None) -> None:
        if scope["type"] == "websocket":
            await receive()
            await send({"type": "websocket.close", "code": 1008})
            return
        answer = JSONResponse({"detail": detail}, status, headers=extra)
        await answer(scope, receive, lambda m: send(_with_headers(scope, m)))


def _with_headers(scope: Scope, message: Message) -> Message:
    if message["type"] == "http.response.start":
        _headers(scope, message)
    return message


class TooLarge(Exception):
    pass
