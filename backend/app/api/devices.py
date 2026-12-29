"""Links the laptop program, and its connection."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, StringConstraints

from app.api.security import require_allowed_origin
from app.config import get_settings
from app.files.cloud import project_url
from app.devices.laptop import Laptop
from app.tools.base import ConnectError

router = APIRouter(prefix="/devices")


def get_laptop(request: Request) -> Laptop:
    if request.state.home.runner is None:
        raise HTTPException(503, "A1 is not ready. Check backend/.env.")
    return request.state.home.accounts["laptop"]


MyLaptop = Annotated[Laptop, Depends(get_laptop)]
protected = [Depends(require_allowed_origin)]


class Pairing(BaseModel):
    code: Annotated[str, StringConstraints(pattern=r"^\d{8}$")]
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


@router.get("/download")
async def download() -> RedirectResponse:
    """The laptop program for Windows, put on Storage by scripts/publish_laptop_program.py."""
    url = project_url(get_settings())
    if url is None:
        raise HTTPException(404, "The laptop program is not available here.")
    return RedirectResponse(f"{url}/storage/v1/object/public/a1-downloads/A1-laptop.exe", 302)


@router.post("/code", dependencies=protected)
async def new_code(laptop: MyLaptop) -> dict[str, str]:
    return {"code": laptop.new_code()}


@router.post("/pair")
async def pair(body: Pairing, request: Request) -> dict[str, str]:
    if request.headers.get("origin"):
        raise HTTPException(403, "Only the laptop program can do this.")
    if request.app.state.homes is None:
        raise HTTPException(503, "A1 is not ready. Check backend/.env.")
    homes = request.app.state.homes
    try:
        token = await homes.pair_laptop(body.code, body.name)
    except ConnectError as error:
        raise HTTPException(400, str(error)) from error
    # The program shows whose A1 this is and asks first, so nobody can link somebody else's
    # laptop to their own account by giving them a code.
    owner = await homes.pool.fetchrow(
        "SELECT u.display_name, u.email FROM devices d JOIN users u ON u.id = d.user_id "
        "WHERE d.id = $1", UUID(token.partition(".")[0]),
    )
    return {"token": token, "account": _account(owner)}


def _account(owner) -> str:
    if owner is None:
        return ""
    user, _, domain = (owner["email"] or "").partition("@")
    hidden = f"{user[:2]}***@{domain}" if domain else ""
    return " ".join(part for part in (owner["display_name"] or "", f"({hidden})" if hidden else "") if part)


@router.delete("", status_code=204, dependencies=protected)
async def unlink(laptop: MyLaptop, request: Request) -> None:
    await laptop.unlink()
    if socket := request.state.home.laptop_socket:
        await socket.close(1000)


@router.post("/stop", status_code=204, dependencies=protected)
async def stop(laptop: MyLaptop) -> None:
    await laptop.stop("the user stopped it")


@router.websocket("/ws")
async def connection(socket: WebSocket) -> None:
    """Only the laptop program connects here. A web page always sends an origin."""
    homes = socket.app.state.homes
    token = socket.headers.get("authorization", "").removeprefix("Bearer ")
    if homes is None or socket.headers.get("origin"):
        await socket.close(1008)
        return
    home = await homes.home_of_laptop(token)
    if home is None:
        await socket.close(1008)
        return
    laptop: Laptop = home.accounts["laptop"]
    await socket.accept()
    send = socket.send_text
    laptop.attach(send)
    home.laptop_socket = socket
    try:
        async with homes.hold(laptop.user_id):
            while True:
                await laptop.receive(await socket.receive_text())
    except (WebSocketDisconnect, RuntimeError, ValueError, KeyError):
        pass
    finally:
        laptop.detach(send)
