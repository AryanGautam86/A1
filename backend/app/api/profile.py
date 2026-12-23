"""Your own profile: the picture in the account menu, and your name."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, StringConstraints

from app.accounts import Person
from app.api.login import COOKIE, NOT_READY
from app.api.security import require_allowed_origin

router = APIRouter(prefix="/profile", dependencies=[Depends(require_allowed_origin)])
MAX_BYTES = 300_000
# The first bytes of each kind of picture: the type the page says is not trusted.
KINDS = {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG\r\n\x1a\n": "image/png"}


def _kind(data: bytes) -> str | None:
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return next((kind for start, kind in KINDS.items() if data.startswith(start)), None)


async def _person(request: Request) -> Person:
    accounts = request.app.state.logins
    if accounts is None:
        raise HTTPException(503, NOT_READY)
    person = await accounts.who(request.cookies.get(COOKIE))
    if person is None:
        raise HTTPException(401, "Please log in.")
    return person


Me = Annotated[Person, Depends(_person)]


@router.get("/picture")
async def picture(request: Request, me: Me) -> Response:
    row = await request.app.state.logins.pool.fetchrow(
        "SELECT picture, picture_type FROM users WHERE id = $1", me.id
    )
    if row is None or row["picture"] is None:
        raise HTTPException(404, "No picture.")
    return Response(
        bytes(row["picture"]), media_type=row["picture_type"],
        headers={"Cache-Control": "private, no-cache", "X-Content-Type-Options": "nosniff"},
    )


@router.put("/picture", status_code=204)
async def set_picture(request: Request, me: Me) -> None:
    if int(request.headers.get("content-length") or 0) > MAX_BYTES:
        raise HTTPException(413, "The picture is too big.")
    data = await request.body()
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "The picture is too big.")
    kind = _kind(data)
    if kind is None:
        raise HTTPException(415, "Please choose a JPG, PNG or WebP picture.")
    await request.app.state.logins.pool.execute(
        "UPDATE users SET picture = $2, picture_type = $3 WHERE id = $1", me.id, data, kind
    )


@router.delete("/picture", status_code=204)
async def remove_picture(request: Request, me: Me) -> None:
    await request.app.state.logins.pool.execute(
        "UPDATE users SET picture = NULL, picture_type = NULL WHERE id = $1", me.id
    )


class Name(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


@router.put("/name")
async def set_name(body: Name, request: Request, me: Me) -> dict:
    accounts = request.app.state.logins
    await accounts.pool.execute("UPDATE users SET display_name = $2 WHERE id = $1", me.id, body.name)
    accounts.renamed(me.id, body.name)
    return {"name": body.name}
