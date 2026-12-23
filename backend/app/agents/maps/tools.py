"""Tools of the Maps agent."""

import re
from dataclasses import asdict
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.connectors.maps.osm import Place
from app.tools.base import Artifact, Tool, ToolContext, ToolError, ToolOutput

ME = "me"
PLACE_HELP = (
    "'me' for the user's current position, a saved label such as 'home', "
    "'latitude,longitude', or a name with its city."
)
_COORDINATES = re.compile(r"\s*(-?\d{1,2}(?:\.\d+)?)\s*,\s*(-?\d{1,3}(?:\.\d+)?)\s*")


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(
        title="Looking for",
        min_length=1,
        max_length=100,
        description=(
            "One kind of place in simple English, such as cafe, restaurant, pharmacy, "
            "hospital, fuel, atm, hotel, park. Or the name of a place."
        ),
    )
    near: str = Field(title="Near", min_length=1, max_length=200, description=PLACE_HELP)
    radius_km: float = Field(default=2, title="Within (km)", gt=0, le=25)


class RouteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    origin: str = Field(title="From", min_length=1, max_length=200, description=PLACE_HELP)
    destination: str = Field(title="To", min_length=1, max_length=200, description=PLACE_HELP)
    mode: Literal["car", "bike", "foot"] = Field(
        default="car", title="By", description="Use car for motorbikes. bike means bicycle."
    )


class SavePlace(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str = Field(title="Save as", min_length=1, max_length=40, pattern=r"^[^,]*$")
    place: str = Field(
        title="Place",
        min_length=1,
        max_length=200,
        description="'latitude,longitude', or a name or address with its city.",
    )


async def resolve(
    text: str, context: ToolContext, around: tuple[float, float] | None = None
) -> Place:
    """Turns what the model wrote into a position.

    With `around`, a place of that name within 25 km is preferred.
    """
    text = text.strip()
    if text.lower() in (ME, "near me", "my location", "current location"):
        position = await context.get_location()
        if position is None:
            raise ToolError("The user's location is not available. Ask which area to use.")
        return Place(ME, "you", "", *position)
    if match := _COORDINATES.fullmatch(text):
        latitude, longitude = float(match[1]), float(match[2])
        if abs(latitude) <= 90 and abs(longitude) <= 180:
            return Place("point", text, "", latitude, longitude)
    if saved := await context.services.places.get(text):
        return saved
    if around and (close := await context.services.maps.nearby(text, around, 25)):
        return close[0][1]
    if found := await context.services.maps.find(text):
        return found
    raise ToolError(f"No place called '{text}' was found. Try adding the city.")


def km(metres: float) -> str:
    return f"{metres / 1000:.1f} km" if metres >= 1000 else f"{round(metres, -1):.0f} m"


def minutes(seconds: float) -> str:
    total = max(1, round(seconds / 60))
    return f"{total // 60} h {total % 60} min" if total >= 60 else f"{total} min"


async def places_search(value: Search, context: ToolContext) -> str | ToolOutput:
    center = await resolve(value.near, context)
    found = await context.services.maps.nearby(value.query, center.position, value.radius_km)
    if not found:
        return (
            f"Nothing found for '{value.query}' within {value.radius_km} km. "
            "Try a simpler word or a larger distance."
        )
    found = found[:8]
    lines = [
        f"{i}. {p.name} - {km(metres)} away ({p.latitude},{p.longitude})"
        + (f", hours: {p.hours}" if p.hours else "")
        for i, (metres, p) in enumerate(found, 1)
    ]
    places = [
        {**asdict(p), "number": i, "distance": km(metres)}
        for i, (metres, p) in enumerate(found, 1)
    ]
    data = {"places": places}
    live = None
    if center.id == ME:
        live = {**data, "me": center.position}
    return ToolOutput(
        "Distances are in a straight line. No route or travel time was calculated; use "
        "compute_route for that. The user sees this list on a map.\n" + "\n".join(lines),
        [Artifact("map", f"{value.query.capitalize()} near {center.name}", data, live)],
    )


async def compute_route(value: RouteRequest, context: ToolContext) -> ToolOutput:
    start = await resolve(value.origin, context)
    end = await resolve(value.destination, context, start.position)
    route = await context.services.maps.route(start.position, end.position, value.mode)
    summary = {"distance": km(route.metres), "duration": minutes(route.seconds), "mode": value.mode}

    def numbered(*places: Place) -> list[dict]:
        return [{**asdict(p), "number": i} for i, p in enumerate(places, 1)]

    full = {"places": numbered(start, end), "line": route.line, "route": summary}
    data, live = full, None
    if ME in (start.id, end.id):
        # The line starts or ends at the user's position, so it is shown but not saved.
        known = [p for p in (start, end) if p.id != ME]
        data = {"places": numbered(*known), "route": summary}
        live = {**full, "places": numbered(*known), "me": (start if start.id == ME else end).position}
    start_name = "Your location" if start.id == ME else start.name
    end_name = "your location" if end.id == ME else end.name
    by = {"car": "car", "bike": "bicycle", "foot": "foot"}[value.mode]
    return ToolOutput(
        f"{start_name} to {end_name} by {by}: {summary['distance']}, about "
        f"{summary['duration']} without traffic. The user sees the route on a map. "
        "You do NOT have the turns or street names. Never describe them; say to follow the map.",
        [Artifact("map", f"{start_name} to {end_name}", data, live)],
    )


async def save_place(value: SavePlace, context: ToolContext) -> str:
    label = value.label.strip().lower()
    if label in (ME, ""):
        raise ToolError("Choose another name for this place.")
    place = await resolve(value.place, context)
    if place.id == ME:
        raise ToolError("Ask for the address. The current position is not saved.")
    await context.services.places.save(label, place)
    return f"Saved '{label}' as {place.name}, {place.address or 'at that position'}."


TOOLS = [
    Tool(
        name="places_search",
        title="Find places",
        description="Finds places near a position and shows them on a map.",
        input_model=Search,
        run=places_search,
    ),
    Tool(
        name="compute_route",
        title="Plan a route",
        description=(
            "Use this for any directions. It accepts place names, so do not search first. "
            "Gives distance and time between two places and shows the route on a map. "
            "It has no live traffic and no buses or trains."
        ),
        input_model=RouteRequest,
        run=compute_route,
    ),
    Tool(
        name="save_place",
        title="Save a place",
        description="Saves a place under a short name. Use it only when the user asks.",
        input_model=SavePlace,
        run=save_place,
    ),
]
