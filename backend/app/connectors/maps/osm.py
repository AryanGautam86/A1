"""Free map services based on OpenStreetMap.

These are run by volunteers. Their rules: at most one request a second, a clear
User-Agent, no repeated identical requests, and visible credit on screen.
  https://operations.osmfoundation.org/policies/nominatim/
  https://routing.openstreetmap.de/about.html
"""

import asyncio
import math
import time
from collections import OrderedDict
from dataclasses import dataclass

import httpx

from app.tools.base import ToolError

USER_AGENT = "A1-Assistant/0.1 (personal project)"
SEARCH_URL = "https://nominatim.openstreetmap.org/search"
AREA_URL = "https://nominatim.openstreetmap.org/reverse"
ROUTE_URL = "https://routing.openstreetmap.de/routed-{profile}/route/v1/driving/{points}"
CACHE_SIZE = 200


@dataclass(frozen=True)
class Place:
    id: str
    name: str
    address: str
    latitude: float
    longitude: float
    website: str | None = None
    phone: str | None = None
    hours: str | None = None

    @property
    def position(self) -> tuple[float, float]:
        return self.latitude, self.longitude


@dataclass(frozen=True)
class Route:
    metres: float
    seconds: float
    line: list[tuple[float, float]]  # latitude, longitude


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def _clean(text: str | None, limit: int) -> str | None:
    """Anyone can edit map data, so keep each value short and on one line."""
    return " ".join(text.split())[:limit] if text else None


def _to_place(item: dict) -> Place:
    tags = item.get("extratags") or {}
    address = _clean(item.get("display_name"), 160) or ""
    website = tags.get("website") or tags.get("contact:website")
    return Place(
        id=f"osm:{item['osm_type']}/{item['osm_id']}",
        name=_clean(item.get("name"), 80) or address.split(",")[0],
        address=address,
        latitude=float(item["lat"]),
        longitude=float(item["lon"]),
        website=website if website and website.startswith(("https://", "http://")) else None,
        phone=_clean(tags.get("phone") or tags.get("contact:phone"), 40),
        hours=_clean(tags.get("opening_hours"), 80),
    )


class OpenStreetMap:
    def __init__(self, client: httpx.AsyncClient, interval: float = 1.1):
        self.client = client
        self.interval = interval
        self._locks: dict[str, asyncio.Lock] = {}
        self._last: dict[str, float] = {}
        self._cache: OrderedDict[str, dict | list] = OrderedDict()

    async def _get(self, url: str, params: dict) -> dict | list:
        full = httpx.URL(url, params=params)
        key = str(full)
        async with self._locks.setdefault(full.host, asyncio.Lock()):
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]
            wait = self._last.get(full.host, 0) + self.interval - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            try:
                response = await self.client.get(full, headers={"User-Agent": USER_AGENT})
                response.raise_for_status()
                data = response.json()
            except (httpx.HTTPError, ValueError) as error:
                raise ToolError("The free map service is not responding right now.") from error
            finally:
                self._last[full.host] = time.monotonic()
            self._cache[key] = data
            if len(self._cache) > CACHE_SIZE:
                self._cache.popitem(last=False)
            return data

    async def find(self, text: str) -> Place | None:
        items = await self._get(SEARCH_URL, {"q": text, "format": "jsonv2", "limit": 1})
        return _to_place(items[0]) if items else None

    async def area(self, position: tuple[float, float], with_city: bool = True) -> dict[str, str]:
        """City, state and country of a position, in English. Unknown parts are left out."""
        data = await self._get(
            AREA_URL,
            {
                "lat": f"{position[0]:.5f}", "lon": f"{position[1]:.5f}", "format": "jsonv2",
                "zoom": 18 if with_city else 6, "accept-language": "en",
            },
        )
        address = data.get("address", {}) if isinstance(data, dict) else {}
        parts = {
            "city": ("city", "town", "municipality", "village"),
            "state": ("state", "region", "province", "territory"),
            "country": ("country",),
        }
        if not with_city:
            del parts["city"]
        found = {}
        for part, keys in parts.items():
            if name := next((_clean(address.get(k), 60) for k in keys if address.get(k)), None):
                found[part] = name
        return found

    async def nearby(
        self, query: str, center: tuple[float, float], radius_km: float
    ) -> list[tuple[float, Place]]:
        """Places within the radius as (metres, place), nearest first."""
        lat, lon = center
        dlat = radius_km / 111
        dlon = dlat / max(0.1, math.cos(math.radians(lat)))
        items = await self._get(
            SEARCH_URL,
            {
                "q": query,
                "format": "jsonv2",
                "limit": 30,
                "extratags": 1,
                "bounded": 1,
                "viewbox": f"{lon - dlon:.5f},{lat + dlat:.5f},{lon + dlon:.5f},{lat - dlat:.5f}",
            },
        )
        found = [(distance_m(center, p.position), p) for p in map(_to_place, items)]
        return sorted(
            (f for f in found if f[0] <= radius_km * 1000), key=lambda f: f[0]
        )

    async def route(
        self, start: tuple[float, float], end: tuple[float, float], profile: str
    ) -> Route:
        points = f"{start[1]:.6f},{start[0]:.6f};{end[1]:.6f},{end[0]:.6f}"
        try:
            data = await self._get(
                ROUTE_URL.format(profile=profile, points=points),
                {"overview": "simplified", "geometries": "geojson"},
            )
        except ToolError as error:
            if isinstance(error.__cause__, httpx.HTTPStatusError):
                raise ToolError("No route was found between these places.") from error
            raise
        best = data["routes"][0]
        line = [(lat, lon) for lon, lat in best["geometry"]["coordinates"]]
        return Route(best["distance"], best["duration"], line)
