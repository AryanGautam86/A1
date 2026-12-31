"""What every tool looks like."""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING
from uuid import UUID

from pydantic import BaseModel

if TYPE_CHECKING:
    from app.connectors.figma.account import FigmaAccount
    from app.connectors.google.account import GoogleAccount
    from app.connectors.youtube import YouTube
    from app.connectors.maps.osm import OpenStreetMap
    from app.db.places import PlaceStore
    from app.devices.laptop import Laptop
    from app.devices.this_computer import ThisComputer
    from app.files.store import FileStore
    from app.memory.store import MemoryStore


class ToolError(Exception):
    """Raised by a tool when it is certain that nothing was done."""


class UnclearResult(Exception):
    """An outside service did not answer clearly, so a change may or may not have happened."""


class ConnectError(Exception):
    """An account could not be connected. The message is safe to show to the user."""


@dataclass
class Artifact:
    """A card for the screen, such as a map."""

    kind: str
    title: str
    data: dict
    # Shown now but never saved, for example the user's own position.
    live_data: dict | None = None


@dataclass
class ToolOutput:
    text: str  # read by the model
    artifacts: list[Artifact] = field(default_factory=list)
    spoken: str = ""  # what voice mode can say at once, without asking the AI again


@dataclass
class Services:
    """Outside services that tools may use."""

    maps: "OpenStreetMap"
    places: "PlaceStore"
    memories: "MemoryStore"
    files: "FileStore | None" = None
    google: "GoogleAccount | None" = None
    figma: "FigmaAccount | None" = None
    laptop: "Laptop | None" = None
    computer: "ThisComputer | None" = None  # the computer where A1 itself runs
    youtube: "YouTube | None" = None


@dataclass
class ToolContext:
    services: Services
    conversation_id: UUID
    # Asks the browser for the user's position. Returns None if it is refused.
    get_location: Callable[[], Awaitable[tuple[float, float] | None]]
    run_id: UUID | None = None
    # Lets the browser ask Wikipedia something. Returns None if it does not answer.
    ask_wikipedia: Callable[[dict], Awaitable[dict | None]] | None = None
    # Opens a web page in the user's browser. True if it opened, False if pop-ups are blocked.
    open_in_browser: Callable[[str], Awaitable[bool | None]] | None = None
    # True if the user's browser runs on the computer where A1 itself runs.
    on_this_computer: bool = False
    # The video player inside A1's page: (done, what happened), or None if the page did not answer.
    in_page: Callable[[dict], Awaitable[tuple[bool, str] | None]] | None = None


@dataclass
class Prepared:
    """What code found out before asking the user, such as which event an ID means."""

    fields: list[tuple[str, str]] = field(default_factory=list)
    risk: int = 0  # can raise the level in policy.yaml, never lower it


@dataclass(frozen=True)
class Tool:
    """The risk level is not set here. It comes from guardrails/policy.yaml."""

    name: str
    title: str  # shown on the approval card, such as "Send an email"
    description: str  # read by the model
    input_model: type[BaseModel]
    run: Callable[[BaseModel, ToolContext], Awaitable[str | ToolOutput]]
    # True if the result contains free text written by others: emails, web pages, files.
    untrusted_output: bool = False
    # Runs before an approval card is shown. It must not change anything that cannot be undone:
    # a WhatsApp message is typed here, but only sent after the approval.
    prepare: Callable[[BaseModel, ToolContext], Awaitable[Prepared]] | None = None
    # How long it may take. Some must finish what they started, such as sending a message.
    seconds: float = 30

    def definition(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_model.model_json_schema(),
        }

    def preview(self, value: BaseModel, prepared: Prepared | None = None) -> dict:
        """Everything the user must see before deciding. Built by code, not by the model."""
        fields = type(value).model_fields
        return {
            "title": self.title,
            "fields": [
                {"key": f"_{i}", "label": label, "value": text, "fixed": True}
                for i, (label, text) in enumerate(prepared.fields if prepared else [])
            ]
            + [
                {
                    "key": key,
                    # Tools of MCP servers have fields that are known only to their schema.
                    "label": (fields[key].title if key in fields else None) or key,
                    "value": json.dumps(item, ensure_ascii=False)
                    if isinstance(item, dict | list) else str(item),
                    **((fields[key].json_schema_extra if key in fields else None) or {}),
                }
                for key, item in value.model_dump(mode="json").items()
            ],
        }
