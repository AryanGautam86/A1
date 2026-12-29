"""Apps mode: the apps of the user's computer, opened with a click.

On the computer where A1 itself runs, A1 opens them there. Anywhere else, on the linked laptop.
Websites are opened by the page itself, in the user's own browser.
"""

import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, StringConstraints

from app.api.security import require_allowed_origin
from app.tools.base import ToolError, UnclearResult

router = APIRouter(prefix="/apps")
protected = [Depends(require_allowed_origin)]
# Start menu entries that are not apps to use: uninstallers, manuals, offers.
_NOT_AN_APP = re.compile(
    r"\buninstall|\bmanuals?\b|module docs|reset preferences|promotion|\boffers\b|readme|release notes",
    re.I,
)


def _usable(names: list[str]) -> list[str]:
    return [name for name in names if not _NOT_AN_APP.search(name)]


class Permission(BaseModel):
    computer_control: bool


class Opening(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


def _here(request: Request):
    """This computer, if the page was opened on the computer where A1 runs."""
    homes = request.app.state.homes
    client = request.client.host if request.client else ""
    if homes is None or homes.computer is None or client not in ("127.0.0.1", "::1", "localhost"):
        return None
    return homes.computer


def _laptop(request: Request):
    if request.state.home.runner is None:
        return None
    return request.state.home.accounts.get("laptop")


@router.get("")
async def list_apps(request: Request) -> dict:
    computer = _here(request)
    if computer is not None:
        denied = computer._denied()
        found = await computer._installed()
        names = _usable([app.name for app in found if app.id not in denied])
        return {"where": "here", "name": "this computer", "apps": names}
    laptop = _laptop(request)
    if laptop is not None and laptop.id is not None:
        return {
            "where": "laptop" if laptop.connected else "offline", "name": laptop.name,
            "apps": _usable([app["name"] for app in laptop.apps]),
        }
    return {"where": "none", "name": None, "apps": []}


@router.post("/open", dependencies=protected)
async def open_app(body: Opening, request: Request) -> dict[str, str]:
    try:
        computer = _here(request)
        if computer is not None:
            return {"text": await computer.run("open_app", app=body.name)}
        laptop = _laptop(request)
        if laptop is not None and laptop.connected:
            done = await laptop.command("open_app", True, app=body.name)
            return {"text": done if isinstance(done, str) else f"{body.name} was opened."}
    except UnclearResult as error:
        raise HTTPException(504, "The laptop did not answer in time. It may still open.") from error
    except ToolError as error:
        raise HTTPException(400, str(error)) from error
    raise HTTPException(
        409, "Apps open on a linked laptop. Start the A1 laptop program and link it under Connections."
    )


@router.get("/permission")
async def permission(request: Request) -> dict:
    """Whether A1 may control the browser's tabs and windows on this computer. None: never asked.
    Only on the computer where A1 runs: a linked laptop asks in its own program."""
    computer = _here(request)
    if computer is None:
        return {"here": False, "computer_control": None}
    return {"here": True, "computer_control": computer.tabs.allowed()}


@router.put("/permission", dependencies=protected)
async def set_permission(body: Permission, request: Request) -> dict:
    computer = _here(request)
    if computer is None:
        raise HTTPException(403, "Only on the computer where A1 runs. A linked laptop asks in its own program.")
    computer.tabs.allow(body.computer_control)
    return {"here": True, "computer_control": body.computer_control}
