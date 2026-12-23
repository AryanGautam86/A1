"""Turns text into numbers, so that memories can be found by meaning.

The model runs on this computer. It is downloaded once (about 240 MB) and the
text never leaves the computer.
"""

import asyncio
import logging
import os

from app.config import BACKEND_DIR

log = logging.getLogger("uvicorn.error")

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CACHE = BACKEND_DIR.parent / "data" / "models"


def _text(vector) -> str:
    """The form that pgvector reads."""
    return "[" + ",".join(f"{x:.6f}" for x in vector) + "]"


class Embedder:
    """`embed` returns None until the model is ready. Search then uses words only."""

    def __init__(self):
        self._model = None
        self._loaded = asyncio.Event()

    def skip(self) -> None:
        """No model on a small server: search uses words only, without waiting."""
        self._loaded.set()

    async def load(self) -> None:
        try:
            self._model = await asyncio.to_thread(self._load)
        except Exception as error:
            log.error("Memory search will use words only: %s", type(error).__name__)
        finally:
            self._loaded.set()

    @staticmethod
    def _load():
        os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
        os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
        from fastembed import TextEmbedding  # slow to import, so only when needed

        try:
            # Use the copy on disk without contacting the internet.
            return TextEmbedding(MODEL, cache_dir=str(CACHE), threads=2, local_files_only=True)
        except Exception:
            log.warning("Downloading the memory search model (about 240 MB, once)")
            return TextEmbedding(MODEL, cache_dir=str(CACHE), threads=2)

    async def embed(self, text: str) -> str | None:
        """Returns the vector in the form pgvector reads."""
        if self._model is None:
            return None
        vector = await asyncio.to_thread(lambda: next(iter(self._model.embed([text[:1000]]))))
        return _text(vector)

    async def embed_many(self, texts: list[str]) -> list[str | None]:
        """For uploaded documents. Waits a while if the model is still loading."""
        if not texts:
            return []
        try:
            await asyncio.wait_for(self._loaded.wait(), 60)
        except TimeoutError:
            log.warning("The search model is not ready. This file can be searched by words only.")
        if self._model is None:
            return [None] * len(texts)
        vectors = await asyncio.to_thread(lambda: list(self._model.embed(texts, batch_size=32)))
        return [_text(vector) for vector in vectors]
