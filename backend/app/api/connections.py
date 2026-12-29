"""Connect and disconnect outside accounts and apps."""

import hashlib
import hmac
from html import escape
from urllib.parse import parse_qs, urlparse
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, SecretStr

from app.api.security import require_allowed_origin
from app.config import get_settings
from app.connectors.figma.account import FigmaAccount
from app.connectors.google.account import GoogleAccount
from app.connectors.mcp.hub import McpHub
from app.tools.base import ConnectError

router = APIRouter(prefix="/connections")


def _account(name: str):
    def get(request: Request):
        if request.state.home.runner is None:
            raise HTTPException(503, "A1 is not ready. Check backend/.env.")
        return request.state.home.accounts[name]

    return Depends(get)


Google = Annotated[GoogleAccount, _account("google")]
Figma = Annotated[FigmaAccount, _account("figma")]
Mcp = Annotated[McpHub, _account("mcp")]
protected = [Depends(require_allowed_origin)]


class FigmaToken(BaseModel):
    token: SecretStr


class Switch(BaseModel):
    on: bool


@router.get("", dependencies=protected)
async def list_connections(request: Request, google: Google, figma: Figma, mcp: Mcp) -> dict:
    return {"google": google.describe(), "figma": figma.describe(), "mcp": mcp.describe(),
            "laptop": request.state.home.accounts["laptop"].describe()}


GOOGLE_COOKIE = "a1_google"
GOOGLE_PATH = "/api/connections/google/callback"


def _mark(state: str) -> str:
    return hashlib.sha256(state.encode()).hexdigest()


@router.post("/google/start", dependencies=protected)
async def start(google: Google, response: Response) -> dict[str, str]:
    try:
        url = google.start()
    except ConnectError as error:
        raise HTTPException(400, str(error)) from error
    # Only this browser may finish this sign-in. Otherwise somebody could send their own sign-in
    # link to another person, and that person's Google would be connected to their A1.
    state = parse_qs(urlparse(url).query).get("state", [""])[0]
    response.set_cookie(
        GOOGLE_COOKIE, _mark(state), max_age=15 * 60, path=GOOGLE_PATH, httponly=True,
        samesite="lax", secure=get_settings().public_host is not None,
    )
    return {"url": url}


@router.get("/google/callback")
async def callback(
    request: Request, state: str = "", code: str = "", error: str = ""
) -> HTMLResponse:
    """Google sends the browser here. The secret `state` is what makes this safe."""
    try:
        if error or not code:
            raise ConnectError("Google was not connected, because access was not allowed.")
        mark = request.cookies.get(GOOGLE_COOKIE, "")
        if not state or not hmac.compare_digest(mark, _mark(state)):
            raise ConnectError(
                "This sign-in was not started in this browser. Click Connect Google in A1 again."
            )
        homes = request.app.state.homes
        google = homes and homes.google_for(state)
        if google is None:
            raise ConnectError("This sign-in is too old or was not started by A1. Try again.")
        await google.finish(state, code)
        title, text = "Google is connected", "You can close this page and go back to A1."
    except ConnectError as problem:
        title, text = "Google is not connected", str(problem)
    answer = HTMLResponse(
        "<!doctype html><meta charset=utf-8><meta name=color-scheme content=dark>"
        f"<title>A1</title><body style='font:1.1rem system-ui;padding:3rem'>"
        f"<h1>{escape(title)}</h1><p>{escape(text)}</p>",
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                 "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'"},
    )
    answer.delete_cookie(GOOGLE_COOKIE, path=GOOGLE_PATH)
    return answer


@router.delete("/google", dependencies=protected)
async def disconnect(google: Google) -> dict[str, bool]:
    return {"revoked": await google.disconnect()}


@router.put("/figma", status_code=204, dependencies=protected)
async def connect_figma(body: FigmaToken, figma: Figma) -> None:
    token = body.token.get_secret_value().strip()
    if not 10 <= len(token) <= 300 or not token.isascii() or not token.isprintable() or " " in token:
        raise HTTPException(400, "This does not look like a Figma token. It starts with figd_.")
    try:
        await figma.connect(token)
    except ConnectError as error:
        raise HTTPException(400, str(error)) from error


@router.delete("/figma", status_code=204, dependencies=protected)
async def disconnect_figma(figma: Figma) -> None:
    await figma.disconnect()


@router.get("/figma/images/{image_id}.png", dependencies=protected)
async def figma_image(image_id: UUID, figma: Figma) -> FileResponse:
    path = figma.folder / f"{image_id}.png"
    if not path.is_file():
        raise HTTPException(404, "This picture is no longer on this computer.")
    return FileResponse(path, media_type="image/png", headers={"X-Content-Type-Options": "nosniff"})


@router.put("/mcp/{name}", status_code=204, dependencies=protected)
async def switch_mcp(name: str, body: Switch, mcp: Mcp) -> None:
    try:
        await mcp.switch(name, body.on)
    except ConnectError as error:
        raise HTTPException(400, str(error)) from error
