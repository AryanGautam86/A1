"""Gmail, Calendar and Drive tools.

Text fields that the user can edit on the approval card are plain strings, and
an empty string means "none". Everything read from Google counts as untrusted.
"""

import asyncio
import base64
import re
from datetime import date, datetime, time, timedelta
from email.message import EmailMessage
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.connectors.google.account import GoogleAccount
from app.tools.base import Artifact, Prepared, Tool, ToolContext, ToolError, ToolOutput

GMAIL = "https://gmail.googleapis.com/gmail/v1/users/me"
CALENDAR = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
DRIVE = "https://www.googleapis.com/drive/v3/files"
MAX_TEXT = 4500

_ADDRESS = re.compile(r"[^@\s,;<>\"]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+")


def _addresses(text: str) -> str:
    """Plain addresses only, so the card shows exactly who gets it."""
    parts = [p.strip() for p in re.split(r"[,;]", text) if p.strip()]
    for part in parts:
        if not _ADDRESS.fullmatch(part):
            raise ValueError(f"'{part[:60]}' is not a full email address")
    return ", ".join(dict.fromkeys(parts))


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _no_placeholder(text: str) -> str:
    """Small models leave gaps such as [Your Name] for the user to fill in."""
    if gap := re.search(r"[\[<{](?:your|my|insert|recipient|sender|name|date|time|address)\b[^\]>}]*[\]>}]", text, re.I):
        raise ValueError(
            f"replace {gap[0]} with the real text, or leave it out. End without a name if you do "
            "not know the user's name"
        )
    return text


def _is_id(text: str) -> str:
    if text and not re.fullmatch(r"[A-Za-z0-9_\-]{5,1024}", text):
        raise ValueError("this is not an ID from a search result")
    return text


Addresses = Annotated[str, AfterValidator(_addresses)]
Line = Annotated[str, AfterValidator(_one_line)]
Id = Annotated[str, AfterValidator(_is_id)]
Text = Annotated[str, AfterValidator(_no_placeholder)]
HIDDEN_FIELD = {"hidden": True}  # sent back when editing, but not shown on the card
WHEN = "Local time as 2026-01-31T15:00, or 2026-01-31 for a whole day."


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MailSearch(Input):
    query: str = Field(
        max_length=300,
        description="Gmail search, such as 'from:priya newer_than:7d' or 'is:unread in:inbox'.",
    )


class MailRead(Input):
    message_id: Id = Field(min_length=5)


class Mail(Input):
    to: Addresses = Field(
        title="To", min_length=3, max_length=1000,
        description="Full email addresses, separated by commas.",
    )
    cc: Addresses = Field(default="", title="Cc", max_length=1000)
    subject: Line = Field(title="Subject", min_length=1, max_length=300)
    body: Text = Field(title="Message", min_length=1, max_length=8000)
    reply_to: Id = Field(
        default="", title="Reply to", json_schema_extra=HIDDEN_FIELD,
        description="Only for a reply: the message_id that this answers.",
    )


class EventList(Input):
    first_day: date
    last_day: date
    search: str = Field(default="", max_length=100)


class NewEvent(Input):
    title: Line = Field(title="Title", min_length=1, max_length=200)
    start: str = Field(title="Start", max_length=25, description=WHEN)
    end: str = Field(
        default="", title="End", max_length=25,
        description="Same form as start. Empty means one hour, or one whole day.",
    )
    place: Line = Field(default="", title="Place", max_length=300)
    notes: str = Field(default="", title="Notes", max_length=3000)
    guests: Addresses = Field(
        default="", title="Guests", max_length=1000,
        description="Full email addresses. Guests get an invitation.",
    )


class EventChange(Input):
    event_id: Id = Field(min_length=5, title="Event", json_schema_extra=HIDDEN_FIELD)
    title: Line = Field(default="", title="New title", max_length=200)
    start: str = Field(default="", title="New start", max_length=25, description=WHEN)
    end: str = Field(default="", title="New end", max_length=25)
    place: Line = Field(default="", title="New place", max_length=300)
    notes: str = Field(default="", title="New notes", max_length=3000)


class EventDelete(Input):
    event_id: Id = Field(min_length=5, title="Event", json_schema_extra=HIDDEN_FIELD)


class FileSearch(Input):
    words: str = Field(min_length=1, max_length=200, description="Words in the name or the text.")


class FileRead(Input):
    file_id: Id = Field(min_length=5)


def _google(context: ToolContext) -> GoogleAccount:
    google = context.services.google
    if google is None:
        raise ToolError("Google is not available.")
    return google


