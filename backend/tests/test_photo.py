import asyncio
from uuid import uuid4

import httpx
import pytest

from app.connectors.maps.osm import OpenStreetMap
from app.tools.base import Services, ToolContext, ToolError
from app.tools.photo import SHOW_PHOTO, ShowPhoto

SRC = "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/a1/Gate.jpg/1280px-Gate.jpg"


def page(title="India Gate", kind="landmark", dim=1000, src=SRC, index=1):
    return {
        "index": index, "title": title, "description": "Arch in <b>New Delhi</b>", "extract": "It is an arch.",
        "fullurl": "https://en.wikipedia.org/wiki/India_Gate", "pageimage": "Gate.jpg",
        "coordinates": [{"lat": 28.6, "lon": 77.2, "globe": "earth", "type": kind, "dim": dim}],
        "thumbnail": {"source": src + "?utm_source=x", "width": 1280, "height": 900},
    }


def show(name, pages, area=None, seen=None):
    """`pages` maps what is searched for to the pages that are found."""
    def locate(request):
        if seen is not None:
            seen.append(dict(request.url.params))
        return httpx.Response(200, json={"address": area}) if area else httpx.Response(500)

    async def ask(q):
        if pages is None:
            return None
        if q.get("prop") == "imageinfo":
            about = {"Artist": {"value": "<a href='x'>Priya &amp; Co</a>"}, "LicenseShortName": {"value": "CC BY 4.0"}}
            return {"query": {"pages": [{"imageinfo": [{"extmetadata": about}]}]}}
        return {"query": {"pages": pages.get(q.get("gsrsearch") or q["gpsprofile"], [])}}

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(locate)) as http:
            services = Services(OpenStreetMap(http, interval=0), None, None)
            return await SHOW_PHOTO.run(ShowPhoto(name=name), ToolContext(services, uuid4(), None, None, ask))

    return asyncio.run(go())


DELHI = {"suburb": "x", "city": "New Delhi", "state": "Delhi", "country": "India"}


def test_photo_with_city_state_and_country():
    output = show("India Gate", {"India Gate": [page()]}, DELHI)
    [card] = output.artifacts
    assert card.kind == "photo" and card.title == "India Gate"
    assert card.data["where"] == {"city": "New Delhi", "state": "Delhi", "country": "India"}
    assert card.data["src"] == SRC and card.data["credit"] == "Priya & Co"
    assert card.data["about"] == "Arch in New Delhi"
    assert "Location: New Delhi, Delhi, India" in output.text
    assert SHOW_PHOTO.untrusted_output


def test_spelling_mistake():
    output = show("effil tower", {"fuzzy": [page("Eiffel Tower")]}, DELHI)
    assert output.artifacts[0].title == "Eiffel Tower"


@pytest.mark.parametrize("kind, dim", [("country", 1000), ("river", 1000), ("mountain", 1000), (None, 3_000_000)])
def test_a_country_has_no_city(kind, dim):
    seen = []
    output = show("India", {"India": [page("India", kind, dim)]}, DELHI, seen)
    assert output.artifacts[0].data["where"] == {} and not any("lat" in q for q in seen)


def test_a_state_has_no_city():
    output = show("Kerala", {"Kerala": [page("Kerala", "adm1st", 400_000)]}, DELHI)
    assert list(output.artifacts[0].data["where"]) == ["state", "country"]


def test_a_state_that_wikipedia_does_not_mark():
    area = {"city": "Kochi", "state": "Kerala", "country": "India"}
    output = show("Kerala", {"Kerala": [page("Kerala", None)]}, area)
    assert output.artifacts[0].data["where"] == {"state": "Kerala", "country": "India"}


def test_shown_even_if_the_map_service_fails():
    assert show("India Gate", {"India Gate": [page()]}).artifacts[0].data["where"] == {}


def test_never_shows_something_else_or_from_elsewhere():
    other = page("Gates of Delhi", index=2)
    empty = {**page(), "thumbnail": {}}
    for pages in ([], [empty, other], [page(src="https://evil.example/x.jpg")]):
        with pytest.raises(ToolError):
            show("India Gate", {"India Gate": pages}, DELHI)


def test_wikipedia_does_not_answer():
    with pytest.raises(ToolError, match="did not answer"):
        show("India Gate", None)
