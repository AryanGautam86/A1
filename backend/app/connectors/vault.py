"""Encrypts sign-ins before they are stored in the database.

The key stays in data/ on this computer, so neither place is enough on its own.
"""

import json
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from app.config import BACKEND_DIR

KEY_FILE = BACKEND_DIR.parent / "data" / "connection.key"


def load_key(path: Path = KEY_FILE) -> bytes:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(Fernet.generate_key())
    return path.read_bytes().strip()


def encrypt(value: dict, path: Path = KEY_FILE) -> bytes:
    return Fernet(load_key(path)).encrypt(json.dumps(value).encode())


def decrypt(data: bytes | None, path: Path = KEY_FILE) -> dict | None:
    """Returns None if it cannot be read, for example because the key file was deleted."""
    try:
        return json.loads(Fernet(load_key(path)).decrypt(data or b""))
    except (InvalidToken, ValueError):
        return None