def _items(title: str, items: list[dict]) -> list[Artifact]:
    """A card with links. Links that are not https are dropped."""
    for item in items:
        if not str(item.get("url") or "").startswith("https://"):
            item["url"] = None
    return [Artifact("items", title, {"items": items})]


def _shorten(text: str) -> str:
    text = re.sub(r"\n\s*\n\s*", "\n\n", text.replace("\r", "")).strip()
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT] + "\n(The rest is not shown here.)"


# ---------- Gmail ----------


class _PlainText(HTMLParser):
    """The visible text of an HTML email."""

    SKIP = {"script", "style", "title"}
    BREAK = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "table"}

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.skipping = 0

    def handle_starttag(self, tag, attrs):
        self.skipping += tag in self.SKIP
        if tag in self.BREAK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skipping:
            self.skipping -= 1

    def handle_data(self, data):
        if not self.skipping:
            self.parts.append(re.sub(r"\s+", " ", data))


def _header(message: dict, name: str) -> str:
    for header in message.get("payload", {}).get("headers", []):
        if header["name"].lower() == name:
            return _one_line(header["value"])[:500]
    return ""


def _when(message: dict) -> str:
    moment = datetime.fromtimestamp(int(message.get("internalDate", 0)) / 1000)
    return f"{moment:%a %d %b %Y, %H:%M}"


def _read_parts(part: dict, found: dict[str, list]) -> None:
    if part.get("filename"):
        found["files"].append(part["filename"])
    elif part.get("mimeType") in ("text/plain", "text/html"):
        data = part.get("body", {}).get("data", "")
        text = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode(errors="replace")
        found[part["mimeType"]].append(text)
    for child in part.get("parts", []):
        _read_parts(child, found)


async def _mail_summary(google: GoogleAccount, message_id: str) -> dict:
    return await google.json(
        "gmail.readonly", "GET", f"{GMAIL}/messages/{message_id}",
        params={
            "format": "metadata",
            "metadataHeaders": ["From", "Subject", "Message-ID", "References"],
        },
    )


async def gmail_search(value: MailSearch, context: ToolContext) -> ToolOutput:
    google = _google(context)
    found = await google.json(
        "gmail.readonly", "GET", f"{GMAIL}/messages", params={"q": value.query, "maxResults": 8}
    )
    ids = [m["id"] for m in found.get("messages", [])]
    if not ids:
        return ToolOutput("No emails match.")
    messages = await asyncio.gather(*(_mail_summary(google, i) for i in ids))
    lines, items = [], []
    for m in messages:
        sender, subject = _header(m, "from"), _header(m, "subject") or "(no subject)"
        unread = ", unread" if "UNREAD" in m.get("labelIds", []) else ""
        lines.append(
            f"message_id {m['id']}{unread}\nFrom: {sender}\nDate: {_when(m)}\n"
            f"Subject: {subject}\n{m.get('snippet', '')[:160]}"
        )
        items.append(
            {
                "title": subject,
                "detail": f"{sender} · {_when(m)}",
                "url": f"https://mail.google.com/mail/u/0/#all/{m['id']}",
            }
        )
    if found.get("nextPageToken"):
        lines.append("(There are more. Use a narrower search if needed.)")
    return ToolOutput("\n\n".join(lines), _items(f"Emails: {value.query}", items))


async def gmail_read(value: MailRead, context: ToolContext) -> str:
    m = await _google(context).json(
        "gmail.readonly", "GET", f"{GMAIL}/messages/{value.message_id}", params={"format": "full"}
    )
    found: dict[str, list] = {"text/plain": [], "text/html": [], "files": []}
    _read_parts(m.get("payload", {}), found)
    text = "\n".join(found["text/plain"])
    if not text.strip():
        parser = _PlainText()
        parser.feed("\n".join(found["text/html"]))
        text = "".join(parser.parts)
    files = f"\nAttachments (not read): {', '.join(found['files'])}" if found["files"] else ""
    return (
        f"From: {_header(m, 'from')}\nTo: {_header(m, 'to')}\nDate: {_when(m)}\n"
        f"Subject: {_header(m, 'subject')}{files}\n\n{_shorten(text)}"
    )


async def prepare_mail(value: Mail, context: ToolContext) -> Prepared:
    google = _google(context)
    fields = [("From", google.email or "")]
    if value.reply_to:
        m = await _mail_summary(google, value.reply_to)
        fields.append(("Reply to", f"{_header(m, 'subject')} (from {_header(m, 'from')})"))
    return Prepared(fields)


