"""Sign up, log in and out, and the check that protects everything else."""

import logging
from typing import Annotated

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, SecretStr, StringConstraints
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.accounts import SESSION_DAYS, AccountError, Accounts, Person
from app.api.guard import address
from app.api.security import require_allowed_origin
from app.config import get_settings
from app.visits import facts

log = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/login", dependencies=[Depends(require_allowed_origin)])
COOKIE = "a1_session"
KNOWN = "a1_known"  # this browser has logged in to the account before (see Accounts.log_in)

# Everything else under /api needs a login, so a new page is protected even if nobody thinks about it.
OPEN = {
    "/api/login",
    "/api/login/new",
    "/api/login/reset",  # protected by a code
    "/api/connections/google/callback",  # protected by Google's secret `state`
    "/api/devices/pair",  # protected by the linking code
    "/api/devices/ws",  # protected by the laptop program's own key
}
NOT_READY = "A1 cannot reach its database. Check the internet and backend/.env."


class RequireLogin:
    """Finds out who is asking, and gives the request that person's own home."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        page = scope["type"] == "http" and scope["path"].split("/")[1:2] != ["api"]
        if scope["type"] == "lifespan" or page or scope["path"] in OPEN:
            await self.app(scope, receive, send)
            return
        state = scope["app"].state
        accounts: Accounts | None = state.logins
        token = HTTPConnection(scope).cookies.get(COOKIE)
        home, person, status, detail = None, None, 401, "Please log in."
        if token and accounts is None:
            status, detail = 503, NOT_READY
        elif token:
            try:
                if person := await accounts.who(token):
                    home = await state.homes.get(person.id)
            except (OSError, TimeoutError, asyncpg.PostgresError, asyncpg.InterfaceError) as error:
                log.error("The database did not answer: %s", type(error).__name__)
                status, detail = 503, NOT_READY
        if home is None:
            if scope["type"] == "websocket":
                await receive()
                await send({"type": "websocket.close", "code": 1008})
            else:
                await JSONResponse({"detail": detail}, status)(scope, receive, send)
            return

        async def receive_if_in() -> Message:
            message = await receive()
            # An open connection also ends when the person logs out or changes the password.
            if message["type"] == "websocket.receive" and not accounts.still_in(token):
                await send({"type": "websocket.close", "code": 1008})
                return {"type": "websocket.disconnect", "code": 1008}
            return message

        scope["state"] = {**scope.get("state", {}), "home": home}
        if scope["type"] == "websocket":
            async with state.homes.hold(person.id):  # an open page keeps the home awake
                await self.app(scope, receive_if_in, send)
        else:
            await self.app(scope, receive, send)


def _accounts(request: Request) -> Accounts:
    if request.app.state.logins is None:
        raise HTTPException(503, NOT_READY)
    return request.app.state.logins


MyAccounts = Annotated[Accounts, Depends(_accounts)]
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    ),
]
NewPassword = Annotated[SecretStr, StringConstraints(min_length=8, max_length=200)]


class Visit(BaseModel):
    """Sent by the page for the admin dashboard: the browser's time zone and the site that sent the person."""

    time_zone: Annotated[str, StringConstraints(max_length=64, pattern=r"^[A-Za-z0-9_+/-]*$")] | None = None
    came_from: Annotated[str, StringConstraints(max_length=60)] | None = None


class LogIn(Visit):
    email: Email
    password: Annotated[SecretStr, StringConstraints(min_length=1, max_length=200)]


class SignUp(Visit):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    email: Email
    password: NewPassword


class Confirm(Visit):
    email: Email
    code: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{8}$")]


class Forgot(BaseModel):
    email: Email


class Reset(BaseModel):
    email: Email
    code: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{8}$")]
    password: NewPassword


class NewPasswordIn(BaseModel):
    current: Annotated[SecretStr, StringConstraints(min_length=1, max_length=200)]
    password: NewPassword


def _user(person: Person, admin: bool = False, picture: bool = False) -> dict:
    return {
        "id": str(person.id), "name": person.name, "email": person.email,
        "is_admin": admin, "picture": picture,
    }


async def is_admin(accounts: Accounts, person: Person) -> bool:
    """Read each time, so that taking the role away works at once."""
    return bool(await accounts.pool.fetchval("SELECT is_admin FROM users WHERE id = $1", person.id))


async def _me(accounts: Accounts, person: Person) -> dict:
    row = await accounts.pool.fetchrow(
        "SELECT is_admin, picture IS NOT NULL AS picture FROM users WHERE id = $1", person.id
    )
    return _user(person, bool(row and row["is_admin"]), bool(row and row["picture"]))


