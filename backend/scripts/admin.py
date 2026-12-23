"""Makes an account an admin and gives it a new admin password, shown only once.

    backend/.venv/Scripts/python backend/scripts/admin.py someone@example.com
    backend/.venv/Scripts/python backend/scripts/admin.py someone@example.com --remove
"""

import asyncio
import secrets
import string
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.accounts import Accounts  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db.pool import connect  # noqa: E402


def new_password() -> str:
    letters = string.ascii_letters + string.digits
    return "-".join("".join(secrets.choice(letters) for _ in range(5)) for _ in range(4))


async def main(email: str, remove: bool) -> None:
    db = await connect()
    try:
        if remove:
            done = await db.execute(
                "UPDATE users SET is_admin = false, admin_password = NULL WHERE email = $1", email
            )
            print("No longer an admin." if done.endswith("1") else "No account has this email.")
            return
        password = new_password()
        hashed = await Accounts(db, get_settings())._hash(password)
        done = await db.execute(
            "UPDATE users SET is_admin = true, admin_password = $2 WHERE email = $1", email, hashed
        )
        if not done.endswith("1"):
            print("No account has this email.")
            return
        print(f"Admin password (shown only now): {password}")
    finally:
        await db.close()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    asyncio.run(main(sys.argv[1].strip().lower(), "--remove" in sys.argv[2:]))
