"""Accounts: sign up, log in, log out and reset a forgotten password.

Passwords are kept only scrambled (scrypt), sessions and reset codes only as hashes.
"""

import asyncio
import hashlib
import hmac
import json
import logging
import secrets
import smtplib
import ssl
import time
from dataclasses import dataclass
from email.message import EmailMessage
from pathlib import Path
from uuid import UUID

import asyncpg

from app.config import BACKEND_DIR, Settings
from app.db.store import LOCAL_USER_EMAIL

log = logging.getLogger("uvicorn.error")

DATA = BACKEND_DIR.parent / "data"
SESSION_DAYS = 30
IDLE_MINUTES = 60  # a login ends after this long without use
IDLE = IDLE_MINUTES * 60
TOUCH_EVERY = 60  # seconds between two writes of the time of use
MAX_WRONG = 5
WAIT_SECONDS = 60
CODE_SECONDS = 10 * 60
# Wrong passwords for one email from everywhere together. Past this, only a browser that has
# logged in to the account before may try, so a stranger can neither keep guessing nor lock
# the owner out. A reset code by email always works too.
MAX_WRONG_ANYWHERE = 20
ANYWHERE_SECONDS = 15 * 60
MAX_WAITING = 10  # password checks waiting at once; more is a flood, not people logging in
UNKNOWN_SECONDS = 60  # a wrong session cookie is not looked up again for this long
CODE_GAP = 60  # seconds before the same email can get another code, so nobody fills a mailbox


class AccountError(Exception):
    """The message is safe to show to the user."""


@dataclass
class Person:
    id: UUID
    name: str
    email: str


@dataclass
class _Tries:
    wrong: int = 0
    blocked_until: float = 0.0


@dataclass
class _Code:
    digest: str
    until: float
    tries: int = MAX_WRONG


@dataclass
class _NewAccount:
    """A sign-up that waits for the code sent to its email. The password is already scrambled."""
    name: str
    hashed: str
    old_owner: bool
    code: _Code


def _scramble(password: str, salt: bytes) -> str:
    return hashlib.scrypt(
        password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64 * 1024 * 1024
    ).hex()


def _digest(text: str) -> str:
    # Only for long random tokens and for codes that allow very few tries.
    return hashlib.sha256(text.encode()).hexdigest()


