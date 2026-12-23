"""The timers that are running, with their time left. Used by this program and by A1 itself."""

import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass


@dataclass
class Running:
    label: str
    ends: float  # time.time() when it rings
    stop: Callable[[], None]


def duration(seconds: float) -> str:
    seconds = max(0, round(seconds))
    hours, rest = divmod(seconds, 3600)
    parts = [(hours, "hour"), (rest // 60, "minute"), (rest % 60, "second")]
    return " ".join(f"{n} {word}{'s' if n != 1 else ''}" for n, word in parts if n) or "0 seconds"


def _matches(words: set[str], label: str) -> bool:
    """Spoken words are often heard a little wrong: "T timer" for "tea timer"."""
    have = set(re.findall(r"\w+", label.lower()))
    return any(a.startswith(b) or b.startswith(a) for a in words for b in have)


def _name(timer: Running) -> str:
    return f"the {timer.label} timer" if timer.label else "the timer"


class Timers:
    def __init__(self):
        self.running: list[Running] = []
        self.lock = threading.Lock()

    def add(self, label: str, seconds: float, stop: Callable[[], None]) -> Running:
        timer = Running(label.strip()[:100], time.time() + seconds, stop)
        with self.lock:
            self.running.append(timer)
        return timer

    def done(self, timer: Running) -> None:
        with self.lock:
            if timer in self.running:
                self.running.remove(timer)

    def left(self) -> str:
        with self.lock:
            running = sorted(self.running, key=lambda t: t.ends)
        if not running:
            return "No timer is running."
        return " ".join(
            f"T{_name(t)[1:]} has {duration(t.ends - time.time())} left, it rings at "
            f"{time.strftime('%H:%M:%S', time.localtime(t.ends))}." for t in running
        )

    def cancel(self, label: str = "") -> str:
        """Without a label, every timer stops. Otherwise the ones whose label has its words."""
        words = set(re.findall(r"\w+", label.lower())) - {"the", "timer", "my", "a"}
        with self.lock:
            chosen = [t for t in self.running if not words or _matches(words, t.label)]
            for timer in chosen:
                self.running.remove(timer)
        if not chosen:
            if not self.running:
                return "No timer is running."
            return f"No timer is called {label}. Running: " + ", ".join(
                _name(t) for t in self.running
            ) + "."
        for timer in chosen:
            timer.stop()
        names = [_name(t) for t in chosen]
        return f"Cancelled {', '.join(names)}." if len(names) < 3 else f"Cancelled {len(names)} timers."
