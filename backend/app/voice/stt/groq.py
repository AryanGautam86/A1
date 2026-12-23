"""Speech-to-text with Whisper on Groq."""

import logging

import httpx

log = logging.getLogger("uvicorn.error")


class SpeechError(Exception):
    """The message is safe to show to the user."""


class GroqSpeechToText:
    def __init__(self, client: httpx.AsyncClient, model: str):
        self.client = client
        self.model = model

    async def transcribe(self, audio: bytes, content_type: str) -> str:
        extension = content_type.split(";")[0].split("/")[-1]
        try:
            response = await self.client.post(
                "/audio/transcriptions",
                data={"model": self.model, "response_format": "json", "temperature": "0"},
                files={"file": (f"speech.{extension}", audio, content_type)},
            )
        except httpx.HTTPError as error:
            raise SpeechError("Could not reach the speech service.") from error
        if response.status_code == 429:
            raise SpeechError("The free speech limit is used up for now. Please type instead.")
        if response.status_code != 200:
            log.error("Groq speech returned %s: %s", response.status_code, response.text[:300])
            raise SpeechError("The recording could not be understood. Please try again.")
        return response.json()["text"].strip()