async def _message(value: Mail, google: GoogleAccount) -> dict:
    mail = EmailMessage()
    mail["To"] = value.to
    if value.cc:
        mail["Cc"] = value.cc
    mail["Subject"] = value.subject
    result = {}
    if value.reply_to:
        original = await _mail_summary(google, value.reply_to)
        if message_id := _header(original, "message-id"):
            mail["In-Reply-To"] = message_id
            mail["References"] = f"{_header(original, 'references')} {message_id}".strip()
        result["threadId"] = original["threadId"]
    mail.set_content(value.body)
    return {**result, "raw": base64.urlsafe_b64encode(mail.as_bytes()).decode()}


async def gmail_create_draft(value: Mail, context: ToolContext) -> ToolOutput:
    google = _google(context)
    message = await _message(value, google)
    await google.json("gmail.compose", "POST", f"{GMAIL}/drafts", body={"message": message})
    item = {
        "title": value.subject,
        "detail": f"To {value.to}\n\n{value.body}",
        "url": "https://mail.google.com/mail/u/0/#drafts",
    }
    return ToolOutput("The draft was saved in Gmail. It was not sent.", _items("Email draft", [item]))


async def gmail_send(value: Mail, context: ToolContext) -> str:
    google = _google(context)
    message = await _message(value, google)
    await google.json("gmail.compose", "POST", f"{GMAIL}/messages/send", body=message)
    return f"The email was sent to {value.to}."


# ---------- Calendar ----------


def _moment(text: str) -> date | datetime:
    try:
        if len(text) == 10:
            return date.fromisoformat(text)
        moment = datetime.fromisoformat(text)
    except ValueError as error:
        raise ToolError(f"'{text}' is not a date. {WHEN}") from error
    return moment if moment.tzinfo else moment.astimezone()


def _times(start_text: str, end_text: str, length: timedelta | None = None) -> tuple[dict, dict]:
    """Google's form of the two times. For whole days, its end is the day after."""
    start = _moment(start_text)
    if isinstance(start, datetime):
        end = _moment(end_text) if end_text else start + (length or timedelta(hours=1))
        if not isinstance(end, datetime):
            raise ToolError("Give the end as a time too.")
        if end <= start:
            raise ToolError("The end must be after the start.")
        return {"dateTime": start.isoformat()}, {"dateTime": end.isoformat()}
    last = _moment(end_text) if end_text else start + (length or timedelta())
    if isinstance(last, datetime):
        raise ToolError("Give both as days, or both as times.")
    if last < start:
        raise ToolError("The end must be after the start.")
    return {"date": start.isoformat()}, {"date": (last + timedelta(days=1)).isoformat()}


def _period(start: dict, end: dict) -> str:
    """In words with the weekday, so that a wrong date is easy to notice."""
    if start.get("date"):
        first = date.fromisoformat(start["date"])
        last = date.fromisoformat(end["date"]) - timedelta(days=1)
        until = f" to {last:%A, %d %B %Y}" if last > first else ""
        return f"{first:%A, %d %B %Y}{until} (all day)"
    first = datetime.fromisoformat(start["dateTime"]).astimezone()
    last = datetime.fromisoformat(end["dateTime"]).astimezone()
    until = f"{last:%H:%M}" if last.date() == first.date() else f"{last:%A, %d %B %Y, %H:%M}"
    return f"{first:%A, %d %B %Y, %H:%M} to {until}"


def _guests(event: dict) -> str:
    return ", ".join(g["email"] for g in event.get("attendees", []) if not g.get("self"))


def _describe(event: dict) -> str:
    return f"{event.get('summary', '(no title)')}, {_period(event['start'], event['end'])}"


async def calendar_list(value: EventList, context: ToolContext) -> ToolOutput:
    if not 0 <= (value.last_day - value.first_day).days <= 92:
        raise ToolError("Choose a period of up to three months, with the first day first.")
    after = value.last_day + timedelta(days=1)
    params = {
        "timeMin": datetime.combine(value.first_day, time()).astimezone().isoformat(),
        "timeMax": datetime.combine(after, time()).astimezone().isoformat(),
        "singleEvents": "true",
        "orderBy": "startTime",
        "maxResults": 40,
    }
    if value.search:
        params["q"] = value.search
    found = await _google(context).json("calendar.events", "GET", CALENDAR, params=params)
    events = [e for e in found.get("items", []) if "start" in e and e.get("status") != "cancelled"]
    if not events:
        return ToolOutput("There are no events in this period.")
    lines, items = [], []
    for e in events:
        details = (("place", e.get("location", "")), ("guests", _guests(e)))
        extra = "".join(f"; {name}: {text[:150]}" for name, text in details if text)
        lines.append(f"- {_describe(e)}{extra} [event_id {e['id']}]")
        items.append(
            {
                "title": e.get("summary", "(no title)"),
                "detail": _period(e["start"], e["end"]),
                "url": e.get("htmlLink"),
            }
        )
    if found.get("nextPageToken"):
        lines.append("(There are more. Ask for a shorter period.)")
    return ToolOutput("\n".join(lines), _items("Calendar", items))


