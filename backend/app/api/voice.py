"""Turns a recording into text, and hands-free mode. The audio is never saved.

Hands-free, the browser sends:  sound (16-bit, 16 kHz, one channel) and
    {"type": "talking", "on"}   A1 started or stopped speaking
    {"type": "answer"}          A1 asked something, so the answer needs no name
    {"type": "forget"}          drop what was heard
The backend sends:  ready, wake, sleep, understanding, command, error
"""

import json
import logging

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect

from app.api.security import origin_allowed, require_allowed_origin
from app.voice.stt.groq import SpeechError
from app.voice.wake import Listener

log = logging.getLogger("uvicorn.error")

router = APIRouter()
MAX_BYTES = 10 * 1024 * 1024
AUDIO_TYPES = {"audio/webm", "audio/ogg", "audio/mp4", "audio/wav"}


@router.post("/voice/transcribe", dependencies=[Depends(require_allowed_origin)])
async def transcribe(request: Request) -> dict[str, str]:
    content_type = request.headers.get("content-type", "")
    if content_type.split(";")[0] not in AUDIO_TYPES:
        raise HTTPException(415, "This audio format is not supported.")
    if request.app.state.speech is None:
        raise HTTPException(503, "Speech is not connected. Check GROQ_API_KEY in backend/.env.")
    audio = bytearray()
    async for chunk in request.stream():
        audio += chunk
        if len(audio) > MAX_BYTES:
            raise HTTPException(413, "The recording is too long.")
    if not audio:
        raise HTTPException(400, "The recording is empty.")
    try:
        return {"text": await request.app.state.speech.transcribe(bytes(audio), content_type)}
    except SpeechError as error:
        raise HTTPException(502, str(error)) from error


@router.websocket("/voice/listen")
async def listen(socket: WebSocket) -> None:
    if not origin_allowed(socket):
        await socket.close(1008)
        return
    await socket.accept()
    state = socket.app.state
    try:
        if state.speech is None:
            await socket.send_json(
                {"type": "error", "stop": True,
                 "message": "Speech is not connected. Check GROQ_API_KEY in backend/.env."}
            )
            return
        try:
            await state.ears.load(state.web)
        except Exception as error:
            log.error("Hands-free mode could not start: %s", type(error).__name__)
            await socket.send_json(
                {"type": "error", "stop": True,
                 "message": "The listening model could not be loaded. Check the internet and "
                            "try again."}
            )
            return
        listener = Listener(
            state.ears.new_detector(),
            state.ears.read,
            lambda sound: state.speech.transcribe(sound, "audio/wav"),
            socket.send_json,
        )
        await socket.send_json({"type": "ready"})
        while True:
            message = await socket.receive()
            if message["type"] == "websocket.disconnect":
                return
            if sound := message.get("bytes"):
                samples = np.frombuffer(sound[: len(sound) // 2 * 2], "<i2")
                try:
                    await listener.feed(samples.astype(np.float32) / 32768)
                except SpeechError as error:
                    await socket.send_json({"type": "error", "message": str(error)})
                continue
            match json.loads(message.get("text") or "{}"):
                case {"type": "talking", "on": bool(on)}:
                    listener.talks(on)
                case {"type": "answer"}:
                    listener.expect_answer()
                case {"type": "forget"}:
                    listener.forget()
    except (WebSocketDisconnect, RuntimeError, ValueError):
        pass
