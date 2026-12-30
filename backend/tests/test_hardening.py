"""Security and many-people-at-once checks: outside text, idle homes, chat turns, files, logins."""

import asyncio
import time
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.accounts import MAX_WAITING, AccountError, Accounts
from app.core.registry import load_agents
from app.core.runner import Runner
from app.files import store as file_store
from app.files.load import FileError
from app.homes import SLEEP_AFTER, Homes
from tests.test_attacks import obey


@pytest.mark.parametrize("name, args", [
    ("switch_setting", {"action": "wifi_off"}),
    ("switch_setting", {"action": "airplane_on"}),
    ("control_browser", {"action": "close_tab"}),
])
def test_outside_text_cannot_cut_the_internet_or_close_tabs(name, args):
    orchestrator = load_agents()["orchestrator"]
    assert obey(orchestrator, name, args, saw_untrusted=False)[2] == 1  # the user asked: done
    status, risk, times = obey(orchestrator, name, args, saw_untrusted=True)
    assert (status, times) == ("pending", 0) and risk >= 2


@pytest.mark.parametrize("name, args", [
    ("switch_setting", {"action": "dark_mode"}),
    ("control_browser", {"action": "next_tab"}),
    ("media_control", {"key": "pause"}),
])
def test_harmless_controls_still_work_after_outside_text(name, args):
    orchestrator = load_agents()["orchestrator"]
    status, _, times = obey(orchestrator, name, args, saw_untrusted=True)
    assert times == 1, status


def homes_with(*people):
    homes = Homes.__new__(Homes)
    homes._opening, homes._used, homes._held, homes._sweeper = {}, {}, {}, None
    loop = asyncio.new_event_loop()
    created = {}
    for user, connected in people:
        laptop = SimpleNamespace(connected=connected)
        work = loop.create_task(asyncio.sleep(3600))
        home = SimpleNamespace(accounts={"laptop": laptop}, background=[work])
        future = loop.create_future()
        future.set_result(home)
        homes._opening[user], created[user] = future, home
    return homes, loop, created


def test_idle_homes_sleep_but_not_while_connected():
    idle, busy, laptop = uuid4(), uuid4(), uuid4()
    homes, loop, created = homes_with((idle, False), (busy, False), (laptop, True))
    long_ago = time.monotonic() - SLEEP_AFTER - 1
    homes._used = {idle: long_ago, busy: long_ago, laptop: long_ago}
    homes._held[busy] = 1  # a chat page is open
    assert homes.sleep_idle() == 1
    assert set(homes._opening) == {busy, laptop}
    loop.run_until_complete(asyncio.sleep(0))
    assert created[idle].background[0].cancelled()
    homes._used[busy] = time.monotonic()
    assert homes.sleep_idle() == 0
    for home in created.values():
        home.background[0].cancel()
    loop.run_until_complete(asyncio.sleep(0))
    loop.close()


def test_turns_of_one_chat_wait_for_each_other():
    runner = Runner.__new__(Runner)
    runner._chat_locks = {}
    chat, order = uuid4(), []

    async def turn(name):
        async with runner.chat_lock(chat):
            order.append(f"{name} start")
            await asyncio.sleep(0.01)
            order.append(f"{name} end")

    async def main():
        await asyncio.gather(turn("a"), turn("b"), turn("c"))

    asyncio.run(main())
    assert order == ["a start", "a end", "b start", "b end", "c start", "c end"]
    assert runner._chat_locks == {}  # forgotten when free


def test_files_have_a_limit_for_each_person(tmp_path, monkeypatch):
    files = file_store.FileStore.__new__(file_store.FileStore)
    files._adding = asyncio.Lock()
    files.files = [{"sha256": str(n), "size": 1} for n in range(file_store.MAX_FILES)]
    upload = tmp_path / "x.part"
    upload.write_bytes(b"a,b\n1,2\n")
    with pytest.raises(FileError, match="most"):
        asyncio.run(files.add(upload, "new.csv", "new"))
    files.files = [{"sha256": "big", "size": file_store.MAX_TOTAL}]
    with pytest.raises(FileError, match="500 MB"):
        asyncio.run(files.add(upload, "new.csv", "new"))


class NoPool:
    def __init__(self):
        self.calls = 0

    async def fetchrow(self, *args):
        self.calls += 1

    async def execute(self, *args):
        self.calls += 1


def test_a_made_up_cookie_is_looked_up_only_once(tmp_path):
    accounts = Accounts(NoPool(), SimpleNamespace(), Path(tmp_path))
    assert asyncio.run(accounts.who("made-up")) is None
    first = accounts.pool.calls
    assert asyncio.run(accounts.who("made-up")) is None
    assert accounts.pool.calls == first


def test_a_flood_of_logins_is_refused_quickly(tmp_path):
    accounts = Accounts(NoPool(), SimpleNamespace(), Path(tmp_path))
    accounts._waiting = MAX_WAITING
    with pytest.raises(AccountError, match="busy"):
        asyncio.run(accounts._hash("password"))


