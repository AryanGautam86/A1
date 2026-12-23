"""Google sign-in and the Productivity tools, against a pretend Google."""

import asyncio
import base64
import json
from datetime import datetime
from email import message_from_bytes
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx
import pytest
from pydantic import ValidationError

from app.agents.productivity import tools as t
from app.config import Settings
from app.connectors.google.account import (
    SCOPES, ConnectError, GoogleAccount, UnclearResult, _Tokens,
)
from app.core.context import build_system
from app.core.registry import load_agents
from app.tools.base import Services, ToolContext, ToolError


class FakeGoogle:
    """Answers like Google. `answers` maps the end of an address to a reply."""

    def __init__(self, answers=None):
        self.answers = answers or {}
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        if request.url.path == "/token":
            return httpx.Response(200, json={"access_token": "new", "expires_in": 3600})
        for (method, end), answer in self.answers.items():
            if request.method == method and request.url.path.endswith(end):
                if isinstance(answer, Exception):
                    raise answer
                return answer if isinstance(answer, httpx.Response) else httpx.Response(200, json=answer)
        return httpx.Response(404, json={"error": {"code": 404}})

    def sent(self, method="POST"):
        return [r for r in self.requests if r.method == method and r.url.path != "/token"]


class NoDatabase:
    async def execute(self, *args):
        pass


def use(work, google: FakeGoogle, scopes=SCOPES, expires_in=3600):
    """Runs `work(context)` with a connected account."""

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(google)) as http:
            settings = Settings(_env_file=None, google_client_id="id", google_client_secret="s")
            account = GoogleAccount(NoDatabase(), uuid4(), http, settings)
            account._encrypt = lambda tokens: b""
            account.status, account.scopes, account.email = "active", set(scopes), "me@example.com"
            account._tokens = _Tokens("old", "refresh", datetime.now().timestamp() + expires_in)
            services = Services(None, None, None, None, account)
            return await work(ToolContext(services, uuid4(), None))

    return asyncio.run(go())


def mail(**changes):
    return t.Mail(**{"to": "priya@example.com", "subject": "Hi", "body": "Hello", **changes})


def summary(**extra):
    headers = [
        {"name": "From", "value": "Priya <priya@example.com>"},
        {"name": "Subject", "value": "Lunch"},
        {"name": "Message-ID", "value": "<abc@mail>"},
    ]
    return {"id": "m12345", "threadId": "t1", "internalDate": "1760000000000",
            "payload": {"headers": headers}, **extra}


def test_sends_exactly_what_was_approved():
    google = FakeGoogle({("POST", "/messages/send"): {"id": "x"}, ("GET", "/m12345"): summary()})
    value = mail(to="priya@example.com; ravi@example.com", subject="Café ₹", reply_to="m12345")
    assert "priya@example.com, ravi@example.com" in use(lambda c: t.gmail_send(value, c), google)
    [request] = google.sent()
    body = json.loads(request.content)
    message = message_from_bytes(base64.urlsafe_b64decode(body["raw"]))
    assert message["To"] == "priya@example.com, ravi@example.com"
    assert message["In-Reply-To"] == "<abc@mail>" and body["threadId"] == "t1"
    assert message.get_payload(decode=True).decode().strip() == "Hello"

    prepared = use(lambda c: t.prepare_mail(value, c), google)
    assert prepared.fields == [
        ("From", "me@example.com"), ("Reply to", "Lunch (from Priya <priya@example.com>)"),
    ]


@pytest.mark.parametrize("to", ["Priya", "priya@", "Priya <p@example.com>", "a@b.com\nBcc: x@y.com"])
def test_unclear_addresses_are_refused(to):
    with pytest.raises(ValidationError):
        mail(to=to)


def test_a_subject_cannot_add_headers():
    assert mail(subject="Hi\r\nBcc: x@example.com").subject == "Hi Bcc: x@example.com"


