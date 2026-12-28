"""Gives every fictional staff account the DEMO_PASSWORD from .env.

Run from the project folder:  python -m scripts.set_demo_passwords
"""

import psycopg

from app.config import load_database_settings, read_setting
from app.database import connect
from app.services.passwords import hash_password
from scripts.add_starter_data import EMAIL_DOMAIN, STAFF

SHORTEST_ALLOWED = 12


def set_demo_passwords(connection: psycopg.Connection, password: str) -> int:
    """Set the password for the starter accounts and return how many. The caller commits."""
    if password.startswith("replace-with"):
        raise RuntimeError("Choose your own DEMO_PASSWORD in .env and save the file.")
    if len(password) < SHORTEST_ALLOWED:
        raise RuntimeError(f"DEMO_PASSWORD needs at least {SHORTEST_ALLOWED} characters.")

    changed = 0
    for _, email_name, *_ in STAFF:
        changed += connection.execute(
            "UPDATE staff SET password_hash = %s WHERE email = %s",
            (hash_password(password), f"{email_name}@{EMAIL_DOMAIN}"),
        ).rowcount
    return changed


def main() -> None:
    settings = load_database_settings()
    with connect(settings) as connection:
        changed = set_demo_passwords(connection, read_setting("DEMO_PASSWORD"))

    print(f"Database: {settings.name}")
    print(f"  Passwords set for {changed} fictional accounts.")


if __name__ == "__main__":
    main()
