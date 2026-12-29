"""Apps mode: apps open on this computer, else on the linked laptop."""

import asyncio
from types import SimpleNamespace as N

import pytest
from fastapi import HTTPException

from app.api import apps as api
from app.tools.base import ToolError


class Computer:
    def __init__(self):
        self.opened = []

    def _denied(self):
        return {"denied-id"}

    async def _installed(self):
        return [N(id="chrome", name="Google Chrome"), N(id="denied-id", name="Secret App")]

    async def run(self, do, **args):
        if args["app"] == "Nothing":
            raise ToolError("No app is called Nothing.")
        self.opened.append(args["app"])
        return f"{args['app']} was opened."


class Laptop:
    def __init__(self, connected=True):
        self.id, self.name, self.connected = "x", "Aryan's laptop", connected
        self.apps = [{"name": "Edge", "access": "open_only"}]
        self.sent = []

    async def command(self, do, changes=True, **args):
        self.sent.append((do, args))
        return f"{args['app']} was opened."


def request(host, computer=None, laptop=None):
    home = N(runner=object(), accounts={"laptop": laptop} if laptop else {})
    return N(app=N(state=N(homes=N(computer=computer))), client=N(host=host), state=N(home=home))


def test_on_this_computer_lists_its_apps_without_the_denied_ones():
    found = asyncio.run(api.list_apps(request("127.0.0.1", Computer(), Laptop())))
    assert found["where"] == "here" and found["apps"] == ["Google Chrome"]


def test_from_another_device_the_linked_laptop_is_used():
    computer, laptop = Computer(), Laptop()
    found = asyncio.run(api.list_apps(request("10.0.0.5", computer, laptop)))
    assert found == {"where": "laptop", "name": "Aryan's laptop", "apps": ["Edge"]}
    done = asyncio.run(api.open_app(api.Opening(name="Edge"), request("10.0.0.5", computer, laptop)))
    assert done["text"] == "Edge was opened." and laptop.sent == [("open_app", {"app": "Edge"})]
    assert computer.opened == []


def test_a_laptop_that_is_off_opens_nothing():
    req = request("10.0.0.5", None, Laptop(connected=False))
    assert asyncio.run(api.list_apps(req))["where"] == "offline"
    with pytest.raises(HTTPException) as error:
        asyncio.run(api.open_app(api.Opening(name="Edge"), req))
    assert error.value.status_code == 409


def test_without_a_laptop_there_are_no_apps():
    assert asyncio.run(api.list_apps(request("10.0.0.5")))["where"] == "none"


def test_an_app_that_cannot_open_says_why():
    with pytest.raises(HTTPException) as error:
        asyncio.run(api.open_app(api.Opening(name="Nothing"), request("::1", Computer())))
    assert error.value.status_code == 400 and "Nothing" in error.value.detail


def test_uninstallers_and_manuals_are_not_shown():
    assert api._usable(["VLC media player", "Uninstall Node.js", "Python 3.8 Manuals (64-bit)", "Adobe offers"]) == [
        "VLC media player"
    ]


def test_permission_only_on_this_computer(tmp_path):
    import sys

    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2] / "companions" / "windows"))
    import tabs

    path = tmp_path / "companion.json"
    computer = Computer()
    computer.tabs = N(allowed=lambda: tabs.allowed(path), allow=lambda on: tabs.allow(on, path))
    here, away = request("127.0.0.1", computer), request("10.0.0.5", computer, Laptop())
    assert asyncio.run(api.permission(here)) == {"here": True, "computer_control": None}
    assert asyncio.run(api.set_permission(api.Permission(computer_control=True), here))["computer_control"] is True
    assert tabs.allowed(path) is True
    assert asyncio.run(api.permission(away)) == {"here": False, "computer_control": None}
    with pytest.raises(HTTPException) as error:
        asyncio.run(api.set_permission(api.Permission(computer_control=True), away))
    assert error.value.status_code == 403
