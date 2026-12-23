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
