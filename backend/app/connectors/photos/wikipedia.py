"""Free photos of places and things from Wikipedia, with the name of the photographer.

The user's browser sends the questions, and this file decides what to ask and checks the
answers. Wikimedia blocks programs without public contact details, but web pages may ask:
  https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy
"""

import html
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import httpx

from app.tools.base import ToolError

WIDTH = 1280
# A country or a river has no single city. Wikipedia gives its middle, which is a random village.
# Mountains often stand on a border.
TOO_BIG = {"country", "river", "waterbody", "satellite", "event", "isle", "mountain", "pass"}
REGION = {"adm1st", "adm2nd", "forest", "glacier"}
TOO_WIDE_M = 100_000


@dataclass(frozen=True)
class Photo:
    title: str
    about: str  # one line, such as "War memorial arch in New Delhi, India"
    summary: str
    src: str
    width: int
    height: int
    page: str
    credit: str
    license: str
    position: tuple[float, float] | None
    precise: bool  # False: only state and country make sense


def _short(text: str | None, limit: int) -> str:
    plain = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return " ".join(plain.split())[:limit]


def _position(page: dict) -> tuple[tuple[float, float] | None, bool]:
    for place in page.get("coordinates", []):
        kind = place.get("type") or "landmark"
        if place.get("globe", "earth") != "earth" or kind in TOO_BIG:
            return None, False
        if kind not in REGION and float(place.get("dim") or 0) >= TOO_WIDE_M:
            return None, False
        return (float(place["lat"]), float(place["lon"])), kind not in REGION
    return None, False


class Wikipedia:
    def __init__(self, ask: Callable[[dict], Awaitable[dict | None]]):
        self.ask = ask

    async def _get(self, **params) -> dict:
        answer = await self.ask({k: str(v) for k, v in params.items()})
        if answer is None:
            raise ToolError("Wikipedia did not answer. Tell the user to try again later.")
        return answer

    async def _pages(self, **search) -> list[dict]:
        found = await self._get(
            **search,
            prop="pageimages|coordinates|description|extracts|info", inprop="url",
            piprop="thumbnail|name", pithumbsize=WIDTH, pilicense="free",
            coprop="type|dim|globe", exintro=1, explaintext=1, exsentences=3, exlimit=4,
        )
        pages = found.get("query", {}).get("pages", [])
        return sorted(pages, key=lambda page: page.get("index", 99))

    async def find(self, name: str) -> Photo | None:
        pages = await self._pages(generator="search", gsrsearch=name, gsrlimit=4)
        if not pages:
            # A spelling mistake, such as "effil tower". This search compares only titles.
            pages = await self._pages(
                generator="prefixsearch", gpssearch=name, gpsprofile="fuzzy", gpslimit=4
            )
        # The best match is first. A later one counts only if its title has every wanted word.
        wanted = set(re.findall(r"\w+", name.lower()))
        for number, page in enumerate(pages):
            image = page.get("thumbnail") or {}
            fits = number == 0 or wanted <= set(re.findall(r"\w+", page["title"].lower()))
            src = str(image.get("source", "")).split("?")[0]
            if fits and httpx.URL(src or "x:").host.endswith(".wikimedia.org"):
                try:
                    return await self._photo(page, src, image)
                except (KeyError, TypeError, ValueError) as error:
                    raise ToolError("Wikipedia sent an answer that A1 cannot read.") from error
        return None

    async def _photo(self, page: dict, src: str, image: dict) -> Photo:
        about: dict = {}
        try:
            file = await self._get(
                prop="imageinfo", iiprop="extmetadata", titles=f"File:{page['pageimage']}",
                iiextmetadatafilter="Artist|LicenseShortName",
            )
            about = file["query"]["pages"][0]["imageinfo"][0]["extmetadata"]
        except (ToolError, KeyError, IndexError):
            pass  # the link to the page still shows where the photo is from
        position, precise = _position(page)
        return Photo(
            title=_short(page["title"], 120),
            about=_short(page.get("description"), 160),
            summary=_short(page.get("extract"), 600),
            src=src,
            width=int(image.get("width", WIDTH)),
            height=int(image.get("height", WIDTH)),
            page=str(page.get("fullurl", "https://en.wikipedia.org/"))[:500],
            credit=_short((about.get("Artist") or {}).get("value"), 80),
            license=_short((about.get("LicenseShortName") or {}).get("value"), 40),
            position=position,
            precise=precise,
        )
