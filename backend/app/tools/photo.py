"""Shows a photo, with the city, state and country if it is a place.

The Orchestrator has this tool itself, because asking a specialist first would be slower.
"""

import re

from pydantic import BaseModel, ConfigDict, Field

from app.connectors.photos.wikipedia import Photo, Wikipedia
from app.tools.base import Artifact, Tool, ToolContext, ToolError, ToolOutput


class ShowPhoto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        title="Photo of", min_length=1, max_length=120,
        description=(
            "The full English name with correct spelling, such as Eiffel Tower or India Gate. "
            "Add the city only if the name alone is not clear."
        ),
    )
    nothing_else: bool = Field(
        default=False,
        title="Nothing else to do",
        description=(
            "Voice mode: true if seeing this is all that the user asked for. A1 then describes it "
            "at once. False if you must do or add something afterwards."
        ),
    )


def _spoken(photo: Photo, where: dict[str, str]) -> str:
    """What it is and where it is. Only facts from Wikipedia and the map."""
    # Brackets hold spellings and dates of birth, which are hard to listen to.
    summary = re.sub(r"\s*\([^()]*\)", "", re.sub(r"\s*\([^()]*\)", "", photo.summary))
    first = re.split(r"(?<=[a-z0-9)]{2}\.)\s+(?=[A-Z])", summary)[0]
    if not first or len(first) > 260:
        first = f"This is {photo.title}" + (f": {photo.about}." if photo.about else ".")
    unsaid = [part for part in where.values() if part.lower() not in first.lower()]
    return f"{first} It is in {', '.join(where.values())}." if unsaid else first


async def show_photo(value: ShowPhoto, context: ToolContext) -> ToolOutput:
    if context.ask_wikipedia is None:
        raise ToolError("Photos can be shown only while A1 is open in the browser.")
    photo = await Wikipedia(context.ask_wikipedia).find(value.name)
    if photo is None:
        raise ToolError(f"No free photo of {value.name} was found. Tell the user.")
    where: dict[str, str] = {}
    if photo.position:
        try:
            where = await context.services.maps.area(photo.position, photo.precise)
        except ToolError:
            pass  # the photo is still worth showing
    # "Kerala" is itself the state, so a city in it would be wrong.
    if photo.title == where.get("state") != where.get("city"):
        where.pop("city", None)
    if photo.title == where.get("country"):
        where = {}
    data = {
        "src": photo.src, "width": photo.width, "height": photo.height,
        "about": photo.about, "where": where,
        "page": photo.page, "credit": photo.credit, "license": photo.license,
    }
    location = ", ".join(where.values()) or "not a single place, or not known"
    return ToolOutput(
        f"The photo is on the user's screen now.\nShown: {photo.title} ({photo.about})\n"
        f"Location: {location}\nFrom Wikipedia: {photo.summary}",
        [Artifact("photo", photo.title, data)],
        _spoken(photo, where),
    )


SHOW_PHOTO = Tool(
    name="show_photo",
    title="Show a photo",
    description=(
        "Shows one real photo of a place, building, animal, object or famous person on the "
        "user's screen, with its city, state and country. Use it when the user wants to see "
        "something or asks what it looks like."
    ),
    input_model=ShowPhoto,
    run=show_photo,
    untrusted_output=True,
)
