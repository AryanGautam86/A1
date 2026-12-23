"""Clicks and page views, for the admin dashboard's click analysis.

Only fixed names of buttons and pages are kept, never text that someone typed.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, StringConstraints

from app.api.login import COOKIE, NOT_READY
from app.api.security import require_allowed_origin

router = APIRouter(dependencies=[Depends(require_allowed_origin)])

Name = Annotated[str, StringConstraints(pattern=r"^[a-z0-9_.:-]{1,60}$")]


class Events(BaseModel):
    names: list[Name] = Field(min_length=1, max_length=50)


@router.post("/events", status_code=204)
async def record(body: Events, request: Request) -> None:
    accounts = request.app.state.logins
    if accounts is None:
        raise HTTPException(503, NOT_READY)
    person = await accounts.who(request.cookies.get(COOKIE))
    if person is None:
        raise HTTPException(401, "Please log in.")
    await accounts.pool.executemany(
        "INSERT INTO ui_events (user_id, name) VALUES ($1, $2)",
        [(person.id, name) for name in body.names],
    )
