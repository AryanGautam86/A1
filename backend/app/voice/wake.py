"""Hears the name "A1" on this computer.

Until A1 hears its name, the sound is checked here, in memory, and nothing is kept or sent. Only
what is said after the name goes to the speech service.

Two small free models do the work: one notices speech, the other reads its first words.
"""

import asyncio
import hashlib
import io
import logging
import re
import tarfile
import wave
from collections import deque
from collections.abc import Awaitable, Callable
from pathlib import Path

import httpx
import numpy as np

from app.config import BACKEND_DIR
from app.core.quick import is_quick

log = logging.getLogger("uvicorn.error")

RATE = 16000
WINDOW = 512  # samples in one step of the speech detector (32 ms)
FOLDER = BACKEND_DIR.parent / "data" / "models" / "wake"
_FROM = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
_WORDS = "sherpa-onnx-moonshine-base-en-int8"
_WORD_FILES = (
    "preprocess.onnx", "encode.int8.onnx", "uncached_decode.int8.onnx",
    "cached_decode.int8.onnx", "tokens.txt",
)
DOWNLOADS = {
    "silero_vad.onnx": "9e2449e1087496d8d4caba907f23e0bd3f78d91fa552479bb9c23ac09cbb1fd6",
    f"{_WORDS}.tar.bz2": "21870cecaa2e44e4e2bf63e02d1072bed183ccd10284871353bd9d24dad14e5e",
}

# The name as the models write it. "Hey A1" is often heard as "Hey one" or "Here are one".
_NAME = r"(?:(?:hey|hay|hi|ok|okay|here|k)\b[\s,.-]*)?(?:(?:a|ay|eh|hey|are|k)[\s,.-]*(?:1|one)\b|1\b)"
_GREETED = r"(?:hey|hay|ok|okay|here)[\s,.-]*(?:(?:ya|yeah|you|are)\b[\s,.-]*)*(?:1|one)\b"
STARTS = re.compile(rf"\W*(?:{_NAME}|{_GREETED})", re.I)
# Used only after the name was heard here: the speech service can write "Oh one, ...".
_MISHEARD = re.compile(r"\W*(?:(?:hey|ok|okay)\W+)?\w{1,3}[\s,.-]*(?:1|one)\b", re.I)
# How the speech service often writes "A1" said alone. Used only after the name was heard here.
_LIKE_NAME = re.compile(
    r"\W*(?:(?:hey|ok|okay)\W+)?(?:evan|even|ewan|ewen|evon|avon|ivan|aven|eon|a van|एवन|ए वन)\b\W*",
    re.I,
)
# What the speech service writes for a noise or a breath, without anything said.
_NOT_SAID = re.compile(r"\W*(?:thank you|thanks for watching|you|bye|okay|uh|um|hmm)\W*$", re.I)
INSIDE = re.compile(r"\b(?:a|ay)[\s,.-]*(?:1|one)\b", re.I)
# Words after which the user is probably not finished yet: "play the ...", "call my ...".
UNFINISHED = re.compile(
    r"\b(?:and|or|but|the|a|an|to|of|for|with|in|on|at|my|your|is|are|about|from|then|so|"
    r"because|like|um|uh|er|me|this|that|some|please)\W*$", re.I,
)


def is_called(text: str) -> bool:
    return STARTS.match(text) is not None


def without_name(text: str, called: bool = True) -> str:
    """The request without "A1" in front, and without anything said before the name.

    If the name was not just heard, the text can be an answer such as "1" or "the first one".
    """
    if called:
        found = (
            STARTS.match(text) or INSIDE.search(text[:60]) or _MISHEARD.match(text)
            or _LIKE_NAME.match(text)
        )
    else:
        found = re.match(r"\W*(?:(?:hey|ok|okay)\W+)?a[\s.-]?(?:1|one)\b", text, re.I)
    return (text[found.end():] if found else text).lstrip(" ,.!?;:-–—").strip()


