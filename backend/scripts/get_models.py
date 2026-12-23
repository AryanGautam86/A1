"""Downloads the listening model of voice mode ahead of time. Used when the server is built."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402

from app.voice.wake import Ears  # noqa: E402


async def main() -> None:
    async with httpx.AsyncClient(timeout=600) as web:
        await Ears()._download(web)


if __name__ == "__main__":
    asyncio.run(main())
