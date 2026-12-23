import asyncio
import json
import time
from uuid import uuid4

import httpx
import pytest

from app.agents.maps.tools import (
    RouteRequest, SavePlace, Search, compute_route, places_search, save_place,
)
from app.connectors.maps.osm import OpenStreetMap, Place
from app.core.context import build_system
from app.core.llm import Source, Usage, read_search_answer
from app.core.registry import load_agents
from app.tools.base import Services, ToolContext, ToolError

CAFE = {
    "osm_type": "node", "osm_id": 1, "name": "Cafe\nOne", "display_name": "Cafe One, MG Road",
    "lat": "12.9720", "lon": "77.5950", "extratags": {"website": "javascript:alert(1)"},
}
FAR = {**CAFE, "osm_id": 2, "name": "Far", "lat": "12.9800"}
ROUTE = {
    "routes": [
        {"distance": 2697, "duration": 4200, "geometry": {"coordinates": [[77.5, 12.9], [77.6, 13.0]]}}
    ]
}


class FakePlaces:
    def __init__(self):
        self.saved = {}

    async def get(self, label):
        return self.saved.get(label.lower())

    async def save(self, label, place):
        self.saved[label] = place


def use(tool, value, *, location=None, items=(FAR, CAFE), places=None):
    """Runs a map tool against a fake service. Returns (output, requests made)."""
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=ROUTE if "routing" in request.url.host else list(items))

    async def get_location():
        return location

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            services = Services(OpenStreetMap(http, interval=0), places or FakePlaces(), None)
            return await tool(value, ToolContext(services, uuid4(), get_location))

    return asyncio.run(go()), requests


def test_nearby_places_are_sorted_and_clean():
    output, requests = use(places_search, Search(query="cafe", near="me"), location=(12.9716, 77.5946))
    places = output.artifacts[0].data["places"]
    assert [p["name"] for p in places] == ["Cafe One", "Far"]
    assert places[0]["website"] is None
    assert requests[0].headers["user-agent"].startswith("A1-Assistant")


def test_the_users_position_is_shown_but_never_saved_or_given_to_the_model():
    here = (12.97161, 77.59462)
    for tool, value in [
        (places_search, Search(query="cafe", near="me")),
        (compute_route, RouteRequest(origin="me", destination="12.98,77.6")),
    ]:
        output, _ = use(tool, value, location=here)
        artifact = output.artifacts[0]
        assert artifact.live_data["me"] == here
        for kept in (json.dumps(artifact.data), artifact.title, output.text):
            assert "12.97161" not in kept and "line" not in artifact.data


def test_asks_for_an_area_when_location_is_refused():
    with pytest.raises(ToolError, match="Ask which area"):
        use(places_search, Search(query="cafe", near="me"))


def test_route_summary():
    output, _ = use(compute_route, RouteRequest(origin="12.9,77.5", destination="13,77.6"))
    assert "2.7 km, about 1 h 10 min" in output.text
    assert output.artifacts[0].data["line"][0] == (12.9, 77.5)


def test_saved_places_can_be_used_by_name():
    places = FakePlaces()
    use(save_place, SavePlace(label="Home", place="MG Road"), places=places, items=[CAFE])
    assert isinstance(places.saved["home"], Place)
    _, requests = use(places_search, Search(query="cafe", near="home"), places=places)
    assert len(requests) == 1  # no lookup needed for "home"


def test_map_service_limits_are_respected():
    times = []

    def handler(request):
        times.append(time.monotonic())
        return httpx.Response(200, json=[CAFE])

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            osm = OpenStreetMap(http, interval=0.2)
            await asyncio.gather(osm.find("a"), osm.find("b"), osm.find("a"))

    asyncio.run(go())
    assert len(times) == 2 and times[1] - times[0] >= 0.18


def test_citations_become_numbered_sources():
    def page(index, url, title, name="browser.open"):
        return {"index": index, "name": name, "output": f"L0: \nL1: URL: {url}\nL2: {title}\nL3: x"}

    message = {
        "content": "A【2†L1-L2】【2†L5】. B【1†L3】. C【2†L9】. D【0†L1】. E【7†L1】.",
        "executed_tools": [
            page(0, "https://exa.ai/search", "Search", "browser.search"),
            page(1, "https://one.example", "One"),
            page(2, "https://two.example", "Two \\| Site"),
        ],
    }
    result = read_search_answer({"choices": [{"message": message}], "usage": {}}, "m")
    assert result == [
        "A [1]. B [2]. C [1]. D. E.",
        Source(1, "Two | Site", "https://two.example"),
        Source(2, "One", "https://one.example"),
        Usage("m"),
    ]


def test_orchestrator_knows_who_is_ready():
    agents = load_agents()
    agents["productivity"].config.enabled = False
    system = build_system(agents["orchestrator"], agents, "text")
    ready, missing = system.split("Not available yet:")
    assert "- maps:" in ready and "- research:" in ready
    assert "Gmail" in missing and "Gmail" not in ready.split("Specialists you can ask:")[1]


def test_pages_that_were_read_are_listed_without_citations():
    step = {"index": 1, "name": "browser.open", "output": "L1: URL: https://a.example\nL2: A"}
    data = {"choices": [{"message": {"content": "Answer.", "executed_tools": [step]}}]}
    assert read_search_answer(data, "m")[1] == Source(1, "A", "https://a.example")
    data["choices"][0]["message"]["executed_tools"] = []
    assert read_search_answer(data, "m") == ["Answer.", Usage("m")]


def test_route_finds_a_named_place_close_to_the_start():
    output, requests = use(
        compute_route, RouteRequest(origin="me", destination="Cafe One"), location=(12.97, 77.59)
    )
    assert "to Cafe One" in output.text
    assert "viewbox" in str(requests[0].url)
