"""Hides secrets before text is saved or sent to the AI service.

Patterns cannot catch everything, so this is a safety net, not a guarantee.
"""

import re

HIDDEN = "[hidden]"

_CARD = re.compile(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)")
_SECRETS = [
    # API keys of common services
    re.compile(r"\b(?:gsk_|figd_|GOCSPX-|sk-|ghp_|github_pat_|xox[abp]-|AIza|AKIA)[A-Za-z0-9_\-]{12,}"),
    # The password inside a database address
    re.compile(r"(?<=://)[^\s:/@]+:[^\s@]+(?=@)"),
    # "password: abc", "password = abc", "password is abc123"
    re.compile(r"(?i)\b(?:password|passcode|passwd)\s*[:=]\s*\S+"),
    re.compile(r"(?i)\b(?:password|passcode|passwd)\s+is\s+(?=\S*\d)\S+"),
    re.compile(r"(?i)\b(?:otp|cvv|cvc)\b\D{0,12}\d{3,8}\b"),
]


def _is_card(number: str) -> bool:
    digits = [int(d) for d in number if d.isdigit()]
    total = sum(digits[-1::-2]) + sum(sum(divmod(2 * d, 10)) for d in digits[-2::-2])
    return total % 10 == 0


def redact(text: str) -> str:
    text = _CARD.sub(lambda m: HIDDEN if _is_card(m[0]) else m[0], text)
    for pattern in _SECRETS:
        text = pattern.sub(HIDDEN, text)
    return text
