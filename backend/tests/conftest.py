import pytest

from app.api.login import RequireLogin
from app.core.registry import load_agents
from app.homes import Home


@pytest.fixture(autouse=True)
def logged_in(request, monkeypatch):
    """Most tests are about something else, so they are let in, with an empty home."""
    if request.module.__name__ in ("test_login", "test_accounts_db"):
        return

    async def let_in(self, scope, receive, send):
        scope["state"] = {**scope.get("state", {}), "home": Home(load_agents())}
        await self.app(scope, receive, send)

    monkeypatch.setattr(RequireLogin, "__call__", let_in)


@pytest.fixture(autouse=True)
def no_real_windows(monkeypatch):
    """Tests never find, bring forward or type into the windows on this computer."""
    import sys

    from app.devices.this_computer import COMPANION

    if str(COMPANION) not in sys.path:
        sys.path.append(str(COMPANION))
    import system

    monkeypatch.setattr(system, "_windows", lambda: [])


@pytest.fixture(autouse=True)
def fresh_try_limits():
    """Each test starts with no tries counted, as if it came from a new address."""
    from app.api import guard

    for limits in guard.TRIES.values():
        for limit in limits:
            limit._times.clear()
