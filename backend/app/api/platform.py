"""Platform mode: organize and take coding contests, online assessments, quizzes, quant tests
and hackathons. Anyone logged in can do both."""

import json
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response
from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, model_validator

from app.api.login import COOKIE, NOT_READY
from app.api.guard import Limit
from app.api.security import require_allowed_origin
from app.core.llm import LLMError
from app.platform.events import Events, Refused
from app.platform.generate import generate
from app.platform.marking import Question, Unmarkable
from app.platform.practice.kit import TOPICS
from app.platform.practice.patterns import PATTERNS
from app.platform.practice.store import Practice, Unknown

router = APIRouter(prefix="/platform", dependencies=[Depends(require_allowed_origin)])
MOST_SIZE = 200_000  # characters of one event's questions, tests included


class Proctoring(BaseModel):
    """Off unless the organizer turns a check on."""

    camera: bool = False      # a small photo each minute
    microphone: bool = False  # flags for long loud sound; no sound is kept
    screen: bool = False      # flags for leaving the page or full screen, and for pasting


class EventIn(BaseModel):
    kind: Literal["coding", "assessment", "quiz", "quant", "hackathon"]
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    about: Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)] = ""
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    minutes: int | None = Field(None, ge=1, le=1440)
    listed: bool = True
    results: Literal["now", "end"] = "now"
    proctoring: Proctoring = Field(default_factory=Proctoring)
    questions: list[Question] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def _times(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("The end must be after the start.")
        if (self.ends_at - self.starts_at).days > 366:
            raise ValueError("An event can last up to a year.")
        return self

    def parts(self) -> tuple[dict, list[dict]]:
        details = self.model_dump(exclude={"questions"})
        questions = [q.model_dump() for q in self.questions]
        if len(json.dumps(questions)) > MOST_SIZE:
            raise HTTPException(413, "The questions are too long. Use fewer or shorter tests.")
        return details, questions


class AnswerIn(BaseModel):
    picked: list[int] | None = Field(None, max_length=10)
    text: Annotated[str, StringConstraints(max_length=5000)] | None = None
    language: Literal["python", "javascript", "cpp", "c"] | None = None
    code: Annotated[str, StringConstraints(max_length=50_000)] | None = None
    outputs: list[Annotated[str, StringConstraints(max_length=40_000)]] | None = Field(None, max_length=50)


class Marks(BaseModel):
    person: UUID
    score: float = Field(ge=0, le=1000)


async def _who(request: Request):
    accounts = request.app.state.logins
    if accounts is None:
        raise HTTPException(503, NOT_READY)
    person = await accounts.who(request.cookies.get(COOKIE))
    if person is None:
        raise HTTPException(401, "Please log in.")
    return Events(accounts.pool), person.id


async def _do(work):
    try:
        return await work
    except Refused as refused:
        raise HTTPException(refused.status, str(refused)) from None
    except Unmarkable as wrong:
        raise HTTPException(400, str(wrong)) from None


@router.get("/events")
async def list_events(request: Request) -> dict:
    events, me = await _who(request)
    return await _do(events.listing(me))


@router.post("/events")
async def create_event(body: EventIn, request: Request) -> dict:
    events, me = await _who(request)
    details, questions = body.parts()
    return {"id": str(await _do(events.create(me, details, questions)))}


@router.get("/events/{event_id}")
async def get_event(event_id: UUID, request: Request) -> dict:
    events, me = await _who(request)
    return await _do(events.view(me, event_id))


@router.put("/events/{event_id}", status_code=204)
async def change_event(event_id: UUID, body: EventIn, request: Request) -> None:
    events, me = await _who(request)
    details, questions = body.parts()
    await _do(events.update(me, event_id, details, questions))


@router.delete("/events/{event_id}", status_code=204)
async def delete_event(event_id: UUID, request: Request) -> None:
    events, me = await _who(request)
    await _do(events.delete(me, event_id))


@router.post("/events/{event_id}/start")
async def start(event_id: UUID, request: Request) -> dict:
    events, me = await _who(request)
    return await _do(events.start(me, event_id))


@router.get("/events/{event_id}/paper")
async def paper(event_id: UUID, request: Request) -> dict:
    events, me = await _who(request)
    return await _do(events.paper(me, event_id))


@router.post("/events/{event_id}/answers/{question_id}")
async def answer(event_id: UUID, question_id: UUID, body: AnswerIn, request: Request) -> dict:
    events, me = await _who(request)
    return await _do(events.answer(me, event_id, question_id, body.model_dump(exclude_none=True)))


@router.post("/events/{event_id}/finish", status_code=204)
async def finish(event_id: UUID, request: Request) -> None:
    events, me = await _who(request)
    await _do(events.finish(me, event_id))


@router.get("/events/{event_id}/results")
async def results(event_id: UUID, request: Request) -> dict:
    events, me = await _who(request)
    return await _do(events.results(me, event_id))


@router.put("/events/{event_id}/marks/{question_id}", status_code=204)
async def give_marks(event_id: UUID, question_id: UUID, body: Marks, request: Request) -> None:
    events, me = await _who(request)
    await _do(events.grade(me, event_id, question_id, body.person, body.score))


# ---- Practice: A1's own problems in the usual interview topics, always open ----------------

SLUG = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class CodeIn(BaseModel):
    language: Literal["python", "javascript", "cpp", "c"]
    code: Annotated[str, StringConstraints(max_length=50_000)]
    outputs: list[Annotated[str, StringConstraints(max_length=40_000)]] = Field(max_length=50)


async def _practice(request: Request):
    events, me = await _who(request)
    return Practice(events.pool), me


async def _find(work):
    try:
        return await work
    except Unknown:
        raise HTTPException(404, "That practice problem was not found.") from None
    except Unmarkable as wrong:
        raise HTTPException(400, str(wrong)) from None


@router.get("/practice")
async def practice_list(request: Request) -> dict:
    practice, me = await _practice(request)
    patterns = [{"key": k, "family": f, "name": n, "when": w} for k, (f, n, w) in PATTERNS.items()]
    return {"problems": await practice.listing(me), "topics": TOPICS, "patterns": patterns}


@router.get("/practice/{slug}")
async def practice_problem(slug: Annotated[str, Path(pattern=SLUG, max_length=80)], request: Request) -> dict:
    practice, me = await _practice(request)
    return await _find(practice.problem(me, slug))


@router.post("/practice/{slug}")
async def practice_answer(slug: Annotated[str, Path(pattern=SLUG, max_length=80)], body: CodeIn, request: Request) -> dict:
    practice, me = await _practice(request)
    return await _find(practice.answer(me, slug, body.model_dump()))


# ---- Proctoring: only for events whose organizer turned it on -------------------------------

MOST_PHOTO = 60_000  # bytes of one small JPEG


class FlagIn(BaseModel):
    kind: Literal["left_page", "back_on_page", "left_window", "left_fullscreen", "pasted",
                  "camera_off", "microphone_off", "loud"]
    detail: Annotated[str, StringConstraints(max_length=200)] = ""


@router.post("/events/{event_id}/proctor/flag", status_code=204)
async def proctor_flag(event_id: UUID, body: FlagIn, request: Request) -> None:
    events, me = await _who(request)
    await _do(events.flag(me, event_id, body.kind, body.detail))


@router.post("/events/{event_id}/proctor/photo", status_code=204)
async def proctor_photo(event_id: UUID, request: Request) -> None:
    events, me = await _who(request)
    image = await request.body()
    if not 100 < len(image) <= MOST_PHOTO or not image.startswith(b"\xff\xd8"):
        raise HTTPException(400, "Send one small JPEG photo.")
    await _do(events.photo(me, event_id, image))


@router.get("/events/{event_id}/proctor/{person}")
async def proctor_log(event_id: UUID, person: UUID, request: Request) -> dict:
    events, me = await _who(request)
    return await _do(events.proctor_log(me, event_id, person))


@router.get("/events/{event_id}/photos/{photo_id}")
async def proctor_photo_image(event_id: UUID, photo_id: int, request: Request) -> Response:
    events, me = await _who(request)
    image = await _do(events.photo_image(me, event_id, photo_id))
    return Response(image, media_type="image/jpeg",
                    headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"})


# ---- Questions written by the AI, for the organizer to check ---------------------------------

GENERATIONS = Limit(8, 3600)  # each person, an hour: the free AI service has a daily limit


class GenerateIn(BaseModel):
    topic: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
    kinds: list[Literal["choice", "answer", "code"]] = Field(min_length=1, max_length=3)
    count: int = Field(5, ge=1, le=10)
    difficulty: Literal["easy", "medium", "hard", "mixed"] = "medium"
    event_kind: Literal["coding", "assessment", "quiz", "quant", "hackathon"] = "quiz"


@router.post("/generate")
async def generate_questions(body: GenerateIn, request: Request) -> dict:
    _, me = await _who(request)
    llm = request.app.state.llm
    if llm is None:
        raise HTTPException(503, "The AI is not set up on this server.")
    wait = GENERATIONS.wait(str(me))
    if wait:
        raise HTTPException(429, f"You can generate questions 8 times an hour. Try again in {int(wait // 60) + 1} minutes.")
    try:
        return await generate(llm, body.topic, list(dict.fromkeys(body.kinds)), body.count,
                              body.difficulty, body.event_kind)
    except LLMError as error:
        raise HTTPException(503, str(error)) from None
