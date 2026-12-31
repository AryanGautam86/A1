"""Devices without laptop control: A1 plays and controls videos inside its own page."""

import asyncio
import json
from uuid import uuid4

import pytest

from app.agents.device_control.tools import (
    Media, Page, Play, Volume, control_page, media_control, play_on_youtube, set_volume,
)
from app.connectors.youtube import read_search_page
from app.tools.base import Services, ToolContext, ToolError


class FakeYouTube:
    def __init__(self, found):
        self.found, self.asked = found, []

    async def first_video(self, query):
        return None

    async def videos(self, query, count=5):
        self.asked.append(query)
        return self.found


class Page_:
    """The browser: answers each command with what the player in A1's page did."""

    def __init__(self, *answers):
        self.answers, self.sent, self.opened = list(answers), [], []

    async def __call__(self, command):
        self.sent.append(command)
        return self.answers.pop(0) if self.answers else (False, "")

    async def open(self, url):
        self.opened.append(url)
        return True


def context(page, youtube=None, laptop=None):
    services = Services(*[None] * 6, laptop, None, youtube)
    return ToolContext(services, uuid4(), None, None, None, page.open, False, page)


def test_a_song_plays_inside_the_page():
    page = Page_((True, "Tum Hi Ho"))
    youtube = FakeYouTube([("abcdefghijk", "Tum Hi Ho &amp; more"), ("bcdefghijkl", "Other")])
    output = asyncio.run(play_on_youtube(Play(what="tum hi ho"), context(page, youtube)))
    assert page.sent == [{"do": "play", "videos": [
        {"id": "abcdefghijk", "title": "Tum Hi Ho & more"}, {"id": "bcdefghijkl", "title": "Other"},
    ]}]
    assert output.spoken == "Playing Tum Hi Ho." and not page.opened


def test_a_video_that_may_not_play_outside_youtube_opens_on_youtube():
    page = Page_((False, ""))
    youtube = FakeYouTube([("abcdefghijk", "Song")])
    output = asyncio.run(play_on_youtube(Play(what="song"), context(page, youtube)))
    assert page.opened == ["https://www.youtube.com/watch?v=abcdefghijk"]
    assert "cannot control that tab" in output.text


def test_the_browser_may_want_a_tap_first():
    page = Page_((False, "Song is on the screen. Tap play to start it."))
    output = asyncio.run(play_on_youtube(Play(what="song"), context(page, FakeYouTube([("abcdefghijk", "Song")]))))
    assert output.spoken == "Song is on the screen. Tap play to start it." and not page.opened


def test_pause_skip_and_volume_go_to_the_page():
    page = Page_((True, "Paused."), (True, "Forward 10 seconds."), (True, "Video volume 70."))
    here = context(page)
    assert asyncio.run(media_control(Media(key="pause"), here)).spoken == "Paused."
    assert asyncio.run(control_page(Page(action="skip_forward"), here)).spoken == "Forward 10 seconds."
    assert asyncio.run(set_volume(Volume(change=20), here)).spoken == "Video volume 70."
    assert [c["do"] for c in page.sent] == ["media", "page", "volume"]


def test_what_the_page_cannot_do_says_what_it_can():
    page = Page_((False, "The video in A1 cannot scroll down."))
    with pytest.raises(ToolError, match="cannot scroll down.*laptop control"):
        asyncio.run(control_page(Page(action="scroll_down"), context(page)))


def test_a_linked_laptop_still_comes_first():
    class Laptop:
        connected = True

        async def command(self, do, changes=True, **args):
            return "Paused on the laptop."

    page = Page_()
    output = asyncio.run(media_control(Media(key="pause"), context(page, laptop=Laptop())))
    assert output.spoken == "Paused on the laptop." and page.sent == []


def test_reads_youtubes_search_page():
    data = {"contents": [
        {"adSlotRenderer": {}},
        {"videoRenderer": {"videoId": "abcdefghijk", "title": {"runs": [{"text": "Tum Hi Ho"}]}}},
        {"shelf": [{"videoRenderer": {"videoId": "bcdefghijkl", "title": {"runs": [{"text": "B"}, {"text": "C"}]}}}]},
        {"videoRenderer": {"videoId": "abcdefghijk", "title": {"runs": [{"text": "Again"}]}}},
        {"videoRenderer": {"videoId": "bad", "title": {"runs": [{"text": "Bad"}]}}},
    ]}
    page = f"<script>var ytInitialData = {json.dumps(data)};</script>"
    assert read_search_page(page, 5) == [("abcdefghijk", "Tum Hi Ho"), ("bcdefghijkl", "BC")]
    assert read_search_page(page, 1) == [("abcdefghijk", "Tum Hi Ho")]
    assert read_search_page("<html>nothing</html>", 5) == []
