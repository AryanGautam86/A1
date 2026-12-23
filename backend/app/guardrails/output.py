"""Checks the final answer: did A1 really do what it says it did?

Ordinary code compares the wording with the log of actions. It covers English
wording only, so it is a safety net. The action cards always show the truth.
"""

import re

_DONE = r"(?:(?:has|have) (?:now |just |successfully )*been|is now|are now)"
_FIRST = r"\bI(?:'ve| have)? (?:now |just |successfully |also )*"
_MAIL = r"(?:e-?mail|message|reply|invitation|mail)s?"
_EVENT = r"(?:event|meeting|appointment|reminder|calendar|call)s?"
_CHANGED = (
    r"(?:added|created|scheduled|booked|moved|rescheduled|updated|changed|deleted|removed|"
    r"cancell?ed)"
)
# Not a claim about what was done just now.
_NOT_NOW = re.compile(
    r"\b(?:not|never|once|when|if|until|unless|will|would|before|after|already|earlier|"
    r"previously|yesterday|last|practice)\b|n't\b|\?", re.I,
)

CLAIMS = [
    (
        re.compile(rf"{_FIRST}(?:opened|launched|started) (?!by\b)(?:the |your )?[A-Z]", 0),
        {"open_app", "start_control_session"},
        "nothing was opened on the laptop",
    ),
    (
        re.compile(
            rf"{_FIRST}(?:posted|left|added)\b.*\bcomment\b|\bcomment {_DONE} posted\b"
            r"|\byour comment was posted\b|^comment posted\b", re.I,
        ),
        {"figma_post_comment"},
        "no comment was posted",
    ),
    (
        re.compile(
            rf"{_FIRST}(?:sent|e-?mailed)\b|\b{_MAIL} {_DONE} sent\b|\byour {_MAIL} (?:was|were) sent\b"
            rf"|^(?:your )?{_MAIL} sent\b|^sent\b", re.I,
        ),
        {"gmail_send", "send_whatsapp"},
        "no email or message was sent",
    ),
    (
        re.compile(
            rf"{_FIRST}{_CHANGED}\b.*\b{_EVENT}\b|\b{_EVENT}\b.* {_DONE} {_CHANGED}\b"
            rf"|\byour {_EVENT}\b.* (?:was|were) {_CHANGED}\b|^{_EVENT} {_CHANGED}\b", re.I,
        ),
        {"calendar_create", "calendar_update", "calendar_delete"},
        "nothing in your calendar was changed",
    ),
]


def unsupported_claims(answer: str) -> list[tuple[set[str], str]]:
    """Claims in the answer, each with the tools that could make it true."""
    sentences = re.split(r"(?<=[.!?])\s+|\n+", answer.replace("’", "'").replace("*", ""))
    return [
        (tools, note)
        for pattern, tools, note in CLAIMS
        if any(pattern.search(s.strip()) and not _NOT_NOW.search(s) for s in sentences)
    ]


def correction(answer: str, executed: set[str]) -> str:
    """A sentence to add if the log does not support the answer, or an empty text."""
    wrong = [note for tools, note in unsupported_claims(answer) if not tools & executed]
    return f"\n\nCorrection: my activity log shows that {' and '.join(wrong)} just now." if wrong else ""