def test_gaps_in_the_text_are_refused():
    for text in ("Cheers,\n[Your Name]", "Hi <name>", "See you at {time}"):
        with pytest.raises(ValidationError, match="real text"):
            mail(body=text)
    assert mail(body="See [1] and my notes (draft) <3").body


@pytest.mark.parametrize("problem", [httpx.ReadTimeout("slow"), httpx.Response(503)])
def test_an_unclear_send_is_never_repeated(problem):
    google = FakeGoogle({("POST", "/messages/send"): problem})
    with pytest.raises(UnclearResult):
        use(lambda c: t.gmail_send(mail(), c), google)
    assert len(google.sent()) == 1


@pytest.mark.parametrize(
    "problem", [httpx.ConnectError("offline"), httpx.Response(400), httpx.Response(429)]
)
def test_a_refused_send_is_reported_as_not_done(problem):
    google = FakeGoogle({("POST", "/messages/send"): problem})
    with pytest.raises(ToolError, match="Nothing was done"):
        use(lambda c: t.gmail_send(mail(), c), google)


def test_the_sign_in_is_renewed_when_it_is_old():
    google = FakeGoogle({("GET", "/messages"): {}})
    use(lambda c: t.gmail_search(t.MailSearch(query="x"), c), google, expires_in=5)
    assert [r.url.path for r in google.requests][0] == "/token"
    assert google.requests[1].headers["authorization"] == "Bearer new"


def test_a_permission_that_was_not_given():
    with pytest.raises(ToolError, match="did not allow A1 to write and send email"):
        use(lambda c: t.gmail_send(mail(), c), FakeGoogle(), scopes=["gmail.readonly"])


def test_reading_email():
    html = base64.urlsafe_b64encode(b"<style>x{}</style><p>Hi&nbsp;there</p><script>bad()</script>Bye")
    payload = {"mimeType": "multipart/mixed", "headers": summary()["payload"]["headers"], "parts": [
        {"mimeType": "text/html", "body": {"data": html.decode().rstrip("=")}},
        {"mimeType": "application/pdf", "filename": "bill.pdf", "body": {}},
    ]}
    google = FakeGoogle({
        ("GET", "/messages"): {"messages": [{"id": "m12345"}]},
        ("GET", "/m12345"): summary(payload=payload, labelIds=["UNREAD"], snippet="Hi there"),
    })
    text = use(lambda c: t.gmail_read(t.MailRead(message_id="m12345"), c), google)
    assert "Hi there" in text and "Bye" in text and "bad()" not in text and "bill.pdf" in text
    found = use(lambda c: t.gmail_search(t.MailSearch(query="lunch"), c), google)
    assert "message_id m12345, unread" in found.text
    assert found.artifacts[0].data["items"][0]["title"] == "Lunch"


def test_new_event_and_its_risk():
    google = FakeGoogle({("POST", "/events"): {"htmlLink": "javascript:x"}})
    alone = t.NewEvent(title="Dentist", start="2026-12-25T15:00")
    invited = t.NewEvent(title="Trip", start="2026-12-25", end="2026-12-27", guests="a@example.com")
    one, two = (use(lambda c, v=v: t.prepare_new_event(v, c), google) for v in (alone, invited))
    assert one.fields == [("When", "Friday, 25 December 2026, 15:00 to 16:00")] and one.risk == 2
    assert two.fields[0][1].endswith("to Sunday, 27 December 2026 (all day)") and two.risk == 3
    output = use(lambda c: t.calendar_create(invited, c), google)
    assert output.artifacts[0].data["items"][0]["url"] is None
    [request] = google.sent()
    body = json.loads(request.content)
    assert body["end"] == {"date": "2026-12-28"} and request.url.params["sendUpdates"] == "all"
    for start, end in (("soon", ""), ("2026-12-25T15:00", "2026-12-25T14:00"), ("2026-12-25", "2026-12-25T10:00")):
        with pytest.raises(ToolError):
            use(lambda c, v=t.NewEvent(title="x", start=start, end=end): t.prepare_new_event(v, c), google)