async def _note_visit(accounts: Accounts, request: Request, person: Person, kind: str, visit: Visit) -> None:
    """Never stops a login: the dashboard can do without one row."""
    found = facts(request.headers.get("user-agent", ""), visit.time_zone, visit.came_from)
    try:
        await accounts.pool.execute(
            "INSERT INTO sign_ins (user_id, kind, device, os, browser, country, came_from) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7)",
            person.id, kind, *found.values(),
        )
    except (asyncpg.PostgresError, OSError) as error:
        log.warning("The sign-in could not be noted: %s", type(error).__name__)


async def _welcome(accounts: Accounts, response: Response, token: str, person: Person) -> dict:
    # The page's own code cannot read this cookie, and other websites cannot use it.
    secure = get_settings().public_host is not None
    response.set_cookie(
        COOKIE, token, max_age=SESSION_DAYS * 86400, path="/api", httponly=True, samesite="strict",
        secure=secure
    )
    response.set_cookie(
        KNOWN, accounts.known_browser(person.email), max_age=365 * 86400, path="/api/login",
        httponly=True, samesite="strict", secure=secure,
    )
    return {"user": await _me(accounts, person)}


@router.get("")
async def state(request: Request, accounts: MyAccounts) -> dict:
    person = await accounts.who(request.cookies.get(COOKIE))
    return {
        "user": await _me(accounts, person) if person else None,
        "by_email": accounts.by_email,
        "old_login": accounts.old_login.exists(),
    }


@router.post("/new", status_code=201)
async def sign_up(body: SignUp, accounts: MyAccounts, request: Request, response: Response) -> dict:
    """With email sending, a code goes to the email first: the answer is {"confirm": true}."""
    try:
        if accounts.by_email:
            await accounts.start_sign_up(body.name, body.email, body.password.get_secret_value())
            response.status_code = 202
            return {"confirm": True}
        found = await accounts.sign_up(body.name, body.email, body.password.get_secret_value())
    except AccountError as error:
        raise HTTPException(409, str(error)) from error
    await _note_visit(accounts, request, found[1], "signup", body)
    return await _welcome(accounts, response, *found)


@router.put("/new", status_code=201)
async def confirm_sign_up(body: Confirm, accounts: MyAccounts, request: Request, response: Response) -> dict:
    try:
        found = await accounts.finish_sign_up(body.email, body.code)
    except AccountError as error:
        raise HTTPException(400, str(error)) from error
    await _note_visit(accounts, request, found[1], "signup", body)
    return await _welcome(accounts, response, *found)


@router.post("")
async def log_in(body: LogIn, accounts: MyAccounts, request: Request, response: Response) -> dict:
    try:
        found = await accounts.log_in(
            body.email, body.password.get_secret_value(), address(request.scope),
            request.cookies.get(KNOWN, ""),
        )
    except AccountError as error:
        raise HTTPException(401, str(error)) from error
    await _note_visit(accounts, request, found[1], "login", body)
    return await _welcome(accounts, response, *found)


@router.delete("", status_code=204)
async def log_out(request: Request, accounts: MyAccounts, response: Response) -> None:
    await accounts.log_out(request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE, path="/api")


@router.post("/alive", status_code=204)
async def alive(request: Request, accounts: MyAccounts) -> None:
    """Sent by the page while the person uses A1. Without it, the login ends after an hour."""
    if not await accounts.touch(request.cookies.get(COOKIE) or ""):
        raise HTTPException(401, "Please log in.")


@router.post("/reset", status_code=204)
async def start_reset(body: Forgot, accounts: MyAccounts) -> None:
    await accounts.start_reset(body.email)


@router.put("/reset")
async def finish_reset(body: Reset, accounts: MyAccounts, response: Response) -> dict:
    try:
        found = await accounts.finish_reset(
            body.email, body.code, body.password.get_secret_value()
        )
    except AccountError as error:
        raise HTTPException(400, str(error)) from error
    return await _welcome(accounts, response, *found)


@router.put("/password", dependencies=[Depends(require_allowed_origin)])
async def change_password(
    body: NewPasswordIn, request: Request, accounts: MyAccounts, response: Response
) -> dict:
    """Privacy and security: a new password, with the current one. Other devices are logged out."""
    person = await accounts.who(request.cookies.get(COOKIE))
    if person is None:
        raise HTTPException(401, "Please log in.")
    try:
        token = await accounts.change_password(
            person, body.current.get_secret_value(), body.password.get_secret_value()
        )
    except AccountError as error:
        raise HTTPException(400, str(error)) from error
    return await _welcome(accounts, response, token, person)
