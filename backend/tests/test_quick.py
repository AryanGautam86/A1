import pytest

from app.core.quick import quick_call, shorts_open


@pytest.mark.parametrize(
    ("said", "tool", "args"),
    [
        ("Pause.", "media_control", {"key": "pause"}),
        ("A1, can you pause the video please?", "media_control", {"key": "pause"}),
        ("next song", "media_control", {"key": "next"}),
        ("Volume up.", "set_volume", {"change": 10}),
        ("set the volume to fifty", "set_volume", {"level": 50}),
        ("mute", "set_volume", {"mute": True}),
        ("brightness 70%", "change_system_setting", {"setting": "brightness", "value": 70}),
        ("scroll down", "control_page", {"action": "scroll_down"}),
        ("close this tab", "control_browser", {"action": "close_tab"}),
        ("Turn off the Wi-Fi.", "switch_setting", {"action": "wifi_off"}),
        ("how much battery do I have", "get_battery", {}),
        ("set a timer for 30 seconds", "set_timer", {"minutes": 0.5, "label": ""}),
    ],
)
def test_short_commands_need_no_ai(said, tool, args):
    assert quick_call(said) == (tool, {**args, "nothing_else": True})


@pytest.mark.parametrize(
    "said",
    ["next", "up", "continue", "play kesariya", "set a timer for 5 minutes for tea",
     "what is the weather", "pause and then play the next song", "timer for 0 minutes", ""],
)
def test_everything_else_goes_to_the_ai(said):
    assert quick_call(said) is None


def test_in_shorts_scrolling_is_for_the_ai():
    history = [
        {"role": "user", "content": [{"type": "text", "text": "play shorts"}]},
        {"role": "assistant", "content": [
            {"type": "tool_use", "name": "control_page", "input": {"action": "play_shorts"}}]},
        {"role": "user", "content": [{"type": "text", "text": "scroll down"}]},
    ]
    assert shorts_open(history) and quick_call("scroll down", shorts_open(history)) is None
    assert quick_call("pause", shorts_open(history)) is not None