async def prepare_new_event(value: NewEvent, context: ToolContext) -> Prepared:
    when = _period(*_times(value.start, value.end))
    # Inviting people sends them email, so it needs the same care as sending.
    return Prepared([("When", when)], risk=3 if value.guests else 2)


async def calendar_create(value: NewEvent, context: ToolContext) -> ToolOutput:
    start, end = _times(value.start, value.end)
    event = await _google(context).json(
        "calendar.events", "POST", CALENDAR,
        params={"sendUpdates": "all" if value.guests else "none"},
        body={
            "summary": value.title,
            "start": start,
            "end": end,
            "location": value.place,
            "description": value.notes,
            "attendees": [{"email": guest} for guest in value.guests.split(", ") if guest],
        },
    )
    item = {"title": value.title, "detail": _period(start, end), "url": event.get("htmlLink")}
    return ToolOutput(
        f"Added to the calendar: {value.title}, {_period(start, end)}.", _items("New event", [item])
    )


async def _event(context: ToolContext, event_id: str) -> dict:
    return await _google(context).json("calendar.events", "GET", f"{CALENDAR}/{event_id}")


def _changes(value: EventChange, event: dict) -> dict:
    """Only what changes. A new start without a new end keeps the length."""
    new = {"summary": value.title, "location": value.place, "description": value.notes}
    changes: dict = {key: text for key, text in new.items() if text}
    if value.start or value.end:
        length = None
        if "dateTime" in event["start"]:
            start = value.start or event["start"]["dateTime"]
            if len(start) > 10:
                length = datetime.fromisoformat(event["end"]["dateTime"]) - datetime.fromisoformat(
                    event["start"]["dateTime"]
                )
        else:
            start = value.start or event["start"]["date"]
            if len(start) == 10:
                length = date.fromisoformat(event["end"]["date"]) - date.fromisoformat(
                    event["start"]["date"]
                ) - timedelta(days=1)
        new_start, new_end = _times(start, value.end, length)
        # Google keeps the old form unless it is told to remove it.
        other = "date" if "dateTime" in new_start else "dateTime"
        changes["start"], changes["end"] = {**new_start, other: None}, {**new_end, other: None}
    if not changes:
        raise ToolError("Say what should change.")
    return changes


async def prepare_change(value: EventChange, context: ToolContext) -> Prepared:
    event = await _event(context, value.event_id)
    changes = _changes(value, event)
    fields = [("Event", _describe(event))]
    if "start" in changes:
        fields.append(("New time", _period(changes["start"], changes["end"])))
    if event.get("recurrence"):
        fields.append(("Note", "This changes every repeat of the event."))
    if guests := _guests(event):
        fields.append(("Guests who will be told", guests))
    return Prepared(fields, risk=3 if guests else 2)


async def calendar_update(value: EventChange, context: ToolContext) -> str:
    event = await _event(context, value.event_id)
    new = await _google(context).json(
        "calendar.events", "PATCH", f"{CALENDAR}/{value.event_id}", body=_changes(value, event),
        params={"sendUpdates": "all" if _guests(event) else "none"},
    )
    return f"The event was changed. It is now: {_describe(new)}."


async def prepare_delete(value: EventDelete, context: ToolContext) -> Prepared:
    event = await _event(context, value.event_id)
    fields = [("Delete this event", _describe(event))]
    if event.get("recurringEventId"):
        fields.append(("Note", "Only this day is deleted. The other days stay."))
    elif event.get("recurrence"):
        fields.append(("Note", "This deletes every repeat of the event."))
    if guests := _guests(event):
        fields.append(("Guests who will be told", guests))
    return Prepared(fields, risk=3)


async def calendar_delete(value: EventDelete, context: ToolContext) -> str:
    await _google(context).request(
        "calendar.events", "DELETE", f"{CALENDAR}/{value.event_id}", params={"sendUpdates": "all"}
    )
    return "The event was deleted."


# ---------- Drive ----------

