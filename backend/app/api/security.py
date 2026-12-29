"""Stops other websites open in the browser from using the local backend."""

from fastapi import HTTPException
from starlette.requests import HTTPConnection

from app.config import get_settings


def origin_allowed(connection: HTTPConnection) -> bool:
    origin = connection.headers.get("origin")
    return origin is None or origin in get_settings().origins


def require_allowed_origin(connection: HTTPConnection) -> None:
    if not origin_allowed(connection):
        raise HTTPException(403, "This website may not use A1.")


def on_this_computer(connection: HTTPConnection) -> bool:
    """The page was opened on the computer where A1 runs. Never on a server, where the visitor's
    address comes from a header that anybody can write."""
    if get_settings().public_host:
        return False
    client = connection.client.host if connection.client else ""
    return client in ("127.0.0.1", "::1", "localhost")
