"""Reads and uses a real window through Windows accessibility. The window stays off-screen."""

import subprocess
import time
from pathlib import Path

import pytest

import apps
import screen
from agent import Agent
from apps import App
from session import Desktop, NeedsApproval, Refused, Session

TITLE = "A1 test app"


@pytest.fixture
def control(monkeypatch):
    """An agent with a running session for the test window."""
    screen.set_time_limits()
    process = subprocess.Popen(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
         str(Path(__file__).with_name("testapp.ps1"))],
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    try:
        for _ in range(100):
            time.sleep(0.2)
            window = next((w for w in apps.windows() if apps.title(w) == TITLE), None)
            if window:
                break
        time.sleep(0.5)
        app = App("test", "Test app", "", "control")
        agent = Agent()
        agent.allow(app, "control")
        monkeypatch.setattr(apps, "belongs_to", lambda w, a: apps.process_of(w) == process.pid)
        monkeypatch.setattr(apps, "front_window", lambda: window)
        desktop = Desktop(lambda: 0.0, lambda: "test", lambda ids: True)
        agent.session = Session("s", "test", ["test"], desktop)
        yield agent
    finally:
        process.kill()


def find(view, name):
    return next(i for i in view["items"] if i["name"] == name)


def step(agent, view, action, name, **extra):
    return agent.run("act", {"id": "s", "snapshot": view["snapshot"], "action": action,
                             "ref": find(view, name)["ref"], **extra})


def test_a_real_window(control):
    view = control.run("read", {"id": "s"})
    secret = find(view, "Account password")
    assert secret["secret"] and secret["value"] == "" and "hunter2" not in str(view)

    view = step(control, view, "type", "Empty note", text="milk\neggs ₹50")
    assert "eggs ₹50" in find(view, "Empty note")["value"] and "note" not in view
    view = step(control, view, "type", "Empty note", text="only milk")  # its own text
    view = step(control, view, "type", "File name", text="list.txt")
    view = step(control, view, "click", "Save")
    assert "pressed Save" in view["texts"]

    with pytest.raises(NeedsApproval, match="already there"):
        step(control, view, "type", "Old note", text="gone")
    with pytest.raises(NeedsApproval, match="'Send'"):
        step(control, view, "click", "Send")
    for options in ({}, {"approved": True}):
        with pytest.raises(Refused, match="never buys or pays"):
            step(control, view, "click", "Pay now", **options)
        with pytest.raises(Refused, match="never types passwords"):
            step(control, view, "type", "Account password", text="x", **options)
    old = view
    view = step(control, view, "click", "Send", approved=True)
    assert "pressed Send" in view["texts"]
    assert "my own words" in find(view, "Old note")["value"]
    with pytest.raises(Refused, match="newest numbers"):
        step(control, old, "click", "Save")

    # A button that opens a question must not block A1, and the question can be seen.
    started = time.monotonic()
    view = step(control, view, "click", "New")
    assert time.monotonic() - started < 8 and "question" in view["texts"]

    control.stop("the user stopped it")
    with pytest.raises(Refused, match="the user stopped it"):
        control.run("read", {"id": "s"})


def test_a_control_that_changed_is_not_pressed(control):
    view = control.run("read", {"id": "s"})
    control.snapshot.items[find(view, "Save")["ref"]].name = "Something else"
    with pytest.raises(Refused, match="nothing was pressed"):
        step(control, view, "click", "Save") if any(i["name"] == "Save" for i in view["items"]) else None
    assert not any("pressed" in t for t in control.run("read", {"id": "s"})["texts"])


def test_a_step_that_was_done_is_never_called_undone(control, monkeypatch):
    view = control.run("read", {"id": "s"})
    real = screen.click

    def click_then_stop(item):
        real(item)
        control.stop("the user stopped it")

    monkeypatch.setattr(screen, "click", click_then_stop)
    assert "The step was done, but then" in step(control, view, "click", "Save")["note"]
