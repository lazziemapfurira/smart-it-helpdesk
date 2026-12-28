"""Reads the app's settings from .env, so no secret is written in the code."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_FOLDER = Path(__file__).resolve().parent.parent

# Copies the lines of .env into environment variables. A variable that is
# already set on the computer wins over the one in the file.
load_dotenv(PROJECT_FOLDER / ".env")


@dataclass(frozen=True)
class DatabaseSettings:
    host: str
    port: str
    name: str
    user: str
    # repr=False keeps the password out of printed output and error messages.
    password: str = field(repr=False)


def read_setting(name: str) -> str:
    """Return one setting, or stop with a message that says which is missing."""
    value = os.environ.get(name, "")
    if not value:
        raise RuntimeError(f"{name} is missing. Add it to .env (see .env.example).")
    return value


def load_database_settings() -> DatabaseSettings:
    return DatabaseSettings(
        host=read_setting("DB_HOST"),
        port=read_setting("DB_PORT"),
        name=read_setting("DB_NAME"),
        user=read_setting("DB_USER"),
        password=read_setting("DB_PASSWORD"),
    )


def load_session_secret() -> str:
    """Return the key that signs login cookies. A guessable key would be unsafe."""
    secret = read_setting("SESSION_SECRET")
    if len(secret) < 40 or secret.startswith("replace-with"):
        raise RuntimeError("SESSION_SECRET must be a long random value (see .env.example).")
    return secret