def test_google_sign_in_finishes_only_in_the_browser_that_started_it():
    """Somebody's own sign-in link, sent to another person, must not connect that person's Google."""
    from starlette.testclient import TestClient

    from app.api.connections import GOOGLE_COOKIE, _mark
    from app.main import app

    client = TestClient(app)
    page = client.get("/api/connections/google/callback?state=attackers-state&code=abc")
    assert "not started in this browser" in page.text
    client.cookies.set(GOOGLE_COOKIE, _mark("another-state"))
    page = client.get("/api/connections/google/callback?state=attackers-state&code=abc")
    assert "not started in this browser" in page.text


class OnePerson:
    """A database with one account, asha@a1.invalid, password "right password"."""

    def __init__(self, hashed):
        self.row = {"id": uuid4(), "display_name": "Asha", "password": hashed}

    async def fetchrow(self, query, *args):
        return self.row if "FROM users" in query else None

    async def execute(self, *args):
        pass


def accounts_with_asha(tmp_path):
    settings = SimpleNamespace(database_url=None)
    accounts = Accounts(None, settings, Path(tmp_path))
    accounts.pool = OnePerson(asyncio.run(accounts._hash("right password")))
    return accounts


EMAIL = "asha@a1.invalid"


def test_wrong_passwords_from_a_stranger_do_not_lock_the_owner_out(tmp_path):
    accounts = accounts_with_asha(tmp_path)
    for _ in range(6):
        with pytest.raises(AccountError):
            asyncio.run(accounts.log_in(EMAIL, "guess", "6.6.6.6"))
    with pytest.raises(AccountError, match="Too many"):  # the stranger is slowed down
        asyncio.run(accounts.log_in(EMAIL, "right password", "6.6.6.6"))
    token, person = asyncio.run(accounts.log_in(EMAIL, "right password", "1.2.3.4"))
    assert token and person.name == "Asha"  # the owner, from her own place, gets in


def test_guessing_from_many_places_stops_but_a_known_browser_still_gets_in(tmp_path):
    from app.accounts import MAX_WRONG_ANYWHERE

    accounts = accounts_with_asha(tmp_path)
    for n in range(MAX_WRONG_ANYWHERE):
        with pytest.raises(AccountError):
            asyncio.run(accounts.log_in(EMAIL, "guess", f"10.0.0.{n}"))
    with pytest.raises(AccountError, match="browser you used before"):
        asyncio.run(accounts.log_in(EMAIL, "right password", "10.9.9.9"))
    with pytest.raises(AccountError, match="browser you used before"):  # a made-up cookie
        asyncio.run(accounts.log_in(EMAIL, "right password", "10.9.9.9", "f" * 64))
    known = accounts.known_browser(EMAIL)
    assert asyncio.run(accounts.log_in(EMAIL, "right password", "1.2.3.4", known))[0]


def test_wrong_logins_do_not_block_changing_the_password(tmp_path):
    accounts = accounts_with_asha(tmp_path)
    for _ in range(6):
        with pytest.raises(AccountError):
            asyncio.run(accounts.log_in(EMAIL, "guess", "6.6.6.6"))
    assert accounts._counted(f"change|{accounts.pool.row['id']}").wrong == 1


class NewPeople:
    """A database without accounts, which remembers the ones made."""

    def __init__(self):
        self.made = []

    async def fetchval(self, query, *args):
        if query.startswith("INSERT INTO users"):
            self.made.append(args[0])
            return uuid4()
        return None

    async def execute(self, *args):
        pass


def signing_up(tmp_path):
    accounts = Accounts(NewPeople(), SimpleNamespace(smtp_user="a1@example.com"), Path(tmp_path))
    sent = []
    accounts._email = lambda email, code, purpose, otherwise: sent.append((email, code))
    return accounts, sent


def test_sign_up_waits_for_the_code_sent_to_the_email(tmp_path):
    accounts, sent = signing_up(tmp_path)
    asyncio.run(accounts.start_sign_up("Asha", "asha@a1.invalid", "a good password"))
    assert accounts.pool.made == [] and len(sent) == 1  # no account before the code
    email, code = sent[0]
    wrong = "00000000" if code != "00000000" else "11111111"
    with pytest.raises(AccountError, match="not right"):
        asyncio.run(accounts.finish_sign_up(email, wrong))
    with pytest.raises(AccountError, match="not right"):  # the code is only for its own email
        asyncio.run(accounts.finish_sign_up("eve@a1.invalid", code))
    token, person = asyncio.run(accounts.finish_sign_up(email, code))
    assert token and person.name == "Asha" and accounts.pool.made == [email]
    with pytest.raises(AccountError):  # used once
        asyncio.run(accounts.finish_sign_up(email, code))


def test_sign_up_code_cannot_be_guessed_or_sent_again_at_once(tmp_path):
    accounts, sent = signing_up(tmp_path)
    asyncio.run(accounts.start_sign_up("Asha", "asha@a1.invalid", "a good password"))
    with pytest.raises(AccountError, match="less than a minute"):
        asyncio.run(accounts.start_sign_up("Asha", "asha@a1.invalid", "a good password"))
    code = sent[0][1]
    for _ in range(5):
        with pytest.raises(AccountError):
            asyncio.run(accounts.finish_sign_up("asha@a1.invalid", "00000000" if code != "00000000" else "1" * 8))
    with pytest.raises(AccountError):  # after 5 wrong tries even the right code is gone
        asyncio.run(accounts.finish_sign_up("asha@a1.invalid", code))
    assert accounts.pool.made == []
