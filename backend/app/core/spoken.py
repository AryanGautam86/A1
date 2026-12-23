"""Turns a written result into the few words that A1 says aloud, without asking the AI again."""

import re
import unicodedata
from collections import Counter

LIMIT = 300  # about 20 seconds of speech
_SENTENCE = re.compile(r"(?<=[.!?।])\s+(?=[^\sa-z])")
_ITEM = re.compile(r"^\s*(?:[-•*]|\d+[.)])\s+")
# A second wish in the same request, such as "... and email it to Priya".
_MORE = re.compile(
    r"\b(?:and|then|also|aur)\b.*\b(?:e-?mail|mail|send|share|remember|remind|save|open|play|"
    r"add|book|schedule|draft|write|route|directions)\b", re.I | re.S,
)
_LANGUAGES = {"DEVANAGARI": "Hindi", "ARABIC": "Urdu"}


def script(text: str) -> str:
    """The alphabet that most letters belong to, such as LATIN or DEVANAGARI."""
    names = Counter(unicodedata.name(c, "?").split()[0] for c in text if c.isalpha())
    return names.most_common(1)[0][0] if names else "LATIN"


def language_hint(text: str) -> str:
    """Tells a specialist the user's language. It cannot see what the user said."""
    letters = script(text)
    return "" if letters == "LATIN" else f" Answer in {_LANGUAGES.get(letters, letters.title())}."


def asks_for_more(text: str) -> bool:
    return _MORE.search(text) is not None


def _first_sentences(text: str, limit: int) -> str:
    kept = ""
    for sentence in _SENTENCE.split(text)[:3]:
        if kept and len(kept) + len(sentence) >= limit:
            break
        kept = f"{kept} {sentence}".strip()
    return kept


def to_say(answer: str, user_text: str) -> str:
    """The start of an answer, or its first three points.

    Empty if the AI has to put it into words: a table, another alphabet, or one endless sentence.
    """
    plain = re.sub(r"\s?\[\d+\]|[*_`]|^#+ ", "", answer, flags=re.M)
    lines = [line.strip() for line in plain.splitlines() if line.strip()]
    if not lines or lines[0].startswith("|") or script(plain) != script(user_text):
        return ""
    if not _ITEM.match(lines[0]) and not lines[0].endswith(":"):
        words = _first_sentences(lines[0], LIMIT)
    else:
        intro = [] if _ITEM.match(lines[0]) else [lines[0]]
        items = [_ITEM.sub("", line) for line in lines if _ITEM.match(line)][:3]
        if not items:
            return ""
        words = " ".join(
            [*intro, *(i if i[-1] in ".!?।" else f"{i}." for i in items)]
        )
    return words if len(words) <= LIMIT * 1.5 else ""