def to_wav(sound: np.ndarray) -> bytes:
    file = io.BytesIO()
    with wave.open(file, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes((np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes())
    return file.getvalue()


class Ears:
    """The two models. They are loaded once, when hands-free mode is first used."""

    def __init__(self, folder: Path = FOLDER):
        self.folder = folder
        self.lock = asyncio.Lock()
        self.words = None

    async def load(self, web: httpx.AsyncClient) -> None:
        async with self.lock:
            if self.words is None:
                await self._download(web)
                self.words = await asyncio.to_thread(self._open)

    async def _download(self, web: httpx.AsyncClient) -> None:
        needed = {
            "silero_vad.onnx": ("silero_vad.onnx",),
            f"{_WORDS}.tar.bz2": tuple(f"{_WORDS}/{name}" for name in _WORD_FILES),
        }
        self.folder.mkdir(parents=True, exist_ok=True)
        for name, digest in DOWNLOADS.items():
            if all((self.folder / file).is_file() for file in needed[name]):
                continue
            part = self.folder / f"{name}.part"
            check = hashlib.sha256()
            async with web.stream("GET", _FROM + name, follow_redirects=True) as response:
                response.raise_for_status()
                with part.open("wb") as file:
                    async for chunk in response.aiter_bytes(2**20):
                        check.update(chunk)
                        file.write(chunk)
            if check.hexdigest() != digest:
                part.unlink()
                raise RuntimeError(f"{name} is not the expected file")
            if name.endswith(".onnx"):
                part.replace(self.folder / name)
            else:
                await asyncio.to_thread(self._unpack, part, needed[name])
                part.unlink()

    def _unpack(self, archive: Path, wanted: tuple[str, ...]) -> None:
        with tarfile.open(archive, "r:bz2") as tar:
            for name in wanted:
                tar.extract(tar.getmember(name), self.folder, filter="data")

    def _open(self):
        import sherpa_onnx

        model = self.folder / _WORDS
        return sherpa_onnx.OfflineRecognizer.from_moonshine(
            preprocessor=str(model / "preprocess.onnx"),
            encoder=str(model / "encode.int8.onnx"),
            uncached_decoder=str(model / "uncached_decode.int8.onnx"),
            cached_decoder=str(model / "cached_decode.int8.onnx"),
            tokens=str(model / "tokens.txt"),
            num_threads=2,
        )

    def new_detector(self):
        import sherpa_onnx

        config = sherpa_onnx.VadModelConfig()
        config.silero_vad.model = str(self.folder / "silero_vad.onnx")
        config.silero_vad.min_silence_duration = 0.2
        config.silero_vad.min_speech_duration = 0.1
        config.silero_vad.max_speech_duration = 60
        config.sample_rate = RATE
        detector = sherpa_onnx.VoiceActivityDetector(config, buffer_size_in_seconds=90)

        def speaking(window: np.ndarray) -> bool:
            detector.accept_waveform(window)
            while not detector.empty():
                detector.pop()  # the Listener keeps its own copy of what it needs
            return detector.is_speech_detected()

        return speaking

    async def read(self, sound: np.ndarray) -> str:
        def work() -> str:
            stream = self.words.create_stream()
            # A quiet start helps the model to catch the very first sound.
            stream.accept_waveform(RATE, np.concatenate([np.zeros(RATE // 5, np.float32), sound]))
            self.words.decode_stream(stream)
            return stream.result.text

        return await asyncio.to_thread(work)


class Listener:
    """Follows one microphone: waits for the name, then collects the request."""

    BEFORE = 0.4  # seconds kept from before the speech detector reacts
    CHECKS = (1.2, 2.0)  # seconds of speech after which the first words are read
    LOOK_BACK = 1.6  # while A1 talks, the name can come at any moment
    EVERY = 1.0  # seconds between looks over music or a voice that goes on
    LOUD_LONGEST = 4.0  # over music a request has no silence at its end
    MUSIC = 10.0  # seconds after long sound in which a short pause does not end the song
    END = 0.6  # seconds of silence that end a request
    UNFINISHED_END = 0.9  # when the last word sounds unfinished, such as "and" or "the"
    READ_HERE = 8.0  # a request this short is read here first, which takes a moment only
    PATIENCE = 6.0  # seconds to wait for a request after the name
    LONGEST = 30.0
    AWAKE = 60.0  # after the name, a request or A1's answer, the next request needs no name this long
    AWAKE_LONGEST = 8.0
    TAIL = 2.0  # sound that stops this soon after A1 stopped talking was A1's own voice  # a request without the name that goes on longer is a song, not the user

    def __init__(
        self,
        speaking: Callable[[np.ndarray], bool],
        read: Callable[[np.ndarray], Awaitable[str]],
        understand: Callable[[bytes], Awaitable[str]],
        send: Callable[[dict], Awaitable[None]],
    ):
        self.speaking, self.read, self.understand, self.send = speaking, read, understand, send
        self.a1_talks = False
        self.music = 0  # windows left in which a song probably plays
        self.awake = 0  # windows left in which a request needs no name
        self.rest = np.zeros(0, np.float32)
        self.recent: deque[np.ndarray] = deque(maxlen=self._windows(self.BEFORE))
        self._wait()

    @staticmethod
    def _windows(seconds: float) -> int:
        return int(seconds * RATE / WINDOW)

    def _wait(self) -> None:
        """Back to waiting for the name."""
        self.sound: list[np.ndarray] = []  # the current speech
        self.called = False
        self.named = False  # this speech has the name in it
        self.free = False  # this request started without the name, in the 2 minutes after one
        self.ignore = False  # this speech does not start with the name: watch only its end
        self.loud = False  # the name came over music, so silence may never end the request
        self.words = ""  # over music, what the request said at the last look
        self.checked = 0
        self.silent = 0
        self.patience = 0
        self.heard: str | None = None  # read here at the end of the request
        self.tail = 0  # windows in which sound after A1 stopped may still be its own voice

    def expect_answer(self) -> None:
        """A1 asked a question, so the answer needs no name."""
        self._wait()
        self.called = True

    def talks(self, on: bool) -> None:
        if self.a1_talks and not on and self.awake:
            self.awake = self._windows(self.AWAKE)  # the minute starts when A1 has answered
        self.a1_talks = on
        if not on and self.sound and not self.called:
            # The sound goes on without A1, such as a song: keep watching it for the name.
            self.ignore, self.checked = True, 0
            self.tail = self._windows(self.TAIL)

    def forget(self) -> None:
        self.recent.clear()
        self.rest = self.rest[:0]
        self._wait()

    async def feed(self, samples: np.ndarray) -> None:
        self.rest = np.concatenate([self.rest, samples])
        while len(self.rest) >= WINDOW:
            window, self.rest = self.rest[:WINDOW], self.rest[WINDOW:]
            await self._step(window, self.speaking(window))

    async def _step(self, window: np.ndarray, speech: bool) -> None:
        self.recent.append(window)
        if self.ignore and self.tail:
            self.tail -= 1  # not yet known whether this is a song or the end of A1's voice
        elif self.ignore:
            self.music = self._windows(self.MUSIC)
        elif self.music:
            self.music -= 1
        if self.awake and not self.a1_talks:  # while A1 answers, the minute waits
            self.awake -= 1
        if self.called:
            await self._collect(window, speech)
        elif not speech:
            if self.sound and (not self.ignore or self.checked >= self._windows(0.3)):
                await self._check()  # a short call, such as just "A1", or the end of a song's line
            if not self.called:
                if self.ignore and self.tail:
                    self.music = 0  # it stopped soon after A1: A1's own voice, not a song
                self._wait()
        else:
            if not self.sound and self.awake and not self.a1_talks and not self.music:
                # Soon after the last request: whatever the user says now is the next one.
                self.called = self.free = True
                self.silent = self.patience = 0
                self.sound = list(self.recent)
                return
            if not self.sound:
                self.sound = list(self.recent)
            else:
                self.sound.append(window)
            spoken = len(self.sound) - self.recent.maxlen
            if self.a1_talks or self.ignore:
                # While A1 talks, or a song plays, the name can come at any moment.
                self.sound = self.sound[-self._windows(self.LOOK_BACK):]
                self.checked += 1
                if self.checked >= self._windows(0.7 if self.a1_talks else self.EVERY):
                    self.checked = 0
                    await self._check()
            elif spoken >= self._windows(self.CHECKS[self.checked]):
                self.checked += 1
                await self._check()
                if not self.called and self.checked == len(self.CHECKS):
                    self.ignore, self.checked = True, 0

    async def _check(self) -> None:
        text = await self.read(np.concatenate(self.sound))
        # While A1 talks or a song plays, the name can be in the middle of what was heard.
        if is_called(text) or ((self.a1_talks or self.music) and INSIDE.search(text)):
            self.called = self.named = True
            self.loud = self.music > 0 and not self.a1_talks
            self.silent = self.patience = 0
            self.checked = 0
            self.awake = self._windows(self.AWAKE)
            await self.send({"type": "wake"})

    async def _said_all(self) -> bool:
        """Over music: the request ends when its words stop changing, or after a few seconds."""
        after = len(self.sound) - self._windows(self.LOOK_BACK)
        if after >= self._windows(self.LOUD_LONGEST):
            return True
        self.checked += 1
        if after < self._windows(1.0) or self.checked < self._windows(0.7):
            return False
        self.checked = 0
        words = re.sub(r"\W+", " ", await self.read(np.concatenate(self.sound))).strip().lower()
        same = words == self.words
        self.words = words
        return same

    async def _finished(self) -> bool:
        """After a short pause: True unless the words so far sound unfinished.

        A short request is read here once, which also lets a command skip the speech service.
        """
        if self.loud or len(self.sound) >= self._windows(self.LONGEST):
            return True
        if len(self.sound) > self._windows(self.READ_HERE + self.BEFORE):
            return self.silent >= self._windows(self.UNFINISHED_END - 0.2)
        if self.heard is None:
            self.heard = (await self.read(np.concatenate(self.sound))).strip()
        return (
            UNFINISHED.search(self.heard) is None
            or self.silent >= self._windows(self.UNFINISHED_END - 0.2)
        )

    async def _collect(self, window: np.ndarray, speech: bool) -> None:
        if not self.sound:
            if not speech:
                self.patience += 1
                if self.patience >= self._windows(self.PATIENCE):
                    self._wait()
                    await self.send({"type": "sleep"})
                return
            self.sound = list(self.recent)
        else:
            self.sound.append(window)
        self.silent = 0 if speech else self.silent + 1
        if speech:
            self.heard = None  # the user goes on, so it is read again at the next pause
        if self.free and len(self.sound) >= self._windows(self.AWAKE_LONGEST):
            # No pause for this long: a song or a video, not the user. Nothing is sent.
            self._wait()
            self.ignore, self.music = True, self._windows(self.MUSIC)
            return
        # The detector itself waits 0.2 s before it reports silence.
        if self.silent < self._windows(self.END - 0.2) and len(self.sound) < self._windows(
            self.LONGEST
        ) and not (self.loud and await self._said_all()):
            return
        if not await self._finished():
            return
        sound = np.concatenate(self.sound)
        named, loud, free, heard = self.named, self.loud, self.free, self.heard
        self._wait()
        await self.send({"type": "understanding"})
        if heard is not None and is_quick(without_name(heard, named or free)):
            # A short command such as "pause", read here: the speech service is not needed.
            text = without_name(heard, named or free)
        else:
            text = without_name(await self.understand(to_wav(sound)), named or free)
        if free and (not re.search(r"\w", text) or _NOT_SAID.match(text)):
            await self.send({"type": "sleep"})  # a noise, not words: A1 keeps listening
        elif re.search(r"\w", text):
            self.awake = self._windows(self.AWAKE)
            await self.send({"type": "command", "text": text})
        else:
            # Only the name was said. The request comes now.
            self.called, self.loud = True, loud
            await self.send({"type": "wake", "again": True})
