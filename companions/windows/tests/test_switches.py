"""Windows switches: only with permission; never cut a linked laptop off."""

import pytest

import switches
from agent import Agent
from session import Refused


def test_device_names_are_found_by_a_few_words():
    assert switches.matches("my airpods", "Aryan’s AirPods Pro")
    assert switches.matches("oneplus buds", "OnePlus Nord Buds 2r")
    assert not switches.matches("rockerz", "OnePlus Nord Buds 2r")
    assert not switches.matches("my", "Rockerz 430")


def test_nothing_changes_without_permission(monkeypatch):
    monkeypatch.setattr(switches.tabs, "allowed", lambda: None)
    with pytest.raises(Refused, match="Privacy and security"):
        switches.switch("bluetooth_off")
    with pytest.raises(Refused):
        switches.switch("format_disk")


def test_a_linked_laptop_never_loses_its_internet(monkeypatch):
    monkeypatch.setattr(switches.tabs, "allowed", lambda: True)
    for action in ("wifi_off", "airplane_on"):
        with pytest.raises(Refused, match="lose the connection"):
            Agent().run("switch", {"action": action})


def test_a_device_needs_its_name(monkeypatch):
    monkeypatch.setattr(switches.tabs, "allowed", lambda: True)
    with pytest.raises(Refused, match="Say which one"):
        switches.switch("connect_device")
