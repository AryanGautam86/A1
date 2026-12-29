"""Starts A1 on a server, such as Render: updates the database, then serves the page and the API.

On your own laptop, use "Start A1.cmd" instead.
"""

import asyncio
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
os.chdir(BACKEND)
sys.path.insert(0, str(BACKEND))


def main() -> None:
    from app.db.migrate import migrate

    if names := asyncio.run(migrate()):
        print("Database updated: " + ", ".join(names), flush=True)

    import uvicorn

    # Render sends the visitor's address and https through its own proxy.
    uvicorn.run(
        "app.main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")),
        proxy_headers=True, forwarded_allow_ips="*", ws_max_size=4 * 1024 * 1024,
    )


if __name__ == "__main__":
    main()