# How each type is called, and the form in which Google can export it.
_KINDS = {
    "application/vnd.google-apps.document": ("Google Doc", "text/plain"),
    "application/vnd.google-apps.spreadsheet": ("Google Sheet", "text/csv"),
    "application/vnd.google-apps.presentation": ("Google Slides", "text/plain"),
    "application/pdf": ("PDF", None),
    "text/plain": ("text file", None),
    "text/markdown": ("text file", None),
    "text/csv": ("CSV file", None),
}


async def drive_search(value: FileSearch, context: ToolContext) -> ToolOutput:
    words = value.words.replace("\\", "\\\\").replace("'", "\\'")
    found = await _google(context).json(
        "drive.readonly", "GET", DRIVE,
        params={
            "q": f"(name contains '{words}' or fullText contains '{words}') and trashed = false",
            "pageSize": 10,
            "fields": "files(id,name,mimeType,modifiedTime,webViewLink)",
        },
    )
    files = found.get("files", [])
    if not files:
        return ToolOutput("No files match.")
    lines, items = [], []
    for f in files:
        kind = _KINDS.get(f["mimeType"], (f["mimeType"].split(".")[-1], None))[0]
        changed = f"{datetime.fromisoformat(f['modifiedTime']).astimezone():%d %b %Y}"
        lines.append(f"- {f['name'][:150]} ({kind}, changed {changed}) [file_id {f['id']}]")
        items.append(
            {"title": f["name"], "detail": f"{kind} · changed {changed}", "url": f.get("webViewLink")}
        )
    return ToolOutput("\n".join(lines), _items(f"Drive files: {value.words}", items))


def _pdf_text(data: bytes) -> str:
    from app.files.load import FileError, read_pdf

    with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        path = Path(folder) / "file.pdf"
        path.write_bytes(data)
        try:
            return "\n".join(text for _, text in read_pdf(path)[1])
        except FileError as error:
            raise ToolError(str(error)) from error


async def drive_read(value: FileRead, context: ToolContext) -> str:
    google = _google(context)
    url = f"{DRIVE}/{value.file_id}"
    file = await google.json("drive.readonly", "GET", url, params={"fields": "name,mimeType"})
    if file["mimeType"] not in _KINDS:
        raise ToolError(
            f"'{file['name'][:100]}' is a type A1 cannot read from Drive. For Excel files, the user "
            "can download it and use Add file."
        )
    export = _KINDS[file["mimeType"]][1]
    if export:
        data = await google.request(
            "drive.readonly", "GET", f"{url}/export", params={"mimeType": export}
        )
    else:
        data = await google.request("drive.readonly", "GET", url, params={"alt": "media"})
    if file["mimeType"] == "application/pdf":
        text = await asyncio.to_thread(_pdf_text, data)
    else:
        text = data.decode("utf-8-sig", errors="replace")
    return f"{file['name'][:150]}\n\n{_shorten(text)}"


TOOLS = [
    Tool(
        "gmail_search", "Search email",
        "Finds emails and returns their message_id, sender, subject and first words.",
        MailSearch, gmail_search, untrusted_output=True,
    ),
    Tool(
        "gmail_read", "Read an email", "Returns the full text of one email.",
        MailRead, gmail_read, untrusted_output=True,
    ),
    Tool(
        "gmail_create_draft", "Save an email draft",
        "Saves a draft in Gmail without sending it.",
        Mail, gmail_create_draft, prepare=prepare_mail,
    ),
    Tool(
        "gmail_send", "Send an email",
        "Sends an email. The user sees the full email first and decides.",
        Mail, gmail_send, prepare=prepare_mail,
    ),
    Tool(
        "calendar_list", "Look at the calendar",
        "Lists events between two days, with their event_id.",
        EventList, calendar_list, untrusted_output=True,
    ),
    Tool(
        "calendar_create", "Add to the calendar", "Adds an event.",
        NewEvent, calendar_create, prepare=prepare_new_event,
    ),
    Tool(
        "calendar_update", "Change an event",
        "Changes an event. Leave out everything that stays the same.",
        EventChange, calendar_update, untrusted_output=True, prepare=prepare_change,
    ),
    Tool(
        "calendar_delete", "Delete an event", "Deletes an event.",
        EventDelete, calendar_delete, prepare=prepare_delete,
    ),
    Tool(
        "drive_search", "Search Drive",
        "Finds files in Google Drive and returns their file_id.",
        FileSearch, drive_search, untrusted_output=True,
    ),
    Tool(
        "drive_read", "Read a Drive file",
        "Returns the text of a Google Doc, Sheet, Slides, PDF or text file.",
        FileRead, drive_read, untrusted_output=True,
    ),
]
