"""Short spoken commands that need no AI, such as "pause" or "volume up".

Voice mode only. Each one becomes the same tool call that the AI would make, so approvals,
limits and the log work as for any other call. Anything that is not on this list, or that
depends on what is on the screen, goes to the AI as before.
"""

import re

_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100, "a": 1, "an": 1,
}
_NUMBER = r"(\d{1,4}(?:\.\d+)?|" + "|".join(_NUMBERS) + r")"
_THE = r"(?:the |this |my )?"
_THING = r"(?: (?:the |this |my )?(?:song|music|video|track|audio))?"
_TAB = r"(?: (?:the |this )?(?:tab|window))?"


def _number(word: str) -> float:
    return float(word) if word[0].isdigit() else float(_NUMBERS[word])


def _clean(text: str) -> str:
    text = text.lower().replace("’", "'")
    text = re.sub(r"[^\w\s.%'-]", " ", text)
    text = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", text)  # full stops, but not 2.5
    text = re.sub(r"^(?:(?:please|can you|could you|a1|hey|ok|okay)\s+)+", "", text.strip())
    text = re.sub(r"(?:\s+(?:please|now|a little|a bit))+$", "", text)
    return re.sub(r"\s+", " ", text).strip()


# (pattern, tool, input). The input may use the groups of the pattern through a function.
_RULES: list[tuple[str, str, object]] = [
    (rf"pause{_THING}", "media_control", {"key": "pause"}),
    (rf"(?:play|resume|unpause){_THING}(?: again)?|continue (?:the |this |my )?(?:song|music|video|track|audio)", "media_control", {"key": "play"}),
    (rf"stop{_THING}", "media_control", {"key": "stop"}),
    (rf"(?:play )?(?:the )?next (?:song|track)|skip (?:this |the )?(?:song|track)",
     "media_control", {"key": "next"}),
    (r"(?:play )?(?:the )?(?:previous|last) (?:song|track)", "media_control", {"key": "previous"}),
    (r"(?:turn it |make it )?louder|turn it up|(?:turn )?(?:the )?volume up"
     r"|increase (?:the )?volume", "set_volume", {"change": 10}),
    (r"(?:turn |make it )?(?:quieter|softer)|(?:turn )?(?:the )?volume down|turn it down"
     r"|decrease (?:the )?volume|lower (?:the )?volume", "set_volume", {"change": -10}),
    (r"(?:turn (?:the )?volume up|volume up) a lot|much louder", "set_volume", {"change": 20}),
    (r"(?:turn (?:the )?volume down|volume down) a lot|much quieter", "set_volume", {"change": -20}),
    (rf"(?:set (?:the )?)?volume (?:to |at )?{_NUMBER}(?: ?%| percent)?",
     "set_volume", lambda m: {"level": min(100, int(_number(m[1])))}),
    (r"mute(?: (?:the )?(?:sound|volume|computer|laptop))?", "set_volume", {"mute": True}),
    (r"unmute(?: (?:the )?(?:sound|volume|computer|laptop))?", "set_volume", {"mute": False}),
    (r"(?:make (?:the )?screen |make it )?brighter|(?:turn )?(?:the )?brightness up"
     r"|increase (?:the )?brightness", "change_system_setting",
     {"setting": "brightness", "change": 10}),
    (r"(?:make (?:the )?screen |make it )?darker|(?:turn )?(?:the )?brightness down"
     r"|decrease (?:the )?brightness|lower (?:the )?brightness", "change_system_setting",
     {"setting": "brightness", "change": -10}),
    (rf"(?:set (?:the )?)?brightness (?:to |at )?{_NUMBER}(?: ?%| percent)?",
     "change_system_setting",
     lambda m: {"setting": "brightness", "value": max(5, min(100, int(_number(m[1]))))}),
    (r"scroll down", "control_page", {"action": "scroll_down"}),
    (r"scroll up", "control_page", {"action": "scroll_up"}),
    (r"(?:go |scroll )?(?:to )?the top(?: of the page)?", "control_page", {"action": "top"}),
    (r"(?:go |scroll )?(?:to )?the bottom(?: of the page)?", "control_page", {"action": "bottom"}),
    (r"(?:refresh|reload)(?: (?:the |this )?page)?", "control_page", {"action": "refresh"}),
    (r"(?:go )?full ?screen|make it full ?screen", "control_page", {"action": "full_screen"}),
    (r"exit full ?screen|leave full ?screen", "control_page", {"action": "exit_full_screen"}),
    (r"skip (?:the |this )?ad(?:vert)?s?", "control_page", {"action": "skip_ad"}),
    (r"(?:go to (?:the )?|switch to (?:the )?)?next tab", "control_browser", {"action": "next_tab"}),
    (r"(?:go to (?:the )?|switch to (?:the )?)?previous tab", "control_browser",
     {"action": "previous_tab"}),
    (r"(?:open )?(?:a )?new tab", "control_browser", {"action": "new_tab"}),
    (r"close (?:this |the )?tab", "control_browser", {"action": "close_tab"}),
    (rf"maximi[sz]e{_TAB}", "control_browser", {"action": "maximize"}),
    (rf"minimi[sz]e{_TAB}", "control_browser", {"action": "minimize"}),
    (r"(?:turn |switch )?(?:the )?bluetooth on|(?:turn|switch) on (?:the )?bluetooth",
     "switch_setting", {"action": "bluetooth_on"}),
    (r"(?:turn |switch )?(?:the )?bluetooth off|(?:turn|switch) off (?:the )?bluetooth",
     "switch_setting", {"action": "bluetooth_off"}),
    (r"(?:turn |switch )?(?:the )?wi-?fi on|(?:turn|switch) on (?:the )?wi-?fi",
     "switch_setting", {"action": "wifi_on"}),
    (r"(?:turn |switch )?(?:the )?wi-?fi off|(?:turn|switch) off (?:the )?wi-?fi",
     "switch_setting", {"action": "wifi_off"}),
    (r"(?:turn on |switch to )?dark mode(?: on)?", "switch_setting", {"action": "dark_mode"}),
    (r"(?:turn on |switch to )?light mode(?: on)?", "switch_setting", {"action": "light_mode"}),
    (r"(?:check (?:the )?)?battery|how much battery(?: is (?:left|there))?(?: do i have)?"
     r"|what(?:'s| is) (?:the |my )?battery(?: level)?", "get_battery", {}),
    (rf"(?:set |start )?(?:a )?timer (?:for )?{_NUMBER} (minutes?|mins?|seconds?|secs?|hours?)"
     rf"|{_NUMBER} (minutes?|mins?|seconds?|secs?|hours?) timer",
     "set_timer", lambda m: _timer(m)),
]
_COMPILED = [(re.compile(pattern), tool, made) for pattern, tool, made in _RULES]
# What the page does in Shorts: there "scroll down" means the next Short, so the AI decides.
_SHORTS = {"play_shorts", "open_short", "next_short", "previous_short", "stay_short"}


