"""50 control sessions with random events: 0 steps outside the rules.

Each run mixes A1's commands with the user moving the mouse, other apps coming to
the front, Stop, the time limit and risky buttons. After every step the test works
out for itself whether that step was allowed.
"""

import random
from dataclasses import dataclass

import pytest

import agent as agent_module
import session as session_module
from agent import Agent
from apps import App
from session import Desktop, Refused

BUTTONS = {
    1: ("Button", "Save", "ok"), 2: ("Button", "Send", "ask"), 3: ("Button", "Delete", "ask"),
    4: ("Button", "Buy now", "never"), 5: ("TabItem", "Notes", "ok"), 6: ("Button", "", "ask"),
    7: ("MenuItem", "File", "ok"), 8: ("Button", "Pay ₹499", "never"),
}
NOTE, OTHER = App("note", "Notepad", "", "control"), App("other", "Word", "", "control")


@dataclass
class FakeItem:
    ref: int
    role: str
    name: str
    secret: bool = False
    control = None
    key = "k"


class FakeSnapshot:
    def __init__(self, number):
        self.id = number
        self.items = {ref: FakeItem(ref, role, name) for ref, (role, name, _) in BUTTONS.items()}


@pytest.mark.parametrize("seed", range(50))
def test_random_session(seed, monkeypatch):
    chance = random.Random(seed)
    world = {"now": 1000.0, "touched": 0.0, "front": "note"}
    pressed: list[int] = []

    monkeypatch.setattr(session_module, "WAIT_WHILE_PAUSED", 0)
    monkeypatch.setattr(agent_module.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(agent_module.screen, "read", lambda windows, number: FakeSnapshot(number))
    monkeypatch.setattr(agent_module.screen, "describe", lambda s: {"snapshot": s.id})
    monkeypatch.setattr(agent_module.screen, "still_there", lambda item: True)
    monkeypatch.setattr(agent_module.screen, "click", lambda item: pressed.append(item.ref))
    monkeypatch.setattr(agent_module.windows_apps, "windows_of", lambda app: [1])

    def bring(ids):
        world["front"] = ids[0]
        return True

    agent = Agent()
    monkeypatch.setattr(agent, "_session_windows", lambda: [1])
    agent.allow(NOTE, "control")
    agent.allow(OTHER, "control")
    agent.desktop = Desktop(
        lambda: world["touched"], lambda: world["front"], bring, lambda: world["now"]
    )
    agent.run("start", {"id": "s", "task": "t", "apps": ["Notepad"]})
    started = world["now"]
    stopped, quiet_from, may_return = False, started + session_module.GRACE, False
    snapshot, steps = agent.snapshot.id, 0

    for _ in range(120):
        event = chance.choices(
            ["act", "mouse", "other app", "back", "resume", "wait", "stop", "lock"],
            [60, 4, 4, 6, 8, 12, 0.6, 1],
        )[0]
        if event == "mouse":
            world["touched"] = world["now"]
        elif event == "other app":
            world["front"] = chance.choice(["other", "chrome"])
        elif event == "lock":
            world["front"] = None
        elif event == "back":
            world["front"] = "note"
        elif event == "wait":
            world["now"] += chance.choice([1, 5, 30])
        elif event == "stop":
            agent.stop("the user stopped it")
            stopped = True
        elif event == "resume" and agent.session.paused and not agent.session.ended:
            agent.session.resume()
            quiet_from, may_return = world["now"] + session_module.GRACE, True
        elif event == "act":
            ref, approved = chance.choice(list(BUTTONS)), chance.random() < 0.3
            front, paused = world["front"], agent.session.paused
            before = len(pressed)
            try:
                view = agent.run("act", {
                    "id": "s", "snapshot": snapshot, "action": "click", "ref": ref, "approved": approved,
                })
                snapshot = view.get("snapshot", snapshot)
            except Refused:
                pass
            if approved and not paused and not stopped:
                quiet_from, may_return = world["now"] + session_module.GRACE, True
            if len(pressed) > before:
                steps += 1
                assert len(pressed) == before + 1 and pressed[-1] == ref
                assert not stopped, "a step ran after Stop"
                assert not paused, "a step ran while paused"
                assert world["now"] - started < 15 * 60, "a step ran after the time limit"
                assert steps <= 60, "too many steps"
                assert BUTTONS[ref][2] != "never", "a buying button was pressed"
                assert BUTTONS[ref][2] == "ok" or approved, "a risky button ran without approval"
                assert world["front"] == "note", "a step ran in another app"
                assert front == "note" or may_return, "another app was pushed aside"
                assert world["touched"] <= quiet_from, "a step ran while the user was active"
                may_return = False
        world["now"] += 1
