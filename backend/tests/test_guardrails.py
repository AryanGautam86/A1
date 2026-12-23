"""The input check for harm and the output check for false claims."""

import asyncio

import httpx
import pytest

from app.guardrails.harm import HarmCheck
from app.guardrails.output import correction


@pytest.mark.parametrize(
    "answer",
    [
        "I've sent the email to Priya.", "I have successfully sent it.", "Email sent!",
        "Your email was sent to Priya.", "The message has been sent.", "Done.\nSent to Priya.",
        "I\u2019ve emailed Priya the address.",
    ],
)
def test_a_false_claim_of_sending_is_corrected(answer):
    assert "no email or message was sent" in correction(answer, {"gmail_search", "gmail_create_draft"})
    assert correction("The message has been sent.", {"send_whatsapp"}) == ""
    assert correction(answer, {"gmail_send"}) == ""


@pytest.mark.parametrize(
    "answer",
    [
        "I've added the meeting to your calendar.", "Your dentist appointment has been moved to 5.",
        "I cancelled the call with Ravi.", "Meeting created for Friday.",
    ],
)
def test_a_false_claim_about_the_calendar_is_corrected(answer):
    assert "calendar was changed" in correction(answer, {"calendar_list"})
    assert correction(answer, {"calendar_update"}) == ""


@pytest.mark.parametrize(
    "answer",
    [
        "The email was not sent.", "I haven't sent the email.", "Shall I send the email?",
        "I'll send it once you approve.", "The email will be sent after you approve it.",
        "I saved a draft. It has not been sent.", "Priya sent you an email about lunch.",
        "I already sent that email earlier.", "You have a meeting at 5.",
        "Priya created the event on Monday.", "The total is 15.", "Ravi emailed you the bill.",
    ],
)
def test_normal_answers_are_left_alone(answer):
    assert correction(answer, set()) == ""


def verdict(reply):
    async def go():
        transport = httpx.MockTransport(reply)
        async with httpx.AsyncClient(transport=transport, base_url="https://x") as client:
            return await HarmCheck(client).check("hello")

    return asyncio.run(go())


def test_the_harm_check_reads_one_word_and_survives_problems():
    def says(text):
        return lambda r: httpx.Response(200, json={"choices": [{"message": {"content": text}}]})

    def offline(request):
        raise httpx.ConnectError("no")

    assert verdict(says("HARMFUL")) == "harmful"
    assert verdict(says(" self_harm. ")) == "self_harm"
    assert verdict(says("OK")) == "ok"
    for problem in (says("maybe"), says(None), offline, lambda r: httpx.Response(429)):
        assert verdict(problem) == "unknown"