def _timer(found: re.Match) -> dict:
    amount, unit = (found[1], found[2]) if found[1] else (found[3], found[4])
    minutes = _number(amount) * {"s": 1 / 60, "h": 60}.get(unit[0], 1)
    return {"minutes": round(minutes, 2), "label": ""}


def quick_call(text: str, in_shorts: bool = False) -> tuple[str, dict] | None:
    """The tool call for a short command, or None if the AI should decide."""
    words = _clean(text)
    if not words or len(words) > 60:
        return None
    for pattern, tool, made in _COMPILED:
        found = pattern.fullmatch(words)
        if found is None:
            continue
        if tool == "control_page" and in_shorts:
            return None
        args = made(found) if callable(made) else dict(made)
        if tool == "set_timer" and not 0 < args["minutes"] <= 1440:
            return None
        return tool, {**args, "nothing_else": True}
    return None


def is_quick(text: str) -> bool:
    return quick_call(text) is not None


def shorts_open(history: list[dict]) -> bool:
    """True if A1 worked with Shorts in the last few requests."""
    turns = 0
    for message in reversed(history):
        if message["role"] == "user" and message["content"][0].get("type") == "text":
            turns += 1
            if turns > 4:
                return False
        for block in message["content"]:
            if block.get("type") == "tool_use" and block.get("name") == "control_page" \
                    and block.get("input", {}).get("action") in _SHORTS:
                return True
    return False
