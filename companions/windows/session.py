"""One approved period of control, with its limits. The laptop enforces them itself."""

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

MAX_MINUTES = 15
MAX_ACTIONS = 60
WAIT_WHILE_PAUSED = 20  # seconds that a command waits for the user to press Resume
GRACE = 2.0  # seconds for the user's hand to leave the mouse after a click


class Refused(Exception):
    """Nothing was done. The text goes back to A1."""


class NeedsApproval(Refused):
    """The user must approve this step on its own."""


@dataclass
class Desktop:
    """What a session needs to know about the laptop. Replaced in the tests."""

    last_input: Callable[[], float]  # when the user last touched anything, as time.monotonic()
    front_app: Callable[[], str | None]  # ID of the allowed app in front, or None
    bring_forward: Callable[[list[str]], bool]
    clock: Callable[[], float] = time.monotonic


@dataclass
class Session:
    id: str
    task: str
    apps: list[str]  # app IDs, fixed when approved
    desktop: Desktop
    on_change: Callable[[], None] = lambda: None
    minutes: int = MAX_MINUTES
    actions: int = 0
    ended: str | None = None  # the reason, once it has ended
    paused: str | None = None
    # Text that A1 itself typed, by field.
    own_text: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        self.until = self.desktop.clock() + min(self.minutes, MAX_MINUTES) * 60
        self._resumed = threading.Event()
        self._hands_off()

    def _hands_off(self) -> None:
        """The user just clicked Approve or Resume, so that input does not count."""
        self.quiet_from = self.desktop.clock() + GRACE
        self.may_bring_forward = True

    def end(self, reason: str) -> None:
        if self.ended is None:
            self.ended = reason
            self._resumed.set()
            self.on_change()

    def resume(self) -> None:
        if self.paused and not self.ended:
            self.paused = None
            self._hands_off()
            self._resumed.set()
            self.on_change()

    def approved_step(self) -> None:
        """The user was just in the browser to approve one step."""
        if not self.paused:
            self._hands_off()

    def _pause(self, reason: str) -> None:
        self.paused = reason
        self._resumed.clear()
        self.on_change()
        self._resumed.wait(WAIT_WHILE_PAUSED)
        self._alive()
        if self.paused:
            raise Refused(
                f"Control is paused: {reason} The user can press Resume in the A1 bar on the laptop. "
                "Stop here and tell them."
            )

    def _alive(self) -> None:
        if self.ended is None and self.desktop.clock() >= self.until:
            self.end("the time limit was reached")
        if self.ended:
            raise Refused(f"The control session has ended: {self.ended}. Do not try again.")

    def check(self, *, acting: bool) -> None:
        """Called before every look at the screen and before every action."""
        self._alive()
        if acting and self.actions >= MAX_ACTIONS:
            self.end(f"the limit of {MAX_ACTIONS} actions was reached")
            self._alive()
        if self.paused:
            self._pause(self.paused)
        while True:
            if self.desktop.last_input() > self.quiet_from:
                self._pause("the user is using the laptop.")
                continue
            if self.desktop.front_app() in self.apps:
                self.may_bring_forward = False
                return
            if self.may_bring_forward and self.desktop.bring_forward(self.apps):
                self.may_bring_forward = False
                return
            self._pause("another app is in front.")

    def count(self) -> None:
        self.actions += 1
        self.on_change()
