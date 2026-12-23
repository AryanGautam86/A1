"""Finds a YouTube video with the official YouTube Data API. Free: about 100 searches a day.

Without a key, A1 opens YouTube's search page instead and the user clicks the video.
"""

import logging

import httpx

log = logging.getLogger("uvicorn.error")
SEARCH = "https://www.googleapis.com/youtube/v3/search"


class YouTube:
    def __init__(self, web: httpx.AsyncClient, key: str):
        self.web, self.key = web, key

    async def first_video(self, query: str) -> tuple[str, str] | None:
        """The ID and title of the best match, or None if YouTube did not answer."""
        try:
            response = await self.web.get(SEARCH, params={
                "part": "snippet", "type": "video", "maxResults": 1, "q": query[:200],
                "key": self.key,
            }, timeout=10)
            response.raise_for_status()
            items = response.json().get("items") or []
        except (httpx.HTTPError, ValueError) as error:
            log.warning("YouTube search failed: %s", type(error).__name__)
            return None
        if not items:
            return None
        video = str(items[0].get("id", {}).get("videoId", ""))
        title = str(items[0].get("snippet", {}).get("title", ""))[:150]
        return (video, title) if len(video) == 11 and video.replace("-", "").replace("_", "").isalnum() else None