def event(**extra):
    return {"id": "e12345", "summary": "Call", "start": {"dateTime": "2026-12-25T10:00:00+05:30"},
            "end": {"dateTime": "2026-12-25T10:45:00+05:30"}, **extra}


def test_changing_an_event_keeps_its_length_and_names_it():
    guests = [{"email": "ravi@example.com"}, {"email": "me@example.com", "self": True}]
    google = FakeGoogle({("GET", "/e12345"): event(attendees=guests), ("PATCH", "/e12345"): event()})
    value = t.EventChange(event_id="e12345", start="2026-12-26T09:00")
    prepared = use(lambda c: t.prepare_change(value, c), google)
    assert prepared.risk == 3
    labels = dict(prepared.fields)
    assert labels["Event"].startswith("Call, ") and "09:00 to 09:45" in labels["New time"]
    assert labels["Guests who will be told"] == "ravi@example.com"
    use(lambda c: t.calendar_update(value, c), google)
    [request] = google.sent("PATCH")
    body = json.loads(request.content)
    assert set(body) == {"start", "end"} and body["start"]["date"] is None

    whole = event(start={"date": "2026-12-25"}, end={"date": "2026-12-27"})
    google = FakeGoogle({("GET", "/e12345"): whole})
    moved = t.EventChange(event_id="e12345", start="2026-12-30")
    fields = dict(use(lambda c: t.prepare_change(moved, c), google).fields)
    assert "30 December 2026 to Thursday, 31 December 2026" in fields["New time"]


def test_deleting_names_the_event_first():
    google = FakeGoogle({("GET", "/e12345"): event(recurringEventId="r")})
    value = t.EventDelete(event_id="e12345")
    prepared = use(lambda c: t.prepare_delete(value, c), google)
    assert "Call, Friday" in prepared.fields[0][1] and "Only this day" in prepared.fields[1][1]
    for bad in ("../../other", "a?b=c12"):
        with pytest.raises(ValidationError):
            t.EventDelete(event_id=bad)


def test_drive():
    doc = {"id": "f12345", "name": "Plan", "mimeType": "application/vnd.google-apps.document",
           "modifiedTime": "2026-12-01T10:00:00.000Z", "webViewLink": "https://docs.google.com/x"}
    google = FakeGoogle({
        ("GET", "/files"): {"files": [doc]}, ("GET", "/f12345"): doc,
        ("GET", "/export"): httpx.Response(200, content="Budget ₹500".encode()),
    })
    found = use(lambda c: t.drive_search(t.FileSearch(words="Priya's plan"), c), google)
    assert "Plan (Google Doc" in found.text and "Priya\\'s plan" in google.requests[0].url.params["q"]
    read = use(lambda c: t.drive_read(t.FileRead(file_id="f12345"), c), google)
    assert read == "Plan\n\nBudget ₹500"


def test_sign_in_must_be_started_here():
    account = GoogleAccount(None, uuid4(), None, Settings(_env_file=None, google_client_id="id"))
    query = parse_qs(urlsplit(account.start()).query)
    assert query["redirect_uri"] == ["http://127.0.0.1:8000/api/connections/google/callback"]
    assert query["code_challenge_method"] == ["S256"] and len(query["state"][0]) > 30
    assert "gmail.send" not in query["scope"][0] and "/auth/drive.readonly" in query["scope"][0]
    with pytest.raises(ConnectError, match="not started by A1"):
        asyncio.run(account.finish("made-up", "code"))
    with pytest.raises(ConnectError, match="GOOGLE_CLIENT_ID"):
        GoogleAccount(None, uuid4(), None, Settings(_env_file=None)).start()


def test_the_orchestrator_knows_if_google_is_connected():
    agents = load_agents()
    before = build_system(agents["orchestrator"], agents, "text")
    after = build_system(agents["orchestrator"], agents, "text", connected={"google"})
    assert "Google (Works with Gmail" in before and "- productivity:" not in before
    assert "- productivity:" in after and "Google (Works" not in after
