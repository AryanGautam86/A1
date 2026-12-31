"""Finds YouTube videos.

With a key, the official YouTube Data API (free: about 100 searches a day). Without one,
`videos` reads YouTube's own search page, as a browser would. `first_video` needs the key: without
it, A1 opens the first result through DuckDuckGo instead.
"""

import json
import logging
import re

import httpx

log = logging.getLogger("uvicorn.error")
SEARCH = "https://www.googleapis.com/youtube/v3/search"
SEARCH_PAGE = "https://www.youtube.com/results"
_PAGE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0 Safari/537.36"
    ),
    "Accept-Language": "en",
}
_DATA = re.compile(r"var ytInitialData = (\{.*?\});</script>", re.S)


def _video_id(video: str) -> bool:
    return len(video) == 11 and video.replace("-", "").replace("_", "").isalnum()


def _renderers(node):
    """Every video in the search page's data, in the order shown."""
    stack = [node]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            if "videoRenderer" in item:
                yield item["videoRenderer"]
                continue
            stack.extend(reversed(list(item.values())))
        elif isinstance(item, list):
            stack.extend(reversed(item))


def read_search_page(page: str, count: int) -> list[tuple[str, str]]:
    found = _DATA.search(page)
    if not found:
        return []
    try:
        data = json.loads(found.group(1))
    except ValueError:
        return []
    videos = []
    for video in _renderers(data):
        video_id = str(video.get("videoId", ""))
        title = "".join(run.get("text", "") for run in video.get("title", {}).get("runs", []))[:150]
        if _video_id(video_id) and title and video_id not in (v for v, _ in videos):
            videos.append((video_id, title))
        if len(videos) == count:
            break
    return videos


class YouTube:
    def __init__(self, web: httpx.AsyncClient, key: str | None):
        self.web, self.key = web, key

    async def first_video(self, query: str) -> tuple[str, str] | None:
        """The ID and title of the best match, or None if YouTube did not answer."""
        if not self.key:
            return None
        found = await self._api(query, 1)
        return found[0] if found else None

    async def videos(self, query: str, count: int = 5) -> list[tuple[str, str]]:
        """The best matches, best first. Empty if YouTube did not answer."""
        if self.key:
            found = await self._api(query, count)
            if found:
                return found
        try:
            response = await self.web.get(
                SEARCH_PAGE, params={"search_query": query[:200]}, headers=_PAGE_HEADERS,
                cookies={"CONSENT": "YES+1"}, timeout=10, follow_redirects=True,
            )
            response.raise_for_status()
        except httpx.HTTPError as error:
            log.warning("YouTube search page failed: %s", type(error).__name__)
            return []
        return read_search_page(response.text, count)

    async def _api(self, query: str, count: int) -> list[tuple[str, str]]:
        try:
            response = await self.web.get(SEARCH, params={
                "part": "snippet", "type": "video", "maxResults": count, "q": query[:200],
                "key": self.key,
            }, timeout=10)
            response.raise_for_status()
            items = response.json().get("items") or []
        except (httpx.HTTPError, ValueError) as error:
            log.warning("YouTube search failed: %s", type(error).__name__)
            return []
        videos = []
        for item in items:
            video = str(item.get("id", {}).get("videoId", ""))
            title = str(item.get("snippet", {}).get("title", ""))[:150]
            if _video_id(video):
                videos.append((video, title))
        return videos
