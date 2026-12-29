"""Browser tabs and windows: only with permission, never A1's own tab."""

import pytest

import tabs
from session import Refused


def test_tab_names_without_what_the_browser_adds():
    assert tabs.tab_name("A1 - Microphone recording - Memory usage - 70.2 MB") == "A1"
    assert tabs.tab_name("(1) YouTube - Memory usage - 266 MB") == "(1) YouTube"


def test_a1s_own_tab_is_known():
    assert tabs.is_a1("A1 - Microphone recording - Memory usage - 70 MB")
    assert tabs.is_a1("A1")
    assert not tabs.is_a1("A1 tips for chess - YouTube")


def test_tabs_are_found_by_a_few_words():
    chess = "Play Chess Online for FREE - 2 Player Chess - Chess.com - Memory usage - 588 MB"
    assert tabs.matches("chess", chess)
    assert tabs.matches("the YouTube tab", "(1) YouTube - Memory usage - 266 MB")
    assert not tabs.matches("netflix", chess)
    assert not tabs.matches("", chess)


def test_permission_is_asked_once_and_kept(tmp_path):
    path = tmp_path / "companion.json"
    assert tabs.allowed(path) is None
    tabs.allow(False, path)
    assert tabs.allowed(path) is False
    path.write_text('{"server": "x", "computer_control": false}', encoding="utf-8")
    tabs.allow(True, path)
    assert tabs.allowed(path) is True and '"server": "x"' in path.read_text(encoding="utf-8")


def test_nothing_happens_without_permission(monkeypatch):
    monkeypatch.setattr(tabs, "allowed", lambda: None)
    with pytest.raises(Refused, match="Privacy and security"):
        tabs.browser("close_tab", "chess")
    with pytest.raises(Refused):
        tabs.browser("delete_everything")


def test_a1s_own_tab_is_never_closed(monkeypatch):
    class Tab:
        Name = "A1 - Microphone recording - Memory usage - 70 MB"

    closed = []
    monkeypatch.setattr(tabs, "allowed", lambda: True)
    monkeypatch.setattr(tabs, "_find", lambda name, number: (1, [Tab()], 0))
    monkeypatch.setattr(tabs, "_close", closed.append)
    with pytest.raises(Refused, match="A1's own tab"):
        tabs.browser("close_tab")
    assert closed == []