class Accounts:
    def __init__(self, pool: asyncpg.Pool, settings: Settings, folder: Path = DATA):
        self.pool = pool
        self.settings = settings
        self.code_file = folder / "reset-code.txt"
        # The password from the time when A1 had one user. See sign_up().
        self.old_login = folder / "login.json"
        # token hash: (person, end of the login, last use, last write of the last use)
        self._sessions: dict[str, tuple[Person, float, float, float]] = {}
        self._tries: dict[str, _Tries] = {}  # "email|address", or "change|person" for a new password
        self._wrong: dict[str, list[float]] = {}  # email: times of wrong passwords from anywhere
        self._codes: dict[str, _Code] = {}
        self._new: dict[str, _NewAccount] = {}  # email: sign-up waiting for its code
        self._scrambling = asyncio.Semaphore(2)  # each needs 32 MB of memory
        self._waiting = 0
        self._unknown: dict[str, float] = {}  # token hash: when it was found wrong
        self._sending: set[asyncio.Task] = set()

    @property
    def by_email(self) -> bool:
        return bool(self.settings.smtp_user and self.settings.smtp_password)

    # ---------- Passwords ----------

    async def _scramble(self, password: str, salt: bytes) -> str:
        if self._waiting >= MAX_WAITING:
            raise AccountError("A1 is very busy right now. Try again in a minute.")
        self._waiting += 1
        try:
            async with self._scrambling:
                return await asyncio.to_thread(_scramble, password, salt)
        finally:
            self._waiting -= 1

    async def _hash(self, password: str) -> str:
        salt = secrets.token_bytes(16)
        return f"{salt.hex()}${await self._scramble(password, salt)}"

    async def _matches(self, password: str, saved: str | None) -> bool:
        # An unknown person takes just as long, so that the time does not tell who has an account.
        salt, _, wanted = (saved or f"{'00' * 16}$").partition("$")
        found = await self._scramble(password, bytes.fromhex(salt))
        return hmac.compare_digest(found, wanted)

    # ---------- Sign up and log in ----------

    async def sign_up(self, name: str, email: str, password: str) -> tuple[str, Person]:
        """Without email sending (A1 on one's own laptop): the account is made at once."""
        hashed = await self._hash(password)
        return await self._create(name, email, hashed, await self._is_old_owner(password))

    async def start_sign_up(self, name: str, email: str, password: str) -> None:
        """With email sending: a code goes to the email first, so nobody can sign up with an
        email that is not theirs."""
        if await self.pool.fetchval("SELECT true FROM users WHERE email = $1", email):
            raise AccountError("This email already has an account. Log in instead.")
        now = time.monotonic()
        self._new = {e: n for e, n in self._new.items() if n.code.until > now}
        waiting = self._new.get(email)
        if waiting and waiting.code.until - CODE_SECONDS > now - CODE_GAP:
            raise AccountError("A code was sent less than a minute ago. Check your email and spam folder.")
        code = f"{secrets.randbelow(10**8):08}"
        self._new[email] = _NewAccount(
            name, await self._hash(password), await self._is_old_owner(password),
            _Code(_digest(code), now + CODE_SECONDS),
        )
        self._email(email, code, "confirm your email and finish signing up to A1",
                    "If you did not sign up, ignore this email. No account was made.")

    async def finish_sign_up(self, email: str, code: str) -> tuple[str, Person]:
        waiting = self._new.get(email)
        wrong = AccountError("The code is not right or has expired. Check it, or sign up again.")
        if waiting is None or waiting.code.until < time.monotonic():
            raise wrong
        if not hmac.compare_digest(_digest(code), waiting.code.digest):
            waiting.code.tries -= 1
            if waiting.code.tries <= 0:
                del self._new[email]
            raise wrong
        del self._new[email]
        return await self._create(waiting.name, email, waiting.hashed, waiting.old_owner)

    async def _create(self, name: str, email: str, hashed: str, old_owner: bool) -> tuple[str, Person]:
        person_id = None
        try:
            if old_owner:
                person_id = await self.pool.fetchval(
                    "UPDATE users SET email = $1, display_name = $2, password = $3 "
                    "WHERE email = $4 AND password IS NULL RETURNING id",
                    email, name, hashed, LOCAL_USER_EMAIL,
                )
                if person_id:
                    self.old_login.unlink(missing_ok=True)
            if person_id is None:
                person_id = await self.pool.fetchval(
                    "INSERT INTO users (email, display_name, password) VALUES ($1, $2, $3) "
                    "RETURNING id", email, name, hashed,
                )
        except asyncpg.UniqueViolationError:
            raise AccountError("This email already has an account. Log in instead.") from None
        person = Person(person_id, name, email)
        return await self._new_session(person), person

    async def _is_old_owner(self, password: str) -> bool:
        """The first user of A1 keeps the old chats and files by using the same password."""
        try:
            old = json.loads(self.old_login.read_text("utf-8"))
            return await self._matches(password, f"{old['salt']}${old['password']}")
        except (OSError, ValueError, KeyError):
            return False

    def known_browser(self, email: str) -> str:
        """Kept by a browser after it logged in to this account. Not a login by itself."""
        secret = self.settings.database_url.get_secret_value() if self.settings.database_url else ""
        key = hashlib.sha256(f"a1 known browser|{secret}".encode()).digest()
        return hmac.new(key, email.encode(), hashlib.sha256).hexdigest()

    def _counted(self, key: str) -> _Tries:
        """One more try. Counted before the slow check, so that many tries at once do not help."""
        tries = self._tries.setdefault(key, _Tries())
        wait = tries.blocked_until - time.monotonic()
        if wait > 0:
            raise AccountError(f"Too many wrong passwords. Try again in {int(wait) + 1} seconds.")
        tries.wrong += 1
        if tries.wrong >= MAX_WRONG:
            tries.wrong, tries.blocked_until = 0, time.monotonic() + WAIT_SECONDS
        return tries

    def _wrong_anywhere(self, email: str, now: float) -> list[float]:
        times = [t for t in self._wrong.get(email, []) if t > now - ANYWHERE_SECONDS]
        if times:
            self._wrong[email] = times
        else:
            self._wrong.pop(email, None)
        return times

    async def log_in(
        self, email: str, password: str, address: str = "", known: str = ""
    ) -> tuple[str, Person]:
        """Wrong passwords slow down only the place they come from, so nobody can lock the
        owner out by typing wrong passwords for their email."""
        now = time.monotonic()
        trusted = bool(known) and hmac.compare_digest(known, self.known_browser(email))
        if not trusted and len(self._wrong_anywhere(email, now)) >= MAX_WRONG_ANYWHERE:
            raise AccountError(
                "Too many wrong passwords for this account. Log in from a browser you used "
                "before, or choose Forgot password to get a code."
            )
        key = f"{email}|{'known' if trusted else address}"
        self._counted(key)
        row = await self.pool.fetchrow(
            "SELECT id, display_name, password FROM users WHERE email = $1", email
        )
        if not await self._matches(password, row and row["password"]):
            if not trusted:
                self._wrong.setdefault(email, []).append(now)
            self._tidy()
            raise AccountError("The email or password is not right.")
        self._tries.pop(key, None)
        person = Person(row["id"], row["display_name"] or "", email)
        return await self._new_session(person), person

    async def change_password(self, person: Person, current: str, new: str) -> str:
        """With the password in use. Every other login of the person ends; this one goes on."""
        key = f"change|{person.id}"  # apart from logging in, so neither can block the other
        self._counted(key)
        saved = await self.pool.fetchval("SELECT password FROM users WHERE id = $1", person.id)
        if not await self._matches(current, saved):
            self._tidy()
            raise AccountError("The current password is not right.")
        self._tries.pop(key, None)
        if current == new:
            raise AccountError("The new password is the same as the current one. Choose another.")
        await self.pool.execute(
            "WITH gone AS (DELETE FROM sessions WHERE user_id = $1) "
            "UPDATE users SET password = $2 WHERE id = $1",
            person.id, await self._hash(new),
        )
        self._sessions = {k: v for k, v in self._sessions.items() if v[0].id != person.id}
        return await self._new_session(person)

    def _tidy(self) -> None:
        """Keeps the list of tries small."""
        now = time.monotonic()
        if len(self._tries) > 1000:
            self._tries = {e: t for e, t in self._tries.items() if t.blocked_until > now}
        if len(self._wrong) > 1000:
            for email in list(self._wrong):
                self._wrong_anywhere(email, now)

    # ---------- Sessions ----------

    async def _new_session(self, person: Person) -> str:
        token = secrets.token_urlsafe(32)
        await self.pool.execute(
            "WITH old AS (DELETE FROM sessions WHERE expires_at < now()) "
            "INSERT INTO sessions (token_hash, user_id, expires_at) "
            "VALUES ($1, $2, now() + $3 * interval '1 day')",
            _digest(token), person.id, SESSION_DAYS,
        )
        now = time.time()
        if len(self._sessions) > 1000:  # logins nobody came back to
            self._sessions = {
                k: v for k, v in self._sessions.items() if v[1] > now and v[2] > now - IDLE
            }
        self._sessions[_digest(token)] = (person, now + SESSION_DAYS * 86400, now, now)
        return token

    def still_in(self, token: str) -> bool:
        """Quick check without the database, for a connection that is already open."""
        found = self._sessions.get(_digest(token))
        now = time.time()
        return found is not None and found[1] > now and found[2] > now - IDLE

    async def touch(self, token: str) -> bool:
        """The person is using A1, so the login goes on for another hour."""
        key = _digest(token)
        if not self.still_in(token):
            return False
        person, ends, _, written = self._sessions[key]
        now = time.time()
        if now - written >= TOUCH_EVERY:
            await self.pool.execute("UPDATE sessions SET last_active = now() WHERE token_hash = $1", key)
            written = now
        self._sessions[key] = (person, ends, now, written)
        return True

    async def who(self, token: str | None) -> Person | None:
        if not token:
            return None
        key = _digest(token)
        if self.still_in(token):
            return self._sessions[key][0]
        if self._sessions.pop(key, None) is not None:
            # Ended here: unused for too long. It must not come back from the database.
            await self.pool.execute("DELETE FROM sessions WHERE token_hash = $1", key)
            return None
        now = time.monotonic()
        if self._unknown.get(key, 0) > now - UNKNOWN_SECONDS:
            return None  # a made-up or old cookie: no database work for it again
        row = await self.pool.fetchrow(
            "SELECT u.id, u.display_name, u.email, s.expires_at, s.last_active FROM sessions s "
            "JOIN users u ON u.id = s.user_id WHERE s.token_hash = $1 AND s.expires_at > now() "
            "AND s.last_active > now() - $2 * interval '1 minute'",
            key, IDLE_MINUTES,
        )
        if row is None:
            # Ended or never existed. One statement removes an ended one; nothing to do otherwise.
            await self.pool.execute(
                "DELETE FROM sessions WHERE token_hash = $1 AND "
                "(expires_at <= now() OR last_active <= now() - $2 * interval '1 minute')",
                key, IDLE_MINUTES,
            )
            if len(self._unknown) > 10_000:
                self._unknown = {k: t for k, t in self._unknown.items() if t > now - UNKNOWN_SECONDS}
            self._unknown[key] = now
            return None
        person = Person(row["id"], row["display_name"] or "", row["email"])
        active = row["last_active"].timestamp()
        self._sessions[key] = (person, row["expires_at"].timestamp(), active, active)
        return person

    def renamed(self, user_id, name: str) -> None:
        """Open logins show the new name at once."""
        for person, *_ in self._sessions.values():
            if person.id == user_id:
                person.name = name

    async def log_out(self, token: str | None) -> None:
        if token:
            self._sessions.pop(_digest(token), None)
            await self.pool.execute("DELETE FROM sessions WHERE token_hash = $1", _digest(token))

    # ---------- Forgotten password ----------

    async def start_reset(self, email: str) -> None:
        """Never tells whether the email has an account."""
        known = await self.pool.fetchval(
            "SELECT true FROM users WHERE email = $1 AND password IS NOT NULL", email
        )
        if not known:
            return
        now = time.monotonic()
        self._codes = {e: c for e, c in self._codes.items() if c.until > now}
        if (last := self._codes.get(email)) and last.until - CODE_SECONDS > now - CODE_GAP:
            return
        code = f"{secrets.randbelow(10**8):08}"
        if self.by_email:
            self._email(email, code, "choose a new A1 password",
                        "If you did not ask for this, ignore this email. Your password has not changed.")
        else:
            # Reading this file proves that you can use the computer where A1 runs.
            self.code_file.parent.mkdir(parents=True, exist_ok=True)
            self.code_file.write_text(
                f"A1 password reset code: {code}\nFor: {email}\nIt works for 10 minutes.\n", "utf-8"
            )
        self._codes[email] = _Code(_digest(code), now + CODE_SECONDS)

    def _email(self, email: str, code: str, purpose: str, otherwise: str) -> None:
        task = asyncio.create_task(asyncio.to_thread(self._send, email, code, purpose, otherwise))
        self._sending.add(task)
        task.add_done_callback(self._sent)

    def _send(self, email: str, code: str, purpose: str, otherwise: str) -> None:
        message = EmailMessage()
        message["Subject"] = "Your A1 code"
        message["From"] = self.settings.smtp_user
        message["To"] = email
        message.set_content(f"Your code to {purpose}: {code}\n\nIt works for 10 minutes. {otherwise}\n")
        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=20) as server:
            server.starttls(context=ssl.create_default_context())
            server.login(self.settings.smtp_user, self.settings.smtp_password.get_secret_value())
            server.send_message(message)

    def _sent(self, task: asyncio.Task) -> None:
        self._sending.discard(task)
        if not task.cancelled() and (error := task.exception()):
            log.error("The code email was not sent: %s", type(error).__name__)

    async def finish_reset(self, email: str, code: str, password: str) -> tuple[str, Person]:
        saved = self._codes.get(email)
        wrong = AccountError("The code is not right or has expired. Check it, or get a new one.")
        if saved is None or saved.until < time.monotonic():
            raise wrong
        if not hmac.compare_digest(_digest(code), saved.digest):
            saved.tries -= 1
            if saved.tries <= 0:
                del self._codes[email]
            raise wrong
        del self._codes[email]
        self.code_file.unlink(missing_ok=True)
        row = await self.pool.fetchrow(
            "WITH gone AS (DELETE FROM sessions s USING users u "
            "              WHERE u.id = s.user_id AND u.email = $1) "
            "UPDATE users SET password = $2 WHERE email = $1 RETURNING id, display_name",
            email, await self._hash(password),
        )
        if row is None:
            raise wrong
        # Everyone who used the old password is logged out.
        self._sessions = {k: v for k, v in self._sessions.items() if v[0].id != row["id"]}
        # A new password: guesses of the old one no longer count.
        self._wrong.pop(email, None)
        self._tries = {k: t for k, t in self._tries.items() if not k.startswith(f"{email}|")}
        person = Person(row["id"], row["display_name"] or "", email)
        return await self._new_session(person), person
